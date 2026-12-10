"""Command-line tools for the CeylonGo demand forecasting backend.

    python cli.py seed                 load data/company_bookings.xlsx + data/sltda_arrivals.xlsx into MongoDB
    python cli.py import-bookings F    import a booking export (xlsx/csv), --append to keep existing rows
    python cli.py import-sltda F       import SLTDA monthly arrivals
    python cli.py train [--no-foundation] [--no-tune] [--trials N] [--horizon H]
                                       run the full pipeline synchronously and store the results
    python cli.py status               show what is in the database
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from app import services
from app.config import settings
from app.db import sdb


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, default=str))


def cmd_seed(_):
    _print(services.seed_from_folder(settings.sample_data_dir))


def cmd_import_bookings(a):
    p = Path(a.file)
    _print(services.import_bookings(p.read_bytes(), p.name, "append" if a.append else "replace"))


def cmd_import_sltda(a):
    p = Path(a.file)
    _print(services.import_sltda(p.read_bytes(), p.name))


def cmd_train(a):
    overrides = {"include_foundation": False if a.no_foundation else None, "tune": False if a.no_tune else None,
                 "n_trials": a.trials, "horizon": a.horizon}
    db = sdb()
    job_id = db.jobs.insert_one({"type": "train", "status": "queued", "progress": 0.0, "message": "Queued (CLI)",
                                 "created_at": services.now(), "overrides": overrides}).inserted_id
    services._run_job(job_id, overrides)
    job = db.jobs.find_one({"_id": job_id}, {"trace": 0})
    _print({k: job.get(k) for k in ("status", "summary", "error", "run_id")})
    if job["status"] != "done":
        sys.exit(1)


def cmd_status(_):
    db = sdb()
    run = db.model_runs.find_one(sort=[("created_at", -1)], projection={"meta": 1, "evaluation.champion": 1})
    _print({"database": settings.mongo_db, "bookings": db.bookings.count_documents({}),
            "sltda_months": db.sltda_monthly.count_documents({}), "runs": db.model_runs.count_documents({}),
            "forecasts": db.forecasts.count_documents({}),
            "latest_run": run and {"created_at": run["meta"]["created_at"], "champion": run["evaluation"]["champion"],
                                   "duration_sec": run["meta"]["duration_sec"]}})


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed").set_defaults(fn=cmd_seed)
    p = sub.add_parser("import-bookings"); p.add_argument("file"); p.add_argument("--append", action="store_true")
    p.set_defaults(fn=cmd_import_bookings)
    p = sub.add_parser("import-sltda"); p.add_argument("file"); p.set_defaults(fn=cmd_import_sltda)
    p = sub.add_parser("train")
    p.add_argument("--no-foundation", action="store_true"); p.add_argument("--no-tune", action="store_true")
    p.add_argument("--trials", type=int); p.add_argument("--horizon", type=int)
    p.set_defaults(fn=cmd_train)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
