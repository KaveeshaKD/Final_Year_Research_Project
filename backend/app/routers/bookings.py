from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..auth import current_staff, optional_staff
from ..budget import TripError, get_model
from ..db import Booking, Quote, Staff, get_db
from ..integrations import deliver_pending, queue_booking
from ..notify import notify_booking, send_push
from ..schemas import (
    BookingCreate, BookingDecision, BookingOut, BookingUpdate, ContactLog, PredictRequest, QuoteCreate, QuoteOut, QuoteUpdate, TripInput,
)

router = APIRouter(tags=["Bookings and quotations"])
staff_router = APIRouter(tags=["Bookings and quotations"], dependencies=[Depends(current_staff)])


def trip_fields(t: TripInput) -> dict:
    """Price the trip on the server (never trust a price sent by a client): always the 17.5% margin."""
    req = PredictRequest(**t.model_dump(include=set(TripInput.model_fields)))
    try:
        p = get_model().predict(req)
    except TripError as e:
        raise HTTPException(422, str(e))
    names = [s.name for s in p.stops]
    return dict(
        pickup=names[0], destinations=names[1:-1], dropoff=names[-1],
        start_date=t.start_date, days=t.days, group_size=t.group_size, vehicle=t.vehicle,
        season=p.season, distance_km=p.distance_km, fuel_type=p.fuel_type,
        fuel_price_lkr=p.fuel_price_lkr, predicted_cost_lkr=p.cost_lkr,
        selling_price_lkr=p.selling_price_lkr, profit_lkr=p.profit_lkr, margin=p.margin,
        model_name=p.model, breakdown=[b.model_dump() for b in p.breakdown],
    )


def _ref(prefix: str, pk: int, year: int) -> str:
    return f"{prefix}-{year}-{pk:04d}"


def create_booking(db: Session, fields: dict, **extra) -> Booking:
    b = Booking(**fields, **extra)
    db.add(b)
    db.flush()  # gets the primary key for the reference number
    b.id = _ref("BK", b.pk, b.created_at.year if b.created_at else date.today().year)
    queue_booking(db, b)
    db.commit()
    return b


# ------------------------------ bookings ------------------------------
@router.post("/bookings", response_model=BookingOut, status_code=201,
             summary="Tourist app: request a booking; staff confirm or decline it (shared with Components 2 and 3)")
def book(body: BookingCreate, bg: BackgroundTasks, db: Session = Depends(get_db)):
    extra = body.model_dump(exclude=set(TripInput.model_fields))
    b = create_booking(db, trip_fields(body), source="Mobile app", status="Pending", **extra)
    bg.add_task(deliver_pending)
    return b


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(
    email: str | None = Query(None, description="Tourist app: only this traveller's bookings"),
    status: str | None = None,
    source: str | None = None,
    start_from: date | None = None,
    start_to: date | None = None,
    limit: int = Query(200, le=1000),
    db: Session = Depends(get_db),
    staff: Staff | None = Depends(optional_staff),
):
    if not email and not staff:
        raise HTTPException(401, "Please sign in to the staff web app", headers={"WWW-Authenticate": "Bearer"})
    q = select(Booking).order_by(Booking.created_at.desc()).limit(limit)
    if email:
        q = q.where(Booking.email.ilike(email.strip()))
    if status:
        q = q.where(Booking.status == status)
    if source:
        q = q.where(Booking.source == source)
    if start_from:
        q = q.where(Booking.start_date >= start_from)
    if start_to:
        q = q.where(Booking.start_date <= start_to)
    return db.scalars(q).all()


def _get_booking(db: Session, bid: str) -> Booking:
    b = db.scalar(select(Booking).where(Booking.id == bid))
    if not b:
        raise HTTPException(404, "Booking not found")
    return b


@router.get("/bookings/{booking_id}", response_model=BookingOut)
def get_booking(booking_id: str, db: Session = Depends(get_db)):
    return _get_booking(db, booking_id)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: str, bg: BackgroundTasks, db: Session = Depends(get_db)):
    b = _get_booking(db, booking_id)
    if b.status in ("Completed", "Declined"):
        raise HTTPException(409, f"A {b.status.lower()} booking cannot be cancelled")
    if b.status != "Cancelled":
        b.status = "Cancelled"
        queue_booking(db, b)  # tell the other components too
        db.commit()
        bg.add_task(deliver_pending)
    return b


@staff_router.patch("/bookings/{booking_id}", response_model=BookingOut, summary="Staff: assign driver, update status, record real cost")
def update_booking(booking_id: str, body: BookingUpdate, bg: BackgroundTasks, db: Session = Depends(get_db)):
    b = _get_booking(db, booking_id)
    changes = body.model_dump(exclude_unset=True)
    new_driver = bool(changes.get("driver_name")) and changes["driver_name"] != b.driver_name
    if "status" in changes and changes["status"] != b.status:
        allowed = {"Confirmed": {"Completed"}, "Completed": {"Confirmed"}}
        if changes["status"] not in allowed.get(b.status, set()):
            raise HTTPException(409, f"A {b.status.lower()} booking cannot be marked {changes['status'].lower()}")
    for k, v in changes.items():
        setattr(b, k, v)
    # Tell the tourist when a driver is assigned to a confirmed trip from the app.
    n = notify_booking(db, b, "driver") if new_driver and b.status == "Confirmed" and b.source == "Mobile app" else None
    db.commit()
    if n:
        bg.add_task(send_push, n.id)
    return b


