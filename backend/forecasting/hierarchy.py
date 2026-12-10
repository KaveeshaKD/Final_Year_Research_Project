"""Source-country breakdown with coherent totals (top-down, forecast proportions).

The company total comes from the champion model. Each country gets its own AutoETS base
forecast; the total is split in proportion to those base forecasts (Athanasopoulos, Ahmed &
Hyndman, 2009) and rounded with the largest-remainder method, so every country filter adds up
exactly to the headline forecast.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd


def largest_remainder(raw: np.ndarray, total: int) -> np.ndarray:
    raw = np.maximum(np.asarray(raw, float), 0)
    if raw.sum() <= 0 or total <= 0:
        return np.zeros(len(raw), dtype=int)
    raw = raw / raw.sum() * total
    fl = np.floor(raw).astype(int)
    left = int(total - fl.sum())
    order = np.argsort(-(raw - fl))
    fl[order[:left]] += 1
    return fl


def country_base_forecasts(country_monthly: pd.DataFrame, H: int, history_from: str | None = None) -> np.ndarray:
    """H x C matrix of base forecasts (AutoETS on log1p, fallback: seasonal mean)."""
    from statsforecast.models import AutoETS
    df = country_monthly if history_from is None else country_monthly.loc[history_from:]
    out = np.zeros((H, df.shape[1]))
    for j, c in enumerate(df.columns):
        y = np.log1p(df[c].to_numpy(float))
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                f = np.expm1(np.asarray(AutoETS(season_length=12).forecast(y=y, h=H)["mean"]))
        except Exception:
            f = np.array([df[c].iloc[-12 + ((h - 1) % 12)] for h in range(1, H + 1)], float)
        out[:, j] = np.clip(f, 0, None)
    # guard: a country with no history in the window keeps a tiny share instead of vanishing
    out += 1e-3
    return out


def disaggregate(totals: list[int], base: np.ndarray) -> np.ndarray:
    return np.vstack([largest_remainder(base[i], int(totals[i])) for i in range(len(totals))])
