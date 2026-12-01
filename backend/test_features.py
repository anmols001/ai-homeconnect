"""Listings, house rules, saves, reports, admin, text search, costs and evaluation metrics."""
import os
import tempfile

os.environ.setdefault("HC_DB", os.path.join(tempfile.mkdtemp(), "test.db"))

from fastapi.testclient import TestClient  # noqa: E402
from pytest import approx  # noqa: E402

import accounts  # noqa: E402
from app import app  # noqa: E402
from app import meta as app_meta  # noqa: E402
from costs import costs, emi  # noqa: E402
from listings import locality_profile  # noqa: E402
from evaluate import ndcg_at_k, precision_at_k  # noqa: E402
from nlp import parse  # noqa: E402
from test_accounts import signup  # noqa: E402

HOME = {"mode": "rent", "city": "Hyderabad", "locality": "Kondapur", "price": 21000, "bhk": 2, "area": 1180,
        "furnishing": "semi", "amenities": ["gym", "lift"],
        "rules": {"bachelors_ok": False, "veg_only": True, "pets_ok": False, "gate_closes": "22:30"}}
SEARCH = {"mode": "rent", "city": "Hyderabad", "work": [17.4435, 78.3772], "max_budget": 25000, "max_commute": 60,
          "people": 2, "bhk": [2], "limit": 100}


def test_owner_listing_lifecycle():
    o, _ = signup("lata", "owner")
    t, _ = signup("tarun", "tenant")
    assert t.post("/listings", json=HOME).status_code == 403
    assert o.post("/listings", json={**HOME, "locality": "Nowhere"}).status_code == 422
    assert o.post("/listings", json={**HOME, "amenities": ["helipad"]}).status_code == 422
    lid = o.post("/listings", json=HOME).json()["id"]
    mine = o.get("/listings/mine").json()[0]
    assert mine["title"] == "2 BHK in Kondapur" and 17 < mine["lat"] < 18 and mine["rules"]["gate_closes"] == "22:30"
    assert o.post(f"/listings/{lid}", json={**HOME, "price": 23000}).status_code == 200
    assert o.get("/listings/mine").json()[0]["price"] == 23000
    other, _ = signup("otherowner", "owner")
    assert other.post(f"/listings/{lid}", json=HOME).status_code == 403
    assert o.post(f"/listings/{lid}/active", json={"active": False}).status_code == 200
    assert lid not in [l["id"] for l in o.get("/listings?city=Hyderabad").json()]


def test_house_rules_hide_homes_that_would_say_no():
    o, _ = signup("prakash", "owner")
    lid = o.post("/listings", json=HOME).json()["id"]
    ids = lambda household: [r["listing"]["id"] for r in o.post("/recommend", json={**SEARCH, "household": household}).json()]  # noqa: E731
    assert lid in ids({})
    assert lid not in ids({"bachelor": True})
    assert lid not in ids({"non_veg": True})
    assert lid not in ids({"pets": True})


def test_results_carry_costs():
    r = TestClient(app).post("/recommend", json=SEARCH).json()[0]
    assert r["costs"]["deposit_months"] == 3 and r["costs"]["move_in"] == 4 * r["listing"]["price"]


def test_saves_belong_to_the_account():
    c, _ = signup("sana", "tenant")
    assert c.post("/saves/5").status_code == 200 and c.post("/saves/5").status_code == 200  # saving twice is harmless
    assert c.post("/saves/99999").status_code == 404
    assert c.get("/saves").json() == [5]
    assert c.delete("/saves/5").status_code == 200 and c.get("/saves").json() == []
    assert TestClient(app).get("/saves").status_code == 401


def test_three_broker_reports_hide_a_listing():
    o, _ = signup("deepak", "owner")
    lid = o.post("/listings", json=HOME).json()["id"]
    for name in ("r1", "r2", "r3"):
        c, _ = signup(name, "tenant")
        assert c.post(f"/listings/{lid}/report", json={"reason": "broker"}).status_code == 200
    assert lid not in [l["id"] for l in o.get("/listings").json()]


def test_admin_tools():
    a, admin = signup("admin1", "tenant")
    o, owner = signup("vikram", "owner")
    assert a.get("/admin/analytics").status_code == 403
    accounts.write("UPDATE users SET is_admin = 1 WHERE id = ?", (admin["id"],))
    assert a.get("/admin/analytics").status_code == 200

    assert o.post("/owner/verification", json={"proof": "Electricity bill, consumer no. 1234567"}).status_code == 200
    assert owner["id"] in [p["id"] for p in a.get("/admin/verifications").json()]
    assert a.post(f"/admin/verify/{owner['id']}", json={"approve": True}).status_code == 200
    assert o.get("/auth/me").json()["verified"] == 1
    lid = o.post("/listings", json=HOME).json()["id"]
    assert [l for l in o.get("/listings/mine").json() if l["id"] == lid][0]["owner_verified"] is True

    before = a.get("/admin/analytics").json()["searches"]
    a.post("/recommend", json=SEARCH)
    stats = a.get("/admin/analytics").json()
    assert stats["searches"] == before + 1 and stats["budgets"]["rent"]["₹15–30k"] >= 1

    csv = ("mode,city,locality,price,bhk,area,furnishing,amenities,bachelors_ok\n"
           "rent,Noida,Sector 62,24000,2,1100,semi,gym|lift,no\n"
           "rent,Noida,Atlantis,24000,2,1100,semi,,\n")
    res = a.post("/admin/import", json={"csv": csv}).json()
    assert res["imported"] == 1 and res["errors"][0]["line"] == 3


