"""Living notes, account changes, 'what would change' tips and flatmate matching."""
import os
import tempfile

os.environ.setdefault("HC_DB", os.path.join(tempfile.mkdtemp(), "test.db"))

from fastapi.testclient import TestClient  # noqa: E402

import accounts  # noqa: E402
from app import app  # noqa: E402
from flatmates import compat, compatible, rank, short_name  # noqa: E402
from test_accounts import OWNER_REVIEW, TENANT_REVIEW, signup  # noqa: E402
from test_features import HOME, SEARCH  # noqa: E402
from tips import tips as make_tips  # noqa: E402

LIVING = {"water_hours": 20, "power_cuts": 4, "monsoon": "sometimes", "signal": 4, "quiet": 3}


def listed_stay(owner_name, tenant_name):
    o, owner = signup(owner_name, "owner")
    t, tenant = signup(tenant_name, "tenant")
    lid = o.post("/listings", json=HOME).json()["id"]
    tid = o.post("/tenancies", json={"tenant_email": f"{tenant_name}@example.com", "listing_id": lid, "start_date": "2024-01-01"}).json()["id"]
    t.post(f"/tenancies/{tid}/confirm")
    t.post(f"/tenancies/{tid}/end", json={"end_date": "2025-03-01"})
    return o, owner, t, tenant, lid, tid


def living_of(client, lid):
    r = client.post("/recommend", json=SEARCH).json()
    return next(x["living"] for x in r if x["listing"]["id"] == lid)


# ---------- notes from past tenants ----------
def test_living_notes_are_required_for_listed_homes_and_shown_after_reveal():
    o, _, t, _, lid, tid = listed_stay("lnowner", "lntenant")
    stay = o.get("/tenancies").json()[0]
    assert stay["listing_id"] == lid and "Kondapur" in stay["home"]  # address filled in from the listing
    assert t.post(f"/tenancies/{tid}/review", json=TENANT_REVIEW).status_code == 422  # notes missing
    bad = {**TENANT_REVIEW, "living": {**LIVING, "water_hours": 30}}
    assert t.post(f"/tenancies/{tid}/review", json=bad).status_code == 422
    assert t.post(f"/tenancies/{tid}/review", json={**TENANT_REVIEW, "living": LIVING}).status_code == 200
    assert living_of(t, lid) is None  # blind: the owner has not reviewed yet
    assert o.post(f"/tenancies/{tid}/review", json=OWNER_REVIEW).status_code == 200
    notes = living_of(t, lid)
    assert notes == {"count": 1, "water_hours": 20.0, "power_cuts": 4.0, "signal": 4.0, "quiet": 3.0,
                     "monsoon": {"none": 0, "sometimes": 1, "badly": 0}}


def test_living_notes_never_leak_into_the_owner_record():
    o, owner, t, _, _, tid = listed_stay("lkowner", "lktenant")
    t.post(f"/tenancies/{tid}/review", json={**TENANT_REVIEW, "living": LIVING})
    o.post(f"/tenancies/{tid}/review", json=OWNER_REVIEW)
    assert set(o.get(f"/users/{owner['id']}/record").json()["scores"]) == {"repairs", "as_listed", "deposit", "surprise_charges"}


def test_stay_must_use_own_listing_or_an_address():
    o, _ = signup("stayowner", "owner")
    signup("staytenant", "tenant")
    other, _ = signup("stayother", "owner")
    their_home = other.post("/listings", json=HOME).json()["id"]
    base = {"tenant_email": "staytenant@example.com", "start_date": "2024-01-01"}
    assert o.post("/tenancies", json={**base, "listing_id": their_home}).status_code == 403
    assert o.post("/tenancies", json=base).status_code == 422  # neither listing nor address
    assert o.post("/tenancies", json={**base, "home": "Flat 9, Dwarka, Delhi"}).status_code == 200


