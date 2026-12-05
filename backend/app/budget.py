"""Travel budget prediction: route, season, fuel price, model, breakdown, profit."""
from __future__ import annotations

import json
from functools import lru_cache

import joblib
import pandas as pd

from ml.features import FEATURES, trip_row
from ml.places import (
    ARTIFACTS, REGION_NAMES, SEASON_TO_MODEL, VEHICLES, FuelPrices, PlaceIndex, UnknownPlace, stop_dates,
    trip_season,
)
from ml.routing import best_order, road_calibration, route

from . import config
from .schemas import BestOrder, CostPart, LegInfo, Prediction, PredictRequest, StopInfo, TripInput, VehicleOption

PART_LABELS = {
    "fuel": "Fuel",
    "driver": "Driver",
    "vehicle_hire": "Vehicle hire & wear",
    "tolls_parking": "Highway tolls & parking",
}


class TripError(ValueError):
    """Bad trip input; the API returns it as a 422 with this message."""


class BudgetModel:
    def __init__(self) -> None:
        bundle = joblib.load(ARTIFACTS / "models.joblib")
        self.models = bundle["models"]
        self.parts = bundle["parts"]
        self.best = bundle["best"]
        self.metrics = json.loads((ARTIFACTS / "metrics.json").read_text())
        self.fuel = FuelPrices.load()
        self.range_pct = float(self.metrics.get("range_pct", 6.0))
        self.places = PlaceIndex()
        self.road_scale = road_calibration()

    # ---------- trip details worked out by the system ----------
    def resolve(self, t: TripInput) -> dict:
        try:
            pk, dp = self.places.get(t.pickup), self.places.get(t.dropoff)
            dests = [self.places.get(d) for d in t.destinations]
        except UnknownPlace as e:
            raise TripError(str(e)) from e
        stops = [pk, *dests, dp]
        if len(dests) == 0 and pk == dp:
            raise TripError("Add a destination or a different drop-off location")
        cap = VEHICLES[t.vehicle]["capacity"]
        if t.group_size > cap:
            raise TripError(f"A {t.vehicle} takes up to {cap} people; choose a bigger vehicle")
        rt = route(stops)
        dates = stop_dates(t.start_date, t.days, len(stops))
        season, per_stop = trip_season(stops, t.start_date, t.days)
        fuel_type = VEHICLES[t.vehicle]["fuel_type"]
        # The model learned on the company's recorded km; put road km on that scale.
        model_km = rt.km * (self.road_scale if rt.on_roads else 1.0)
        return {
            "pk": pk, "dp": dp, "dests": dests, "stops": stops, "route": rt, "dates": dates,
            "season": season, "per_stop": per_stop, "distance": rt.km, "model_km": model_km,
            "fuel_type": fuel_type, "fuel_price": self.fuel.price(fuel_type, t.start_date),
        }

    def _row(self, t: TripInput, r: dict, vehicle: str, season: str) -> dict:
        fuel_type = VEHICLES[vehicle]["fuel_type"]
        return trip_row(
            pickup=r["pk"], destinations=r["dests"], dropoff=r["dp"], start=t.start_date,
            # The company never ran a Mini Coach for 2 people, so the model has not seen it.
            # Running a vehicle costs about the same however many seats are filled
            # (Van: Rs 143/km for 1-4 people and for 5-8), so a small group in a big
            # vehicle is priced as the smallest group the company used that vehicle for.
            days=t.days, group_size=max(t.group_size, VEHICLES[vehicle]["min_group"]), vehicle=vehicle,
            fuel_type=fuel_type,
            fuel_price=self.fuel.price(fuel_type, t.start_date),
            season=SEASON_TO_MODEL[season], distance_km=r["model_km"],
        )

    @staticmethod
    def price_for(cost: float, margin: float = config.MARGIN) -> float:
        """Selling price = cost / (1 - margin), in whole rupees (or rounded up to a step if one is set)."""
        step = config.PRICE_ROUNDING_LKR
        raw = cost / (1 - margin)
        return float(-(-raw // step) * step) if step > 0 else float(round(raw))

    # ---------- main prediction ----------
    def predict(self, req: PredictRequest, staff: bool = False) -> Prediction:
        r = self.resolve(req)
        best = self.models[self.best]

        # One batch: the trip, the same trip in Shoulder season (to show the season
        # adjustment), and the trip with every vehicle (for "Compare vehicles").
        rows = [self._row(req, r, req.vehicle, r["season"]), self._row(req, r, req.vehicle, "Shoulder")]
        rows += [self._row(req, r, v, r["season"]) for v in VEHICLES]
        X = pd.DataFrame(rows, columns=FEATURES)
        preds = best.predict(X)
        cost, base = float(preds[0]), float(preds[1])

        # Cost parts are predicted for the Shoulder (baseline) trip, scaled so they
        # add up to the baseline total; the season adjustment is the difference.
        part_raw = {k: max(float(m.predict(X.iloc[[1]])[0]), 0.0) for k, m in self.parts.items()}
        total_raw = sum(part_raw.values()) or 1.0
        breakdown = [CostPart(key=k, label=PART_LABELS[k], lkr=round(v / total_raw * base, 2))
                     for k, v in part_raw.items()]
        breakdown.append(CostPart(key="season_adjustment", label=f"{r['season']} season adjustment",
                                  lkr=round(cost - base, 2)))

        # Company rule: the same 17.5% margin on every trip (staff cannot change it).
        price = self.price_for(cost)
        profit = price - cost
        real_margin = profit / price if price else 0.0
        warning = None

        pct = self.range_pct / 100
        vehicles = []
        for i, v in enumerate(VEHICLES):
            fits = req.group_size <= VEHICLES[v]["capacity"]
            vc = float(preds[2 + i])
            vehicles.append(VehicleOption(
                vehicle=v, capacity=VEHICLES[v]["capacity"], fits=fits,
                cost_lkr=round(vc, 2) if fits else None,
                selling_price_lkr=self.price_for(vc) if fits else None,
            ))

        stops = []
        for i, (p, d, s) in enumerate(zip(r["stops"], r["dates"], r["per_stop"])):
            role = "pickup" if i == 0 else "dropoff" if i == len(r["stops"]) - 1 else "destination"
            stops.append(StopInfo(name=p.name, role=role, lat=p.lat, lng=p.lng, region=REGION_NAMES[p.region],
                                  district=p.district, date=d, day=(d - req.start_date).days + 1, season=s))
        rt = r["route"]
        legs = [LegInfo(start=l.start.name, end=l.end.name, km=round(l.km, 1), hours=round(l.hours, 1),
                        day=stops[i].day, path=[list(pt) for pt in l.path]) for i, l in enumerate(rt.legs)]

        better = None
        if len(r["dests"]) > 1:
            order, km_given, km_best = best_order(r["pk"], r["dests"], r["dp"])
            if km_given - km_best >= 5 and order != r["dests"]:
                better = BestOrder(destinations=[p.name for p in order], km=round(km_best, 1),
                                   saves_km=round(km_given - km_best, 1))

        all_models = None
        if req.all_models:
            x0 = X.iloc[[0]]
            all_models = {n: round(float(m.predict(x0)[0]), 2) for n, m in self.models.items()}

        return Prediction(
            stops=stops, legs=legs, on_roads=rt.on_roads, best_order=better, season=r["season"],
            distance_km=round(r["distance"], 1),
            driving_hours=round(rt.hours, 1),
            fuel_type=r["fuel_type"], fuel_price_lkr=r["fuel_price"],
            model=self.best, cost_lkr=round(cost, 2), range_pct=self.range_pct,
            cost_low_lkr=round(cost * (1 - pct), 2), cost_high_lkr=round(cost * (1 + pct), 2),
            breakdown=breakdown, margin=round(real_margin, 4), selling_price_lkr=price,
            price_low_lkr=round(price * (1 - pct), 2), price_high_lkr=round(price * (1 + pct), 2),
            service_fee_lkr=round(profit, 2), profit_lkr=round(profit, 2),
            margin_ok=warning is None, margin_warning=warning, vehicles=vehicles,
            all_models=all_models, lkr_per_usd=config.LKR_PER_USD,
        )


@lru_cache(maxsize=1)
def get_model() -> BudgetModel:
    return BudgetModel()
