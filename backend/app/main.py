"""CeylonGo · Demand Intelligence API (FastAPI + MongoDB).

Run:  uvicorn app.main:app --reload --port 8000     (from the backend folder)
Docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from . import services
from .config import settings
from .db import adb, close, ensure_indexes
from .routers import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("ceylongo")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await ensure_indexes()
        await asyncio.to_thread(services.recover_stale_jobs)
        db = adb()
        if settings.auto_seed and await db.bookings.count_documents({}) == 0 \
                and (settings.sample_data_dir / "company_bookings.xlsx").exists():
            log.info("Empty database - loading bundled datasets from %s", settings.sample_data_dir)
            await asyncio.to_thread(services.seed_from_folder, settings.sample_data_dir)
        if settings.auto_seed and await db.model_runs.count_documents({}) == 0 \
                and await db.bookings.count_documents({}) > 0:
            log.info("No trained model yet - starting the first training run in the background")
            await asyncio.to_thread(services.start_training, {})
    except Exception as exc:  # keep the API up so /health can report the problem
        log.error("Startup check failed (is MongoDB running at %s?): %s", settings.mongo_uri, exc)
    yield
    await close()


app = FastAPI(
    title="CeylonGo · Demand Intelligence API",
    version="1.0.0",
    description="Company-level monthly tourist demand forecasting and High/Medium/Low classification "
                "(SLIIT research component J26-ISE-312).",
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

if settings.frontend_dist.exists():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="web")
