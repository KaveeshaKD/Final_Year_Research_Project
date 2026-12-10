"""End-to-end training, evaluation and forecasting pipeline.

    bookings + SLTDA --> monthly dataset --> features --> rolling-origin backtests of every model
    --> leaderboard, G1/G2/G3 comparison, significance tests --> champion (validation-selected)
    --> conformal intervals --> production forecast --> classes + probabilities --> country split
    --> SHAP explanations

The function returns plain Python/JSON-friendly structures; persistence is the caller's job.
"""
from __future__ import annotations

import io
import logging
import math
import platform
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Callable

import joblib
import numpy as np
import pandas as pd

from . import __version__
from .backtest import make_split, run_backtest
from .classify import class_probabilities, classify, suggest_thresholds
from .eda import build_eda, operational_profile
from .explain import shap_explain
from .features import GROUPS
from .hierarchy import country_base_forecasts, disaggregate
from .intervals import ConformalCalibrator
from .metrics import classification_metrics, diebold_mariano, interval_metrics, point_metrics
from .models.base import Context, ModelSpec, build_model_specs
from .models.ml import PooledTreeModel, tune_lgbm
from .monthly import build_country_monthly, build_monthly, country_labels

log = logging.getLogger(__name__)
Progress = Callable[[float, str], None]


@dataclass
class PipelineConfig:
    horizon: int | None = None          # production horizon; None = through December of next year
    eval_horizon: int = 12              # horizons evaluated in backtests
    headline_h: int = 6                 # metrics/selection use h <= 6 (operational planning window)
    low_upper: float = 500.0            # < low_upper -> Low
    high_lower: float = 700.0           # >= high_lower -> High
    coverage: float = 0.8               # "likely range"
    tune: bool = True
    n_trials: int = 20
    include_foundation: bool = True
    ensemble_top_k: int = 3
    top_countries: int = 10
    country_history_from: str = "2022-01-01"
    extra: dict = field(default_factory=dict)


def _noop(p: float, m: str) -> None:
    log.info("[%3.0f%%] %s", p * 100, m)


def _sub(df: pd.DataFrame, split: str, hmax: int | None = None, h: int | None = None) -> pd.DataFrame:
    d = df[df["split"] == split]
    if hmax is not None:
        d = d[d["h"] <= hmax]
    if h is not None:
        d = d[d["h"] == h]
    return d


