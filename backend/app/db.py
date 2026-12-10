"""MongoDB access.

The API uses PyMongo's native asyncio client; the training worker (a background thread) uses the
synchronous client. GridFS stores trained model artefacts.

Collections
    bookings              cleaned booking records (no personal data)                FR01
    sltda_monthly         national arrivals per month (+ by country)                 FR02
    uploads               import log with data-quality reports                       FR03
    monthly_dataset       monthly observations used for modelling                    FR04/FR06
    model_runs            training runs: leaderboard, comparisons, SHAP, EDA         FR14
    backtest_predictions  every out-of-sample backtest prediction of a run           FR14
    forecasts             every production forecast ever issued                      FR13
    settings              thresholds and pipeline options                            FR10
    jobs                  background training jobs and their progress
    artifacts.files/.chunks  GridFS model files
"""
from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from bson import ObjectId
from gridfs import GridFS
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient, MongoClient

from .config import settings

_async_client: AsyncMongoClient | None = None
_sync_client: MongoClient | None = None


def adb():
    global _async_client
    if _async_client is None:
        _async_client = AsyncMongoClient(settings.mongo_uri, serverSelectionTimeoutMS=4000, tz_aware=True)
    return _async_client[settings.mongo_db]


def sdb():
    global _sync_client
    if _sync_client is None:
        _sync_client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=4000, tz_aware=True)
    return _sync_client[settings.mongo_db]


def gridfs() -> GridFS:
    return GridFS(sdb(), collection="artifacts")


async def ensure_indexes() -> None:
    db = adb()
    await db.bookings.create_index([("service_date", ASCENDING)])
    await db.bookings.create_index([("booking_status", ASCENDING)])
    await db.sltda_monthly.create_index([("month", ASCENDING)], unique=True)
    await db.monthly_dataset.create_index([("period", ASCENDING)], unique=True)
    await db.model_runs.create_index([("created_at", DESCENDING)])
    await db.forecasts.create_index([("created_at", DESCENDING)])
    await db.backtest_predictions.create_index([("run_id", ASCENDING), ("model", ASCENDING)])
    await db.jobs.create_index([("created_at", DESCENDING)])


async def close() -> None:
    if _async_client is not None:
        await _async_client.close()


# ---------------------------------------------------------------------------------------------
# conversion helpers
# ---------------------------------------------------------------------------------------------

def to_bson(x: Any) -> Any:
    """Make pandas/numpy values storable in MongoDB."""
    if isinstance(x, dict):
        return {str(k): to_bson(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [to_bson(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) or math.isinf(float(x)) else float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return None if pd.isna(x) else x.to_pydatetime()
    if x is pd.NaT or (x is not None and not isinstance(x, (str, bytes, dict, list)) and pd.api.types.is_scalar(x)
                       and pd.isna(x)):
        return None
    return x


def df_to_docs(df: pd.DataFrame) -> list[dict]:
    return [to_bson(r) for r in df.to_dict("records")]


def to_json(x: Any) -> Any:
    """Make Mongo documents JSON-safe (ObjectId, datetimes, NaN)."""
    if isinstance(x, dict):
        return {("id" if k == "_id" else k): to_json(v) for k, v in x.items()}
    if isinstance(x, list):
        return [to_json(v) for v in x]
    if isinstance(x, ObjectId):
        return str(x)
    if isinstance(x, (datetime, date)):
        return x.isoformat()
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return None if math.isnan(float(x)) else float(x)
    if isinstance(x, bytes):
        return None
    return x


def oid(s: str) -> ObjectId:
    try:
        return ObjectId(s)
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(404, "Not found") from exc
