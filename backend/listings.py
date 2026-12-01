"""Listings in the database (sample data + homes owners add), house rules, saves and broker reports."""
import json
import time
from contextlib import closing
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from accounts import _con, current_user, row, rows, write

SEED = json.loads((Path(__file__).parent / "data" / "listings.json").read_text())
AMENITIES = SEED["amenities"]
RATED = ["schools", "safety", "transit", "green", "lifestyle"]
HIDE_AFTER_REPORTS = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
  id INTEGER PRIMARY KEY, owner_id INTEGER REFERENCES users(id), title TEXT NOT NULL, city TEXT NOT NULL, locality TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('rent', 'buy')), lat REAL NOT NULL, lng REAL NOT NULL, price REAL NOT NULL,
  bhk INTEGER NOT NULL, area INTEGER NOT NULL, furnishing TEXT NOT NULL, possession TEXT NOT NULL, amenities TEXT NOT NULL,
  growth REAL NOT NULL, schools INTEGER NOT NULL, safety INTEGER NOT NULL, transit INTEGER NOT NULL, green INTEGER NOT NULL,
  lifestyle INTEGER NOT NULL, rules TEXT NOT NULL DEFAULT '{}', sample INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS saves (
  user_id INTEGER NOT NULL REFERENCES users(id), listing_id INTEGER NOT NULL REFERENCES listings(id), created REAL NOT NULL,
  PRIMARY KEY (user_id, listing_id));
CREATE TABLE IF NOT EXISTS reports (
  listing_id INTEGER NOT NULL REFERENCES listings(id), user_id INTEGER NOT NULL REFERENCES users(id),
  reason TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY (listing_id, user_id));
CREATE TABLE IF NOT EXISTS search_events (
  id INTEGER PRIMARY KEY, user_id INTEGER, city TEXT, mode TEXT, budget REAL, created REAL NOT NULL);
"""
COLS = ["title", "city", "locality", "mode", "lat", "lng", "price", "bhk", "area", "furnishing", "possession", "amenities",
        "growth", *RATED, "rules"]


def init_listings():
    with closing(_con()) as con:
        con.executescript(SCHEMA)
    if not row("SELECT 1 FROM listings LIMIT 1"):
        for l in SEED["listings"]:
            v = {**l, "amenities": json.dumps(l["amenities"]), "rules": json.dumps(l.get("rules") or {})}
            write(f"INSERT INTO listings (id, {', '.join(COLS)}, sample, created) VALUES (?, {', '.join('?' * len(COLS))}, 1, ?)",
                  (l["id"], *[v[c] for c in COLS], time.time()))


def load(where: str = "l.active = 1", args=()):
    """Listings as plain dicts, ready for scoring. `where` is always a constant from this codebase, never user input."""
    out = rows(f"""SELECT l.*, COALESCE(u.verified, 0) AS owner_verified, u.name AS owner_name
                   FROM listings l LEFT JOIN users u ON u.id = l.owner_id WHERE {where}""", args)
    for l in out:
        l["amenities"], l["rules"] = json.loads(l["amenities"]), json.loads(l["rules"])
        l["sample"], l["owner_verified"], l["active"] = bool(l["sample"]), bool(l["owner_verified"]), bool(l["active"])
    return out


# ---------- creating and editing ----------
class Rules(BaseModel):
    bachelors_ok: bool = True
    veg_only: bool = False
    pets_ok: bool = True
    gate_closes: Optional[str] = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ListingIn(BaseModel):
    mode: Literal["rent", "buy"]
    city: str
    locality: str
    price: float = Field(gt=0, le=1e10)
    bhk: int = Field(ge=1, le=10)
    area: int = Field(ge=100, le=20000)
    furnishing: Literal["unfurnished", "semi", "full"]
    possession: Literal["ready", "under_construction"] = "ready"
    amenities: List[str] = []
    rules: Rules = Rules()


def locality_profile(city: str, locality: str):
    """Owners can't rate schools or transit themselves, so a new home borrows its locality's averages."""
    s = row(f"""SELECT COUNT(*) AS n, AVG(lat) AS lat, AVG(lng) AS lng, AVG(growth) AS growth,
                {', '.join(f'AVG({k}) AS {k}' for k in RATED)} FROM listings WHERE sample = 1 AND city = ? AND locality = ?""",
            (city, locality))
    if not s["n"]:
        raise HTTPException(422, f"Unknown locality {locality!r} in {city}. Pick one from the list.")
    return {"lat": round(s["lat"], 5), "lng": round(s["lng"], 5), "growth": round(s["growth"], 1), **{k: round(s[k]) for k in RATED}}


class Measured(BaseModel):
    """Real figures an admin can supply per home; anything left out falls back to the locality's sample averages."""
    lat: Optional[float] = Field(None, ge=6, le=38)
    lng: Optional[float] = Field(None, ge=68, le=98)
    schools: Optional[int] = Field(None, ge=0, le=10)
    safety: Optional[int] = Field(None, ge=0, le=10)
    transit: Optional[int] = Field(None, ge=0, le=10)
    green: Optional[int] = Field(None, ge=0, le=10)
    lifestyle: Optional[int] = Field(None, ge=0, le=10)

    @model_validator(mode="after")
    def both_coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("give both lat and lng, or neither")
        return self