def run_pipeline(bookings: pd.DataFrame, sltda: pd.DataFrame | None, cfg: PipelineConfig | None = None,
                 progress: Progress = _noop) -> dict:
    cfg = cfg or PipelineConfig()
    t_start = time.time()
    progress(0.02, "Building monthly dataset")
    monthly = build_monthly(bookings, sltda)
    countries = country_labels(bookings, cfg.top_countries)
    cm = build_country_monthly(bookings, monthly, countries)
    ctx = Context(monthly)
    split = make_split(ctx)
    HE, HH = cfg.eval_horizon, cfg.headline_h
    last = ctx.n - 1
    last_date = ctx.dates[last]
    H = cfg.horizon or (12 - last_date.month) + 12
    H = int(min(max(H, 6), 24))

    # ---- hyper-parameter tuning on validation only -----------------------------------------
    tuning = None
    if cfg.tune:
        progress(0.06, f"Tuning LightGBM with Optuna ({cfg.n_trials} trials, validation window only)")
        val_max = split.test_start - 1
        tuning = tune_lgbm(ctx, split.origins("val"), val_max, HE, n_trials=cfg.n_trials)
    specs = build_model_specs(cfg.include_foundation, tuning["params"] if tuning else None)

    # ---- rolling-origin backtests -------------------------------------------------------------
    frames = []
    for i, spec in enumerate(specs):
        progress(0.15 + 0.55 * i / len(specs), f"Backtesting {spec.label}")
        try:
            frames.append(run_backtest(ctx, spec, split, HE))
        except Exception as exc:  # a failing model must not break the whole run
            log.exception("Backtest failed for %s: %s", spec.key, exc)
    bt = pd.concat(frames, ignore_index=True)
    specs = [s for s in specs if s.key in set(bt["model"])]
    spec_by_key = {s.key: s for s in specs}

    # MASE scale: in-sample seasonal-naive MAE before the test window
    pre = ctx.y[: split.test_start]
    mase_scale = float(np.mean(np.abs(pre[12:] - pre[:-12]))) if len(pre) > 24 else None

    # ---- ensemble (inverse-MAE weights from validation) --------------------------------------
    val_mae = {k: float(np.mean(np.abs(g["y_pred"] - g["y_true"])))
               for k, g in _sub(bt, "val", HH).groupby("model")}
    candidates = sorted([k for k in val_mae if not spec_by_key[k].baseline], key=val_mae.get)[: cfg.ensemble_top_k]
    weights = {k: 1 / max(val_mae[k], 1e-6) for k in candidates}
    wsum = sum(weights.values())
    weights = {k: v / wsum for k, v in weights.items()}
    piv = bt[bt["model"].isin(candidates)].pivot_table(index=["split", "origin", "origin_idx", "h", "target",
                                                               "target_idx", "y_true"], columns="model",
                                                        values="y_pred").dropna()
    ens = piv.mul(pd.Series(weights)).sum(axis=1).rename("y_pred").reset_index()
    ens["model"] = "ensemble"
    bt = pd.concat([bt, ens[bt.columns]], ignore_index=True)
    ens_spec = ModelSpec("ensemble", "Weighted ensemble", "Ensemble", "G3", lambda: None,
                         description="Inverse-validation-MAE weighted average of the "
                                     f"{len(candidates)} best models: " + ", ".join(
                                         spec_by_key[k].label for k in candidates))
    all_specs = specs + [ens_spec]
    spec_by_key["ensemble"] = ens_spec
    val_mae["ensemble"] = float(np.mean(np.abs(_sub(bt[bt.model == "ensemble"], "val", HH).eval("y_pred - y_true"))))

    # ---- champion: best validation MAE (test is never used for choices) --------------------
    champion = min(val_mae, key=val_mae.get)

    # ---- leaderboard ------------------------------------------------------------------------
    progress(0.72, "Scoring models")
    thr = (cfg.low_upper, cfg.high_lower)
    leaderboard, per_horizon = [], {}
    for s in all_specs:
        d = bt[bt["model"] == s.key]
        v, te = _sub(d, "val", HH), _sub(d, "test", HH)
        cal = ConformalCalibrator(cfg.coverage).fit(_sub(d, "val")["h"], _sub(d, "val")["y_true"],
                                                    _sub(d, "val")["y_pred"])
        lo_hi = [cal.interval(p, h) for p, h in zip(te["y_pred"], te["h"])]
        cls = classification_metrics([classify(x, *thr) for x in te["y_true"]],
                                     [classify(x, *thr) for x in te["y_pred"]])
        leaderboard.append({
            "key": s.key, "label": s.label, "family": s.family, "group": s.group, "baseline": s.baseline,
            "description": s.description,
            "val": point_metrics(v["y_true"], v["y_pred"], mase_scale),
            "test": point_metrics(te["y_true"], te["y_pred"], mase_scale),
            "test_h1": point_metrics(_sub(d, "test", h=1)["y_true"], _sub(d, "test", h=1)["y_pred"], mase_scale),
            "test_all": point_metrics(_sub(d, "test")["y_true"], _sub(d, "test")["y_pred"], mase_scale),
            "interval": interval_metrics(te["y_true"], [a for a, _ in lo_hi], [b for _, b in lo_hi],
                                         1 - cfg.coverage),
            "classification": {k: cls.get(k) for k in ("accuracy", "f1_macro", "precision_macro", "recall_macro")},
            "selected": s.key == champion,
            "ensemble_weight": weights.get(s.key),
        })
        per_horizon[s.key] = [
            {"h": h, "mae": float(np.mean(np.abs(g["y_pred"] - g["y_true"]))), "n": int(len(g))}
            for h, g in _sub(d, "test").groupby("h")]
    leaderboard.sort(key=lambda r: r["val"]["mae"])

    # ---- research question: does national / seasonal information help? -----------------------
    families = {
        "LightGBM": ["lgbm_g1", "lgbm_g2", "lgbm_g3"],
        "Chronos-3": ["chronos_g1", "chronos_g2", "chronos_g3"],
        "ARIMA family": ["sarima", "sarimax_g2", "sarimax_g3"],
    }
    group_cmp = []
    for fam, keys in families.items():
        keys = [k for k in keys if k in spec_by_key]
        if len(keys) < 2:
            continue
        base = bt[bt["model"] == keys[0]]
        base_t = _sub(base, "test", HH)
        base_mae = float(np.mean(np.abs(base_t["y_pred"] - base_t["y_true"])))
        rows = []
        for k in keys:
            d = bt[bt["model"] == k]
            te = _sub(d, "test", HH)
            mae = float(np.mean(np.abs(te["y_pred"] - te["y_true"])))
            rmse = float(np.sqrt(np.mean((te["y_pred"] - te["y_true"]) ** 2)))
            dm = None
            if k != keys[0]:
                a = _sub(d, "test", h=1).sort_values("target_idx")
                b = _sub(base, "test", h=1).sort_values("target_idx")
                dm = diebold_mariano(a["y_pred"].values - a["y_true"].values,
                                     b["y_pred"].values - b["y_true"].values)
            rows.append({"key": k, "label": spec_by_key[k].label, "group": spec_by_key[k].group,
                         "group_name": GROUPS[spec_by_key[k].group], "test_mae": mae, "test_rmse": rmse,
                         "improvement_vs_g1_pct": (base_mae - mae) / base_mae * 100 if base_mae else None,
                         "dm_vs_g1_h1": dm})
        group_cmp.append({"family": fam, "rows": rows})

    # significance vs the seasonal-naive benchmark (1-step-ahead test errors)
    dm_tests = []
    sn = _sub(bt[bt["model"] == "snaive"], "test", h=1).sort_values("target_idx")
    for s in all_specs:
        if s.key == "snaive":
            continue
        d = _sub(bt[bt["model"] == s.key], "test", h=1).sort_values("target_idx")
        if len(d) == len(sn):
            r = diebold_mariano(d["y_pred"].values - d["y_true"].values, sn["y_pred"].values - sn["y_true"].values)
            dm_tests.append({"key": s.key, "label": s.label, **r})

    # ---- champion production forecast ----------------------------------------------------------
    progress(0.78, f"Fitting champion ({spec_by_key[champion].label}) on all data and forecasting {H} months")
    members = list(weights) if champion == "ensemble" else [champion]
    future_by_model: dict[str, np.ndarray] = {}
    for s in specs:
        try:
            m = s.make()
            if hasattr(m, "forecast_many"):
                future_by_model[s.key] = m.forecast_many(ctx, [last], H)[last]
            else:
                future_by_model[s.key] = m.forecast(ctx, last, H)
        except Exception as exc:
            log.exception("Final forecast failed for %s: %s", s.key, exc)
    if champion == "ensemble":
        point = sum(weights[k] * future_by_model[k] for k in members)
    else:
        point = future_by_model[champion]
    future_by_model["ensemble"] = sum(weights[k] * future_by_model[k] for k in weights)

    champ_bt = bt[bt["model"] == champion]
    cal = ConformalCalibrator(cfg.coverage).fit(champ_bt["h"], champ_bt["y_true"], champ_bt["y_pred"])

    progress(0.84, "Splitting forecast by source country")
    base_c = country_base_forecasts(cm, H, cfg.country_history_from)
    totals = [int(round(float(v))) for v in point]
    by_country = disaggregate(totals, base_c)

    months_out = []
    for h in range(1, H + 1):
        d = last_date + pd.DateOffset(months=h)
        p = float(point[h - 1])
        lo, hi = cal.interval(p, h)
        tot = totals[h - 1]
        share = by_country[h - 1] / tot if tot else np.zeros(len(countries))
        months_out.append({
            "period": d.strftime("%Y-%m"), "h": h, "pred": tot, "pred_raw": p,
            "lo": int(math.floor(lo)), "hi": int(math.ceil(hi)),
            "class": classify(tot, *thr), "probs": class_probabilities(p, lo, hi, *thr),
            "by_model": {k: float(v[h - 1]) for k, v in future_by_model.items()},
            "countries": {c: int(by_country[h - 1][j]) for j, c in enumerate(countries)},
            "countries_lo": {c: int(math.floor(lo * share[j])) for j, c in enumerate(countries)},
            "countries_hi": {c: int(math.ceil(hi * share[j])) for j, c in enumerate(countries)},
        })

    # ---- explainability ------------------------------------------------------------------------
    progress(0.9, "Explaining forecast drivers (SHAP)")
    explain, final_lgbm = None, None
    try:
        final_lgbm = PooledTreeModel("lgbm", "G3", tuning["params"] if tuning else None).fit(ctx, last, H)
        explain = shap_explain(final_lgbm, ctx, last, H)
    except Exception as exc:
        log.exception("SHAP failed: %s", exc)

    progress(0.94, "Exploratory analysis")
    eda = build_eda(bookings, monthly)
    ops = operational_profile(bookings)

    hist = []
    for i, r in monthly.iterrows():
        hist.append({
            "period": r["period"], "y": int(r["y"]), "national": float(r["national"]),
            "completed_bookings": int(r["completed_bookings"]), "cancelled_bookings": int(r["cancelled_bookings"]),
            "cancel_rate": float(r["cancel_rate"]), "foreign_share": float(r["foreign_share"]),
            "avg_group_size": float(r["avg_group_size"]), "national_imputed": bool(r.get("national_imputed", False)),
            "season": r["season"], "disruption": r["disruption"],
            "dis_any": int(r["dis_any"]), "class": classify(r["y"], *thr),
            "countries": {c: int(cm.iloc[i][c]) for c in countries},
        })

    # backtest series for charts: champion, benchmark and best of each family
    chart_models = {champion, "snaive", "ensemble"} | {
        min((r for r in leaderboard if r["family"] == f), key=lambda r: r["val"]["mae"])["key"]
        for f in {r["family"] for r in leaderboard}}
    champ_cls_d = _sub(champ_bt, "test", HH)
    champ_cls = classification_metrics([classify(x, *thr) for x in champ_cls_d["y_true"]],
                                       [classify(x, *thr) for x in champ_cls_d["y_pred"]])

    artifacts = {}
    if final_lgbm is not None:
        buf = io.BytesIO()
        joblib.dump({"model": final_lgbm.model, "features": final_lgbm.features, "group": "G3",
                     "params": tuning["params"] if tuning else None}, buf)
        artifacts["lgbm_g3_final.joblib"] = buf.getvalue()

    progress(0.98, "Saving results")
    versions = {}
    for pkg in ("lightgbm", "xgboost", "statsforecast", "sklearn", "chronos", "torch", "shap", "optuna"):
        try:
            versions[pkg] = __import__(pkg).__version__
        except Exception:
            pass

    return {
        "meta": {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "engine_version": __version__, "python": platform.python_version(), "packages": versions,
            "duration_sec": round(time.time() - t_start, 1),
            "data_range": [monthly["period"].iloc[0], monthly["period"].iloc[-1]],
            "months": int(len(monthly)), "bookings": int(len(bookings)),
            "config": asdict(cfg),
        },
        "split": {
            "train": [monthly["period"].iloc[0], monthly["period"].iloc[split.val_start - 1]],
            "validation": [monthly["period"].iloc[split.val_start], monthly["period"].iloc[split.test_start - 1]],
            "test": [monthly["period"].iloc[split.test_start], monthly["period"].iloc[split.last]],
            "eval_horizon": HE, "headline_h": HH,
            "description": "Rolling-origin (expanding window) evaluation. Each origin is re-fitted on data up to "
                           "that month only. Validation chooses the champion, tuning and ensemble weights; "
                           "the test window is used only for reporting.",
        },
        "thresholds": {"low_upper": cfg.low_upper, "high_lower": cfg.high_lower,
                       "suggested_tertile": suggest_thresholds(monthly[monthly["year"] >= 2023]["y"].values)},
        "countries": countries,
        "history": hist,
        "forecast": {
            "origin": monthly["period"].iloc[-1], "horizon": H, "champion": champion,
            "champion_label": spec_by_key[champion].label, "members": members,
            "ensemble_weights": weights, "months": months_out, "conformal": cal.to_dict(),
        },
        "evaluation": {
            "leaderboard": leaderboard, "per_horizon": per_horizon, "group_comparison": group_cmp,
            "dm_vs_seasonal_naive": dm_tests, "champion": champion,
            "champion_classification": champ_cls, "tuning": tuning, "mase_scale": mase_scale,
            "groups": GROUPS, "chart_models": sorted(chart_models),
        },
        "backtest_rows": bt[bt["model"].isin(chart_models) | (bt["h"] <= HE)].to_dict("records"),
        "explain": explain,
        "eda": eda,
        "ops_profile": ops,
        "artifacts": artifacts,
    }
