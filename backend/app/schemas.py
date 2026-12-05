from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Vehicle = Literal["Car", "Van", "Mini Coach", "Coach"]


class TripInput(BaseModel):
    """What the tourist (or staff member) enters. Places use their display names."""
    pickup: str = Field(examples=["Colombo Airport"])
    destinations: list[str] = Field(default_factory=list, max_length=10, examples=[["Kandy", "Ella", "Yala"]])
    dropoff: str = Field(examples=["Colombo Airport"])
    start_date: date = Field(examples=["2026-12-12"])
    days: int = Field(ge=1, le=30, examples=[6])
    group_size: int = Field(ge=1, le=45, examples=[4])
    vehicle: Vehicle = Field(examples=["Van"])


class PredictRequest(TripInput):
    all_models: bool = Field(False, description="Also return the cost from every trained model (staff planner).")


class StopInfo(BaseModel):
    name: str
    role: Literal["pickup", "destination", "dropoff"]
    lat: float
    lng: float
    region: str
    district: str = ""
    date: date
    day: int
    season: str


class LegInfo(BaseModel):
    start: str
    end: str
    km: float
    hours: float
    day: int
    path: list[list[float]] = Field(default_factory=list, description="[lat, lng] points along the road")


class CostPart(BaseModel):
    key: str
    label: str
    lkr: float


class VehicleOption(BaseModel):
    vehicle: Vehicle
    capacity: int
    fits: bool
    cost_lkr: float | None
    selling_price_lkr: float | None


class BestOrder(BaseModel):
    destinations: list[str]
    km: float
    saves_km: float


class Prediction(BaseModel):
    stops: list[StopInfo]
    legs: list[LegInfo]
    on_roads: bool = Field(True, description="False when the road router was unreachable (straight-line estimate)")
    best_order: BestOrder | None = Field(None, description="A shorter visiting order, when one exists")
    season: str
    distance_km: float
    driving_hours: float
    fuel_type: str
    fuel_price_lkr: float
    model: str
    cost_lkr: float
    range_pct: float
    cost_low_lkr: float
    cost_high_lkr: float
    breakdown: list[CostPart]
    margin: float
    selling_price_lkr: float
    price_low_lkr: float
    price_high_lkr: float
    service_fee_lkr: float
    profit_lkr: float
    margin_ok: bool
    margin_warning: str | None
    vehicles: list[VehicleOption]
    all_models: dict[str, float] | None = None
    lkr_per_usd: float


class BookingCreate(TripInput):
    lead_traveller: str = Field(min_length=1, max_length=120)
    email: str | None = Field(None, max_length=200)
    phone: str | None = Field(None, max_length=40)
    flight_no: str | None = Field(None, max_length=20)
    country: str | None = Field(None, max_length=80)
    pickup_detail: str | None = Field(None, max_length=200)
    payment_option: Literal["Pay on arrival", "Card - 20% deposit now"] = "Pay on arrival"
    notes: str | None = None


class BookingUpdate(BaseModel):
    """Staff web app: assign a driver, change status or record the real cost after the trip."""
    status: Literal["Confirmed", "Completed"] | None = None
    driver_name: str | None = None
    driver_phone: str | None = None
    vehicle_detail: str | None = None
    actual_cost_lkr: float | None = None
    notes: str | None = None


class TripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    pickup: str
    destinations: list[str]
    dropoff: str
    start_date: date
    days: int
    group_size: int
    vehicle: str
    season: str
    distance_km: float
    fuel_type: str
    fuel_price_lkr: float
    predicted_cost_lkr: float
    selling_price_lkr: float
    profit_lkr: float
    margin: float
    model_name: str
    breakdown: list[CostPart]
    created_at: datetime


class BookingOut(TripOut):
    customer_type: str
    lead_traveller: str
    email: str | None
    phone: str | None
    flight_no: str | None
    country: str | None
    pickup_detail: str | None
    payment_option: str
    source: str
    status: str
    quote_id: str | None
    driver_name: str | None
    driver_phone: str | None
    vehicle_detail: str | None
    actual_cost_lkr: float | None
    notes: str | None
    client_message: str | None = None
    handled_by: str | None = None
    handled_at: datetime | None = None
    last_contact: str | None = None


class BookingDecision(BaseModel):
    """Staff: confirm or decline a booking from the mobile app."""
    message: str | None = Field(None, max_length=1000, description="Shown to the tourist in the app")
    driver_name: str | None = None
    driver_phone: str | None = None
    vehicle_detail: str | None = None


class ContactLog(BaseModel):
    channel: Literal["Email", "WhatsApp", "Phone call"]
    note: str | None = Field(None, max_length=500)


class QuoteCreate(TripInput):
    client_name: str = Field(min_length=1, max_length=120)
    client_email: str | None = None
    country: str | None = None
    status: Literal["Draft", "Sent"] = "Draft"


class QuoteUpdate(BaseModel):
    status: Literal["Draft", "Sent", "Accepted", "Expired"] | None = None


class QuoteOut(TripOut):
    client_name: str
    client_email: str | None
    country: str | None
    status: str
    booking_id: str | None
