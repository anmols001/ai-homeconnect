"""AI HomeConnect scoring: weighted multi-criteria ranking with explanations. Pure Python, no deps."""
from math import radians, sin, cos, asin, sqrt

KEYS = ["budget", "commute", "schools", "safety", "transit", "green", "lifestyle", "growth", "amenities", "space"]
RATED = ["schools", "safety", "transit", "green", "lifestyle"]  # 0-10 listing ratings; also the taste vector

PERSONAS = {
    "young_professional": dict(budget=4, commute=5, schools=0, safety=3, transit=5, green=2, lifestyle=5, growth=1, amenities=3, space=1),
    "family": dict(budget=4, commute=3, schools=5, safety=5, transit=3, green=4, lifestyle=2, growth=2, amenities=3, space=5),
    "investor": dict(budget=5, commute=1, schools=2, safety=3, transit=4, green=1, lifestyle=2, growth=5, amenities=2, space=2),
    "remote_worker": dict(budget=4, commute=0, schools=1, safety=4, transit=2, green=5, lifestyle=3, growth=1, amenities=4, space=5),
}

# (strength text, trade-off text)
REASONS = {
    "budget": ("Comfortably within budget", "Stretches your budget"),
    "commute": ("Short commute to work", "Long commute to work"),
    "schools": ("Good schools nearby", "Few good schools nearby"),
    "safety": ("Safe neighbourhood", "Below-average safety"),
    "transit": ("Well connected by public transport", "Weak public transport"),
    "green": ("Green, open surroundings", "Little greenery"),
    "lifestyle": ("Lots of cafes, shops and malls", "Few lifestyle options"),
    "growth": ("Strong price growth in the area", "Slow price growth"),
    "amenities": ("Has the amenities you want", "Missing amenities you want"),
    "space": ("Spacious for your household", "Tight for your household"),
}


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def haversine_km(lat1, lng1, lat2, lng2):
    h = sin(radians(lat2 - lat1) / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def commute_minutes(l, work):
    # shortcut: straight-line distance x1.35 road factor, upgrade to a routing API (OSRM) if accuracy matters
    speed = 30 if l["transit"] >= 8 else 26 if l["transit"] >= 6 else 22
    return haversine_km(l["lat"], l["lng"], work[0], work[1]) * 1.35 / speed * 60 + 5


def passes(l, p):
    return (l["mode"] == p["mode"] and l["city"] == p["city"]
            and l["price"] <= 1.25 * p["max_budget"]
            and (not p.get("bhk") or l["bhk"] in p["bhk"])
            and (not p.get("furnishing") or l["furnishing"] in p["furnishing"])
            and (not p.get("possession") or l["possession"] in p["possession"])
            and (not p.get("strict_amenities") or set(p.get("amenities") or []) <= set(l["amenities"]))
            and rules_allow(l.get("rules") or {}, p.get("household") or {}))


def rules_allow(rules, household):
    """Hide homes whose house rules would turn this household away."""
    return not ((household.get("bachelor") and rules.get("bachelors_ok") is False)
                or (household.get("non_veg") and rules.get("veg_only"))
                or (household.get("pets") and rules.get("pets_ok") is False))


def sub_scores(l, p):
    r = l["price"] / p["max_budget"]
    s = {"budget": 60 + 40 * (1 - r) if r <= 1 else max(0.0, 60 - 240 * (r - 1))}
    s["commute"] = max(0.0, 100 * (1 - commute_minutes(l, p["work"]) / (1.6 * p["max_commute"])))
    for k in RATED:
        s[k] = l[k] * 10
    s["growth"] = clamp((l["growth"] - 3) / 9) * 100
    want = p.get("amenities") or []
    s["amenities"] = (100 * len(set(want) & set(l["amenities"])) / len(want) if want
                      else min(100.0, len(l["amenities"]) / 7 * 100))
    space = min(100.0, l["area"] / (p["people"] * 320) * 100)
    s["space"] = space * 0.6 if l["bhk"] * 2 < p["people"] else space
    return s


def taste_boost(l, saved):
    """Up to +6 for listings that resemble the mean of saved listings on the RATED features."""
    if not saved:
        return 0.0
    mean = [sum(x[k] for x in saved) / len(saved) for k in RATED]
    rms = sqrt(sum((l[k] - m) ** 2 for k, m in zip(RATED, mean)) / len(RATED))
    return 6 * clamp(1 - rms * 10 / 35)


def recommend(listings, p, saved=(), limit=20):
    w = {k: p["weights"].get(k, 0) for k in KEYS}
    if p["mode"] == "rent":
        w["growth"] = 0  # resale growth is irrelevant to a tenant; dropping the weight keeps the average honest
    total = sum(w.values())
    out = []
    for l in listings:
        if not passes(l, p):
            continue
        s = sub_scores(l, p)
        base = sum(w[k] * s[k] for k in KEYS) / total if total else 0.0
        boost = taste_boost(l, saved)
        strengths = sorted((k for k in KEYS if w[k] > 0 and s[k] >= 65), key=lambda k: -w[k] * s[k])[:3]
        tradeoffs = sorted((k for k in KEYS if w[k] >= 3 and s[k] < 50), key=lambda k: s[k])[:2]
        out.append({
            "listing": l,
            "score": round(min(100.0, base + boost), 1),
            "taste_boost": round(boost, 1),
            "commute_min": round(commute_minutes(l, p["work"])),
            "breakdown": {k: round(v) for k, v in s.items()},
            "strengths": [REASONS[k][0] for k in strengths],
            "tradeoffs": [REASONS[k][1] for k in tradeoffs],
        })
    out.sort(key=lambda r: -r["score"])
    return out[:limit]
