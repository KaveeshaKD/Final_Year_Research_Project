"""CeylonGo / LankaTour360 - Component 1 API: Travel Budget Prediction and Company Profit Analysis.

Run:  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .auth import ensure_admin, router as auth_router
from .budget import get_model
from .db import init_db
from .integrations import deliver_pending, router as integrations_router
from .notify import router as notify_router
from .routers import bookings, budget, finance


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    ensure_admin()
    get_model()  # load the trained model once at start-up
    deliver_pending()  # retry messages that could not be sent before
    yield


app = FastAPI(
    title="CeylonGo - Travel Budget API (Component 1)",
    version="1.0.0",
    description="Predicts the transport cost of a tour, prices it with the company margin, "
                "and stores quotations and bookings for the tourist mobile app and the staff web app. "
                "All amounts are in LKR; use lkr_per_usd to show USD.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials="*" not in config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(budget.router)
app.include_router(auth_router)
app.include_router(bookings.router)
app.include_router(bookings.staff_router)
app.include_router(finance.router)
app.include_router(notify_router)
app.include_router(integrations_router)


@app.get("/health", tags=["Meta"])
def health():
    m = get_model()
    return {"status": "ok", "model": m.best, "trained_at": m.metrics.get("trained_at")}


# Staff web app (built with `npm run build` in ../web) at http://localhost:8000/web/
WEB_DIST = Path(__file__).resolve().parent.parent.parent / "web" / "dist"
if WEB_DIST.exists():
    from fastapi.responses import FileResponse, RedirectResponse
    from fastapi.staticfiles import StaticFiles

    app.mount("/web/assets", StaticFiles(directory=WEB_DIST / "assets"), name="web-assets")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/web/")

    @app.get("/web/{path:path}", include_in_schema=False)
    def web(path: str):
        # Single-page app: real files are served as they are, every page route gets index.html.
        f = (WEB_DIST / path).resolve()
        if path and f.is_file() and WEB_DIST in f.parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")
