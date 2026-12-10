"""Split-conformal prediction intervals ("likely range").

Calibrated on out-of-sample backtest residuals in log1p space, per horizon bucket, so the range
widens with the horizon and has (approximately) the stated coverage without any distributional
assumption about the model.
"""
from __future__ import annotations

import math

import numpy as np

BUCKETS = [(1, 1), (2, 3), (4, 6), (7, 12)]


def _bucket(h: int) -> int:
    for i, (a, b) in enumerate(BUCKETS):
        if a <= h <= b:
            return i
    return len(BUCKETS) - 1


class ConformalCalibrator:
    def __init__(self, coverage: float = 0.8):
        self.coverage = coverage
        self.q: list[float] = []

    def fit(self, h: np.ndarray, y: np.ndarray, p: np.ndarray) -> "ConformalCalibrator":
        h, y, p = (np.asarray(a, float) for a in (h, y, p))
        r = np.abs(np.log1p(np.maximum(y, 0)) - np.log1p(np.maximum(p, 0)))
        pooled = self._quantile(r)
        qs = []
        for i in range(len(BUCKETS)):
            m = np.array([_bucket(int(x)) == i for x in h])
            qs.append(self._quantile(r[m]) if m.sum() >= 5 else None)
        # fill gaps and enforce monotone widening with the horizon
        last = pooled * 0.6
        for i in range(len(qs)):
            qs[i] = max(qs[i] if qs[i] is not None else pooled, last)
            last = qs[i]
        self.q = [float(x) for x in qs]
        return self

    def _quantile(self, r: np.ndarray) -> float:
        n = len(r)
        if n == 0:
            return 0.25
        level = min(1.0, math.ceil((n + 1) * self.coverage) / n)   # finite-sample correction
        return float(np.quantile(r, level))

    def half_width(self, h: int) -> float:
        q = self.q[_bucket(h)]
        if h > BUCKETS[-1][1]:
            q *= math.sqrt(h / 9.5)   # extrapolate beyond 12 months ahead
        return q

    def interval(self, pred: float, h: int) -> tuple[float, float]:
        q = self.half_width(h)
        c = math.log1p(max(pred, 0))
        return max(0.0, math.expm1(c - q)), math.expm1(c + q)

    def to_dict(self) -> dict:
        return {"coverage": self.coverage, "buckets": [list(b) for b in BUCKETS], "log_half_widths": self.q}
