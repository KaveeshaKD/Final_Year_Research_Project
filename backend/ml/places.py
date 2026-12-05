"""Places, regions, seasons, route distance and fuel prices.

Shared by the training script and the API, so the features the model sees at
prediction time are worked out exactly the same way as during training.
"""
from __future__ import annotations

import bisect
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent.parent / "artifacts"

# Name used in the dataset -> (display name, lat, lng, region)
# Regions: W = West & south coast, H = Hill country & Cultural Triangle,
#          E = East & north coast, Y = Yala & southern parks
PLACES: dict[str, tuple[str, float, float, str]] = {
    "Airport": ("Colombo Airport", 7.1806, 79.8837, "W"),
    "Colombo": ("Colombo", 6.9271, 79.8612, "W"),
    "Negombo": ("Negombo", 7.2083, 79.8358, "W"),
    "Bentota": ("Bentota", 6.4213, 80.0026, "W"),
    "Hikkaduwa": ("Hikkaduwa", 6.1395, 80.1063, "W"),
    "Galle": ("Galle", 6.0535, 80.2210, "W"),
    "Unawatuna": ("Unawatuna", 6.0098, 80.2489, "W"),
    "Mirissa": ("Mirissa", 5.9483, 80.4716, "W"),
    "Tangalle": ("Tangalle", 6.0243, 80.7941, "W"),
    "Wilpattu": ("Wilpattu", 8.4400, 80.0300, "W"),
    "Kandy": ("Kandy", 7.2906, 80.6337, "H"),
    "Pinnawala": ("Pinnawala", 7.3006, 80.3870, "H"),
    "Kitulgala": ("Kitulgala", 6.9906, 80.4176, "H"),
    "Nuwara Eliya": ("Nuwara Eliya", 6.9497, 80.7891, "H"),
    "Horton Plains": ("Horton Plains", 6.8090, 80.8030, "H"),
    "Haputale": ("Haputale", 6.7656, 80.9510, "H"),
    "Ella": ("Ella", 6.8667, 81.0466, "H"),
    "Sigiriya": ("Sigiriya", 7.9570, 80.7603, "H"),
    "Dambulla": ("Dambulla", 7.8742, 80.6511, "H"),
    "Habarana": ("Habarana", 8.0352, 80.7497, "H"),
    "Polonnaruwa": ("Polonnaruwa", 7.9403, 81.0188, "H"),
    "Anuradhapura": ("Anuradhapura", 8.3114, 80.4037, "H"),
    "Trincomalee": ("Trincomalee", 8.5874, 81.2152, "E"),
    "Pasikudah": ("Pasikudah", 7.9290, 81.5610, "E"),
    "Batticaloa": ("Batticaloa", 7.7102, 81.6924, "E"),
    "Arugam Bay": ("Arugam Bay", 6.8406, 81.8361, "E"),
    "Jaffna": ("Jaffna", 9.6615, 80.0255, "E"),
    "Yala": ("Yala", 6.3728, 81.5168, "Y"),
    "Udawalawe": ("Udawalawe", 6.4740, 80.8987, "Y"),
}
DISPLAY_TO_KEY = {v[0].lower(): k for k, v in PLACES.items()}
DISPLAY_TO_KEY.update({k.lower(): k for k in PLACES})
DISPLAY_TO_KEY["colombo airport (cmb)"] = "Airport"
DISPLAY_TO_KEY["bandaranaike international airport"] = "Airport"

PICKUP_KEYS = ["Airport", "Colombo", "Negombo"]          # seen as pickups in the data
DROPOFF_KEYS = ["Airport", "Colombo", "Kandy", "Negombo", "Galle"]
DESTINATION_KEYS = [k for k in PLACES if k != "Airport"]