def listing_values(body: ListingIn, measured: Optional[Measured] = None):
    bad = set(body.amenities) - set(AMENITIES)
    if bad:
        raise HTTPException(422, f"Unknown amenities: {sorted(bad)}")
    return {"title": f"{body.bhk} BHK in {body.locality}", "city": body.city, "locality": body.locality, "mode": body.mode,
            "price": body.price, "bhk": body.bhk, "area": body.area, "furnishing": body.furnishing,
            "possession": "ready" if body.mode == "rent" else body.possession,
            "amenities": json.dumps(sorted(set(body.amenities))), "rules": body.rules.model_dump_json(),
            **locality_profile(body.city, body.locality), **(measured.model_dump(exclude_none=True) if measured else {})}


def insert_listing(body: ListingIn, owner_id: Optional[int], measured: Optional[Measured] = None):
    v = listing_values(body, measured)
    return write(f"INSERT INTO listings ({', '.join(v)}, owner_id, created) VALUES ({', '.join('?' * len(v))}, ?, ?)",
                 (*v.values(), owner_id, time.time()))


def own_listing(lid: int, u):
    l = row("SELECT owner_id FROM listings WHERE id = ?", (lid,))
    if not l:
        raise HTTPException(404, "Listing not found")
    if l["owner_id"] != u["id"] and not u["is_admin"]:
        raise HTTPException(403, "Not your listing")


# ---------- routes ----------
router = APIRouter()


@router.get("/localities")
def localities():
    out = {}
    for r in rows("SELECT DISTINCT city, locality FROM listings WHERE sample = 1 ORDER BY city, locality"):
        out.setdefault(r["city"], []).append(r["locality"])
    return out


@router.get("/listings")
def list_listings(city: Optional[str] = None, mode: Optional[str] = None):
    return [l for l in load() if (not city or l["city"] == city) and (not mode or l["mode"] == mode)]


@router.get("/listings/mine")
def my_listings(u=Depends(current_user)):
    return load("l.owner_id = ? ORDER BY l.id DESC", (u["id"],))


@router.post("/listings")
def add_listing(body: ListingIn, u=Depends(current_user)):
    if u["role"] != "owner":
        raise HTTPException(403, "Only owners can list a home")
    if row("SELECT COUNT(*) AS n FROM listings WHERE owner_id = ? AND active = 1", (u["id"],))["n"] >= 20:
        raise HTTPException(429, "You can have up to 20 homes listed at once")
    return {"id": insert_listing(body, u["id"])}


@router.post("/listings/{lid}")
def edit_listing(lid: int, body: ListingIn, u=Depends(current_user)):
    own_listing(lid, u)
    v = listing_values(body)
    old = row("SELECT city, locality FROM listings WHERE id = ?", (lid,))
    if (old["city"], old["locality"]) == (body.city, body.locality):  # keep real figures an admin imported
        for k in ("lat", "lng", "growth", *RATED):
            v.pop(k)
    write(f"UPDATE listings SET {', '.join(f'{k} = ?' for k in v)} WHERE id = ?", (*v.values(), lid))
    return {"ok": True}


class Active(BaseModel):
    active: bool


@router.post("/listings/{lid}/active")
def set_active(lid: int, body: Active, u=Depends(current_user)):
    own_listing(lid, u)  # owners pause or relist their own homes; admins can do it for any home
    write("UPDATE listings SET active = ? WHERE id = ?", (int(body.active), lid))
    return {"ok": True}


@router.get("/saves")
def my_saves(u=Depends(current_user)):
    return [r["listing_id"] for r in rows("SELECT listing_id FROM saves WHERE user_id = ? ORDER BY created", (u["id"],))]


@router.post("/saves/{lid}")
def save(lid: int, u=Depends(current_user)):
    if not row("SELECT 1 FROM listings WHERE id = ?", (lid,)):
        raise HTTPException(404, "Listing not found")
    write("INSERT OR IGNORE INTO saves VALUES (?, ?, ?)", (u["id"], lid, time.time()))
    return {"ok": True}


@router.delete("/saves/{lid}")
def unsave(lid: int, u=Depends(current_user)):
    write("DELETE FROM saves WHERE user_id = ? AND listing_id = ?", (u["id"], lid))
    return {"ok": True}


class Report(BaseModel):
    reason: Literal["broker", "fake", "already_rented", "other"]


@router.post("/listings/{lid}/report")
def report(lid: int, body: Report, u=Depends(current_user)):
    if not row("SELECT 1 FROM listings WHERE id = ?", (lid,)):
        raise HTTPException(404, "Listing not found")
    write("INSERT OR REPLACE INTO reports VALUES (?, ?, ?, ?)", (lid, u["id"], body.reason, time.time()))
    if row("SELECT COUNT(*) AS n FROM reports WHERE listing_id = ?", (lid,))["n"] >= HIDE_AFTER_REPORTS:
        write("UPDATE listings SET active = 0 WHERE id = ?", (lid,))  # hidden until an admin looks at it
    return {"ok": True}
