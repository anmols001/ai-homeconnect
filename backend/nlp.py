"""Rule-based parser: '2 BHK in Noida under 25k near metro, bachelors, have a dog' -> search fields.
Returns only what it found, so the form keeps the user's other choices."""
import re

CITY_ALIASES = {
    "greater noida": "Noida", "noida": "Noida", "new delhi": "Delhi", "delhi": "Delhi", "gurgaon": "Gurugram", "gurugram": "Gurugram",
    "ghaziabad": "Ghaziabad", "faridabad": "Faridabad", "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "blr": "Bengaluru",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
AMENITY_WORDS = {
    "gym": "gym", "pool": "pool", "swimming": "pool", "parking": "parking", "lift": "lift", "elevator": "lift",
    "security": "security", "guard": "security", "power backup": "power_backup", "backup": "power_backup",
    "clubhouse": "clubhouse", "park": "park", "metro": "metro_nearby",
}
UNITS = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lac": 1e5, "lacs": 1e5, "lakh": 1e5, "lakhs": 1e5,
         "cr": 1e7, "crore": 1e7, "crores": 1e7}
PERSONAS = [(r"famil|kids|children", "family"), (r"invest", "investor"),
            (r"\bwfh\b|work from home|remote", "remote_worker"), (r"professional|office|working", "young_professional")]


def has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


def parse(q: str) -> dict:
    t = " " + q.lower().replace(",", " ") + " "
    out = {}
    if has(r"\b(buy|purchase|for sale|to own)\b", t):
        out["mode"] = "buy"
    if has(r"\b(rent|rental|lease|per month|monthly|pm)\b", t):
        out["mode"] = "rent"
    for alias in sorted(CITY_ALIASES, key=len, reverse=True):  # longest first, so 'new delhi' wins over 'delhi'
        if has(rf"\b{alias}\b", t):
            out["city"] = CITY_ALIASES[alias]
            break
    m = re.search(r"\b([1-6])\s*-?\s*bhk\b", t)
    if m:
        out["bhk"] = int(m.group(1))
    m = re.search(r"(?:under|below|upto|up to|within|max|budget|less than|<)\s*(?:rs\.?|inr|₹)?\s*([\d.]+)\s*"
                  r"(k|thousand|lakhs?|lacs?|l|crores?|cr)?\b", t)
    if m:
        mult = UNITS.get(m.group(2) or "", 1)
        out["budget"] = float(m.group(1)) * mult
        out.setdefault("mode", "buy" if mult >= 1e5 else "rent")
    m = re.search(r"(\d+)\s*(?:min|mins|minutes)\b", t)
    if m:
        out["max_commute"] = int(m.group(1))
    m = re.search(r"(?:family of|for)\s*(\d+)\b(?!\s*(?:k|l|lakh|cr|min|bhk))", t) or re.search(r"(\d+)\s*(?:people|persons|members|adults)\b", t)
    if m:
        out["people"] = int(m.group(1))
    amenities = sorted({v for word, v in AMENITY_WORDS.items() if has(rf"\b{word}\b", t)})
    if amenities:
        out["amenities"] = amenities
    if has(r"\bunfurnished\b", t):
        out["furnishing"] = "unfurnished"
    elif has(r"\bsemi", t):
        out["furnishing"] = "semi"
    elif has(r"\bfurnished\b", t):
        out["furnishing"] = "full"
    persona = next((p for pattern, p in PERSONAS if has(pattern, t)), None)
    if persona:
        out["persona"] = persona
    household = {k: True for k, pattern in [("bachelor", r"\b(bachelors?|single|students?)\b"),
                                             ("pets", r"\b(pets?|dogs?|cats?)\b"),
                                             ("non_veg", r"\bnon[\s-]?veg")] if has(pattern, t)}
    if household:
        out["household"] = household
    return out
