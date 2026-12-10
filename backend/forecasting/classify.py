"""High / Medium / Low demand classification (Section 3.6, FR10).

Thresholds are documented, configurable and stored with every forecast. Besides the hard class
of the point forecast we give the *probability* of each class from the forecast distribution
(log-normal around the forecast, spread taken from the conformal interval), so planners can see
when a month sits on a boundary.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import norm

Z80 = 1.2815515655446004


def classify(v: float, low_upper: float, high_lower: float) -> str:
    if v >= high_lower:
        return "High"
    if v < low_upper:
        return "Low"
    return "Medium"


def class_probabilities(pred: float, lo: float, hi: float, low_upper: float, high_lower: float) -> dict:
    """P(class) assuming log1p(y) ~ Normal(log1p(pred), sigma) with sigma from the 80% interval."""
    mu = math.log1p(max(pred, 0))
    half = max(math.log1p(max(hi, 0)) - mu, mu - math.log1p(max(lo, 0)), 1e-6)
    sigma = half / Z80
    p_low = float(norm.cdf((math.log1p(low_upper) - mu) / sigma))
    p_high = float(1 - norm.cdf((math.log1p(high_lower) - mu) / sigma))
    p_med = max(0.0, 1 - p_low - p_high)
    return {"Low": round(p_low, 4), "Medium": round(p_med, 4), "High": round(p_high, 4)}


def suggest_thresholds(y: np.ndarray, method: str = "tertile") -> dict:
    """Statistical starting point for the thresholds, to be agreed with the company."""
    y = np.asarray(y, float)
    if method == "mean_sd":
        m, s = y.mean(), y.std()
        lo, hi = m - 0.5 * s, m + 0.5 * s
    else:
        lo, hi = np.percentile(y, [33.33, 66.67])
    return {"low_upper": float(round(lo, -1)), "high_lower": float(round(hi, -1)), "method": method}
