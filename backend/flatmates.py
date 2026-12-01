"""Flatmate matching: tenants describe their habits, we rank other tenants in the same city by how well they would get along.
Contact details stay hidden until BOTH people say they are interested."""
import time
from contextlib import closing
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from accounts import _con, current_user, row, rows, write

SCHEMA = """
CREATE TABLE IF NOT EXISTS flatmate_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id), city TEXT NOT NULL, budget REAL NOT NULL, sleep TEXT NOT NULL,
  food TEXT NOT NULL, smoking TEXT NOT NULL, clean INTEGER NOT NULL, guests TEXT NOT NULL, gender TEXT NOT NULL,
  same_gender_only INTEGER NOT NULL DEFAULT 0, about TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS flatmate_interest (
  from_id INTEGER NOT NULL REFERENCES users(id), to_id INTEGER NOT NULL REFERENCES users(id), created REAL NOT NULL,
  PRIMARY KEY (from_id, to_id));
"""


def init_flatmates():
    with closing(_con()) as con:
        con.executescript(SCHEMA)


# ---------- compatibility (pure functions, no database) ----------
WEIGHTS = {"sleep": 4, "food": 3, "smoking": 4, "clean": 4, "guests": 3, "budget": 2}
SLEEP = {("early", "early"): 100, ("late", "late"): 100, ("flexible", "flexible"): 100,
         ("early", "flexible"): 80, ("late", "flexible"): 80, ("early", "late"): 20}
SMOKING = {("no", "no"): 100, ("no", "outside"): 70, ("no", "yes"): 0,
           ("outside", "outside"): 100, ("outside", "yes"): 60, ("yes", "yes"): 100}
GUESTS = {"rarely": 0, "sometimes": 1, "often": 2}
STRENGTH = {"sleep": "Similar sleep schedules", "food": "Same food habits", "smoking": "Same view on smoking",
            "clean": "Similar cleanliness standards", "guests": "Similar about guests", "budget": "Similar budgets"}
TRADEOFF = {"sleep": "Different sleep schedules", "food": "Different food habits (veg and non-veg)",
            "smoking": "Different views on smoking", "clean": "Different cleanliness standards",
            "guests": "Different about guests", "budget": "Budgets are far apart"}


def lookup(table, a, b):
    return table[(a, b)] if (a, b) in table else table[(b, a)]


def compatible(a, b) -> bool:
    """Hard rules: smoking indoors vs a smoke-free person, and same-gender-only preferences, in either direction."""
    if {a["smoking"], b["smoking"]} == {"no", "yes"}:
        return False
    return not ((a["same_gender_only"] and a["gender"] != b["gender"]) or (b["same_gender_only"] and a["gender"] != b["gender"]))


def compat(a, b) -> dict:
    s = {
        "sleep": lookup(SLEEP, a["sleep"], b["sleep"]),
        "food": 100 if a["food"] == b["food"] else 35,
        "smoking": lookup(SMOKING, a["smoking"], b["smoking"]),
        "clean": max(0, 100 - 25 * abs(a["clean"] - b["clean"])),
        "guests": 100 - 50 * abs(GUESTS[a["guests"]] - GUESTS[b["guests"]]),
        "budget": round(100 * min(a["budget"], b["budget"]) / max(a["budget"], b["budget"])),
    }
    score = sum(WEIGHTS[k] * s[k] for k in s) / sum(WEIGHTS.values())
    strengths = sorted((k for k in s if s[k] >= 80), key=lambda k: -WEIGHTS[k] * s[k])[:3]
    tradeoffs = sorted((k for k in s if s[k] < 50), key=lambda k: s[k])[:2]
    return {"score": round(score, 1), "breakdown": s, "strengths": [STRENGTH[k] for k in strengths], "tradeoffs": [TRADEOFF[k] for k in tradeoffs]}


def rank(me, others):
    out = [{**o, **compat(me, o)} for o in others if o["user_id"] != me["user_id"] and o["city"] == me["city"] and compatible(me, o)]
    return sorted(out, key=lambda o: -o["score"])


