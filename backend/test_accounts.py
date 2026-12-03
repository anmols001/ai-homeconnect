"""Login and two-way review tests. Run: .venv/bin/pytest -q"""
import os
import tempfile

os.environ["HC_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")  # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

import accounts  # noqa: E402
from app import app  # noqa: E402

OWNER_REVIEW = {"rent_on_time": 5, "care": 4, "neighbours": 5, "proper_notice": True, "comment": "Paid on the 1st every month"}
TENANT_REVIEW = {"repairs": 3, "as_listed": 4, "deposit": "full", "surprise_charges": False, "comment": ""}


def signup(name, role):
    c = TestClient(app)
    r = c.post("/auth/register", json={"name": name, "email": f"{name}@example.com", "password": "secret123", "role": role})
    assert r.status_code == 200, r.text
    return c, r.json()


def ended_stay(owner_name, tenant_name):
    o, owner = signup(owner_name, "owner")
    t, tenant = signup(tenant_name, "tenant")
    tid = o.post("/tenancies", json={"tenant_email": f"{tenant_name}@example.com", "home": "Flat 4B, Sector 62, Noida",
                                     "start_date": "2024-01-01"}).json()["id"]
    assert t.post(f"/tenancies/{tid}/confirm").status_code == 200
    assert t.post(f"/tenancies/{tid}/end", json={"end_date": "2025-03-01"}).status_code == 200
    return o, owner, t, tenant, tid


def test_register_login_logout():
    c, _ = signup("asha", "tenant")
    assert c.get("/auth/me").json()["name"] == "asha"
    assert "pw" not in c.get("/auth/me").json()
    c.post("/auth/logout")
    assert c.get("/auth/me").json() is None
    assert c.post("/auth/login", json={"email": "asha@example.com", "password": "wrong-pass"}).status_code == 401
    assert c.post("/auth/login", json={"email": "ASHA@example.com", "password": "secret123"}).status_code == 200
    assert c.get("/auth/me").json() is not None
    dup = {"name": "asha", "email": "asha@example.com", "password": "secret123", "role": "tenant"}
    assert c.post("/auth/register", json=dup).status_code == 409
    assert c.post("/auth/register", json={**dup, "email": "new@example.com", "password": "short"}).status_code == 422


def test_password_is_hashed_and_login_is_rate_limited():
    signup("bo", "tenant")
    assert "secret123" not in accounts.row("SELECT pw FROM users WHERE email = 'bo@example.com'")["pw"]
    c = TestClient(app)
    for _ in range(5):
        assert c.post("/auth/login", json={"email": "bo@example.com", "password": "nope-nope"}).status_code == 401
    assert c.post("/auth/login", json={"email": "bo@example.com", "password": "secret123"}).status_code == 429


def test_stay_rules():
    o, _ = signup("ravi", "owner")
    t, _ = signup("meera", "tenant")
    x, _ = signup("stranger", "tenant")
    stay = {"tenant_email": "meera@example.com", "home": "Flat 4B, Sector 62, Noida", "start_date": "2024-01-01"}
    assert t.post("/tenancies", json=stay).status_code == 403  # tenants cannot add stays
    assert o.post("/tenancies", json={**stay, "tenant_email": "nobody@example.com"}).status_code == 404
    tid = o.post("/tenancies", json=stay).json()["id"]
    assert x.post(f"/tenancies/{tid}/confirm").status_code == 404  # outsiders cannot see it
    assert o.post(f"/tenancies/{tid}/confirm").status_code == 403  # only the tenant confirms
    assert o.post(f"/tenancies/{tid}/end", json={"end_date": "2025-01-01"}).status_code == 409  # not confirmed yet
    assert t.post(f"/tenancies/{tid}/confirm").status_code == 200
    assert o.post(f"/tenancies/{tid}/review", json=OWNER_REVIEW).status_code == 409  # not ended yet
    assert o.post(f"/tenancies/{tid}/end", json={"end_date": "2023-01-01"}).status_code == 422  # before move-in


