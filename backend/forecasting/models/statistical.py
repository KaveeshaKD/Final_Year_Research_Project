"""Statistical benchmarks via Nixtla StatsForecast (numba-compiled, fast).

Seasonal Naïve, AutoETS, AutoTheta, auto-SARIMA and SARIMAX. Models other than the naive
benchmark are fitted on log1p(tourists) so seasonality acts multiplicatively and forecasts stay
positive.
"""
from __future__ import annotations

import warnings

import numpy as np

from .base import Context

SEASON = 12


def _model(kind: str):
    from statsforecast.models import AutoARIMA, AutoETS, AutoTheta, SeasonalNaive
    if kind == "snaive":
        return SeasonalNaive(season_length=SEASON)
    if kind == "ets":
        return AutoETS(season_length=SEASON, model="ZZM")      # multiplicative season (chosen on validation)
    if kind == "ets_log":
        return AutoETS(season_length=SEASON, model="ZZA")
    if kind == "theta":
        return AutoTheta(season_length=SEASON)
    if kind in ("arima", "arimax"):
        return AutoARIMA(season_length=SEASON)
    raise ValueError(kind)


def _fc(model, y: np.ndarray, H: int, X=None, Xf=None) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if X is None:
            out = model.forecast(y=y, h=H)
        else:
            out = model.forecast(y=y, h=H, X=X, X_future=Xf)
    return np.asarray(out["mean"], dtype=float)


def forecast_national(nat: np.ndarray, origin: int, H: int) -> np.ndarray:
    """Future SLTDA arrivals are unknown at the cut-off: project them as "same month last year".

    (On the validation window this beat AutoETS/AutoARIMA projections of the national series.)
    """
    return np.array([nat[origin + h - 12 * int(np.ceil(h / 12))] for h in range(1, H + 1)], dtype=float)


class StatModel:
    def __init__(self, kind: str, group: str = "G1"):
        self.kind, self.group = kind, group

    def _exog(self, ctx: Context, origin: int, H: int):
        nat = ctx.nat
        X = [np.log1p(np.maximum(nat[: origin + 1], 0))]
        Xf = [np.log1p(forecast_national(nat, origin, H))]
        if self.group == "G3":
            dis = ctx.fb.dis["dis_any"].astype(float)
            X.append(dis[: origin + 1])
            Xf.append(np.full(H, dis[origin]))          # persistence: current state continues
        return np.column_stack(X), np.column_stack(Xf)

    def forecast(self, ctx: Context, origin: int, H: int) -> np.ndarray:
        y = ctx.y[: origin + 1]
        if self.kind == "snaive":
            return _fc(_model("snaive"), y.astype(float), H).clip(min=0)
        ylog = np.log1p(np.maximum(y, 0))
        if self.kind == "ets":
            try:
                return _fc(_model("ets"), y.astype(float), H).clip(min=0)
            except Exception:
                return np.expm1(_fc(_model("ets_log"), ylog, H)).clip(min=0)
        if self.kind == "arimax":
            X, Xf = self._exog(ctx, origin, H)
            try:
                return np.expm1(_fc(_model("arimax"), ylog, H, X, Xf)).clip(min=0)
            except Exception:
                return np.expm1(_fc(_model("arima"), ylog, H)).clip(min=0)
        return np.expm1(_fc(_model(self.kind), ylog, H)).clip(min=0)
