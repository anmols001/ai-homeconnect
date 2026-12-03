"""AI HomeConnect API. Dev: uvicorn app:app --reload   Production (API + built website): uvicorn server:root"""
import os
import time
from typing import Dict, List, Literal, Optional, Tuple

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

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
# the API docs page lists every endpoint, so it is off unless you ask for it: HC_DOCS=1 uvicorn app:app
docs = os.environ.get("HC_DOCS") == "1"
app = FastAPI(title="AI HomeConnect", docs_url="/docs" if docs else None, redoc_url=None, openapi_url="/openapi.json" if docs else None)


@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, exc: RequestValidationError):
    # FastAPI's own reply echoes the bad input back, and a NaN in it cannot be written as JSON, which turned a 422 into a 500
    return JSONResponse(status_code=422, content={"detail": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]})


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
    model_config = ConfigDict(allow_inf_nan=False)  # NaN slipped past the "too far from the city" check and crashed the search
    mode: Literal["buy", "rent"]
    city: str
    work: Tuple[float, float]  # (lat, lng), usually picked from /meta hubs
    max_budget: float = Field(gt=0)
    max_commute: float = Field(gt=0, le=180)
    people: int = Field(ge=1, le=12)
    bhk: List[int] = Field([], max_length=10)
    furnishing: List[Literal["unfurnished", "semi", "full"]] = Field([], max_length=3)
    possession: List[Literal["ready", "under_construction"]] = Field([], max_length=2)
    amenities: List[str] = Field([], max_length=20)
    strict_amenities: bool = False
    household: Household = Household()
    persona: Optional[Literal["young_professional", "family", "investor", "remote_worker"]] = None
    weights: Dict[str, float] = {}
    saved_ids: List[int] = Field([], max_length=500)
    log: bool = True  # False for the search the page runs by itself on open, so the admin count only holds real searches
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
    if p.log:
        write("INSERT INTO search_events (user_id, city, mode, budget, created) VALUES (?, ?, ?, ?, ?)",
              (u and u["id"], p.city, p.mode, p.max_budget, time.time()))
        write("DELETE FROM search_events WHERE created < ?", (time.time() - 90 * 86400,))  # keeps the table from growing for ever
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
