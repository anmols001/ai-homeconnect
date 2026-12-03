"""AI HomeConnect API. Dev: uvicorn app:app --reload   Production (API + built website): uvicorn server:root"""
import time
from typing import Dict, List, Literal, Optional, Tuple

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

import admin
import flatmates
import listings
import resets
import visits
from accounts import init_db, living_for, optional_user, router as accounts_router, write
from costs import costs, price_check, rates_by_locality
from nlp import parse
from scoring import KEYS, PERSONAS, haversine_km, recommend
from tips import tips

init_db()
listings.init_listings()
flatmates.init_flatmates()
visits.init_visits()
resets.init_resets()
app = FastAPI(title="AI HomeConnect")
app.include_router(accounts_router)
app.include_router(listings.router)
app.include_router(admin.router)
app.include_router(flatmates.router)
app.include_router(visits.router)
app.include_router(resets.router)


class Household(BaseModel):
    bachelor: bool = False
    non_veg: bool = False
    pets: bool = False


class Profile(BaseModel):
    mode: Literal["buy", "rent"]
    city: str
    work: Tuple[float, float]  # (lat, lng), usually picked from /meta hubs
    max_budget: float = Field(gt=0)
    max_commute: float = Field(gt=0, le=180)
    people: int = Field(ge=1, le=12)
    bhk: List[int] = []
    furnishing: List[Literal["unfurnished", "semi", "full"]] = []
    possession: List[Literal["ready", "under_construction"]] = []
    amenities: List[str] = []
    strict_amenities: bool = False
    household: Household = Household()
    persona: Optional[Literal["young_professional", "family", "investor", "remote_worker"]] = None
    weights: Dict[str, float] = {}
    saved_ids: List[int] = []
    limit: int = Field(20, ge=1, le=100)


@app.get("/meta")
def meta():
    return {"note": listings.SEED["note"], "cities": list(listings.SEED["hubs"]), "hubs": listings.SEED["hubs"],
            "amenities": listings.AMENITIES, "personas": PERSONAS}


def prepare(p: Profile) -> dict:
    """Validate the search and fill in the weights (explicit sliders override the persona preset)."""
    if p.city not in listings.SEED["hubs"]:
        raise HTTPException(422, f"unknown city, choose one of {list(listings.SEED['hubs'])}")
    if min(haversine_km(*p.work, *h) for h in listings.SEED["hubs"][p.city].values()) > 100:
        raise HTTPException(422, f"That workplace is too far from {p.city}")
    weights = {**PERSONAS.get(p.persona or "", {}), **p.weights} or PERSONAS["young_professional"]
    bad = [k for k, v in weights.items() if k not in KEYS or not 0 <= v <= 5]
    if bad:
        raise HTTPException(422, f"invalid weights: {bad} (keys {KEYS}, values 0-5)")
    return {**p.model_dump(), "weights": weights}


@app.post("/recommend")
def recommend_route(p: Profile, u=Depends(optional_user)):
    profile = prepare(p)
    all_listings = listings.load()
    by_id = {l["id"]: l for l in all_listings}
    saved = [by_id[i] for i in p.saved_ids if i in by_id]
    write("INSERT INTO search_events (user_id, city, mode, budget, created) VALUES (?, ?, ?, ?, ?)",
          (u and u["id"], p.city, p.mode, p.max_budget, time.time()))
    results = recommend(all_listings, profile, saved, p.limit)
    rates = rates_by_locality(all_listings)
    notes = living_for([r["listing"]["id"] for r in results])
    for r in results:
        r["costs"] = costs(r["listing"])
        r["price_check"] = price_check(r["listing"], rates)
        r["living"] = notes.get(r["listing"]["id"])
    return results


@app.post("/recommend/tips")
def recommend_tips(p: Profile):
    return tips(listings.load(), prepare(p))


class Query(BaseModel):
    q: str = Field(min_length=1, max_length=300)


@app.post("/nlp/parse")
def nlp_parse(body: Query):
    return parse(body.q)
