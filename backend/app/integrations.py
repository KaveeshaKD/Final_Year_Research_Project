"""Links to Component 2 (demand forecasting) and Component 3 (safety risk)."""
from __future__ import annotations

import json
import logging

import httpx
from fastapi import APIRouter, Query

from ml.places import ARTIFACTS

from . import config
from .db import Booking, OutboxMessage, SessionLocal

log = logging.getLogger("integrations")
router = APIRouter(tags=["Integration with Components 2 and 3"])


def booking_message(b: Booking) -> dict:
    """Shared booking format from the Component 1 guide (section 7)."""
    return {
        "booking_id": b.id,
        "customer_type": b.customer_type,
        "country": b.country,
        "pickup": b.pickup,
        "destinations": b.destinations,
        "drop_off": b.dropoff,
        "start_date": b.start_date.isoformat(),
        "days": b.days,
        "group_size": b.group_size,
        "vehicle": b.vehicle,
        "season": b.season,
        "distance_km": round(b.distance_km),
        "status": b.status,
        "predicted_cost_lkr": round(b.predicted_cost_lkr),
        "selling_price_lkr": round(b.selling_price_lkr),
        "predicted_cost_usd": round(b.predicted_cost_lkr / config.LKR_PER_USD),
        "selling_price_usd": round(b.selling_price_lkr / config.LKR_PER_USD),
    }


TARGETS = {"component2": lambda: config.COMPONENT2_URL, "component3": lambda: config.COMPONENT3_URL}


def queue_booking(db, b: Booking) -> None:
    msg = booking_message(b)
    for t in TARGETS:
        db.add(OutboxMessage(booking_id=b.id, target=t, payload=msg))


def deliver_pending() -> None:
    """Send queued messages to teammates' APIs (POST {url}/bookings/events). Safe to call often."""
    with SessionLocal() as db:
        rows = db.query(OutboxMessage).filter(OutboxMessage.status != "sent", OutboxMessage.attempts < 10).all()
        for m in rows:
            base = TARGETS[m.target]()
            if not base:
                continue  # that component is not connected yet; keep the message
            m.attempts += 1
            try:
                r = httpx.post(f"{base.rstrip('/')}/bookings/events", json=m.payload, timeout=5)
                r.raise_for_status()
                m.status, m.last_error = "sent", None
            except Exception as e:  # network errors must never break a booking
                m.status, m.last_error = "failed", str(e)[:500]
                log.warning("Could not send %s to %s: %s", m.booking_id, m.target, e)
        db.commit()


def _fallback_demand() -> dict:
    p = ARTIFACTS / "monthly_demand.json"
    return json.loads(p.read_text()) if p.exists() else {}


@router.get("/demand/level", summary="Demand level for a month (from Component 2, with a fallback)")
def demand_level(month: str = Query(..., pattern=r"^\d{4}-\d{2}$", examples=["2026-12"])):
    if config.COMPONENT2_URL:
        try:
            r = httpx.get(f"{config.COMPONENT2_URL.rstrip('/')}/demand/level", params={"month": month}, timeout=4)
            r.raise_for_status()
            data = r.json()
            return {"month": month, "level": data.get("level"), "source": "component2", "detail": data}
        except Exception as e:
            log.warning("Component 2 unavailable: %s", e)
    level = _fallback_demand().get(str(int(month[5:7])))
    return {"month": month, "level": level, "source": "company trip history"}


@router.get("/safety/route-risk", summary="Risk of the places on a route (from Component 3)")
def route_risk(places: str = Query(..., examples=["Kandy,Ella,Yala"]), start_date: str | None = None):
    names = [p.strip() for p in places.split(",") if p.strip()]
    if config.COMPONENT3_URL:
        try:
            r = httpx.get(f"{config.COMPONENT3_URL.rstrip('/')}/safety/route-risk",
                          params={"places": ",".join(names), "start_date": start_date}, timeout=4)
            r.raise_for_status()
            return {"available": True, "source": "component3", **r.json()}
        except Exception as e:
            log.warning("Component 3 unavailable: %s", e)
    return {"available": False, "source": None, "places": names,
            "message": "Safety service is not connected yet"}