def test_import_real_figures():
    a, admin = signup("admin2", "tenant")
    accounts.write("UPDATE users SET is_admin = 1 WHERE id = ?", (admin["id"],))
    head = "mode,city,locality,price,bhk,area,furnishing,lat,lng,schools,safety\n"
    csv = (head + "rent,Noida,Sector 62,24000,2,1100,semi,28.6270,77.3649,9,3\n"  # real figures
           "rent,Noida,Sector 62,25000,2,1100,semi,,,,\n"  # blanks fall back to the locality averages
           "rent,Noida,Sector 62,25000,2,1100,semi,28.6,,,\n"  # lat without lng
           "rent,Noida,Sector 62,25000,2,1100,semi,,,11,\n")  # rating out of range
    res = a.post("/admin/import", json={"csv": csv}).json()
    assert res["imported"] == 2 and [e["line"] for e in res["errors"]] == [4, 5]
    real, avg = [l for l in accounts.rows("SELECT * FROM listings WHERE sample = 0 AND price IN (24000, 25000) ORDER BY id")][-2:]
    assert (real["lat"], real["lng"], real["schools"], real["safety"]) == (28.627, 77.3649, 9, 3)
    prof = locality_profile("Noida", "Sector 62")  # blanks keep the locality's sample figures
    assert (avg["lat"], avg["schools"], avg["safety"]) == (prof["lat"], prof["schools"], prof["safety"])

    # an admin edit must not overwrite the real figures with locality averages
    edit = {"mode": "rent", "city": "Noida", "locality": "Sector 62", "price": 23000, "bhk": 2, "area": 1100, "furnishing": "semi"}
    assert a.post(f"/listings/{real['id']}", json=edit).status_code == 200
    now = accounts.row("SELECT * FROM listings WHERE id = ?", (real["id"],))
    assert now["price"] == 23000 and (now["lat"], now["schools"]) == (28.627, 9)


def test_workplaces():
    hubs = app_meta()["hubs"]
    assert all(len(h) >= 5 for h in hubs.values()) and set(hubs) == {"Delhi", "Noida", "Gurugram", "Ghaziabad", "Faridabad", "Bengaluru", "Hyderabad"}
    c = TestClient(app)
    pin = {**SEARCH, "work": [17.4400, 78.3800]}  # any point near the city is fine, e.g. a spot picked on the map
    assert c.post("/recommend", json=pin).status_code == 200
    far = c.post("/recommend", json={**SEARCH, "work": [28.6315, 77.2167]})  # Delhi's Connaught Place, but the search is for Hyderabad
    assert far.status_code == 422 and "too far" in far.json()["detail"]


def test_text_search_parser():
    assert parse("2 BHK in Noida under 25k near metro with gym, bachelors, have a dog") == {
        "mode": "rent", "city": "Noida", "bhk": 2, "budget": 25000, "amenities": ["gym", "metro_nearby"],
        "household": {"bachelor": True, "pets": True}}
    p = parse("buy 3bhk gurgaon below 1.5 cr for family of 4, 30 mins to office")
    assert p["mode"] == "buy" and p["city"] == "Gurugram" and p["budget"] == 1.5e7 and p["people"] == 4
    assert p["max_commute"] == 30 and p["persona"] == "family"
    assert parse("semi furnished flat in new delhi, non-veg")["city"] == "Delhi"
    assert parse("hello") == {}


def test_costs():
    assert emi(100000, 12, 1) == approx(8884.88, abs=0.01)  # textbook example: 1 lakh, 12%, 12 months
    buy = costs({"mode": "buy", "city": "Noida", "price": 1e7, "growth": 5})
    assert buy["down_payment"] == 2_000_000 and buy["value_in_5y"] == round(1e7 * 1.05 ** 5)
    assert buy["income_needed"] == round(buy["emi"] / 0.4)
    assert costs({"mode": "rent", "city": "Bengaluru", "price": 30000})["deposit"] == 180000


def test_ranking_metrics():
    rel = {1: 3, 2: 0, 3: 2}
    assert precision_at_k([1, 2, 3, 4, 5], rel) == 0.4
    assert ndcg_at_k([1, 3, 2], rel) == approx(1.0)
    assert ndcg_at_k([2, 3, 1], rel) < 1
    assert ndcg_at_k([1], {}) == 0.0


def test_price_check():
    from costs import price_check, rates_by_locality
    home = lambda i, price, area=1000, sample=True: {"id": i, "city": "Noida", "locality": "X", "mode": "rent", "price": price, "area": area, "sample": sample}  # noqa: E731
    homes = [home(i, 20000) for i in range(1, 6)] + [home(6, 26000), home(7, 15000, 1500)]
    rates = rates_by_locality(homes)
    dear = price_check(homes[5], rates)  # 26,000 against a typical 20,000 for 1,000 sq ft
    assert dear == {"typical": 20000, "diff_pct": 30, "n": 6, "n_sample": 6}
    assert price_check(homes[6], rates)["typical"] == 30000  # per sq ft, so a bigger flat is judged on its own size
    assert price_check(homes[0], rates)["n"] == 6  # the home itself is not part of its own comparison
    assert price_check(home(9, 1, sample=False), rates_by_locality(homes[:2])) is None  # too few homes to call anything typical
    assert price_check(home(9, 1), rates_by_locality([home(1, 1, sample=False)] * 3 + [home(2, 1)]))["n_sample"] == 1  # real and sample homes are counted apart
