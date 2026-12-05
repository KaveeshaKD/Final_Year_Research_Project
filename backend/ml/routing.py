"""Real road routes and the best visiting order, using an OSRM routing server.

OSRM (Open Source Routing Machine) works on OpenStreetMap roads. By default the
public demo server is used, which is fine for development and the research
demo. For production, run your own (Docker image osrm/osrm-backend with the
Sri Lanka extract from download.geofabrik.de) and set ROUTER_URL.

If the router cannot be reached, routes fall back to straight-line distance x
the road factor calibrated on the dataset, so prices still work offline.
"""
from __future__ import annotations

import itertools
import json
import os
from dataclasses import dataclass, field
from functools import lru_cache

import httpx

from .places import ARTIFACTS, AVG_SPEED_KMH, Place, place_km, road_factor

ROUTER_URL = os.getenv("ROUTER_URL", "https://router.project-osrm.org").rstrip("/")
# OSRM's car speeds assume free-flowing roads; Sri Lankan roads (towns, buses,
# hairpin bends in the hills) take about a third longer.
TRAFFIC_FACTOR = float(os.getenv("TRAFFIC_FACTOR", "1.35"))
_client = httpx.Client(timeout=12, headers={"User-Agent": "CeylonGo-travel-budget/1.0"})


@dataclass
class RouteLeg:
    start: Place
    end: Place
    km: float
    hours: float
    path: list[tuple[float, float]] = field(default_factory=list)  # (lat, lng) along the road


@dataclass
class Route:
    legs: list[RouteLeg]
    on_roads: bool  # False when the router was unreachable (straight-line estimate)

    @property
    def km(self) -> float:
        return sum(l.km for l in self.legs)

    @property
    def hours(self) -> float:
        return sum(l.hours for l in self.legs)


def road_calibration() -> float:
    """Company distances (dataset) ÷ OSRM road distances for the same trips.

    The company's recorded kilometres include driving inside towns and to hotels,
    so they run a little above the shortest road route. The model was trained on
    the company's numbers, so road distances are scaled the same way before
    they go into the model.
    """
    p = ARTIFACTS / "road_calibration.json"
    return float(json.loads(p.read_text())["factor"]) if p.exists() else 1.0


def _coords(places: list[Place]) -> str:
    return ";".join(f"{p.lng:.5f},{p.lat:.5f}" for p in places)


def _decode(poly: str, precision: int = 5) -> list[tuple[float, float]]:
    """Google encoded polyline -> [(lat, lng)]."""
    out, i, lat, lng, f = [], 0, 0, 0, 10 ** precision
    while i < len(poly):
        vals = []
        for _ in range(2):
            shift = res = 0
            while True:
                b = ord(poly[i]) - 63
                i += 1
                res |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(res >> 1) if res & 1 else res >> 1)
        lat += vals[0]
        lng += vals[1]
        out.append((lat / f, lng / f))
    return out


@lru_cache(maxsize=2048)
def _osrm_leg(a: Place, b: Place) -> RouteLeg | None:
    try:
        r = _client.get(f"{ROUTER_URL}/route/v1/driving/{_coords([a, b])}",
                        params={"overview": "full", "geometries": "polyline"})
        data = r.json()
    except (httpx.HTTPError, ValueError):
        return None
    if data.get("code") != "Ok":
        return None
    rt = data["routes"][0]
    path = _decode(rt["geometry"])
    return RouteLeg(a, b, rt["distance"] / 1000, rt["duration"] / 3600 * TRAFFIC_FACTOR, _thin(path))


def _thin(path: list[tuple[float, float]], min_step: float = 0.003) -> list[tuple[float, float]]:
    """Drop points closer than ~300 m to the previous one; plenty for a phone map."""
    if len(path) < 3:
        return path
    out = [path[0]]
    for p in path[1:-1]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= min_step:
            out.append(p)
    out.append(path[-1])
    return [(round(la, 5), round(lo, 5)) for la, lo in out]


def _straight_leg(a: Place, b: Place) -> RouteLeg:
    km = place_km(a, b) * road_factor()
    return RouteLeg(a, b, km, km / AVG_SPEED_KMH, [(a.lat, a.lng), (b.lat, b.lng)])


def route(stops: list[Place]) -> Route:
    """Road route through the stops in the given order, leg by leg (legs are cached)."""
    legs, on_roads = [], True
    for a, b in zip(stops, stops[1:]):
        leg = _osrm_leg(a, b) if a != b else RouteLeg(a, b, 0.0, 0.0, [(a.lat, a.lng)])
        if leg is None:
            leg, on_roads = _straight_leg(a, b), False
        legs.append(leg)
    return Route(legs, on_roads)


@lru_cache(maxsize=512)
def _table(places: tuple[Place, ...]) -> list[list[float]] | None:
    """Road distance (km) between every pair of places, one OSRM request."""
    try:
        data = _client.get(f"{ROUTER_URL}/table/v1/driving/{_coords(list(places))}",
                           params={"annotations": "distance"}).json()
    except (httpx.HTTPError, ValueError):
        return None
    if data.get("code") != "Ok":
        return None
    return [[(d or 0) / 1000 for d in row] for row in data["distances"]]


def best_order(pickup: Place, destinations: list[Place], dropoff: Place) -> tuple[list[Place], float, float]:
    """Visiting order of the destinations with the shortest total road distance.

    Pickup stays first and drop-off last. Exact for up to 8 destinations (every
    order is tried); for more, nearest-neighbour followed by 2-opt improvement.
    Returns (ordered destinations, km in the tourist's order, km in the best order).
    """
    n = len(destinations)
    places = (pickup, *destinations, dropoff)
    dist = _table(places)
    if dist is None:  # router offline: straight-line distances give the same order in practice
        dist = [[place_km(a, b) for b in places] for a in places]

    def length(order: list[int]) -> float:
        path = [0, *order, n + 1]
        return sum(dist[i][j] for i, j in zip(path, path[1:]))

    given = list(range(1, n + 1))
    if n <= 1:
        return list(destinations), length(given), length(given)
    if n <= 8:
        best = min((list(p) for p in itertools.permutations(given)), key=length)
    else:
        left, best, here = set(given), [], 0
        while left:
            here = min(left, key=lambda j: dist[here][j])
            best.append(here)
            left.remove(here)
        improved = True
        while improved:
            improved = False
            for i in range(n - 1):
                for j in range(i + 1, n):
                    cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                    if length(cand) < length(best) - 1e-6:
                        best, improved = cand, True
    return [places[i] for i in best], length(given), length(best)
