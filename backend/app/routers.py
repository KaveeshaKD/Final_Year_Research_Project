"""REST API (FR01-FR15). All responses are JSON; see /docs for the interactive OpenAPI page."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone

import pandas as pd
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator

from forecasting.classify import class_probabilities, classify, suggest_thresholds
from forecasting.metrics import classification_metrics

from . import services
from .config import settings
from .db import adb, gridfs, oid, to_json

router = APIRouter(prefix="/api")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]


def require_key(x_api_key: str | None = Header(default=None)):
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid or missing X-API-Key header")


async def current_settings() -> dict:
    return await asyncio.to_thread(services.get_settings)


def _label(period: str, long: bool = False) -> str:
    y, m = period.split("-")
    return f"{(MONTHS_LONG if long else MONTHS)[int(m) - 1]} {y}"


def _reclassify(months: list[dict], st: dict) -> list[dict]:
    lo_t, hi_t = float(st["low_upper"]), float(st["high_lower"])
    for m in months:
        m["class"] = classify(m["pred"], lo_t, hi_t)
        m["probs"] = class_probabilities(m.get("pred_raw", m["pred"]), m["lo"], m["hi"], lo_t, hi_t)
        m["label"] = _label(m["period"])
    return months


# =================================================================================================
# health
# =================================================================================================

@router.get("/health", tags=["system"])
async def health():
    db = adb()
    try:
        await db.command("ping")
        mongo = "ok"
    except Exception as exc:  # pragma: no cover
        return {"status": "degraded", "mongo": str(exc)}
    run = await db.model_runs.find_one(sort=[("created_at", -1)], projection={"created_at": 1, "meta.data_range": 1})
    return to_json({"status": "ok", "mongo": mongo, "database": settings.mongo_db,
                    "bookings": await db.bookings.count_documents({}),
                    "sltda_months": await db.sltda_monthly.count_documents({}),
                    "latest_run": run})


# =================================================================================================
# data import (FR01-FR04)
# =================================================================================================

@router.post("/data/bookings", tags=["data"], dependencies=[Depends(require_key)])
async def upload_bookings(file: UploadFile = File(...), mode: str = Query("replace", pattern="^(replace|append)$")):
    content = await file.read()
    try:
        return await asyncio.to_thread(services.import_bookings, content, file.filename or "upload.xlsx", mode)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/data/sltda", tags=["data"], dependencies=[Depends(require_key)])
async def upload_sltda(file: UploadFile = File(...)):
    content = await file.read()
    try:
        return await asyncio.to_thread(services.import_sltda, content, file.filename or "sltda.xlsx")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/data/seed", tags=["data"], dependencies=[Depends(require_key)])
async def seed():
    """Load the datasets bundled in /data (company bookings + SLTDA)."""
    return await asyncio.to_thread(services.seed_from_folder, settings.sample_data_dir)


@router.get("/data/summary", tags=["data"])
async def data_summary():
    db = adb()
    first = await db.bookings.find_one(sort=[("service_date", 1)], projection={"service_date": 1})
    lastb = await db.bookings.find_one(sort=[("service_date", -1)], projection={"service_date": 1})
    cur = await db.bookings.aggregate([{"$group": {"_id": "$booking_status", "n": {"$sum": 1},
                                                    "pax": {"$sum": "$passenger_count"}}}])
    by_status = await cur.to_list(None)
    s_first = await db.sltda_monthly.find_one(sort=[("month", 1)], projection={"month": 1})
    s_last = await db.sltda_monthly.find_one(sort=[("month", -1)], projection={"month": 1})
    uploads = await db.uploads.find({}).sort("created_at", -1).limit(10).to_list(None)
    return to_json({
        "bookings": {"count": await db.bookings.count_documents({}),
                     "first_service_date": first and first["service_date"],
                     "last_service_date": lastb and lastb["service_date"],
                     "by_status": {r["_id"]: {"bookings": r["n"], "passengers": r["pax"]} for r in by_status}},
        "sltda": {"months": await db.sltda_monthly.count_documents({}),
                  "first": s_first and s_first["month"], "last": s_last and s_last["month"]},
        "uploads": uploads,
    })


@router.get("/data/monthly", tags=["data"])
async def monthly_dataset():
    rows = await adb().monthly_dataset.find({}, {"_id": 0, "run_id": 0}).sort("period", 1).to_list(None)
    return to_json(rows)


@router.get("/data/eda", tags=["data"])
async def eda():
    run = await adb().model_runs.find_one(sort=[("created_at", -1)], projection={"eda": 1, "ops_profile": 1})
    if not run:
        raise HTTPException(404, "No trained run yet")
    return to_json({"eda": run["eda"], "ops_profile": run.get("ops_profile")})


# =================================================================================================
# pipeline / training (FR08, FR14)
# =================================================================================================

class TrainRequest(BaseModel):
    horizon: int | None = Field(None, ge=6, le=24)
    tune: bool | None = None
    n_trials: int | None = Field(None, ge=1, le=200)
    include_foundation: bool | None = None


@router.post("/pipeline/train", tags=["pipeline"], dependencies=[Depends(require_key)])
async def train(req: TrainRequest | None = None):
    job_id = await asyncio.to_thread(services.start_training, (req.model_dump() if req else {}))
    return {"job_id": str(job_id)}


@router.get("/pipeline/status", tags=["pipeline"])
async def latest_job():
    job = await adb().jobs.find_one(sort=[("created_at", -1)], projection={"trace": 0})
    return to_json(job) if job else {"status": "none"}


@router.get("/pipeline/jobs/{job_id}", tags=["pipeline"])
async def job(job_id: str):
    j = await adb().jobs.find_one({"_id": oid(job_id)})
    if not j:
        raise HTTPException(404, "Job not found")
    return to_json(j)


@router.get("/runs", tags=["pipeline"])
async def runs(limit: int = 20):
    rs = await adb().model_runs.find({}, {"meta": 1, "created_at": 1, "evaluation.champion": 1, "split": 1,
                                          "artifacts": 1, "forecast_id": 1}).sort("created_at", -1) \
        .limit(limit).to_list(None)
    return to_json(rs)


@router.get("/runs/{run_id}/artifacts/{name}", tags=["pipeline"])
async def artifact(run_id: str, name: str):
    run = await adb().model_runs.find_one({"_id": oid(run_id)}, {"artifacts": 1})
    fid = run and run.get("artifacts", {}).get(name.replace(".", "_"))
    if not fid:
        raise HTTPException(404, "Artifact not found")
    data = await asyncio.to_thread(lambda: gridfs().get(fid).read())
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# =================================================================================================
# forecasts (FR09-FR13)
# =================================================================================================

async def _forecast_payload(fc: dict) -> dict:
    db = adb()
    st = await current_settings()
    run = await db.model_runs.find_one({"_id": fc["run_id"]},
                                       {"countries": 1, "explain": 1, "ops_profile": 1, "split": 1,
                                        "meta.created_at": 1, "meta.data_range": 1, "meta.duration_sec": 1,
                                        "evaluation.leaderboard": 1, "thresholds.suggested_tertile": 1})
    history = await db.monthly_dataset.find({}, {"_id": 0, "run_id": 0}).sort("period", 1).to_list(None)
    for h in history:
        h["class"] = classify(h["y"], st["low_upper"], st["high_lower"])
        h["label"] = _label(h["period"])
    champ = next((r for r in (run or {}).get("evaluation", {}).get("leaderboard", []) if r["selected"]), None)
    return to_json({
        "id": fc["_id"], "created_at": fc["created_at"], "origin": fc["origin"], "horizon": fc["horizon"],
        "champion": fc["champion"], "champion_label": fc["champion_label"],
        "champion_metrics": champ and {"test": champ["test"], "test_h1": champ["test_h1"],
                                       "interval": champ["interval"], "classification": champ["classification"]},
        "ensemble_weights": fc.get("ensemble_weights"),
        "thresholds": {"low_upper": st["low_upper"], "high_lower": st["high_lower"],
                       "suggested": (run or {}).get("thresholds", {}).get("suggested_tertile")},
        "coverage": fc.get("conformal", {}).get("coverage", 0.8),
        "months": _reclassify(fc["months"], st),
        "history": history,
        "countries": (run or {}).get("countries", []),
        "explain": (run or {}).get("explain"),
        "ops_profile": (run or {}).get("ops_profile"),
        "split": (run or {}).get("split"),
    })


@router.get("/forecast/latest", tags=["forecast"])
async def latest_forecast():
    fc = await adb().forecasts.find_one(sort=[("created_at", -1)])
    if not fc:
        raise HTTPException(404, "No forecast yet - run the training pipeline first.")
    return await _forecast_payload(fc)


@router.get("/forecast/history", tags=["forecast"])
async def forecast_history(limit: int = 50):
    """FR13: every issued forecast, newest first, with realised actuals where now known."""
    db = adb()
    st = await current_settings()
    actual = {d["period"]: d["y"] for d in await db.monthly_dataset.find({}, {"period": 1, "y": 1}).to_list(None)}
    out = []
    async for fc in db.forecasts.find({}, {"months.by_model": 0, "months.countries": 0, "months.countries_lo": 0,
                                           "months.countries_hi": 0}).sort("created_at", -1).limit(limit):
        months = _reclassify(fc["months"], st)
        for m in months:
            m["actual"] = actual.get(m["period"])
            m["actual_class"] = (classify(m["actual"], st["low_upper"], st["high_lower"])
                                 if m["actual"] is not None else None)
        realised = [m for m in months if m["actual"] is not None]
        out.append({"id": fc["_id"], "created_at": fc["created_at"], "origin": fc["origin"],
                    "horizon": fc["horizon"], "champion_label": fc["champion_label"],
                    "data_range": fc.get("data_range"), "months": months,
                    "realised_mae": (sum(abs(m["pred"] - m["actual"]) for m in realised) / len(realised))
                    if realised else None})
    return to_json(out)


@router.get("/forecast/predict", tags=["forecast"])
async def predict_month(period: str = Query(..., pattern=r"^\d{4}-\d{2}$")):
    """FR09: predicted tourists + demand level for one upcoming month (from the latest forecast)."""
    fc = await adb().forecasts.find_one(sort=[("created_at", -1)])
    if not fc:
        raise HTTPException(404, "No forecast yet")
    st = await current_settings()
    m = next((x for x in fc["months"] if x["period"] == period), None)
    if not m:
        raise HTTPException(404, f"{period} is outside the forecast horizon "
                                 f"({fc['months'][0]['period']} to {fc['months'][-1]['period']})")
    m = _reclassify([m], st)[0]
    return to_json({"period": period, "label": _label(period, True), "predicted_tourists": m["pred"],
                    "likely_range": [m["lo"], m["hi"]], "demand_level": m["class"], "probabilities": m["probs"],
                    "model": fc["champion_label"], "issued_at": fc["created_at"]})


@router.get("/forecast/{forecast_id}", tags=["forecast"])
async def forecast_by_id(forecast_id: str):
    fc = await adb().forecasts.find_one({"_id": oid(forecast_id)})
    if not fc:
        raise HTTPException(404, "Forecast not found")
    return await _forecast_payload(fc)


# =================================================================================================
# evaluation (FR14)
# =================================================================================================

@router.get("/evaluation/latest", tags=["evaluation"])
async def evaluation():
    db = adb()
    run = await db.model_runs.find_one(sort=[("created_at", -1)],
                                       projection={"evaluation": 1, "split": 1, "meta": 1, "explain.global": 1})
    if not run:
        raise HTTPException(404, "No trained run yet")
    st = await current_settings()
    ev = run["evaluation"]
    hh = run["split"].get("headline_h", 6)
    rows = await db.backtest_predictions.find({"run_id": run["_id"]}, {"_id": 0, "run_id": 0}).to_list(None)
    # classification re-scored with the *current* thresholds
    grouped = defaultdict(list)
    for r in rows:
        if r["split"] == "test" and r["h"] <= hh:
            grouped[r["model"]].append(r)
    cls = {}
    for k, rs in grouped.items():
        cls[k] = classification_metrics([classify(r["y_true"], st["low_upper"], st["high_lower"]) for r in rs],
                                        [classify(r["y_pred"], st["low_upper"], st["high_lower"]) for r in rs])
    for r in ev["leaderboard"]:
        c = cls.get(r["key"])
        if c:
            r["classification"] = {k: c[k] for k in ("accuracy", "f1_macro", "precision_macro", "recall_macro")}
    chart = [r for r in rows if r["model"] in set(ev.get("chart_models", []))]
    return to_json({**ev, "split": run["split"], "meta": run["meta"], "classification_by_model": cls,
                    "thresholds": {"low_upper": st["low_upper"], "high_lower": st["high_lower"]},
                    "backtest": chart, "feature_importance": (run.get("explain") or {}).get("global")})


# =================================================================================================
# settings (FR10)
# =================================================================================================

class SettingsIn(BaseModel):
    low_upper: float = Field(..., gt=0)
    high_lower: float = Field(..., gt=0)
    horizon: int | None = Field(None, ge=6, le=24)
    coverage: float = Field(0.8, ge=0.5, le=0.95)
    tune: bool = True
    n_trials: int = Field(20, ge=1, le=200)
    include_foundation: bool = True
    ensemble_top_k: int = Field(3, ge=1, le=6)
    top_countries: int = Field(10, ge=3, le=15)

    @model_validator(mode="after")
    def _check(self):
        if self.low_upper >= self.high_lower:
            raise ValueError("The Low threshold must be below the High threshold")
        return self


@router.get("/settings", tags=["settings"])
async def get_settings():
    st = await current_settings()
    hist = await adb().monthly_dataset.find({}, {"y": 1, "period": 1}).to_list(None)
    sug = {}
    recent = [h["y"] for h in hist if h["period"] >= "2023-01"] or [h["y"] for h in hist]
    if recent:
        import numpy as np
        sug = {"tertile": suggest_thresholds(np.array(recent), "tertile"),
               "mean_sd": suggest_thresholds(np.array(recent), "mean_sd")}
    return to_json({**st, "suggestions": sug})


@router.put("/settings", tags=["settings"], dependencies=[Depends(require_key)])
async def put_settings(body: SettingsIn):
    await adb().settings.update_one({"_id": "global"}, {"$set": body.model_dump()}, upsert=True)
    return await get_settings()


# =================================================================================================
# integration for other CeylonGo components (FR15)
# =================================================================================================

@router.get("/integration/demand-summary", tags=["integration"])
async def demand_summary(months: int = Query(6, ge=1, le=24)):
    """Compact feed for the tourist app / operations planner: upcoming months and their demand level."""
    fc = await adb().forecasts.find_one(sort=[("created_at", -1)], projection={"months.by_model": 0,
                                                                               "months.countries_lo": 0,
                                                                               "months.countries_hi": 0})
    if not fc:
        raise HTTPException(404, "No forecast yet")
    st = await current_settings()
    ms = _reclassify(fc["months"][:months], st)
    today = datetime.now(timezone.utc).strftime("%Y-%m")
    upcoming = [m for m in ms if m["period"] >= today] or ms
    nxt = upcoming[0]
    tip = {"High": "Book early to secure your preferred vehicle.",
           "Medium": "Good availability - booking a few weeks ahead is recommended.",
           "Low": "Plenty of availability - a great time for flexible travel."}[nxt["class"]]
    return to_json({
        "issued_at": fc["created_at"], "model": fc["champion_label"],
        "months": [{"period": m["period"], "label": _label(m["period"], True), "predicted_tourists": m["pred"],
                    "likely_range": [m["lo"], m["hi"]], "demand_level": m["class"], "probabilities": m["probs"]}
                   for m in ms],
        "tourist_app_message": f"{_label(nxt['period'], True)} is a {nxt['class'].lower()}-demand month. {tip}",
    })
