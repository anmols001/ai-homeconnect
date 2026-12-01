"""Runs with `pytest` or plain `python3 test_scoring.py`."""
from scoring import sub_scores, recommend, taste_boost, passes, PERSONAS
from seed import build

WORK = (28.6315, 77.2167)
L = dict(id=1, city="Delhi", mode="buy", lat=WORK[0], lng=WORK[1], price=1e7, bhk=2, area=1000,
         furnishing="semi", possession="ready", amenities=["gym", "pool"], growth=7.5,
         schools=8, safety=7, transit=9, green=5, lifestyle=6)
P = dict(mode="buy", city="Delhi", work=WORK, max_budget=1e7, max_commute=40, people=3,
         weights=PERSONAS["family"])


def s(**kw):
    return sub_scores({**L, **kw}, P)


def test_budget():
    assert s(price=1e7)["budget"] == 60
    assert s(price=5e6)["budget"] == 80
    assert s(price=1.25e7)["budget"] == 0


def test_commute_at_workplace():
    assert round(s()["commute"], 1) == round(100 * (1 - 5 / 64), 1)  # 5 min fixed overhead


def test_growth_clamped():
    assert s(growth=3)["growth"] == 0 and s(growth=12)["growth"] == 100 and s(growth=20)["growth"] == 100


def test_amenities():
    assert s()["amenities"] == 2 / 7 * 100
    assert sub_scores(L, {**P, "amenities": ["gym", "lift"]})["amenities"] == 50


def test_space_penalty():
    assert s(area=960)["space"] == 100
    assert sub_scores({**L, "bhk": 1, "area": 960}, P)["space"] == 60  # 1 BHK for 3 people


def test_filters():
    assert not passes({**L, "price": 1.3e7}, P)
    assert not passes(L, {**P, "bhk": [3]})
    assert not passes(L, {**P, "amenities": ["lift"], "strict_amenities": True})


def test_rent_ignores_growth():
    rp = {**P, "mode": "rent", "max_budget": 30000}
    a, b = {**L, "mode": "rent", "price": 25000, "growth": 3}, {**L, "id": 2, "mode": "rent", "price": 25000, "growth": 12}
    r = recommend([a, b], rp)
    assert r[0]["score"] == r[1]["score"]


def test_taste_boost():
    assert taste_boost(L, []) == 0
    assert taste_boost(L, [L]) == 6
    assert taste_boost(L, [{**L, **{k: 0 for k in ["schools", "safety", "transit", "green", "lifestyle"]}}]) == 0


def test_score_capped_and_explained():
    r = recommend([L], P, saved=[L])[0]
    assert 0 <= r["score"] <= 100 and r["strengths"]


def test_seed():
    d = build()
    assert len(d["listings"]) >= 200 and len({l["city"] for l in d["listings"]}) == 7
    assert all(l["sample"] for l in d["listings"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all tests passed")
