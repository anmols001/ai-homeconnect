"""Generates SAMPLE (synthetic) listings into data/listings.json. Not real inventory. Run: python3 seed.py"""
import json
import random
from pathlib import Path

random.seed(42)  # same data every run

# locality: (lat, lng, buy price per sqft, monthly rent per sqft) -- approximate 2024-25 market levels
CITIES = {
    "Delhi": {"Dwarka": (28.5921, 77.0460, 11000, 30), "Rohini": (28.7495, 77.0565, 10000, 28),
              "Saket": (28.5245, 77.2066, 22000, 55), "Laxmi Nagar": (28.6304, 77.2777, 9000, 30),
              "Vasant Kunj": (28.5293, 77.1530, 20000, 50)},
    "Noida": {"Sector 62": (28.6270, 77.3650, 8000, 25), "Sector 137": (28.5101, 77.4040, 7000, 22),
              "Sector 50": (28.5710, 77.3640, 10000, 28), "Noida Extension": (28.5700, 77.4400, 5000, 15)},
    "Gurugram": {"DLF Phase 3": (28.4930, 77.0940, 14000, 45), "Sohna Road": (28.4100, 77.0420, 9000, 30),
                 "Golf Course Extension": (28.4010, 77.0960, 13000, 40), "Sector 56": (28.4240, 77.1010, 11000, 35)},
    "Ghaziabad": {"Indirapuram": (28.6460, 77.3690, 7000, 22), "Raj Nagar Extension": (28.6950, 77.4250, 4500, 14),
                  "Vaishali": (28.6450, 77.3400, 7500, 24)},
    "Faridabad": {"Sector 21": (28.4280, 77.3070, 6500, 20), "Neharpar": (28.3800, 77.3400, 4500, 14),
                  "NIT": (28.3900, 77.2950, 5500, 18)},
    "Bengaluru": {"Whitefield": (12.9698, 77.7500, 8000, 30), "Koramangala": (12.9352, 77.6245, 15000, 50),
                  "Electronic City": (12.8452, 77.6602, 6000, 22), "Hebbal": (13.0358, 77.5970, 10000, 35),
                  "HSR Layout": (12.9116, 77.6474, 12000, 45)},
    "Hyderabad": {"Gachibowli": (17.4401, 78.3489, 9000, 30), "Kondapur": (17.4700, 78.3570, 8500, 28),
                  "Kukatpally": (17.4948, 78.3996, 7000, 22), "Banjara Hills": (17.4126, 78.4482, 15000, 45),
                  "Miyapur": (17.4960, 78.3570, 6000, 20)},
}

# workplace presets per city, avoids needing a geocoding API
HUBS = {  # approximate positions of well-known offices and business districts; people can also pin their own on the map
    "Delhi": {"Connaught Place": (28.6315, 77.2167), "Nehru Place": (28.5494, 77.2519), "Aerocity": (28.5562, 77.1000),
              "Saket District Centre": (28.5285, 77.2190), "Okhla Phase 3": (28.5330, 77.2750), "Karol Bagh": (28.6519, 77.1909),
              "Dwarka Sector 21": (28.5527, 77.0588), "Jasola": (28.5410, 77.2930)},
    "Noida": {"Sector 62 IT hub": (28.6270, 77.3650), "Sector 18": (28.5700, 77.3210), "Sector 125": (28.5430, 77.3340),
              "Sector 63": (28.6190, 77.3800), "Sector 16 Film City": (28.5890, 77.3230), "Greater Noida Pari Chowk": (28.4650, 77.5100)},
    "Gurugram": {"Cyber City": (28.4950, 77.0890), "Golf Course Road": (28.4500, 77.1000), "Udyog Vihar": (28.5020, 77.0850),
                 "MG Road": (28.4800, 77.0800), "Huda City Centre": (28.4590, 77.0720), "Manesar IMT": (28.3530, 76.9380)},
    "Ghaziabad": {"Vaishali Metro": (28.6500, 77.3390), "Noida Sector 62": (28.6270, 77.3650), "Anand Vihar": (28.6469, 77.3165),
                  "Indirapuram Habitat Centre": (28.6440, 77.3720), "Sahibabad Industrial Area": (28.6700, 77.3620)},
    "Faridabad": {"NIT": (28.3900, 77.2950), "Sector 16": (28.4100, 77.3150), "Badarpur Border": (28.4960, 77.3030),
                  "Old Faridabad": (28.4020, 77.3130), "Ballabgarh": (28.3400, 77.3200)},
    "Bengaluru": {"Manyata Tech Park": (13.0450, 77.6200), "Outer Ring Road (Bellandur)": (12.9260, 77.6760),
                  "Electronic City Phase 1": (12.8450, 77.6600), "Whitefield ITPL": (12.9850, 77.7400), "Koramangala": (12.9350, 77.6250),
                  "Indiranagar": (12.9780, 77.6400), "MG Road": (12.9750, 77.6070), "Bagmane Tech Park": (12.9830, 77.6620)},
    "Hyderabad": {"HITEC City": (17.4435, 78.3772), "Financial District": (17.4150, 78.3430), "Gachibowli": (17.4400, 78.3480),
                  "Madhapur": (17.4480, 78.3910), "Kondapur": (17.4690, 78.3600), "Begumpet": (17.4440, 78.4670),
                  "Secunderabad": (17.4400, 78.4980), "Uppal": (17.4050, 78.5590)},
}

