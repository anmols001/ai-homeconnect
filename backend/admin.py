"""Admin tools: verify owners, review broker reports, analytics, CSV import. Make an admin with: python make_admin.py EMAIL"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError

from accounts import require_admin, row, rows, write
from listings import ListingIn, Measured, insert_listing

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


@router.get("/verifications")
def pending_verifications():
    return rows("SELECT id, name, email, verify_note FROM users WHERE role = 'owner' AND verified = 0 AND verify_note IS NOT NULL")


class Decision(BaseModel):
    approve: bool


@router.post("/verify/{uid}")
def verify(uid: int, body: Decision):
    if not row("SELECT 1 FROM users WHERE id = ? AND role = 'owner'", (uid,)):
        raise HTTPException(404, "Owner not found")
    # a rejected owner can send new proof, so clear the old note
    write("UPDATE users SET verified = ?, verify_note = CASE WHEN ? THEN verify_note ELSE NULL END WHERE id = ?",
          (int(body.approve), int(body.approve), uid))
    return {"ok": True}


@router.get("/reports")
def reported_listings():
    return rows("""SELECT l.id, l.title, l.city, l.active, l.owner_id, u.name AS owner_name, COUNT(*) AS reports,
                          GROUP_CONCAT(r.reason) AS reasons
                   FROM reports r JOIN listings l ON l.id = r.listing_id LEFT JOIN users u ON u.id = l.owner_id
                   GROUP BY l.id ORDER BY reports DESC""")


RENT_BUCKETS = [(15000, "Under ₹15k"), (30000, "₹15–30k"), (50000, "₹30–50k"), (float("inf"), "₹50k+")]
BUY_BUCKETS = [(5e6, "Under ₹50 L"), (1e7, "₹50 L–1 Cr"), (2e7, "₹1–2 Cr"), (float("inf"), "₹2 Cr+")]


@router.get("/analytics")
def analytics():
    budgets = {"rent": {label: 0 for _, label in RENT_BUCKETS}, "buy": {label: 0 for _, label in BUY_BUCKETS}}
    for e in rows("SELECT mode, budget FROM search_events WHERE mode IN ('rent', 'buy')"):
        buckets = RENT_BUCKETS if e["mode"] == "rent" else BUY_BUCKETS
        label = next((lab for top, lab in buckets if e["budget"] < top), buckets[-1][1])  # a stray huge value lands in the top bucket, not a 500
        budgets[e["mode"]][label] += 1
    count = lambda sql: row(sql)["n"]  # noqa: E731
    return {
        "users": {r["role"]: r["n"] for r in rows("SELECT role, COUNT(*) AS n FROM users GROUP BY role")},
        "listings": count("SELECT COUNT(*) AS n FROM listings WHERE active = 1"),
        "owner_listings": count("SELECT COUNT(*) AS n FROM listings WHERE owner_id IS NOT NULL AND active = 1"),
        "stays": count("SELECT COUNT(*) AS n FROM tenancies"),
        "reviews": count("SELECT COUNT(*) AS n FROM reviews"),
        "searches": count("SELECT COUNT(*) AS n FROM search_events"),
        "top_cities": rows("SELECT city, COUNT(*) AS n FROM search_events GROUP BY city ORDER BY n DESC LIMIT 5"),
        "budgets": budgets,
        "most_saved": rows("""SELECT l.id, l.title, l.city, COUNT(*) AS n FROM saves s JOIN listings l ON l.id = s.listing_id
                              GROUP BY l.id ORDER BY n DESC LIMIT 5"""),
    }


class CsvImport(BaseModel):
    csv: str = Field(max_length=500_000)


@router.post("/import")
def import_csv(body: CsvImport):
    """Columns: mode, city, locality, price, bhk, area, furnishing, possession, amenities (gym|pool), bachelors_ok, veg_only,
    pets_ok, gate_closes, and optional real figures: lat, lng, schools, safety, transit, green, lifestyle (0-10). Good rows are added; bad rows are listed with the reason so they can be fixed and re-imported."""
    yes = lambda v, default: default if (v or "").strip() == "" else v.strip().lower() in ("1", "yes", "true", "y")  # noqa: E731
    imported, errors = 0, []
    for n, r in enumerate(csv.DictReader(io.StringIO(body.csv.strip())), start=2):  # line 1 is the header
        try:
            item = ListingIn(
                mode=r.get("mode", "").strip(), city=r.get("city", "").strip(), locality=r.get("locality", "").strip(),
                price=r.get("price"), bhk=r.get("bhk"), area=r.get("area"), furnishing=r.get("furnishing", "").strip(),
                possession=(r.get("possession") or "ready").strip(),
                amenities=[a.strip() for a in (r.get("amenities") or "").split("|") if a.strip()],
                rules={"bachelors_ok": yes(r.get("bachelors_ok"), True), "veg_only": yes(r.get("veg_only"), False),
                       "pets_ok": yes(r.get("pets_ok"), True), "gate_closes": (r.get("gate_closes") or "").strip() or None})
            measured = Measured(**{k: r[k].strip() for k in Measured.model_fields if (r.get(k) or "").strip()})
            insert_listing(item, owner_id=None, measured=measured)
            imported += 1
        except ValidationError as e:
            errors.append({"line": n, "error": "; ".join(f"{x['loc'][-1] if x['loc'] else 'row'}: {x['msg']}" for x in e.errors())})
        except HTTPException as e:
            errors.append({"line": n, "error": e.detail})
    return {"imported": imported, "errors": errors}