REGION_NAMES = {
    "W": "West & south coast",
    "H": "Hill country & Cultural Triangle",
    "E": "East & north coast",
    "Y": "Yala & southern parks",
}
# Month-by-month season per region (Jan..Dec): P = Peak, S = Shoulder, O = Off-peak.
# Same table as the CeylonGo prototype.
SEASON_TABLE = {
    "W": "PPPSOOOOOSSP",
    "H": "PPPSOSPPSOOP",
    "E": "OOOSPPPPPSOO",
    "Y": "SPPPPPPSOOOS",
}
SEASON_NAMES = {"P": "Peak", "S": "Shoulder", "O": "Off-peak"}
# The dataset calls the off-peak season "Low".
SEASON_TO_MODEL = {"Peak": "Peak", "Shoulder": "Shoulder", "Off-peak": "Low", "Low": "Low"}

# min_group: the smallest group the company has used each vehicle for (from the dataset).
VEHICLES = {
    "Car": {"capacity": 3, "min_group": 1, "fuel_type": "Petrol 92"},
    "Van": {"capacity": 8, "min_group": 4, "fuel_type": "Auto Diesel"},
    "Mini Coach": {"capacity": 20, "min_group": 9, "fuel_type": "Auto Diesel"},
    "Coach": {"capacity": 45, "min_group": 21, "fuel_type": "Auto Diesel"},
}
ROAD_FACTOR_DEFAULT = 1.45
AVG_SPEED_KMH = 38.0  # Sri Lankan roads, used for driving-time estimates


class UnknownPlace(ValueError):
    pass


def key_of(name: str) -> str:
    k = DISPLAY_TO_KEY.get(name.strip().lower())
    if k is None:
        raise UnknownPlace(f"Unknown place: {name!r}")
    return k


def display(key: str) -> str:
    return PLACES[key][0]


