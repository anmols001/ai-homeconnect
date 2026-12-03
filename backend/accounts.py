"""Login and two-way blind reviews of a stay. Uses SQLite from the standard library: nothing to install or run.

Flow: owner adds a stay (tenant's email + home) -> tenant confirms -> either side marks moved out ->
both review each other. A review stays hidden until both are in, or 14 days after move-out.
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

DB = os.environ.get("HC_DB", str(Path(__file__).parent / "data" / "app.db"))
COOKIE_SECURE = os.environ.get("COOKIE_SECURE") == "1"  # set to 1 when the site is served over https
SESSION_DAYS = 14
REVEAL_DAYS = 14
MIN_STAY_DAYS = 30  # a review needs a stay at least this long, so a stay made up in one sitting cannot earn one

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('tenant', 'owner')), pw TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tenancies (
  id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id), tenant_id INTEGER NOT NULL REFERENCES users(id),
  home TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT, ended_at REAL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'ended')));
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, tenancy_id INTEGER NOT NULL REFERENCES tenancies(id),
  author_id INTEGER NOT NULL REFERENCES users(id), subject_id INTEGER NOT NULL REFERENCES users(id),
  answers TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '', created REAL NOT NULL,
  UNIQUE (tenancy_id, author_id));
"""


# ---------- database helpers ----------
def _con():
    con = sqlite3.connect(DB, timeout=10)  # wait for another writer instead of failing at once with 'database is locked'
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def rows(sql, args=()):
    with closing(_con()) as con:
        return [dict(r) for r in con.execute(sql, args)]


def row(sql, args=()):
    r = rows(sql, args)
    return r[0] if r else None


def write(sql, args=()):
    with closing(_con()) as con, con:
        return con.execute(sql, args).lastrowid


def write_many(statements):
    """Several writes that must all happen or none: a crash half way leaves nothing changed."""
    with closing(_con()) as con, con:
        for sql, args in statements:
            con.execute(sql, args)


