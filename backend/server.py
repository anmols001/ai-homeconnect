"""Production entry point: one service serves the API under /api and the built website at /.
Same origin means the login cookie just works and no CORS setup is needed. Run: uvicorn server:root --host 0.0.0.0"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app import app as api

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

root = FastAPI(docs_url=None, redoc_url=None)
root.add_middleware(GZipMiddleware, minimum_size=1000)


@root.middleware("http")
async def cache_assets(request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/assets/"):  # Vite puts a content hash in these names, so they never change
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


root.mount("/api", api)
if DIST.exists():  # build it first with: cd frontend && npm run build
    root.mount("/", StaticFiles(directory=DIST, html=True), name="site")
