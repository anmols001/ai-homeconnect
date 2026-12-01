"""AI HomeConnect API. Run: uvicorn app:app --reload"""
import json
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from accounts import init_db, router as accounts_router
from scoring import KEYS, PERSONAS, recommend

DATA = json.loads((Path(__file__).parent / "data" / "listings.json").read_text())
BY_ID = {l["id"]: l for l in DATA["listings"]}

init_db()
app = FastAPI(title="AI HomeConnect")
app.include_router(accounts_router)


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
    persona: Optional[Literal["young_professional", "family", "investor", "remote_worker"]] = None
    weights: Dict[str, float] = {}
    saved_ids: List[int] = []
    limit: int = Field(20, ge=1, le=100)


@app.get("/meta")
def meta():
    return {"note": DATA["note"], "cities": list(DATA["hubs"]), "hubs": DATA["hubs"],
            "amenities": DATA["amenities"], "personas": PERSONAS}


@app.get("/listings")
def listings(city: Optional[str] = None, mode: Optional[str] = None):
    return [l for l in DATA["listings"] if (not city or l["city"] == city) and (not mode or l["mode"] == mode)]


@app.post("/recommend")
def recommend_route(p: Profile):
    if p.city not in DATA["hubs"]:
        raise HTTPException(422, f"unknown city, choose one of {list(DATA['hubs'])}")
    weights = {**PERSONAS.get(p.persona or "", {}), **p.weights}  # explicit sliders override the preset
    if not weights:
        weights = PERSONAS["young_professional"]
    bad = [k for k, v in weights.items() if k not in KEYS or not 0 <= v <= 5]
    if bad:
        raise HTTPException(422, f"invalid weights: {bad} (keys {KEYS}, values 0-5)")
    saved = [BY_ID[i] for i in p.saved_ids if i in BY_ID]
    profile = {**p.dict(), "weights": weights}
    return recommend(DATA["listings"], profile, saved, p.limit)
