"""Production entry point: one service serves the API under /api and the built website at /.
Same origin means the login cookie just works and no CORS setup is needed. Run: uvicorn server:root --host 0.0.0.0"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import app as api

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

root = FastAPI(docs_url=None, redoc_url=None)
root.mount("/api", api)
if DIST.exists():  # build it first with: cd frontend && npm run build
    root.mount("/", StaticFiles(directory=DIST, html=True), name="site")