def haversine_km(a: str, b: str) -> float:
    _, la1, lo1, _ = PLACES[a]
    _, la2, lo2, _ = PLACES[b]
    r = math.pi / 180
    dlat, dlng = (la2 - la1) * r, (lo2 - lo1) * r
    x = math.sin(dlat / 2) ** 2 + math.cos(la1 * r) * math.cos(la2 * r) * math.sin(dlng / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


def road_factor() -> float:
    p = ARTIFACTS / "road_factor.json"
    if p.exists():
        return float(json.loads(p.read_text())["road_factor"])
    return ROAD_FACTOR_DEFAULT


@dataclass
class Leg:
    start: str
    end: str
    km: float
    hours: float


def route_legs(stops: list[str], factor: float | None = None) -> list[Leg]:
    f = road_factor() if factor is None else factor
    legs = []
    for a, b in zip(stops, stops[1:]):
        km = haversine_km(a, b) * f
        legs.append(Leg(a, b, km, km / AVG_SPEED_KMH))
    return legs


def stop_dates(start: date, days: int, n_stops: int) -> list[date]:
    """Spread the stops evenly over the tour, as the prototype does."""
    if n_stops <= 1:
        return [start] * n_stops
    return [start + timedelta(days=round(i * (days - 1) / (n_stops - 1))) for i in range(n_stops)]


def season_at(place, d: date) -> str:
    """Season at a place (a dataset key or anything with a .region) on a date."""
    region = PLACES[place][3] if isinstance(place, str) else place.region
    return SEASON_NAMES[SEASON_TABLE[region][d.month - 1]]


def trip_season(stops: list, start: date, days: int) -> tuple[str, list[str]]:
    """Season of every stop on the day the tourist is there, and the trip season.

    The trip season is the most common season among the destinations (the
    pickup and drop-off are skipped when there are destinations); ties go to
    Peak, then Shoulder. This matches the company's labels in 85% of past trips.
    """
    dates = stop_dates(start, days, len(stops))
    per_stop = [season_at(s, d) for s, d in zip(stops, dates)]
    pool = per_stop[1:-1] if len(stops) > 2 else per_stop
    order = ["Peak", "Shoulder", "Off-peak"]
    best = max(order, key=lambda s: (pool.count(s), -order.index(s)))
    return best, per_stop


class FuelPrices:
    """CEYPETCO price on a date: the latest price change on or before it."""

    def __init__(self, table: dict[str, list[tuple[str, float]]]):
        self.table = {k: sorted(v) for k, v in table.items()}

    @classmethod
    def load(cls) -> "FuelPrices":
        return cls(json.loads((ARTIFACTS / "fuel_prices.json").read_text()))

    def price(self, fuel_type: str, d: date) -> float:
        rows = self.table[fuel_type]
        i = bisect.bisect_right([r[0] for r in rows], d.isoformat()) - 1
        return float(rows[max(i, 0)][1])


# ---------------------------------------------------------------------------
# Any place in Sri Lanka (GeoNames towns and sites + the dataset's places)
# ---------------------------------------------------------------------------
PLACES_FILE = Path(__file__).resolve().parent.parent / "data" / "places_lk.json"


def region_of(lat: float, lng: float) -> str:
    """Season region from coordinates (same rule as the prototype, plus the far north)."""
    if lat < 6.6 and lng > 81.2:
        return "Y"
    if lat > 9.3 or lng > 81.15:
        return "E"  # the north and east share the north-east monsoon pattern
    if lng < 80.3 or lat < 6.3:
        return "W"
    return "H"


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lng: float
    region: str
    key: str | None = None      # dataset name (e.g. "Airport") when the place is in the trip data
    district: str = ""
    kind: str = ""
    featured: bool = False

    @property
    def model_key(self) -> str:
        """Name used as a model feature; places outside the dataset are simply unseen values."""
        return self.key or self.name


def place_km(a: Place, b: Place) -> float:
    r = math.pi / 180
    dlat, dlng = (b.lat - a.lat) * r, (b.lng - a.lng) * r
    x = math.sin(dlat / 2) ** 2 + math.cos(a.lat * r) * math.cos(b.lat * r) * math.sin(dlng / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


class PlaceIndex:
    def __init__(self) -> None:
        rows = json.loads(PLACES_FILE.read_text(encoding="utf-8")) if PLACES_FILE.exists() else []
        if not rows:  # town list not built yet: the dataset's places only
            rows = [{"name": n, "lat": la, "lng": lo, "region": reg, "key": k, "featured": True, "kind": "Popular"}
                    for k, (n, la, lo, reg) in PLACES.items()]
        self.places = [Place(r["name"], r["lat"], r["lng"], r["region"], r.get("key"), r.get("district", ""),
                             r.get("kind", ""), r.get("featured", False)) for r in rows]
        self._rank = {p.name: (r.get("rank", 0), r.get("population", 0)) for p, r in zip(self.places, rows)}
        self.by_name = {p.name.lower(): p for p in self.places}
        for alias, k in DISPLAY_TO_KEY.items():  # "Airport", "Colombo Airport (CMB)", ...
            p = self.by_name.get(PLACES[k][0].lower())
            if p:
                self.by_name.setdefault(alias, p)
        self._lower = [(p.name.lower(), p) for p in self.places]

    @property
    def featured(self) -> list[Place]:
        return [p for p in self.places if p.featured]

    def get(self, name: str) -> Place:
        p = self.by_name.get(name.strip().lower())
        if p is None:
            raise UnknownPlace(f"Unknown place: {name!r}. Pick a place from the search list.")
        return p

    def search(self, q: str, limit: int = 12) -> list[Place]:
        q = q.strip().lower()
        if not q:
            return self.featured[:limit]
        hits = []
        for low, p in self._lower:
            if low.startswith(q):
                score = 0
            elif f" {q}" in low or f"({q}" in low:
                score = 1
            elif q in low:
                score = 2
            else:
                continue
            rank, pop = self._rank.get(p.name, (0, 0))
            hits.append((score, not p.featured, -rank, -pop, len(low), p))
        hits.sort(key=lambda h: h[:5])
        return [h[-1] for h in hits[:limit]]