def init_db():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    with closing(_con()) as con:
        con.execute("PRAGMA journal_mode = WAL")  # readers no longer block the writer; the setting stays in the file
        con.executescript(SCHEMA)
    # columns added after the first release; ALTER keeps existing accounts instead of needing a fresh DB
    migrations = {
        "users": [("is_admin", "INTEGER NOT NULL DEFAULT 0"), ("verified", "INTEGER NOT NULL DEFAULT 0"), ("verify_note", "TEXT")],
        "tenancies": [("listing_id", "INTEGER REFERENCES listings(id)")],
        "reviews": [("living", "TEXT")],
    }
    for table, cols in migrations.items():
        have = {c["name"] for c in rows(f"PRAGMA table_info({table})")}
        for col, ddl in cols:
            if col not in have:
                write(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


# ---------- passwords and sessions ----------
def hash_pw(pw: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 310_000).hex()


def check_pw(pw: str, stored: str) -> bool:
    return hmac.compare_digest(hash_pw(pw, bytes.fromhex(stored.split("$")[0])), stored)


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()  # only the hash is stored, so a leaked DB holds no live sessions


def start_session(resp: Response, user_id: int):
    write("DELETE FROM sessions WHERE expires < ?", (time.time(),))  # tidy expired logins on each new one
    token = secrets.token_urlsafe(32)
    write("INSERT INTO sessions VALUES (?, ?, ?)", (sha(token), user_id, time.time() + SESSION_DAYS * 86400))
    resp.set_cookie("session", token, httponly=True, samesite="lax", secure=COOKIE_SECURE, max_age=SESSION_DAYS * 86400)


USER_COLS = "u.id, u.name, u.email, u.role, u.is_admin, u.verified, u.verify_note"


def current_user(session: Optional[str] = Cookie(None)):
    u = session and row(f"""SELECT {USER_COLS} FROM sessions s JOIN users u ON u.id = s.user_id
                            WHERE s.token_hash = ? AND s.expires > ?""", (sha(session), time.time()))
    if not u:
        raise HTTPException(401, "Please log in")
    return u


def optional_user(session: Optional[str] = Cookie(None)):
    try:
        return current_user(session)
    except HTTPException:
        return None


def require_admin(u=Depends(current_user)):
    if not u["is_admin"]:
        raise HTTPException(403, "Admins only")
    return u


# shortcut: in-memory and per-process, resets on restart; move to the DB or Redis if run with several workers
FAILED_LOGINS: Dict[str, List[float]] = {}
IP_LIMIT = 20  # wrong passwords per 15 minutes from one address, over all accounts; behind a proxy every visitor shares one address
MAX_TRACKED = 5000  # keys kept, so someone trying thousands of made-up emails cannot fill the memory
DUMMY_HASH = hash_pw("not a real password")  # an unknown email costs the same time as a wrong password, so timing does not reveal accounts


def too_many_attempts(key: str, limit: int = 5) -> bool:
    now = time.time()
    if len(FAILED_LOGINS) > MAX_TRACKED:
        for k in [k for k, v in FAILED_LOGINS.items() if not v or v[-1] < now - 900]:
            del FAILED_LOGINS[k]
        if len(FAILED_LOGINS) > MAX_TRACKED:
            FAILED_LOGINS.clear()
    recent = [t for t in FAILED_LOGINS.get(key, []) if t > now - 900]
    FAILED_LOGINS[key] = recent
    return len(recent) >= limit


# ---------- request bodies ----------
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(pattern=EMAIL, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["tenant", "owner"]


class Login(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=128)


class NewStay(BaseModel):
    tenant_email: str = Field(pattern=EMAIL, max_length=120)
    listing_id: Optional[int] = None  # one of the owner's listed homes; lets the tenant's notes about living there attach to it
    home: str = Field("", max_length=200)
    start_date: date


class EndStay(BaseModel):
    end_date: date


class Living(BaseModel):  # facts about the home itself, shown to future tenants
    model_config = ConfigDict(extra="forbid")
    water_hours: int = Field(ge=0, le=24)  # hours of running water a day
    power_cuts: int = Field(ge=0, le=60)  # per month
    monsoon: Literal["none", "sometimes", "badly", "na"]  # waterlogging; na = did not live through a monsoon
    signal: int = Field(ge=1, le=5)  # phone network inside the home
    quiet: int = Field(ge=1, le=5)  # 5 = very quiet


class TenantReview(BaseModel):  # written by the tenant, about the owner
    model_config = ConfigDict(extra="forbid")
    living: Optional[Living] = None
    repairs: int = Field(ge=1, le=5)
    as_listed: int = Field(ge=1, le=5)
    deposit: Literal["full", "partly", "no"]
    surprise_charges: bool
    comment: str = Field("", max_length=500)


class OwnerReview(BaseModel):  # written by the owner, about the tenant
    model_config = ConfigDict(extra="forbid")
    rent_on_time: int = Field(ge=1, le=5)
    care: int = Field(ge=1, le=5)
    neighbours: int = Field(ge=1, le=5)
    proper_notice: bool
    comment: str = Field("", max_length=500)


# ---------- review visibility and records ----------
def is_revealed(n_reviews: int, ended_at: Optional[float]) -> bool:
    return n_reviews >= 2 or (ended_at is not None and time.time() >= ended_at + REVEAL_DAYS * 86400)


def public(review):
    return review and {"answers": json.loads(review["answers"]), "comment": review["comment"], "created": review["created"]}


def record(user_id: int):
    """Averages of revealed reviews about a user. Ratings average 1-5; yes/no and 'full deposit' become a share 0-1."""
    rs = rows("""SELECT r.answers, r.comment, t.ended_at,
                        (SELECT COUNT(*) FROM reviews x WHERE x.tenancy_id = r.tenancy_id) AS n
                 FROM reviews r JOIN tenancies t ON t.id = r.tenancy_id
                 WHERE r.subject_id = ? ORDER BY r.created DESC""", (user_id,))
    shown = [r for r in rs if is_revealed(r["n"], r["ended_at"])]
    answers = [json.loads(r["answers"]) for r in shown]
    scores = {k: round(sum((v == "full") if isinstance(v, str) else v for v in (a[k] for a in answers)) / len(answers), 2)
              for k in (answers[0] if answers else {})}
    return {"count": len(shown), "scores": scores, "comments": [r["comment"] for r in shown if r["comment"]][:5]}


def living_for(listing_ids: List[int]) -> dict:
    """Averages of the revealed 'living there' notes, per listing id. Listings with no notes are left out."""
    if not listing_ids:
        return {}
    marks = ",".join("?" * len(listing_ids))  # only '?' placeholders are built into the SQL; ids go in as parameters
    rs = rows(f"""SELECT t.listing_id, r.living, t.ended_at,
                         (SELECT COUNT(*) FROM reviews x WHERE x.tenancy_id = r.tenancy_id) AS n
                  FROM reviews r JOIN tenancies t ON t.id = r.tenancy_id
                  WHERE r.living IS NOT NULL AND t.listing_id IN ({marks})""", tuple(listing_ids))
    grouped: dict = {}
    for r in rs:
        if is_revealed(r["n"], r["ended_at"]):
            grouped.setdefault(r["listing_id"], []).append(json.loads(r["living"]))
    out = {}
    for lid, items in grouped.items():
        n = len(items)
        avg = lambda k: round(sum(i[k] for i in items) / n, 1)  # noqa: E731
        rain = [i["monsoon"] for i in items if i["monsoon"] != "na"]
        out[lid] = {"count": n, "water_hours": avg("water_hours"), "power_cuts": avg("power_cuts"), "signal": avg("signal"),
                    "quiet": avg("quiet"), "monsoon": {k: rain.count(k) for k in ("none", "sometimes", "badly")}}
    return out


def party_stay(tid: int, u):
    t = row("SELECT * FROM tenancies WHERE id = ?", (tid,))
    if not t or u["id"] not in (t["owner_id"], t["tenant_id"]):
        raise HTTPException(404, "Stay not found")
    return t


# ---------- routes ----------
router = APIRouter()


@router.post("/auth/register")
def register(body: Register, response: Response):
    email = body.email.strip().lower()
    if row("SELECT 1 FROM users WHERE email = ?", (email,)):
        raise HTTPException(409, "An account with this email already exists")
    try:
        uid = write("INSERT INTO users (name, email, role, pw, created) VALUES (?, ?, ?, ?, ?)",
                    (body.name.strip(), email, body.role, hash_pw(body.password), time.time()))
    except sqlite3.IntegrityError:  # someone registered this email between the check above and now
        raise HTTPException(409, "An account with this email already exists") from None
    start_session(response, uid)
    return row(f"SELECT {USER_COLS} FROM users u WHERE u.id = ?", (uid,))


@router.post("/auth/login")
def login(body: Login, response: Response, request: Request):
    email = body.email.strip().lower()
    ip = "ip:" + (request.client.host if request.client else "?")
    if too_many_attempts(email) or too_many_attempts(ip, IP_LIMIT):
        raise HTTPException(429, "Too many wrong attempts. Try again in 15 minutes.")
    u = row("SELECT * FROM users WHERE email = ?", (email,))
    ok = check_pw(body.password, u["pw"] if u else DUMMY_HASH)
    if not (u and ok):
        for key in (email, ip):
            FAILED_LOGINS.setdefault(key, []).append(time.time())
        raise HTTPException(401, "Wrong email or password")
    start_session(response, u["id"])
    return row(f"SELECT {USER_COLS} FROM users u WHERE u.id = ?", (u["id"],))


@router.post("/auth/logout")
def logout(response: Response, session: Optional[str] = Cookie(None)):
    if session:
        write("DELETE FROM sessions WHERE token_hash = ?", (sha(session),))
    response.delete_cookie("session")
    return {"ok": True}


@router.get("/auth/me")
def me(u=Depends(optional_user)):
    return u  # null, not 401, when logged out: the page asks on every load and a 401 is logged as a browser error


class ChangePassword(BaseModel):
    current: str
    new: str = Field(min_length=8, max_length=128)


@router.post("/auth/password")
def change_password(body: ChangePassword, response: Response, u=Depends(current_user)):
    if too_many_attempts(u["email"]):
        raise HTTPException(429, "Too many wrong attempts. Try again in 15 minutes.")
    if not check_pw(body.current, row("SELECT pw FROM users WHERE id = ?", (u["id"],))["pw"]):
        FAILED_LOGINS.setdefault(u["email"], []).append(time.time())
        raise HTTPException(403, "Your current password is wrong")
    write_many([("UPDATE users SET pw = ? WHERE id = ?", (hash_pw(body.new), u["id"])),
                ("DELETE FROM sessions WHERE user_id = ?", (u["id"],))])  # the second line logs out every other device
    start_session(response, u["id"])
    return {"ok": True}


class EditProfile(BaseModel):
    name: str = Field(min_length=2, max_length=60)


@router.post("/auth/profile")
def edit_profile(body: EditProfile, u=Depends(current_user)):
    write("UPDATE users SET name = ? WHERE id = ?", (body.name.strip(), u["id"]))
    return row(f"SELECT {USER_COLS} FROM users u WHERE u.id = ?", (u["id"],))


class VerifyRequest(BaseModel):
    proof: str = Field(min_length=10, max_length=300)


@router.post("/owner/verification")
def request_verification(body: VerifyRequest, u=Depends(current_user)):
    if u["role"] != "owner":
        raise HTTPException(403, "Only owners can be verified")
    write("UPDATE users SET verify_note = ? WHERE id = ?", (body.proof.strip(), u["id"]))
    return {"ok": True}


@router.get("/users/{uid}/record")
def user_record(uid: int, u=Depends(current_user)):
    if not row("SELECT 1 FROM users WHERE id = ?", (uid,)):
        raise HTTPException(404, "User not found")
    return record(uid)


@router.post("/tenancies")
def add_stay(body: NewStay, u=Depends(current_user)):
    if u["role"] != "owner":
        raise HTTPException(403, "Only owners can add a stay")
    tenant = row("SELECT id, role FROM users WHERE email = ?", (body.tenant_email.strip().lower(),))
    if not tenant or tenant["role"] != "tenant":
        raise HTTPException(404, "No tenant account with that email. Ask them to sign up first.")
    if body.start_date > date.today():
        raise HTTPException(422, "Move-in date cannot be in the future")
    if row("SELECT COUNT(*) AS n FROM tenancies WHERE owner_id = ? AND status = 'pending'", (u["id"],))["n"] >= 10:
        raise HTTPException(429, "You have 10 stays waiting for tenants to confirm. Wait for those first.")
    home = body.home.strip()
    if body.listing_id is not None:
        l = row("SELECT title, city, owner_id FROM listings WHERE id = ?", (body.listing_id,))
        if not l or l["owner_id"] != u["id"]:
            raise HTTPException(403, "Pick one of your own listed homes")
        home = home or f"{l['title']}, {l['city']}"
    elif len(home) < 5:
        raise HTTPException(422, "Enter the home's address, or pick one of your listed homes")
    # shortcut: one stay per owner, tenant and home for ever, so one pair cannot add, end and review in a loop. A tenant who
    # genuinely moves back into the same home cannot be recorded twice; allow it if that ever matters.
    if row("""SELECT 1 FROM tenancies WHERE owner_id = ? AND tenant_id = ?
              AND (lower(home) = lower(?) OR (listing_id IS NOT NULL AND listing_id = ?))""", (u["id"], tenant["id"], home, body.listing_id)):
        raise HTTPException(409, "You already added this tenant for this home")
    tid = write("INSERT INTO tenancies (owner_id, tenant_id, listing_id, home, start_date) VALUES (?, ?, ?, ?, ?)",
                (u["id"], tenant["id"], body.listing_id, home, body.start_date.isoformat()))
    return {"id": tid}


@router.post("/tenancies/{tid}/confirm")
def confirm_stay(tid: int, u=Depends(current_user)):
    t = party_stay(tid, u)
    if u["id"] != t["tenant_id"]:
        raise HTTPException(403, "Only the tenant can confirm a stay")
    if t["status"] != "pending":
        raise HTTPException(409, "This stay is already confirmed")
    write("UPDATE tenancies SET status = 'active' WHERE id = ?", (tid,))
    return {"ok": True}


@router.post("/tenancies/{tid}/decline")
def decline_stay(tid: int, u=Depends(current_user)):
    t = party_stay(tid, u)
    if u["id"] != t["tenant_id"] or t["status"] != "pending":
        raise HTTPException(409, "Only a tenant can decline a stay they have not confirmed")
    write("DELETE FROM tenancies WHERE id = ?", (tid,))
    return {"ok": True}


@router.post("/tenancies/{tid}/cancel")
def cancel_stay(tid: int, u=Depends(current_user)):
    t = party_stay(tid, u)
    if u["id"] != t["owner_id"] or t["status"] != "pending":
        raise HTTPException(409, "Only the owner can cancel a stay the tenant has not confirmed yet")
    write("DELETE FROM tenancies WHERE id = ?", (tid,))
    return {"ok": True}


@router.post("/tenancies/{tid}/end")
def end_stay(tid: int, body: EndStay, u=Depends(current_user)):
    t = party_stay(tid, u)
    if t["status"] != "active":
        raise HTTPException(409, "Only a confirmed, ongoing stay can be marked as moved out")
    if not date.fromisoformat(t["start_date"]) <= body.end_date <= date.today():
        raise HTTPException(422, "Move-out date must be between the move-in date and today")
    write("UPDATE tenancies SET status = 'ended', end_date = ?, ended_at = ? WHERE id = ?",
          (body.end_date.isoformat(), time.time(), tid))
    return {"ok": True}


@router.post("/tenancies/{tid}/review")
def review_stay(tid: int, body: dict, u=Depends(current_user)):
    t = party_stay(tid, u)
    if t["status"] != "ended":
        raise HTTPException(409, "You can review once the stay has ended")
    if (date.fromisoformat(t["end_date"]) - date.fromisoformat(t["start_date"])).days < MIN_STAY_DAYS:
        raise HTTPException(422, f"Reviews need a stay of at least {MIN_STAY_DAYS} days")
    is_tenant = u["id"] == t["tenant_id"]
    try:
        data = (TenantReview if is_tenant else OwnerReview).model_validate(body).model_dump()
    except ValidationError as e:
        raise HTTPException(422, "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()))
    comment = data.pop("comment").strip()
    living = data.pop("living", None) if is_tenant else None
    if is_tenant and t["listing_id"] and living is None:
        raise HTTPException(422, "Please fill in the notes about living in the home. Future tenants rely on them.")
    try:
        write("INSERT INTO reviews (tenancy_id, author_id, subject_id, answers, comment, created, living) VALUES (?, ?, ?, ?, ?, ?, ?)",
              (tid, u["id"], t["owner_id"] if is_tenant else t["tenant_id"], json.dumps(data), comment, time.time(),
               json.dumps(living) if living and t["listing_id"] else None))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "You have already reviewed this stay")
    return {"ok": True}


@router.get("/tenancies")
def my_stays(u=Depends(current_user)):
    stays = rows("""SELECT t.*, o.name AS owner_name, te.name AS tenant_name FROM tenancies t
                    JOIN users o ON o.id = t.owner_id JOIN users te ON te.id = t.tenant_id
                    WHERE ? IN (t.owner_id, t.tenant_id) ORDER BY t.id DESC""", (u["id"],))
    out = []
    for t in stays:  # shortcut: a few queries per stay, fine for a handful; batch them if a user has hundreds
        i_am = "owner" if t["owner_id"] == u["id"] else "tenant"
        other_id = t["tenant_id"] if i_am == "owner" else t["owner_id"]
        revs = {r["author_id"]: r for r in rows("SELECT * FROM reviews WHERE tenancy_id = ?", (t["id"],))}
        out.append({
            "id": t["id"], "listing_id": t["listing_id"], "home": t["home"], "start_date": t["start_date"], "end_date": t["end_date"], "status": t["status"],
            "i_am": i_am,
            "other": {"id": other_id, "name": t["tenant_name" if i_am == "owner" else "owner_name"],
                      "role": "tenant" if i_am == "owner" else "owner"},
            "other_record": record(other_id),
            "my_review": public(revs.get(u["id"])),
            "their_review": public(revs.get(other_id)) if is_revealed(len(revs), t["ended_at"]) else None,
            "their_review_in": other_id in revs,
            "reveal_on": date.fromtimestamp(t["ended_at"] + REVEAL_DAYS * 86400).isoformat() if t["ended_at"] else None,
        })
    return out
