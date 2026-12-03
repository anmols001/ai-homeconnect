"""NaN and size limits on search, what gets logged, the per-address login limit, and security headers. Run: .venv/bin/pytest -q"""
import os
import tempfile

os.environ["HC_DB"] = os.path.join(tempfile.mkdtemp(), "hardening.db")  # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

import accounts  # noqa: E402
from app import app  # noqa: E402
from server import root  # noqa: E402

SEARCH = {"mode": "rent", "city": "Noida", "work": [28.6, 77.3], "max_budget": 30000, "max_commute": 40, "people": 2, "limit": 1}


def searches():
    return accounts.row("SELECT COUNT(*) AS n FROM search_events")["n"]


def test_search_rejects_nan_infinity_and_oversized_lists():
    c = TestClient(app)
    raw = {"content-type": "application/json"}
    assert c.post("/recommend", content=b'{"mode":"rent","city":"Noida","work":[NaN,NaN],"max_budget":3e4,"max_commute":40,"people":2}', headers=raw).status_code == 422
    assert c.post("/recommend", content=b'{"mode":"rent","city":"Noida","work":[28.6,77.3],"max_budget":Infinity,"max_commute":40,"people":2}', headers=raw).status_code == 422
    assert c.post("/recommend", json={**SEARCH, "saved_ids": list(range(501))}).status_code == 422
    assert c.post("/recommend", json=SEARCH).status_code == 200


def test_only_real_searches_are_logged_and_old_rows_go():
    c = TestClient(app)
    before = searches()
    c.post("/recommend", json={**SEARCH, "log": False})
    assert searches() == before
    accounts.write("INSERT INTO search_events (user_id, city, mode, budget, created) VALUES (NULL, 'Noida', 'rent', 1, 0)")
    c.post("/recommend", json=SEARCH)
    assert searches() == before + 1  # the new one is kept, the row from 1970 is deleted


def test_login_is_limited_per_address_not_only_per_email():
    accounts.FAILED_LOGINS.clear()
    c = TestClient(app)
    for i in range(accounts.IP_LIMIT):  # a new made-up email each time, so the per-email limit never trips
        assert c.post("/auth/login", json={"email": f"nobody{i}@example.com", "password": "whatever1"}).status_code == 401
    assert c.post("/auth/login", json={"email": "another@example.com", "password": "whatever1"}).status_code == 429
    accounts.FAILED_LOGINS.clear()


def test_failed_login_memory_is_capped():
    accounts.FAILED_LOGINS.clear()
    accounts.FAILED_LOGINS.update({f"x{i}": [9e12] for i in range(accounts.MAX_TRACKED + 1)})
    accounts.too_many_attempts("someone@example.com")
    assert len(accounts.FAILED_LOGINS) <= 2
    accounts.FAILED_LOGINS.clear()


def test_two_people_registering_one_email_gets_409_not_500(monkeypatch):
    c = TestClient(app)
    body = {"name": "Dev One", "email": "race@example.com", "password": "secret123", "role": "tenant"}
    assert c.post("/auth/register", json=body).status_code == 200
    real_row = accounts.row  # pretend the "does it exist?" check ran just before the other request finished
    monkeypatch.setattr("accounts.row", lambda sql, args=(): None if "FROM users WHERE email" in sql else real_row(sql, args))
    assert TestClient(app).post("/auth/register", json=body).status_code == 409


def test_database_uses_wal():
    assert accounts.row("PRAGMA journal_mode")["journal_mode"] == "wal"


def test_site_sends_security_headers_and_no_docs():
    c = TestClient(root)
    r = c.get("/api/meta")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "https://tile.openstreetmap.org" in r.headers["content-security-policy"]  # the map tiles come from this exact host
    assert r.headers["x-content-type-options"] == "nosniff"
    assert c.get("/api/docs").status_code != 200


def test_admin_analytics_survives_a_stray_huge_budget():
    accounts.write("INSERT INTO search_events (user_id, city, mode, budget, created) VALUES (NULL, 'Noida', 'rent', ?, 9e12)", (float("inf"),))
    admin_user = TestClient(app)
    admin_user.post("/auth/register", json={"name": "Ad Min", "email": "admin@example.com", "password": "secret123", "role": "owner"})
    accounts.write("UPDATE users SET is_admin = 1 WHERE email = 'admin@example.com'")
    r = admin_user.get("/admin/analytics")
    assert r.status_code == 200 and r.json()["budgets"]["rent"]["₹50k+"] >= 1