AMENITIES = ["gym", "pool", "parking", "lift", "security", "power_backup", "clubhouse", "park", "metro_nearby"]


RULES_RNG = random.Random(7)  # separate generator so adding rules did not change any earlier sample values


def sample_rules():
    r = RULES_RNG
    return {"bachelors_ok": r.random() > .3, "veg_only": r.random() < .2, "pets_ok": r.random() > .5,
            "gate_closes": r.choice([None, None, "22:00", "23:00"])}


def r10(base):
    return max(1, min(10, base + random.randint(-1, 1)))


def build():
    listings, i = [], 1
    for city, locs in CITIES.items():
        for loc, (lat, lng, buy_psf, rent_psf) in locs.items():
            base = {k: random.randint(4, 9) for k in ["schools", "safety", "transit", "green", "lifestyle"]}
            growth = round(random.uniform(3, 12), 1)
            for n in range(8):
                mode = "buy" if n % 2 == 0 else "rent"
                bhk = random.randint(1, 4)
                area = bhk * random.randint(450, 650) + 100
                ratings = {k: r10(v) for k, v in base.items()}
                ams = random.sample(AMENITIES[:-1], random.randint(2, 7))
                if ratings["transit"] >= 8:
                    ams.append("metro_nearby")
                price = (round(area * buy_psf * random.uniform(0.85, 1.2), -5) if mode == "buy"
                         else round(area * rent_psf * random.uniform(0.85, 1.2) / 500) * 500)
                listings.append({
                    "id": i, "title": f"{bhk} BHK in {loc}", "city": city, "locality": loc, "mode": mode,
                    "lat": round(lat + random.uniform(-0.01, 0.01), 5), "lng": round(lng + random.uniform(-0.01, 0.01), 5),
                    "price": price, "bhk": bhk, "area": area,
                    "furnishing": random.choice(["unfurnished", "semi", "full"]),
                    "possession": "ready" if mode == "rent" else random.choice(["ready", "ready", "under_construction"]),
                    "amenities": sorted(ams), "growth": growth, **ratings, "sample": True,
                    "rules": sample_rules() if mode == "rent" else {},
                })
                i += 1
    return {"note": "SAMPLE DATA - synthetic listings for demonstration, not real properties",
            "hubs": HUBS, "amenities": AMENITIES, "listings": listings}


if __name__ == "__main__":
    out = Path(__file__).parent / "data" / "listings.json"
    out.parent.mkdir(exist_ok=True)
    data = build()
    out.write_text(json.dumps(data, indent=1))
    print(f"wrote {len(data['listings'])} listings across {len(CITIES)} cities -> {out}")
