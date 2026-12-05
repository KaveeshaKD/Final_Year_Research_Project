"""Notifications to the tourist app when staff confirm or decline a booking.

Every message is stored in the `notifications` table (the app fetches new ones with
GET /notifications, so nothing is lost when a phone is offline) and, when Firebase is set up
(FCM_SERVICE_ACCOUNT), pushed straight away to the tourist's phones with FCM HTTP v1.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .db import Booking, Device, Notification, SessionLocal, get_db, now

log = logging.getLogger("ceylongo.notify")
router = APIRouter(tags=["Notifications (tourist app)"])
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


# ------------------------------ what the tourist is told ------------------------------
def booking_notification(b: Booking, kind: str) -> tuple[str, str]:
    first = b.lead_traveller.split(" ")[0]
    trip = f"{b.pickup} on {b.start_date.strftime('%d %b %Y')}"
    if kind == "confirmed":
        return "Your booking is confirmed ✅", b.client_message or f"Hi {first}, your CeylonGo transport from {trip} is confirmed."
    if kind == "declined":
        return "Booking not accepted", b.client_message or f"Hi {first}, sorry, we could not accept your booking from {trip}."
    return "Your driver is assigned", f"{b.driver_name} will drive you from {trip}" + (f" ({b.vehicle_detail})" if b.vehicle_detail else "") + "."


def notify_booking(db: Session, b: Booking, kind: str) -> Notification | None:
    """Store a notification for the booking's tourist (sent by push_pending afterwards)."""
    if not b.email:
        return None
    title, body = booking_notification(b, kind)
    n = Notification(email=b.email.strip().lower(), booking_id=b.id, kind=kind, title=title, body=body)
    db.add(n)
    return n


# ------------------------------ Firebase Cloud Messaging ------------------------------
@lru_cache(maxsize=1)
def _fcm():
    """(credentials, project_id) or None when push is not set up."""
    path = config.FCM_SERVICE_ACCOUNT
    if not path:
        return None
    try:
        from google.oauth2 import service_account  # pip install google-auth
    except ImportError:
        log.warning("FCM_SERVICE_ACCOUNT is set but google-auth is not installed: pip install google-auth")
        return None
    f = Path(path) if Path(path).is_absolute() else config.ROOT / path
    if not f.exists():
        log.warning("FCM service account file not found: %s", f)
        return None
    creds = service_account.Credentials.from_service_account_file(str(f), scopes=[FCM_SCOPE])
    return creds, json.loads(f.read_text())["project_id"]


def _access_token(creds) -> str:
    """OAuth token for FCM; google-auth refreshes it about once an hour."""
    if not creds.valid:
        from google.auth.transport.requests import Request  # needs the requests package
        creds.refresh(Request())
    return creds.token


def push_enabled() -> bool:
    return _fcm() is not None


def send_push(notification_id: int) -> None:
    """Background task: push one stored notification to every phone registered for its email."""
    fcm = _fcm()
    if not fcm:
        return
    creds, project = fcm
    with SessionLocal() as db:
        n = db.get(Notification, notification_id)
        if not n:
            return
        devices = db.scalars(select(Device).where(Device.email == n.email)).all()
        if not devices:
            return
        try:
            headers = {"Authorization": "Bearer " + _access_token(creds)}
        except Exception as e:  # no network, bad key...
            log.warning("FCM sign-in failed: %s", e)
            return
        url = f"https://fcm.googleapis.com/v1/projects/{project}/messages:send"
        sent = 0
        for d in devices:
            # A data message: the app builds the notification itself, so a tap opens the booking.
            msg = {"message": {"token": d.token, "android": {"priority": "high"}, "data": {
                "notification_id": str(n.id), "booking_id": n.booking_id, "kind": n.kind,
                "title": n.title, "body": n.body}}}
            try:
                r = httpx.post(url, json=msg, headers=headers, timeout=10)
            except httpx.HTTPError as e:
                log.warning("FCM send failed: %s", e)
                continue
            if r.status_code == 200:
                sent += 1
            elif r.status_code in (400, 404) and ("UNREGISTERED" in r.text or "registration-token-not-registered" in r.text
                                                  or "INVALID_ARGUMENT" in r.text):
                db.delete(d)  # app uninstalled or token replaced
            else:
                log.warning("FCM answered %s: %s", r.status_code, r.text[:300])
        n.pushed = sent
        db.commit()


# ------------------------------ API for the tourist app ------------------------------
class DeviceIn(BaseModel):
    token: str = Field(min_length=20, max_length=400)
    email: str = Field(min_length=3, max_length=200)
    platform: str = "android"


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    booking_id: str
    kind: str
    title: str
    body: str
    created_at: object


@router.post("/devices", status_code=204, summary="Tourist app: register this phone for push notifications")
def register_device(body: DeviceIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    d = db.scalar(select(Device).where(Device.token == body.token))
    if d:
        d.email, d.platform, d.updated_at = email, body.platform, now()
    else:
        db.add(Device(token=body.token, email=email, platform=body.platform))
    db.commit()


@router.delete("/devices/{token}", status_code=204, summary="Tourist app: stop push notifications on this phone")
def remove_device(token: str, db: Session = Depends(get_db)):
    d = db.scalar(select(Device).where(Device.token == token))
    if d:
        db.delete(d)
        db.commit()


@router.get("/notifications", response_model=list[NotificationOut],
            summary="Tourist app: notifications for an email, newer than after_id")
def list_notifications(email: str = Query(..., min_length=3), after_id: int = Query(0, ge=0),
                       limit: int = Query(20, le=100), db: Session = Depends(get_db)):
    q = (select(Notification).where(Notification.email == email.strip().lower(), Notification.id > after_id)
         .order_by(Notification.id).limit(limit))
    return db.scalars(q).all()


@router.get("/notifications/status", summary="Is instant push (Firebase) set up on the server?")
def notifications_status():
    return {"push": push_enabled()}