# ---------- account changes ----------
def test_cancel_only_while_pending_and_only_by_owner():
    o, _ = signup("cnowner", "owner")
    t, _ = signup("cntenant", "tenant")
    stay = {"tenant_email": "cntenant@example.com", "home": "Flat 1, Sector 62, Noida", "start_date": "2024-01-01"}
    tid = o.post("/tenancies", json=stay).json()["id"]
    assert t.post(f"/tenancies/{tid}/cancel").status_code == 409
    assert o.post(f"/tenancies/{tid}/cancel").status_code == 200 and o.get("/tenancies").json() == []
    tid = o.post("/tenancies", json=stay).json()["id"]
    t.post(f"/tenancies/{tid}/confirm")
    assert o.post(f"/tenancies/{tid}/cancel").status_code == 409  # confirmed stays are history


def test_change_password_and_name():
    c, _ = signup("pwuser", "tenant")
    other = TestClient(app)
    other.post("/auth/login", json={"email": "pwuser@example.com", "password": "secret123"})
    assert c.post("/auth/password", json={"current": "wrong-pass", "new": "newsecret99"}).status_code == 403
    assert c.post("/auth/password", json={"current": "secret123", "new": "short"}).status_code == 422
    assert c.post("/auth/password", json={"current": "secret123", "new": "newsecret99"}).status_code == 200
    assert c.get("/auth/me").status_code == 200  # this device stays logged in
    assert other.get("/auth/me").status_code == 401  # other devices are logged out
    assert TestClient(app).post("/auth/login", json={"email": "pwuser@example.com", "password": "secret123"}).status_code == 401
    assert TestClient(app).post("/auth/login", json={"email": "pwuser@example.com", "password": "newsecret99"}).status_code == 200
    assert c.post("/auth/profile", json={"name": "  Pooja Rao "}).json()["name"] == "Pooja Rao"


# ---------- what would change my result ----------
def test_tips_find_the_smallest_change_that_adds_homes():
    from listings import load
    listings = load()
    cheapest = min(l["price"] for l in listings if l["city"] == "Hyderabad" and l["mode"] == "rent")
    tight = {**SEARCH, "max_budget": cheapest / 1.12, "max_commute": 180, "bhk": [], "weights": {"budget": 3}, "household": {},
             "amenities": [], "strict_amenities": False, "furnishing": [], "possession": [], "saved_ids": [], "people": 2}
    tips = make_tips(listings, tight)  # budget is just under the cheapest home, so a small raise must help
    assert tips[0]["field"] == "budget" and tips[0]["gain"] >= 1 and tips[0]["value"] > tight["max_budget"]
    assert [t["gain"] for t in tips] == sorted((t["gain"] for t in tips), reverse=True)
    assert make_tips(listings, {**tight, "max_budget": 1e9}) == []  # nothing left to relax
    assert make_tips(listings, {**tight, "max_budget": 5000}) == []  # too far off for a small change to help


def test_tips_can_suggest_dropping_a_must_have():
    from listings import load
    p = {**SEARCH, "weights": {"budget": 3}, "household": {}, "amenities": ["metro_nearby", "clubhouse", "pool"], "strict_amenities": True,
         "furnishing": [], "possession": [], "saved_ids": [], "people": 2, "bhk": [], "max_budget": 40000, "max_commute": 60}
    found = make_tips(load(), p)
    assert any(t["field"] == "amenity" for t in found)


def test_tips_endpoint():
    r = TestClient(app).post("/recommend/tips", json={**SEARCH, "max_budget": 9000, "max_commute": 10})
    assert r.status_code == 200 and isinstance(r.json(), list)


# ---------- flatmates ----------
ME = {"user_id": 1, "city": "Noida", "budget": 15000, "sleep": "early", "food": "veg", "smoking": "no", "clean": 4,
      "guests": "rarely", "gender": "woman", "same_gender_only": 0}


def person(uid, **kw):
    return {**ME, "user_id": uid, **kw}