def test_two_way_blind_reviews():
    o, owner, t, tenant, tid = ended_stay("kiran", "neha")
    assert t.post(f"/tenancies/{tid}/review", json=OWNER_REVIEW).status_code == 422  # tenant gets the tenant questions
    assert t.post(f"/tenancies/{tid}/review", json=TENANT_REVIEW).status_code == 200
    assert t.post(f"/tenancies/{tid}/review", json=TENANT_REVIEW).status_code == 409  # only once

    seen_by_owner = o.get("/tenancies").json()[0]
    assert seen_by_owner["their_review"] is None and seen_by_owner["their_review_in"]  # blind until both are in
    assert o.get(f"/users/{owner['id']}/record").json()["count"] == 0

    assert o.post(f"/tenancies/{tid}/review", json=OWNER_REVIEW).status_code == 200
    assert o.get("/tenancies").json()[0]["their_review"]["answers"]["deposit"] == "full"
    rec = t.get(f"/users/{tenant['id']}/record").json()
    assert rec["count"] == 1 and rec["scores"] == {"rent_on_time": 5, "care": 4, "neighbours": 5, "proper_notice": 1}
    assert rec["comments"] == ["Paid on the 1st every month"]
    assert o.get(f"/users/{owner['id']}/record").json()["scores"]["deposit"] == 1


def test_review_revealed_after_14_days_even_if_other_side_never_writes():
    o, owner, t, tenant, tid = ended_stay("arjun", "zoya")
    assert t.post(f"/tenancies/{tid}/review", json=TENANT_REVIEW).status_code == 200
    assert o.get("/tenancies").json()[0]["their_review"] is None
    accounts.write("UPDATE tenancies SET ended_at = ended_at - 15 * 86400 WHERE id = ?", (tid,))
    assert o.get("/tenancies").json()[0]["their_review"]["answers"]["repairs"] == 3
    assert o.get(f"/users/{owner['id']}/record").json()["count"] == 1


def add_and_confirm(o, t, tenant_email, start, home="Flat 9A, Sector 18, Noida"):
    r = o.post("/tenancies", json={"tenant_email": tenant_email, "home": home, "start_date": start})
    if r.status_code == 200:
        assert t.post(f"/tenancies/{r.json()['id']}/confirm").status_code == 200
    return r


def test_one_stay_per_owner_tenant_and_home():
    o, _ = signup("fakeowner", "owner")
    t, _ = signup("faketenant", "tenant")
    assert add_and_confirm(o, t, "faketenant@example.com", "2024-01-01").status_code == 200
    again = add_and_confirm(o, t, "faketenant@example.com", "2024-06-01", home="flat 9a, sector 18, noida")  # same home, other spelling
    assert again.status_code == 409
    assert add_and_confirm(o, t, "faketenant@example.com", "2024-06-01", home="Flat 2C, Sector 62, Noida").status_code == 200  # another home is fine


def test_a_stay_under_30_days_cannot_be_reviewed():
    o, _ = signup("quickowner", "owner")
    t, _ = signup("quicktenant", "tenant")
    short = add_and_confirm(o, t, "quicktenant@example.com", "2025-02-01").json()["id"]
    assert t.post(f"/tenancies/{short}/end", json={"end_date": "2025-02-02"}).status_code == 200
    assert t.post(f"/tenancies/{short}/review", json=TENANT_REVIEW).status_code == 422
    long = add_and_confirm(o, t, "quicktenant@example.com", "2025-01-01", home="Flat 3B, Sector 50, Noida").json()["id"]
    assert t.post(f"/tenancies/{long}/end", json={"end_date": "2025-01-31"}).status_code == 200  # exactly 30 days
    assert t.post(f"/tenancies/{long}/review", json=TENANT_REVIEW).status_code == 200
