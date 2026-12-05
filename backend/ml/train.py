"""Train and compare the travel budget models.

    python -m ml.train                       # uses data/trips.xlsx
    python -m ml.train --data path/to/new.xlsx

Steps (as in the Component 1 guide):
  1. Prepare features (distance per day, season, fuel price, ...), drop names.
  2. Split by date: train on 2020-2025 trips, test on 2026 trips.
  3. Tune Linear Regression, Random Forest and Gradient Boosting with 5-fold CV.
  4. Test all models and the staff rate-card method on the 2026 trips.
  5. Keep the model with the lowest error; save feature importance.
  6. Refit on all trips and save everything to artifacts/ for the API.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .features import CATEGORICAL, NUMERIC, PARTS, TARGET, from_dataset
from .places import ARTIFACTS, route_legs

ROOT = Path(__file__).resolve().parent.parent
TEST_YEAR = 2026


def preprocessor() -> ColumnTransformer:
    return ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])


CANDIDATES = {
    "Linear Regression": (LinearRegression(), {}),
    "Random Forest": (
        RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1),
        {"model__max_depth": [None, 20], "model__min_samples_leaf": [1, 3],
         "model__max_features": [1.0, 0.5]},
    ),
    "Gradient Boosting": (
        GradientBoostingRegressor(random_state=42),
        {"model__n_estimators": [300, 600], "model__learning_rate": [0.05, 0.1],
         "model__max_depth": [3, 4], "model__subsample": [0.8]},
    ),
}


def metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {
        "mae": float(mean_absolute_error(y, p)),
        "rmse": float(np.sqrt(mean_squared_error(y, p))),
        "mape": float(np.mean(np.abs((y - p) / y)) * 100),
        "r2": float(r2_score(y, p)),
    }


def rate_card(train_df: pd.DataFrame):
    """The manual method: a fixed rupees-per-km rate for each vehicle type."""
    rates = (train_df[TARGET] / train_df["Total Distance km"]).groupby(train_df["Vehicle Type"]).median()
    return lambda df: df["Total Distance km"].to_numpy() * df["Vehicle Type"].map(rates).to_numpy(), rates


def feature_importance(pipe: Pipeline, top: int = 15) -> list[dict]:
    model = pipe.named_steps["model"]
    if not hasattr(model, "feature_importances_"):
        return []
    names = pipe.named_steps["prep"].get_feature_names_out()
    agg: dict[str, float] = {}
    for n, v in zip(names, model.feature_importances_):
        kind, col = n.split("__", 1)
        if kind == "cat":  # fold one-hot columns back into their feature
            col = next(c for c in CATEGORICAL if col.startswith(c + "_"))
        agg[col] = agg.get(col, 0.0) + float(v)
    labels = {
        "distance_km": "Route distance", "days": "Number of days", "group_size": "Group size",
        "fuel_price": "Fuel price", "n_destinations": "Number of destinations", "month": "Month",
        "km_per_day": "Distance per day", "fuel_need": "Distance x fuel price",
        "seat_use": "Seats used", "trip_time": "Trip date (price trend)", "vehicle": "Vehicle type", "fuel_type": "Fuel type",
        "season": "Travel season", "pickup_region": "Pickup region", "dropoff_region": "Drop-off region",
        "n_west": "Stops on west/south coast", "n_hill": "Stops in hill country", "n_east": "Stops on east coast",
        "n_yala": "Stops in southern parks", "far_km": "Furthest point from pickup",
        "dest_lat": "Destinations (north-south)", "dest_lng": "Destinations (east-west)", "one_way": "One-way trip",
    }
    ranked = sorted(agg.items(), key=lambda kv: -kv[1])[:top]
    return [{"feature": labels.get(k, k), "importance": round(v, 4)} for k, v in ranked]


def fuel_price_table(df: pd.DataFrame) -> dict:
    out = {}
    for ft, g in df.sort_values("Start Date").groupby("Fuel Type"):
        changes = g.loc[g["Fuel Price LKR per litre"].ne(g["Fuel Price LKR per litre"].shift()),
                        ["Start Date", "Fuel Price LKR per litre"]]
        out[ft] = [[d.date().isoformat(), float(p)] for d, p in changes.itertuples(index=False)]
    return out


def monthly_demand(df: pd.DataFrame) -> dict:
    """Fallback demand level per calendar month from the company's own trips.

    Used only until Component 2 (Tourism Demand Forecasting) is connected.
    """
    per = df.groupby([df["Start Date"].dt.year, df["Start Date"].dt.month])["Group Size"].sum()
    avg = per.groupby(level=1).mean()
    lo, hi = avg.quantile(1 / 3), avg.quantile(2 / 3)
    return {str(m): ("High" if v >= hi else "Low" if v <= lo else "Medium") for m, v in avg.items()}


UNSEEN_TESTS = [["Ella"], ["Mirissa"], ["Jaffna"], ["Sigiriya"], ["Arugam Bay"], ["Trincomalee"],
                ["Nuwara Eliya", "Horton Plains"]]


def unseen_place_test(df: pd.DataFrame, X: pd.DataFrame, y: np.ndarray, pipe: Pipeline) -> list[dict]:
    """Can the model price towns it has never seen? Train without every trip that
    visits the held-out places, then test on exactly those trips."""
    out = []
    dests = df["Destination Locations"].map(lambda d: {s.strip() for s in d.split(";")})
    for hold in UNSEEN_TESTS:
        m = dests.map(lambda s: bool(s & set(hold))).to_numpy()
        pred = sklearn.clone(pipe).fit(X[~m], y[~m]).predict(X[m])
        out.append({"held_out": hold, "trips": int(m.sum()), **metrics(y[m], pred)})
        print(f"  unseen {', '.join(hold):28s} trips {m.sum():5d}  MAPE {out[-1]['mape']:5.2f}%  R2 {out[-1]['r2']:.3f}")
    return out


def calibrate_road_factor(df: pd.DataFrame) -> float:
    stops = [[p] + [s.strip() for s in d.split(";")] + [q] for p, d, q in
             zip(df["Pickup Location"], df["Destination Locations"], df["Drop off Location"])]
    straight = np.array([sum(l.km for l in route_legs(s, 1.0)) for s in stops])
    return float(np.median(df["Total Distance km"].to_numpy() / straight))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "trips.xlsx"))
    args = ap.parse_args()
    t0 = time.time()

    df = pd.read_excel(args.data)
    df = df.dropna(subset=[TARGET, "Total Distance km", "Start Date"])
    df = df[(df[TARGET] > 0) & (df["Total Distance km"] > 0)].copy()
    df["Start Date"] = pd.to_datetime(df["Start Date"])
    X = from_dataset(df)
    y = df[TARGET].to_numpy(float)

    is_test = (df["Start Date"].dt.year >= TEST_YEAR).to_numpy()
    Xtr, Xte, ytr, yte = X[~is_test], X[is_test], y[~is_test], y[is_test]
    print(f"Trips: {len(df)}  train (<{TEST_YEAR}): {len(Xtr)}  test ({TEST_YEAR}): {len(Xte)}")

    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    results, tuned = {}, {}
    for name, (est, grid) in CANDIDATES.items():
        pipe = Pipeline([("prep", preprocessor()), ("model", est)])
        search = GridSearchCV(pipe, grid or {}, cv=cv, scoring="neg_mean_absolute_error", n_jobs=-1)
        search.fit(Xtr, ytr)
        best = search.best_estimator_
        pred = best.predict(Xte)
        results[name] = {
            **metrics(yte, pred),
            "cv_mae": float(-search.best_score_),
            "best_params": {k.replace("model__", ""): v for k, v in search.best_params_.items()},
        }
        tuned[name] = (best, pred)
        print(f"{name:18s} MAE {results[name]['mae']:9.0f}  RMSE {results[name]['rmse']:9.0f}  "
              f"MAPE {results[name]['mape']:5.2f}%  R2 {results[name]['r2']:.4f}  (CV MAE {results[name]['cv_mae']:.0f})")

    rc_predict, rates = rate_card(df[~is_test])
    results["Rate card (manual)"] = {**metrics(yte, rc_predict(df[is_test])), "rates_lkr_per_km": rates.round(2).to_dict()}
    r = results["Rate card (manual)"]
    print(f"{'Rate card (manual)':18s} MAE {r['mae']:9.0f}  RMSE {r['rmse']:9.0f}  MAPE {r['mape']:5.2f}%  R2 {r['r2']:.4f}")

    best_name = min(CANDIDATES, key=lambda n: results[n]["mae"])
    best_pipe, best_pred = tuned[best_name]
    ape = np.abs((yte - best_pred) / yte) * 100
    range_pct = float(np.percentile(ape, 80))  # 80% of 2026 trips fall inside +/- this
    print(f"Best model: {best_name}   likely range: +/-{range_pct:.1f}%")

    print("Places the model has never seen:")
    unseen = unseen_place_test(df, X, y, best_pipe)

    # Refit every model on all trips (2020-2026) so the newest prices are learned.
    final = {}
    for name, (pipe, _) in tuned.items():
        final[name] = sklearn.clone(pipe).fit(X, y)
    parts = {}
    for key, col in PARTS.items():
        parts[key] = sklearn.clone(best_pipe).fit(X, df[col].to_numpy(float))

    ARTIFACTS.mkdir(exist_ok=True)
    joblib.dump({"models": final, "parts": parts, "best": best_name}, ARTIFACTS / "models.joblib", compress=3)
    (ARTIFACTS / "fuel_prices.json").write_text(json.dumps(fuel_price_table(df), indent=1))
    (ARTIFACTS / "monthly_demand.json").write_text(json.dumps(monthly_demand(df), indent=1))
    rf = calibrate_road_factor(df)
    (ARTIFACTS / "road_factor.json").write_text(json.dumps({"road_factor": round(rf, 4)}))
    meta = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "dataset": Path(args.data).name,
        "rows": int(len(df)),
        "train_rows": int(len(Xtr)),
        "test_rows": int(len(Xte)),
        "split": f"train {int(df['Start Date'].dt.year.min())}-{TEST_YEAR - 1}, test {TEST_YEAR}",
        "best_model": best_name,
        "range_pct": round(range_pct, 1),
        "road_factor": round(rf, 4),
        "targets": {"mape_max": 15, "r2_min": 0.80},
        "models": results,
        "feature_importance": feature_importance(best_pipe),
        "unseen_places": unseen,
        "unseen_places_mape": round(float(np.mean([u["mape"] for u in unseen])), 2),
    }
    (ARTIFACTS / "metrics.json").write_text(json.dumps(meta, indent=2))
    print(f"Saved to {ARTIFACTS} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