def short_name(name: str) -> str:
    parts = name.split()
    return parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")


# ---------- routes ----------
class FlatmateIn(BaseModel):
    city: str
    budget: float = Field(gt=0, le=1e6)  # what they can pay a month as their share of rent
    sleep: Literal["early", "flexible", "late"]
    food: Literal["veg", "non_veg"]
    smoking: Literal["no", "outside", "yes"]
    clean: int = Field(ge=1, le=5)
    guests: Literal["rarely", "sometimes", "often"]
    gender: Literal["woman", "man", "other"]
    same_gender_only: bool = False
    about: str = Field("", max_length=300)


def tenant_only(u=Depends(current_user)):
    if u["role"] != "tenant":
        raise HTTPException(403, "Flatmate matching is for tenants")
    return u


def profile_of(uid: int):
    return row("SELECT * FROM flatmate_profiles WHERE user_id = ?", (uid,))


router = APIRouter(prefix="/flatmates")


@router.get("/me")
def my_profile(u=Depends(tenant_only)):
    return {"profile": profile_of(u["id"])}


@router.post("/me")
def save_profile(body: FlatmateIn, u=Depends(tenant_only)):
    from listings import SEED  # imported here because listings imports accounts too

    if body.city not in SEED["hubs"]:
        raise HTTPException(422, f"Unknown city, choose one of {list(SEED['hubs'])}")
    v = body.model_dump()
    v["same_gender_only"], v["about"] = int(v["same_gender_only"]), v["about"].strip()
    write(f"""INSERT INTO flatmate_profiles (user_id, {', '.join(v)}, created) VALUES (?, {', '.join('?' * len(v))}, ?)
              ON CONFLICT(user_id) DO UPDATE SET {', '.join(f'{k} = excluded.{k}' for k in v)}""",
          (u["id"], *v.values(), time.time()))
    return {"ok": True}


@router.delete("/me")
def delete_profile(u=Depends(tenant_only)):
    write("DELETE FROM flatmate_profiles WHERE user_id = ?", (u["id"],))
    write("DELETE FROM flatmate_interest WHERE from_id = ? OR to_id = ?", (u["id"], u["id"]))
    return {"ok": True}


@router.get("/matches")
def matches(u=Depends(tenant_only)):
    me = profile_of(u["id"])
    if not me:
        raise HTTPException(404, "Create your flatmate profile first")
    others = rows("""SELECT p.*, u.name, u.email FROM flatmate_profiles p JOIN users u ON u.id = p.user_id
                     WHERE p.city = ? AND p.user_id != ?""", (me["city"], u["id"]))
    mine = {r["to_id"] for r in rows("SELECT to_id FROM flatmate_interest WHERE from_id = ?", (u["id"],))}
    theirs = {r["from_id"] for r in rows("SELECT from_id FROM flatmate_interest WHERE to_id = ?", (u["id"],))}
    out = []
    for m in rank(me, others)[:30]:
        mutual = m["user_id"] in mine and m["user_id"] in theirs
        out.append({
            "user_id": m["user_id"], "name": m["name"] if mutual else short_name(m["name"]), "email": m["email"] if mutual else None,
            **{k: m[k] for k in ("budget", "sleep", "food", "smoking", "clean", "guests", "gender", "about", "score", "breakdown", "strengths", "tradeoffs")},
            "i_interested": m["user_id"] in mine, "mutual": mutual,
        })
    return out


@router.post("/{uid}/interest")
def interested(uid: int, u=Depends(tenant_only)):
    if uid == u["id"] or not profile_of(u["id"]) or not profile_of(uid):
        raise HTTPException(404, "Profile not found. Create yours first, and pick someone from your matches.")
    write("INSERT OR IGNORE INTO flatmate_interest VALUES (?, ?, ?)", (u["id"], uid, time.time()))
    return {"ok": True}


@router.delete("/{uid}/interest")
def not_interested(uid: int, u=Depends(tenant_only)):
    write("DELETE FROM flatmate_interest WHERE from_id = ? AND to_id = ?", (u["id"], uid))
    return {"ok": True}
