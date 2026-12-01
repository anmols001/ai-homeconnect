"""'What would change my result?' Re-runs the same search with one setting relaxed and counts the extra workable homes.
A home is workable when it is within the stated budget AND commute limit (homes up to 25% over budget are still ranked,
but they stretch the budget, so they do not count as a real gain)."""
from math import ceil

from scoring import recommend

BUDGET_STEPS = (0.05, 0.10, 0.15, 0.20, 0.30)
COMMUTE_STEPS = (5, 10, 15, 20, 30)


def workable(listings, p) -> int:
    results = recommend(listings, p, limit=100_000)
    return sum(1 for r in results if r["listing"]["price"] <= p["max_budget"] and r["commute_min"] <= p["max_commute"])


def tips(listings, p, max_tips: int = 4):
    base = workable(listings, p)
    found = []

    def first_good(options):
        """options go from smallest to biggest change: take the first that adds 2+ homes, else the best that adds 1."""
        best = None
        for value, q in options:
            gain = workable(listings, q) - base
            if gain >= 2:
                return value, gain
            if gain >= 1 and (best is None or gain > best[1]):
                best = (value, gain)
        return best

    unit = 500 if p["mode"] == "rent" else 100_000
    budgets = sorted({ceil(p["max_budget"] * (1 + s) / unit) * unit for s in BUDGET_STEPS})
    hit = first_good([(v, {**p, "max_budget": v}) for v in budgets])
    if hit:
        found.append({"field": "budget", "value": hit[0], "gain": hit[1]})

    commutes = sorted({min(180, p["max_commute"] + s) for s in COMMUTE_STEPS} - {p["max_commute"]})
    hit = first_good([(v, {**p, "max_commute": v}) for v in commutes])
    if hit:
        found.append({"field": "commute", "value": hit[0], "gain": hit[1]})

    if p.get("strict_amenities"):
        for a in p.get("amenities") or []:
            gain = workable(listings, {**p, "amenities": [x for x in p["amenities"] if x != a]}) - base
            if gain >= 1:
                found.append({"field": "amenity", "value": a, "gain": gain})
    for field, key in (("bhk", "bhk"), ("furnishing", "furnishing")):
        if p.get(key):
            gain = workable(listings, {**p, key: []}) - base
            if gain >= 1:
                found.append({"field": field, "value": None, "gain": gain})
    return sorted(found, key=lambda t: -t["gain"])[:max_tips]
