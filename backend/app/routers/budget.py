from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from ml.places import AVG_SPEED_KMH, REGION_NAMES, VEHICLES, Place, UnknownPlace, road_factor
from ml.routing import ROUTER_URL, best_order, route

from .. import config
from ..auth import current_staff
from ..budget import TripError, get_model
from ..schemas import Prediction, PredictRequest

router = APIRouter(tags=["Travel budget"])


@router.post("/budget/predict", response_model=Prediction, summary="Tourist app: predict the transport cost")
def predict(req: PredictRequest):
    """Uses the best model and the company's default margin. Staff options are ignored here."""
    try:
        return get_model().predict(req, staff=False)
    except TripError as e:
        raise HTTPException(422, str(e))


@router.post("/staff/budget/predict", response_model=Prediction, dependencies=[Depends(current_staff)],
             summary="Staff web app: predict with every model's estimate (17.5% margin, as for tourists)")
def staff_predict(req: PredictRequest):
    try:
        return get_model().predict(req, staff=True)
    except TripError as e:
        raise HTTPException(422, str(e))


def _place(p: Place) -> dict:
    return {"name": p.name, "lat": p.lat, "lng": p.lng, "region": REGION_NAMES[p.region],
            "district": p.district, "kind": p.kind, "popular": p.featured}


@router.get("/places", summary="Search Sri Lankan towns and tourist sites")
def places(q: str = Query("", description="Part of a name; empty = the popular places"),
           limit: int = Query(12, ge=1, le=50)):
    """26,000+ towns, villages and sites (GeoNames) plus the company's popular places.
    Popular places are listed first."""
    return [_place(p) for p in get_model().places.search(q, limit)]


@router.get("/route", summary="Road route through places, in order, with the shortest visiting order")
def road_route(places: list[str] = Query(..., min_length=2, description="Place names, pickup first, drop-off last")):
    ix = get_model().places
    try:
        stops = [ix.get(n) for n in places]
    except UnknownPlace as e:
        raise HTTPException(422, str(e))
    rt = route(stops)
    out = {
        "on_roads": rt.on_roads, "router": ROUTER_URL,
        "distance_km": round(rt.km, 1), "driving_hours": round(rt.hours, 1),
        "legs": [{"start": l.start.name, "end": l.end.name, "km": round(l.km, 1), "hours": round(l.hours, 1),
                  "path": [list(pt) for pt in l.path]} for l in rt.legs],
        "best_order": None,
    }
    if len(stops) > 3:
        order, given, best = best_order(stops[0], stops[1:-1], stops[-1])
        out["best_order"] = {"destinations": [p.name for p in order], "km": round(best, 1),
                             "saves_km": round(given - best, 1)}
    return out


@router.get("/vehicles")
def vehicles():
    return [{"vehicle": v, "capacity": d["capacity"], "fuel_type": d["fuel_type"]} for v, d in VEHICLES.items()]


@router.get("/fuel-price", summary="CEYPETCO price used for a date")
def fuel_price(fuel_type: str = Query("Auto Diesel"), on: date = Query(default_factory=date.today)):
    fp = get_model().fuel
    if fuel_type not in fp.table:
        raise HTTPException(404, f"Unknown fuel type; use one of {list(fp.table)}")
    return {"fuel_type": fuel_type, "date": on, "price_lkr": fp.price(fuel_type, on)}


@router.get("/model/metrics", dependencies=[Depends(current_staff)], summary="Model evaluation: MAE, RMSE, MAPE, R² on the 2026 test trips")
def model_metrics():
    return get_model().metrics


@router.get("/config", summary="Pricing settings clients need")
def client_config():
    m = get_model()
    return {
        "lkr_per_usd": config.LKR_PER_USD,
        "margin": config.MARGIN,
        "default_margin": config.MARGIN,
        "min_margin": config.MARGIN,
        "max_margin": config.MARGIN,
        "range_pct": m.range_pct,
        "model": m.best,
        "road_factor": road_factor(),
        "road_routing": ROUTER_URL,
        "avg_speed_kmh": AVG_SPEED_KMH,
    }
