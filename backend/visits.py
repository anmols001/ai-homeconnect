"""Visit requests: a tenant asks to see a home at a time, the owner accepts or declines. Contact details are only shown once accepted."""
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from accounts import _con, current_user, row, rows, write

IST = timezone(timedelta(hours=5, minutes=30))  # fixed offset: India has no daylight saving, and slim Docker images lack tz data
OPEN = ("requested", "accepted")
MAX_OPEN_PER_TENANT = 5
SCHEMA = """
CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL REFERENCES listings(id), tenant_id INTEGER NOT NULL REFERENCES users(id),
  slot TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'accepted', 'declined', 'cancelled')));
CREATE UNIQUE INDEX IF NOT EXISTS visits_one_open ON visits (listing_id, tenant_id) WHERE status IN ('requested', 'accepted');
"""
router = APIRouter()


def init_visits():
    with closing(_con()) as con:
        con.executescript(SCHEMA)


def now_ist() -> datetime:
    return datetime.now(IST).replace(tzinfo=None)


class VisitIn(BaseModel):
    slot: datetime  # India time, e.g. 2026-12-10T10:30
    note: str = Field("", max_length=200)


def check_slot(t: datetime):
    if t.tzinfo is not None:
        t = t.astimezone(IST).replace(tzinfo=None)
    if t <= now_ist() or t > now_ist() + timedelta(days=30):
        raise HTTPException(422, "Pick a time within the next 30 days")
    if t.minute not in (0, 30) or not 8 <= t.hour < 20 or t.second:
        raise HTTPException(422, "Visits run between 8:00 and 19:30, on the hour or half hour")
    return t.strftime("%Y-%m-%dT%H:%M")


@router.post("/listings/{lid}/visit")
def request_visit(lid: int, body: VisitIn, u=Depends(current_user)):
    if u["role"] != "tenant":
        raise HTTPException(403, "Only tenants can ask to visit a home")
    l = row("SELECT owner_id FROM listings WHERE id = ? AND active = 1", (lid,))
    if not l:
        raise HTTPException(404, "Listing not found")
    if l["owner_id"] is None:
        raise HTTPException(422, "This is a sample listing with no owner, so it cannot be visited")
    if row(f"SELECT COUNT(*) AS n FROM visits WHERE tenant_id = ? AND status IN {OPEN}", (u["id"],))["n"] >= MAX_OPEN_PER_TENANT:
        raise HTTPException(429, f"You can have up to {MAX_OPEN_PER_TENANT} open visit requests")
    try:
        return {"id": write("INSERT INTO visits (listing_id, tenant_id, slot, note, created) VALUES (?, ?, ?, ?, ?)",
                            (lid, u["id"], check_slot(body.slot), body.note.strip(), now_ist().timestamp()))}
    except sqlite3.IntegrityError:
        raise HTTPException(409, "You already have an open visit request for this home") from None


@router.get("/visits")
def my_visits(u=Depends(current_user)):
    """Tenants see the visits they asked for; owners see requests for their homes. The other side's email appears once accepted."""
    mine = "v.tenant_id" if u["role"] == "tenant" else "l.owner_id"
    out = rows(f"""SELECT v.id, v.listing_id, l.title, l.locality, l.city, v.slot, v.note, v.status,
                          CASE WHEN ? = 'tenant' THEN o.name ELSE t.name END AS other_name,
                          CASE WHEN v.status = 'accepted' THEN (CASE WHEN ? = 'tenant' THEN o.email ELSE t.email END) END AS other_email
                   FROM visits v JOIN listings l ON l.id = v.listing_id JOIN users t ON t.id = v.tenant_id
                   LEFT JOIN users o ON o.id = l.owner_id WHERE {mine} = ? ORDER BY v.slot""", (u["role"], u["role"], u["id"]))
    now = now_ist().strftime("%Y-%m-%dT%H:%M")
    for v in out:
        v["past"] = v["slot"] < now
    return out


def visit_for(vid: int, u, owner_only: bool):
    v = row("""SELECT v.*, l.owner_id FROM visits v JOIN listings l ON l.id = v.listing_id WHERE v.id = ?""", (vid,))
    is_owner, is_tenant = v and v["owner_id"] == u["id"], v and v["tenant_id"] == u["id"]
    if not v or not (is_owner or (is_tenant and not owner_only)):
        raise HTTPException(404, "Visit not found")  # the same answer for "not yours", so ids reveal nothing
    return v


class Decision(BaseModel):
    accept: bool


@router.post("/visits/{vid}/respond")
def respond(vid: int, body: Decision, u=Depends(current_user)):
    v = visit_for(vid, u, owner_only=True)
    if v["status"] != "requested":
        raise HTTPException(409, f"This request is already {v['status']}")
    if body.accept:
        if v["slot"] <= now_ist().strftime("%Y-%m-%dT%H:%M"):
            raise HTTPException(409, "That time has passed")
        clash = row("""SELECT 1 FROM visits v JOIN listings l ON l.id = v.listing_id
                       WHERE l.owner_id = ? AND v.slot = ? AND v.status = 'accepted'""", (u["id"], v["slot"]))
        if clash:
            raise HTTPException(409, "You already have a visit accepted at that time")
    write("UPDATE visits SET status = ? WHERE id = ?", ("accepted" if body.accept else "declined", vid))
    return {"ok": True}


@router.post("/visits/{vid}/cancel")
def cancel(vid: int, u=Depends(current_user)):
    v = visit_for(vid, u, owner_only=False)
    if v["status"] not in OPEN:
        raise HTTPException(409, f"This request is already {v['status']}")
    write("UPDATE visits SET status = 'cancelled' WHERE id = ?", (vid,))
    return {"ok": True}
