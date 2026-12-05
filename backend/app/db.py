from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class TripColumns:
    """Trip details shared by quotations and bookings."""
    pickup: Mapped[str] = mapped_column(String(80))
    destinations: Mapped[list] = mapped_column(JSON)
    dropoff: Mapped[str] = mapped_column(String(80))
    start_date: Mapped[date] = mapped_column(Date, index=True)
    days: Mapped[int] = mapped_column(Integer)
    group_size: Mapped[int] = mapped_column(Integer)
    vehicle: Mapped[str] = mapped_column(String(20), index=True)
    season: Mapped[str] = mapped_column(String(20))
    distance_km: Mapped[float] = mapped_column(Float)
    fuel_type: Mapped[str] = mapped_column(String(20))
    fuel_price_lkr: Mapped[float] = mapped_column(Float)
    predicted_cost_lkr: Mapped[float] = mapped_column(Float)
    selling_price_lkr: Mapped[float] = mapped_column(Float)
    profit_lkr: Mapped[float] = mapped_column(Float)
    margin: Mapped[float] = mapped_column(Float)
    model_name: Mapped[str] = mapped_column(String(40))
    breakdown: Mapped[list] = mapped_column(JSON)


class Quote(TripColumns, Base):
    __tablename__ = "quotes"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    client_name: Mapped[str] = mapped_column(String(120))
    client_email: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="Draft")  # Draft/Sent/Accepted/Expired
    booking_id: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Booking(TripColumns, Base):
    __tablename__ = "bookings"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    customer_type: Mapped[str] = mapped_column(String(30), default="Foreign Tourist")
    lead_traveller: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(200), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    flight_no: Mapped[str | None] = mapped_column(String(20))
    country: Mapped[str | None] = mapped_column(String(80))
    pickup_detail: Mapped[str | None] = mapped_column(String(200))
    payment_option: Mapped[str] = mapped_column(String(40), default="Pay on arrival")
    source: Mapped[str] = mapped_column(String(20), default="Mobile app", index=True)  # Mobile app / Staff quote
    # Mobile app bookings start as Pending until staff confirm or decline them.
    # Pending / Confirmed / Declined / Completed / Cancelled
    status: Mapped[str] = mapped_column(String(20), default="Confirmed", index=True)
    client_message: Mapped[str | None] = mapped_column(Text)  # staff's message, shown in the tourist app
    handled_by: Mapped[str | None] = mapped_column(String(120))  # staff member who confirmed / declined
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_contact: Mapped[str | None] = mapped_column(Text)  # e.g. "WhatsApp by Nimal, 5 Dec 14:20"
    quote_id: Mapped[str | None] = mapped_column(String(20))
    driver_name: Mapped[str | None] = mapped_column(String(120))
    driver_phone: Mapped[str | None] = mapped_column(String(40))
    vehicle_detail: Mapped[str | None] = mapped_column(String(120))
    actual_cost_lkr: Mapped[float | None] = mapped_column(Float)  # filled after the trip, for retraining
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Staff(Base):
    """Staff web app accounts."""
    __tablename__ = "staff"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20), default="Staff")  # Admin / Staff
    password_hash: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)  # +1 signs out every session
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Device(Base):
    """A phone that gets push notifications (Firebase Cloud Messaging token) for a tourist's email."""
    __tablename__ = "devices"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(400), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(200), index=True)
    platform: Mapped[str] = mapped_column(String(20), default="android")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Notification(Base):
    """Messages for a tourist (booking confirmed / declined...). Sent by push and kept for the app to fetch."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(200), index=True)
    booking_id: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(20))  # confirmed / declined / driver
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    pushed: Mapped[int] = mapped_column(Integer, default=0)  # phones the push reached
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class OutboxMessage(Base):
    """Booking messages for Components 2 and 3, kept even if their API is down."""
    __tablename__ = "integration_outbox"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[str] = mapped_column(String(20), ForeignKey("bookings.id"), index=True)
    target: Mapped[str] = mapped_column(String(20))  # component2 / component3
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending / sent / failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


def _add_missing_columns() -> None:
    """Small migration: add columns that newer versions introduced to an existing database."""
    insp = inspect(engine)
    with engine.begin() as con:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    con.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}'))


def _apply_margin_rule() -> None:
    """Re-price open bookings and quotations saved with another margin to the company's 17.5%."""
    from . import config
    from .budget import BudgetModel
    with SessionLocal() as s:
        rows = [*s.scalars(select(Booking).where(Booking.status.in_(["Pending", "Confirmed"]))),
                *s.scalars(select(Quote).where(Quote.status.in_(["Draft", "Sent", "Expired"])))]
        for r in rows:
            if abs(r.margin - config.MARGIN) > 0.0005:
                r.selling_price_lkr = BudgetModel.price_for(r.predicted_cost_lkr)
                r.profit_lkr = round(r.selling_price_lkr - r.predicted_cost_lkr, 2)
                r.margin = round(r.profit_lkr / r.selling_price_lkr, 4)
        s.commit()


def init_db() -> None:
    Base.metadata.create_all(engine)
    _add_missing_columns()
    _apply_margin_rule()


def get_db() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s
