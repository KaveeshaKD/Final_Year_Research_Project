"""Synchronous data services shared by the API worker thread and the CLI."""
from __future__ import annotations

import logging
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from bson import ObjectId

from forecasting.ingest import clean_company_bookings, clean_sltda, read_table
from forecasting.pipeline import PipelineConfig, run_pipeline

from .db import df_to_docs, gridfs, sdb, to_bson

log = logging.getLogger(__name__)

DEFAULT_SETTINGS = {
    "_id": "global",
    "low_upper": 500.0,
    "high_lower": 700.0,
    "horizon": None,
    "coverage": 0.8,
    "tune": True,
    "n_trials": 20,
    "include_foundation": True,
    "ensemble_top_k": 3,
    "top_countries": 10,
}


def now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------------------------------------
# settings
# ------------------------------------------------------------------------------------------------

def get_settings() -> dict:
    doc = sdb().settings.find_one({"_id": "global"})
    if not doc:
        sdb().settings.insert_one(dict(DEFAULT_SETTINGS))
        doc = dict(DEFAULT_SETTINGS)
    return {**DEFAULT_SETTINGS, **doc}


# ------------------------------------------------------------------------------------------------
# imports
# ------------------------------------------------------------------------------------------------

def import_bookings(content: bytes, filename: str, mode: str = "replace") -> dict:
    sheets = read_table(content, filename)
    raw = next(iter(sheets.values())) if len(sheets) == 1 else max(sheets.values(), key=len)
    df, report = clean_company_bookings(raw)
    db = sdb()
    if mode == "replace":
        db.bookings.delete_many({})
    docs = df_to_docs(df)
    if mode == "append":
        existing = pd.DataFrame(list(db.bookings.find({}, {"_id": 0})))
        if len(existing):
            key_cols = [c for c in ("booking_date", "service_date", "passenger_count", "booking_status",
                                    "source_country", "tour_type") if c in df and c in existing]
            ek = set(map(tuple, existing[key_cols].astype(str).values))
            keep = [tuple(map(str, r)) not in ek for r in df[key_cols].values]
            report["already_present_skipped"] = int(len(docs) - sum(keep))
            docs = [d for d, k in zip(docs, keep) if k]
    if docs:
        db.bookings.insert_many(docs)
    report.update({"file": filename, "mode": mode, "inserted": len(docs),
                   "total_in_database": db.bookings.count_documents({})})
    db.uploads.insert_one(to_bson({"kind": "bookings", "created_at": now(), "report": report}))
    return report


def import_sltda(content: bytes, filename: str) -> dict:
    sheets = read_table(content, filename)
    df, report = clean_sltda(sheets)
    db = sdb()
    for d in df_to_docs(df):
        db.sltda_monthly.replace_one({"month": d["month"]}, d, upsert=True)
    report.update({"file": filename, "total_in_database": db.sltda_monthly.count_documents({})})
    db.uploads.insert_one(to_bson({"kind": "sltda", "created_at": now(), "report": report}))
    return report


def seed_from_folder(folder: Path) -> dict:
    out = {}
    b = folder / "company_bookings.xlsx"
    s = folder / "sltda_arrivals.xlsx"
    if b.exists():
        out["bookings"] = import_bookings(b.read_bytes(), b.name, "replace")
    if s.exists():
        out["sltda"] = import_sltda(s.read_bytes(), s.name)
    return out


def load_frames() -> tuple[pd.DataFrame, pd.DataFrame | None]:
    db = sdb()
    b = pd.DataFrame(list(db.bookings.find({}, {"_id": 0})))
    if b.empty:
        raise ValueError("No booking data. Upload company bookings first.")
    for c in ("booking_date", "service_date", "cancellation_date"):
        if c in b:
            b[c] = pd.to_datetime(b[c], utc=True).dt.tz_localize(None)
    s = pd.DataFrame(list(db.sltda_monthly.find({}, {"_id": 0})))
    if not s.empty:
        s["month"] = pd.to_datetime(s["month"], utc=True).dt.tz_localize(None)
    return b, (s if not s.empty else None)


