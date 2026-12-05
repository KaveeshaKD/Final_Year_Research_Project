"""Turns trips (from the dataset or from an API request) into model features.

Places are described by *where they are* (region, coordinates, how far the
trip goes from the pickup) instead of by name. That way the model trained on
the company's 29 places also prices trips to any other town in Sri Lanka.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from .places import PLACES, VEHICLES, Place, place_km

REGIONS = ["W", "H", "E", "Y"]
NUMERIC = [
    "distance_km", "days", "group_size", "fuel_price", "n_destinations", "month",
    "km_per_day", "fuel_need", "seat_use", "trip_time",
    "n_west", "n_hill", "n_east", "n_yala", "far_km", "dest_lat", "dest_lng", "one_way",
]
CATEGORICAL = ["vehicle", "fuel_type", "season", "pickup_region", "dropoff_region"]
FEATURES = NUMERIC + CATEGORICAL

TARGET = "Total Trip Cost LKR"
PARTS = {
    "fuel": "Fuel Cost LKR",
    "driver": "Driver Cost LKR",
    "vehicle_hire": "Vehicle Wear and Meals LKR",
    "tolls_parking": "Tolls and Parking LKR",
}


def dataset_place(key: str) -> Place:
    n, la, lo, reg = PLACES[key]
    return Place(n, la, lo, reg, key)


def trip_row(*, pickup: Place, destinations: list[Place], dropoff: Place, start: date, days: int,
             group_size: int, vehicle: str, fuel_type: str, fuel_price: float, season: str,
             distance_km: float) -> dict:
    """One feature row. Season is Peak / Shoulder / Low (the dataset's labels)."""
    dests = destinations or [dropoff]
    km = float(distance_km)
    return {
        "distance_km": km,
        "days": int(days),
        "group_size": int(group_size),
        "fuel_price": float(fuel_price),
        "n_destinations": len(destinations),
        "month": start.month,
        "km_per_day": km / max(int(days), 1),
        # Litres are not known, but the cost of fuel grows with distance x price.
        "fuel_need": km * float(fuel_price) / 100.0,
        "seat_use": int(group_size) / VEHICLES[vehicle]["capacity"],
        # Years since 2020: driver and vehicle costs rose ~55% from 2020 to 2026.
        "trip_time": (start - date(2020, 1, 1)).days / 365.25,
        # Where the trip goes: stops per region (hill roads are slower, the east is far).
        "n_west": sum(p.region == "W" for p in destinations),
        "n_hill": sum(p.region == "H" for p in destinations),
        "n_east": sum(p.region == "E" for p in destinations),
        "n_yala": sum(p.region == "Y" for p in destinations),
        "far_km": max(place_km(pickup, p) for p in dests),
        "dest_lat": sum(p.lat for p in dests) / len(dests),
        "dest_lng": sum(p.lng for p in dests) / len(dests),
        "one_way": int(place_km(pickup, dropoff) > 5),
        "vehicle": vehicle,
        "fuel_type": fuel_type,
        "season": season,
        "pickup_region": pickup.region,
        "dropoff_region": dropoff.region,
    }


def from_dataset(df: pd.DataFrame) -> pd.DataFrame:
    rows = [
        trip_row(
            pickup=dataset_place(p),
            destinations=[dataset_place(s.strip()) for s in d.split(";")],
            dropoff=dataset_place(q),
            start=sd.date(),
            days=n,
            group_size=g,
            vehicle=v,
            fuel_type=ft,
            fuel_price=fp,
            season=se,
            distance_km=km,
        )
        for p, d, q, sd, n, g, v, ft, fp, se, km in zip(
            df["Pickup Location"], df["Destination Locations"], df["Drop off Location"],
            df["Start Date"], df["Number of Days"], df["Group Size"], df["Vehicle Type"],
            df["Fuel Type"], df["Fuel Price LKR per litre"], df["Travel Season"],
            df["Total Distance km"],
        )
    ]
    return pd.DataFrame(rows, columns=FEATURES)
