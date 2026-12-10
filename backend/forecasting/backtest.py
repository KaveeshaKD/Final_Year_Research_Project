"""Chronological rolling-origin evaluation (Section 3.5).

Train | Validation | Test windows are defined on *target* months:
    validation = the 12 months before the test window (model selection, tuning, ensemble weights,
                 interval calibration)
    test       = from January of the year before the last observed year to the end
                 (e.g. 2025-01 .. 2026-10: never used for any choice, only for reporting)
For every origin o in a window the model is re-fitted on data <= o and forecasts h = 1..H.
A (origin, h) pair counts only if its target falls inside the same window.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .models.base import Context, ModelSpec

log = logging.getLogger(__name__)


@dataclass
class Split:
    val_start: int
    test_start: int
    last: int

    def windows(self) -> dict[str, tuple[int, int]]:
        return {"val": (self.val_start, self.test_start - 1), "test": (self.test_start, self.last)}

    def origins(self, name: str) -> list[int]:
        a, b = self.windows()[name]
        return list(range(a - 1, b))


def make_split(ctx: Context, val_months: int = 12) -> Split:
    last = ctx.n - 1
    last_date = ctx.dates[last]
    test_start_date = pd.Timestamp(year=last_date.year - 1, month=1, day=1)
    test_start = int(np.searchsorted(ctx.dates, test_start_date))
    # keep at least 12 test months and 36 months before validation when data are short
    test_start = min(test_start, last - 11)
    val_start = test_start - val_months
    if val_start < 24:
        raise ValueError("Not enough history: at least ~4 years of monthly data are needed for evaluation.")
    return Split(val_start=val_start, test_start=test_start, last=last)


def run_backtest(ctx: Context, spec: ModelSpec, split: Split, H: int,
                 windows: tuple[str, ...] = ("val", "test")) -> pd.DataFrame:
    rows = []
    t0 = time.time()
    model = spec.make()
    for w in windows:
        a, b = split.windows()[w]
        origins = split.origins(w)
        if hasattr(model, "forecast_many"):
            preds = model.forecast_many(ctx, origins, H)
        else:
            preds = {o: spec.make().forecast(ctx, o, H) for o in origins}
        for o in origins:
            p = preds[o]
            for h in range(1, H + 1):
                t = o + h
                if t < a or t > b:
                    continue
                rows.append({"model": spec.key, "split": w, "origin": ctx.dates[o].strftime("%Y-%m"),
                             "origin_idx": o, "h": h, "target": ctx.dates[t].strftime("%Y-%m"),
                             "target_idx": t, "y_true": float(ctx.y[t]), "y_pred": float(max(p[h - 1], 0.0))})
    log.info("backtest %s done in %.1fs (%d rows)", spec.key, time.time() - t0, len(rows))
    return pd.DataFrame(rows)