# ------------------------------------------------------------------------------------------------
# training job
# ------------------------------------------------------------------------------------------------

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trainer")
_lock = threading.Lock()


def save_results(res: dict, job_id=None) -> ObjectId:
    db = sdb()
    fs = gridfs()
    created = now()
    run = {k: res[k] for k in ("meta", "split", "thresholds", "countries", "evaluation", "explain", "eda",
                                "ops_profile")}
    run["created_at"] = created
    run["job_id"] = job_id
    run["artifacts"] = {}
    run_id = db.model_runs.insert_one(to_bson(run)).inserted_id
    for name, blob in res["artifacts"].items():
        fid = fs.put(blob, filename=name, run_id=run_id, created_at=created)
        db.model_runs.update_one({"_id": run_id}, {"$set": {f"artifacts.{name.replace('.', '_')}": fid}})

    rows = [{**r, "run_id": run_id} for r in res["backtest_rows"]]
    if rows:
        db.backtest_predictions.insert_many(to_bson(rows))

    db.monthly_dataset.delete_many({})
    db.monthly_dataset.insert_many(to_bson([{**h, "run_id": run_id} for h in res["history"]]))

    fc = {**res["forecast"], "run_id": run_id, "created_at": created,
          "thresholds_at_issue": {"low_upper": res["thresholds"]["low_upper"],
                                  "high_lower": res["thresholds"]["high_lower"]},
          "data_range": res["meta"]["data_range"]}
    fid = db.forecasts.insert_one(to_bson(fc)).inserted_id
    db.model_runs.update_one({"_id": run_id}, {"$set": {"forecast_id": fid}})
    return run_id


def _run_job(job_id: ObjectId, overrides: dict) -> None:
    db = sdb()

    def progress(p: float, msg: str):
        log.info("[job %s] %3.0f%% %s", job_id, p * 100, msg)
        db.jobs.update_one({"_id": job_id}, {"$set": {"progress": round(p, 3), "message": msg, "updated_at": now()}})

    with _lock:
        db.jobs.update_one({"_id": job_id}, {"$set": {"status": "running", "started_at": now()}})
        try:
            st = {**get_settings(), **{k: v for k, v in overrides.items() if v is not None}}
            cfg = PipelineConfig(horizon=st.get("horizon"), low_upper=float(st["low_upper"]),
                                 high_lower=float(st["high_lower"]), coverage=float(st["coverage"]),
                                 tune=bool(st["tune"]), n_trials=int(st["n_trials"]),
                                 include_foundation=bool(st["include_foundation"]),
                                 ensemble_top_k=int(st["ensemble_top_k"]), top_countries=int(st["top_countries"]))
            bookings, sltda = load_frames()
            res = run_pipeline(bookings, sltda, cfg, progress)
            run_id = save_results(res, job_id)
            db.jobs.update_one({"_id": job_id}, {"$set": {
                "status": "done", "progress": 1.0, "message": "Finished", "finished_at": now(), "run_id": run_id,
                "summary": {"champion": res["forecast"]["champion_label"],
                            "duration_sec": res["meta"]["duration_sec"]}}})
        except Exception as exc:
            log.exception("Training job failed")
            db.jobs.update_one({"_id": job_id}, {"$set": {"status": "failed", "error": str(exc),
                                                         "trace": traceback.format_exc()[-4000:],
                                                         "finished_at": now()}})


def start_training(overrides: dict | None = None) -> ObjectId:
    db = sdb()
    running = db.jobs.find_one({"status": {"$in": ["queued", "running"]}})
    if running:
        return running["_id"]
    job_id = db.jobs.insert_one({"type": "train", "status": "queued", "progress": 0.0, "message": "Queued",
                                 "created_at": now(), "overrides": overrides or {}}).inserted_id
    _executor.submit(_run_job, job_id, overrides or {})
    return job_id


def recover_stale_jobs() -> None:
    """Jobs left 'running' by a previous process can never finish - mark them failed."""
    sdb().jobs.update_many({"status": {"$in": ["queued", "running"]}},
                           {"$set": {"status": "failed", "error": "Server restarted during training"}})
