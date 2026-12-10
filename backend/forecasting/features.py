"""Leakage-safe multi-horizon feature engineering (FR06, FR07).

Design: *direct, pooled multi-horizon* learning. One training row is (origin o, horizon h):
every feature is computed only from months <= o (the forecast cut-off) and the target is
month t = o + h. One model learns all horizons at once, which gives far more training rows
than one-model-per-horizon on a short monthly series.

Level normalisation: features and target are expressed relative to the company's 12-month
average level at the origin (log space). Tree models cannot extrapolate raw levels, but they
can learn "relative to the current level, this month is +30%".

Feature groups follow the proposal's experimental design (Section 3.3):
    G1  company history only
    G2  G1 + lagged SLTDA national arrivals
    G3  G2 + seasonal/calendar features + external-disruption context
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .monthly import SEASON_BY_MONTH, SEASON_CODE

GROUPS = {
    "G1": "Company history only",
    "G2": "Company + national arrivals (SLTDA)",
    "G3": "Company + national + seasonal & context",
}

FEATURES_G1 = ["h", "lvl_log", "r_y0", "r_y1", "r_y2", "r_roll3", "r_roll6", "r_seas", "r_seas_o",
               "yoy_growth", "trend12", "cancel_rate_o", "foreign_share_o", "group_size_o"]
FEATURES_G2 = FEATURES_G1 + ["n_lvl_log", "n_r0", "n_r_seas", "n_yoy", "n_trend12", "share_log"]
FEATURES_G3 = FEATURES_G2 + ["m_sin", "m_cos", "season_code", "dis_any_o", "dis_covid_o", "dis_econ_o",
                             "dis_conflict_o", "months_since_dis"]
GROUP_FEATURES = {"G1": FEATURES_G1, "G2": FEATURES_G2, "G3": FEATURES_G3}

FEATURE_LABELS = {
    "h": "Months ahead (horizon)",
    "lvl_log": "Company 12-month average level",
    "r_y0": "Last month's tourists vs level",
    "r_y1": "Tourists 2 months ago vs level",
    "r_y2": "Tourists 3 months ago vs level",
    "r_roll3": "3-month average vs level",
    "r_roll6": "6-month average vs level",
    "r_seas": "Same month last year (seasonal index)",
    "r_seas_o": "Same month last year vs current level",
    "yoy_growth": "Company year-on-year growth",
    "trend12": "Company 12-month trend",
    "cancel_rate_o": "Last month's cancellation rate",
    "foreign_share_o": "Last month's foreign-tourist share",
    "group_size_o": "Last month's average group size",
    "n_lvl_log": "National arrivals 12-month level",
    "n_r0": "Last month's national arrivals vs level",
    "n_r_seas": "National seasonal index (same month last year)",
    "n_yoy": "National arrivals year-on-year growth",
    "n_trend12": "National 12-month trend",
    "share_log": "Company share of national arrivals",
    "m_sin": "Month of year (cyclic, sin)",
    "m_cos": "Month of year (cyclic, cos)",
    "season_code": "Tourism season (Peak/Shoulder/Low)",
    "dis_any_o": "External disruption active",
    "dis_covid_o": "COVID-19 disruption active",
    "dis_econ_o": "Economic-crisis disruption active",
    "dis_conflict_o": "Middle-East-conflict disruption active",
    "months_since_dis": "Months since last disruption",
}

MIN_HISTORY = 12  # an origin needs a full year of history


def _l(x: float) -> float:
    return math.log1p(max(float(x), 0.0))


class FeatureBuilder:
    """Builds (origin, horizon) rows from the monthly frame using data up to the origin only."""

    def __init__(self, monthly: pd.DataFrame):
        m = monthly.reset_index(drop=True)
        self.monthly = m
        self.dates = pd.DatetimeIndex(m["date"])
        self.y = m["y"].to_numpy(float)
        self.nat = m["national"].to_numpy(float)
        self.cancel = m["cancel_rate"].to_numpy(float)
        self.foreign = m["foreign_share"].to_numpy(float)
        self.group = m["avg_group_size"].to_numpy(float)
        self.dis = {k: m[k].to_numpy(int) for k in ("dis_any", "dis_covid", "dis_econ", "dis_conflict")}
        self.n = len(m)
        self._cache: dict[tuple[int, int], dict] = {}

    # -- helpers -------------------------------------------------------------------
    @staticmethod
    def _mean(a: np.ndarray, end: int, w: int) -> float:
        if end < 0:
            return float("nan")
        return float(np.mean(a[max(0, end - w + 1): end + 1]))

    def target_month(self, t: int) -> pd.Timestamp:
        return self.dates[0] + pd.DateOffset(months=t)

    def seasonal_index(self, o: int, h: int) -> int:
        """Most recent observed index with the same calendar month as target t=o+h."""
        return o + h - 12 * math.ceil(h / 12)

    # -- one row --------------------------------------------------------------------
    def row(self, o: int, h: int) -> dict:
        key = (o, h)
        if key in self._cache:
            return self._cache[key]
        y, nat = self.y, self.nat
        t = o + h
        s = self.seasonal_index(o, h)
        L = max(self._mean(y, o, 12), 1.0)
        lvl = _l(L)
        r = {"h": h, "lvl_log": lvl,
             "r_y0": _l(y[o]) - lvl,
             "r_y1": _l(y[o - 1]) - lvl if o >= 1 else np.nan,
             "r_y2": _l(y[o - 2]) - lvl if o >= 2 else np.nan,
             "r_roll3": _l(self._mean(y, o, 3)) - lvl,
             "r_roll6": _l(self._mean(y, o, 6)) - lvl}
        if s >= 0:
            Ls = max(self._mean(y, s, 12), 1.0)
            r["r_seas"] = _l(y[s]) - _l(Ls)
            r["r_seas_o"] = _l(y[s]) - lvl
        else:
            r["r_seas"] = r["r_seas_o"] = np.nan
        r["yoy_growth"] = _l(self._mean(y, o, 3)) - _l(self._mean(y, o - 12, 3)) if o >= 14 else np.nan
        r["trend12"] = lvl - _l(max(self._mean(y, o - 12, 12), 1.0)) if o >= 12 else np.nan
        r["cancel_rate_o"] = self.cancel[o]
        r["foreign_share_o"] = self.foreign[o]
        r["group_size_o"] = self.group[o]

        NL = max(self._mean(nat, o, 12), 1.0)
        nlvl = _l(NL)
        r["n_lvl_log"] = nlvl
        r["n_r0"] = _l(nat[o]) - nlvl
        if s >= 0:
            r["n_r_seas"] = _l(nat[s]) - _l(max(self._mean(nat, s, 12), 1.0))
        else:
            r["n_r_seas"] = np.nan
        r["n_yoy"] = _l(self._mean(nat, o, 3)) - _l(self._mean(nat, o - 12, 3)) if o >= 14 else np.nan
        r["n_trend12"] = nlvl - _l(max(self._mean(nat, o - 12, 12), 1.0)) if o >= 12 else np.nan
        r["share_log"] = lvl - nlvl

        tm = self.target_month(t).month
        r["m_sin"] = math.sin(2 * math.pi * tm / 12)
        r["m_cos"] = math.cos(2 * math.pi * tm / 12)
        r["season_code"] = SEASON_CODE[SEASON_BY_MONTH[tm]]
        for k in ("dis_any", "dis_covid", "dis_econ", "dis_conflict"):
            r[f"{k}_o"] = int(self.dis[k][o])
        past = np.flatnonzero(self.dis["dis_any"][: o + 1])
        r["months_since_dis"] = float(min(o - past[-1], 36)) if len(past) else 36.0
        self._cache[key] = r
        return r

    # -- frames -----------------------------------------------------------------------
    def training_frame(self, last_idx: int, H: int, group: str, half_life: float = 24.0):
        """Rows whose *target* is observed by `last_idx` (so nothing after the cut-off leaks)."""
        cols = GROUP_FEATURES[group]
        rows, z, w, meta = [], [], [], []
        for o in range(MIN_HISTORY - 1, last_idx):
            for h in range(1, H + 1):
                t = o + h
                if t > last_idx:
                    break
                r = self.row(o, h)
                rows.append([r[c] for c in cols])
                z.append(_l(self.y[t]) - r["lvl_log"])
                w.append(0.5 ** ((last_idx - t) / half_life))
                meta.append((o, h, t))
        X = pd.DataFrame(rows, columns=cols)
        return X, np.asarray(z), np.asarray(w), meta

    def predict_frame(self, origin: int, H: int, group: str):
        cols = GROUP_FEATURES[group]
        rows = [self.row(origin, h) for h in range(1, H + 1)]
        X = pd.DataFrame([[r[c] for c in cols] for r in rows], columns=cols)
        lvl = np.array([r["lvl_log"] for r in rows])
        return X, lvl
