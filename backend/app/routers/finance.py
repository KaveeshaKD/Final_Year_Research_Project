from __future__ import annotations

from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..auth import current_staff
from ..db import Booking, get_db

router = APIRouter(tags=["Financial dashboard"], dependencies=[Depends(current_staff)])


def _totals(rows: list[Booking]) -> dict:
    rev = sum(b.selling_price_lkr for b in rows)
    cost = sum(b.predicted_cost_lkr for b in rows)
    return {
        "bookings": len(rows),
        "travellers": sum(b.group_size for b in rows),
        "revenue_lkr": round(rev, 2),
        "cost_lkr": round(cost, 2),
        "profit_lkr": round(rev - cost, 2),
        "margin": round((rev - cost) / rev, 4) if rev else 0.0,
    }


@router.get("/finance/summary", summary="Revenue, cost, profit and margin for the dashboard")
def summary(start_from: date | None = None, start_to: date | None = None, db: Session = Depends(get_db)):
    q = select(Booking).where(Booking.status.notin_(["Cancelled", "Declined"]))
    if start_from:
        q = q.where(Booking.start_date >= start_from)
    if start_to:
        q = q.where(Booking.start_date <= start_to)
    rows = list(db.scalars(q))

    monthly: dict[str, list[Booking]] = defaultdict(list)
    by_vehicle: dict[str, list[Booking]] = defaultdict(list)
    by_source: dict[str, list[Booking]] = defaultdict(list)
    for b in rows:
        monthly[b.start_date.strftime("%Y-%m")].append(b)
        by_vehicle[b.vehicle].append(b)
        by_source[b.source].append(b)

    low = [b for b in rows if b.margin < config.MARGIN - 0.0005]  # e.g. trips booked before the 17.5% rule
    return {
        "currency": "LKR",
        "lkr_per_usd": config.LKR_PER_USD,
        "margin": config.MARGIN,
        "min_margin": config.MARGIN,
        "max_margin": config.MARGIN,
        "pending": sum(b.status == "Pending" for b in rows),
        "totals": _totals(rows),
        "monthly": [{"month": m, **_totals(v)} for m, v in sorted(monthly.items())],
        "by_vehicle": [{"vehicle": k, **_totals(v)} for k, v in sorted(by_vehicle.items())],
        "by_source": [{"source": k, **_totals(v)} for k, v in sorted(by_source.items())],
        "low_margin_bookings": [
            {"id": b.id, "client": b.lead_traveller, "start_date": b.start_date, "vehicle": b.vehicle,
             "revenue_lkr": b.selling_price_lkr, "cost_lkr": b.predicted_cost_lkr, "margin": b.margin}
            for b in low
        ],
    }