def test_compatibility_scores_and_reasons():
    twin = compat(ME, person(2))
    assert twin["score"] == 100 and twin["tradeoffs"] == [] and len(twin["strengths"]) == 3
    clash = compat(ME, person(3, sleep="late", food="non_veg", clean=1, guests="often", budget=30000))
    assert clash["score"] < 40
    assert {"Different sleep schedules", "Different food habits (veg and non-veg)"} <= set(clash["tradeoffs"] + twin["tradeoffs"]) or len(clash["tradeoffs"]) == 2
    assert compat(ME, person(4, sleep="flexible"))["breakdown"]["sleep"] == 80


def test_hard_rules_hide_people():
    assert not compatible(ME, person(2, smoking="yes"))  # smoker indoors vs non-smoker
    assert compatible(ME, person(2, smoking="outside"))
    assert not compatible({**ME, "same_gender_only": 1}, person(2, gender="man"))
    assert not compatible(ME, person(2, gender="man", same_gender_only=1))  # works in both directions
    ranked = rank(ME, [person(2), person(3, city="Delhi"), person(4, smoking="yes"), person(5, sleep="late"), ME])
    assert [r["user_id"] for r in ranked] == [2, 5]  # not myself, not another city, not the dealbreaker, best first


def test_short_name():
    assert short_name("Meera Iyer") == "Meera I." and short_name("Meera") == "Meera"


PROFILE = {"city": "Noida", "budget": 15000, "sleep": "early", "food": "veg", "smoking": "no", "clean": 4, "guests": "rarely",
           "gender": "woman", "same_gender_only": False, "about": "Works at a bank, cooks on weekends."}


def test_flatmate_flow_contact_shown_only_when_both_interested():
    a, _ = signup("fmasha", "tenant")
    b, bu = signup("fmbina", "tenant")
    owner, _ = signup("fmowner", "owner")
    assert owner.get("/flatmates/me").status_code == 403
    assert a.get("/flatmates/matches").status_code == 404  # no profile yet
    assert a.post("/flatmates/me", json={**PROFILE, "city": "Atlantis"}).status_code == 422
    assert a.post("/flatmates/me", json=PROFILE).status_code == 200
    assert b.post("/flatmates/me", json={**PROFILE, "sleep": "flexible", "budget": 18000}).status_code == 200

    m = next(x for x in a.get("/flatmates/matches").json() if x["user_id"] == bu["id"])
    assert m["name"] == "fmbina" and m["email"] is None and not m["mutual"] and 80 < m["score"] < 100
    assert a.post(f"/flatmates/{bu['id']}/interest").status_code == 200
    m = next(x for x in a.get("/flatmates/matches").json() if x["user_id"] == bu["id"])
    assert m["i_interested"] and m["email"] is None  # one-sided interest reveals nothing

    asha_id = accounts.row("SELECT id FROM users WHERE email = 'fmasha@example.com'")["id"]
    assert b.post(f"/flatmates/{asha_id}/interest").status_code == 200
    m = next(x for x in a.get("/flatmates/matches").json() if x["user_id"] == bu["id"])
    assert m["mutual"] and m["email"] == "fmbina@example.com"
    assert a.delete(f"/flatmates/{bu['id']}/interest").status_code == 200
    assert a.post("/flatmates/99999/interest").status_code == 404
    assert next(x for x in b.get("/flatmates/matches").json() if x["user_id"] == asha_id)["email"] is None  # no longer mutual


def test_deleting_a_profile_removes_interest():
    a, au = signup("fmdel1", "tenant")
    b, bu = signup("fmdel2", "tenant")
    a.post("/flatmates/me", json=PROFILE)
    b.post("/flatmates/me", json=PROFILE)
    a.post(f"/flatmates/{bu['id']}/interest")
    assert b.delete("/flatmates/me").status_code == 200
    assert b.get("/flatmates/me").json() == {"profile": None}
    assert accounts.row("SELECT COUNT(*) AS n FROM flatmate_interest WHERE to_id = ?", (bu["id"],))["n"] == 0