def _decide(db: Session, booking_id: str, status: str, body: BookingDecision, staff: Staff, bg: BackgroundTasks) -> Booking:
    b = _get_booking(db, booking_id)
    if b.status == status:
        return b
    if b.status != "Pending":
        raise HTTPException(409, f"Only a pending booking can be {status.lower()}; this one is {b.status.lower()}")
    b.status = status
    b.client_message = (body.message or "").strip() or None
    for k in ("driver_name", "driver_phone", "vehicle_detail"):
        if getattr(body, k):
            setattr(b, k, getattr(body, k))
    b.handled_by, b.handled_at = staff.full_name, datetime.now(timezone.utc)
    queue_booking(db, b)  # tell Components 2 and 3
    n = notify_booking(db, b, status.lower())  # tell the tourist (push + in-app)
    db.commit()
    bg.add_task(deliver_pending)
    if n:
        bg.add_task(send_push, n.id)
    return b


@staff_router.post("/bookings/{booking_id}/confirm", response_model=BookingOut, summary="Staff: confirm a mobile app booking")
def confirm_booking(booking_id: str, body: BookingDecision, bg: BackgroundTasks, db: Session = Depends(get_db),
                    staff: Staff = Depends(current_staff)):
    return _decide(db, booking_id, "Confirmed", body, staff, bg)


@staff_router.post("/bookings/{booking_id}/decline", response_model=BookingOut, summary="Staff: decline a mobile app booking")
def decline_booking(booking_id: str, body: BookingDecision, bg: BackgroundTasks, db: Session = Depends(get_db),
                    staff: Staff = Depends(current_staff)):
    if not (body.message or "").strip():
        raise HTTPException(422, "Tell the client why the booking is declined")
    return _decide(db, booking_id, "Declined", body, staff, bg)


@staff_router.post("/bookings/{booking_id}/contact", response_model=BookingOut, summary="Staff: record that the client was contacted")
def log_contact(booking_id: str, body: ContactLog, db: Session = Depends(get_db), staff: Staff = Depends(current_staff)):
    b = _get_booking(db, booking_id)
    when = datetime.now().strftime("%d %b %H:%M")
    b.last_contact = f"{body.channel} by {staff.full_name}, {when}" + (f": {body.note.strip()}" if body.note and body.note.strip() else "")
    db.commit()
    return b


# ------------------------------ quotations (staff web app) ------------------------------
@staff_router.post("/quotes", response_model=QuoteOut, status_code=201, summary="Staff: save or send a quotation")
def create_quote(body: QuoteCreate, db: Session = Depends(get_db)):
    fields = trip_fields(body)
    q = Quote(**fields, client_name=body.client_name, client_email=body.client_email,
              country=body.country, status=body.status)
    db.add(q)
    db.flush()
    q.id = _ref("QT", q.pk, q.created_at.year if q.created_at else date.today().year)
    db.commit()
    return q


@staff_router.get("/quotes", response_model=list[QuoteOut])
def list_quotes(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Quote).order_by(Quote.created_at.desc())
    if status:
        q = q.where(Quote.status == status)
    return db.scalars(q).all()


def _get_quote(db: Session, qid: str) -> Quote:
    q = db.scalar(select(Quote).where(Quote.id == qid))
    if not q:
        raise HTTPException(404, "Quotation not found")
    return q


@staff_router.get("/quotes/{quote_id}", response_model=QuoteOut)
def get_quote(quote_id: str, db: Session = Depends(get_db)):
    return _get_quote(db, quote_id)


@staff_router.patch("/quotes/{quote_id}", response_model=QuoteOut)
def update_quote(quote_id: str, body: QuoteUpdate, db: Session = Depends(get_db)):
    q = _get_quote(db, quote_id)
    if body.status == "Accepted":
        raise HTTPException(422, "Use POST /quotes/{id}/accept to accept a quotation")
    if body.status:
        q.status = body.status
    db.commit()
    return q


@staff_router.put("/quotes/{quote_id}", response_model=QuoteOut, summary="Staff: change a quotation's trip or client and re-price it")
def replace_quote(quote_id: str, body: QuoteCreate, db: Session = Depends(get_db)):
    q = _get_quote(db, quote_id)
    if q.status == "Accepted":
        raise HTTPException(409, "This quotation is already a booking; change the booking instead")
    for k, v in trip_fields(body).items():
        setattr(q, k, v)
    q.client_name, q.client_email, q.country, q.status = body.client_name, body.client_email, body.country, body.status
    db.commit()
    return q


@staff_router.post("/quotes/{quote_id}/accept", response_model=BookingOut, summary="Staff: accepted quotation becomes a booking")
def accept_quote(quote_id: str, bg: BackgroundTasks, db: Session = Depends(get_db),
                 staff: Staff = Depends(current_staff)):
    q = _get_quote(db, quote_id)
    if q.booking_id:
        return _get_booking(db, q.booking_id)
    trip_cols = ["pickup", "destinations", "dropoff", "start_date", "days", "group_size", "vehicle", "season",
                 "distance_km", "fuel_type", "fuel_price_lkr", "predicted_cost_lkr", "selling_price_lkr",
                 "profit_lkr", "margin", "model_name", "breakdown"]
    b = create_booking(db, {c: getattr(q, c) for c in trip_cols}, source="Staff quote", status="Confirmed",
                       lead_traveller=q.client_name, email=q.client_email, country=q.country, quote_id=q.id,
                       handled_by=staff.full_name, handled_at=datetime.now(timezone.utc))
    q.status, q.booking_id = "Accepted", b.id
    db.commit()
    bg.add_task(deliver_pending)
    return b
