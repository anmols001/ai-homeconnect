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


# What the page may load: itself, OpenStreetMap map tiles, and OpenStreetMap place search. Inline styles are allowed because React sets them.
CSP = ("default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; style-src 'self' 'unsafe-inline'; "
       "connect-src 'self' https://nominatim.openstreetmap.org; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@root.middleware("http")
async def cache_assets(request, call_next):
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"  # older browsers that ignore frame-ancestors
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/assets/"):  # Vite puts a content hash in these names, so they never change
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


root.mount("/api", api)
if DIST.exists():  # build it first with: cd frontend && npm run build
    root.mount("/", StaticFiles(directory=DIST, html=True), name="site")
