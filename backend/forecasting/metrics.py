"""Evaluation metrics (Section 3.4) plus probabilistic and significance tests."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

CLASSES = ["Low", "Medium", "High"]


def point_metrics(y: np.ndarray, p: np.ndarray, mase_scale: float | None = None) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    if len(y) == 0:
        return {"n": 0}
    e = p - y
    nz = y > 0
    out = {
        "n": int(len(y)),
        "mae": float(np.mean(np.abs(e))),
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "mape": float(np.mean(np.abs(e[nz]) / y[nz]) * 100) if nz.any() else None,
        "smape": float(np.mean(2 * np.abs(e) / np.maximum(np.abs(y) + np.abs(p), 1e-9)) * 100),
        "bias": float(np.mean(e)),
    }
    if mase_scale:
        out["mase"] = float(out["mae"] / mase_scale)
    return out


def interval_metrics(y, lo, hi, alpha: float = 0.2) -> dict:
    y, lo, hi = (np.asarray(a, float) for a in (y, lo, hi))
    if len(y) == 0:
        return {}
    inside = (y >= lo) & (y <= hi)
    width = hi - lo
    winkler = width + (2 / alpha) * ((lo - y) * (y < lo) + (y - hi) * (y > hi))
    return {"coverage": float(inside.mean()), "mean_width": float(width.mean()),
            "winkler": float(winkler.mean()), "nominal": float(1 - alpha)}


def classification_metrics(true_cls: list[str], pred_cls: list[str]) -> dict:
    t, p = np.asarray(true_cls), np.asarray(pred_cls)
    if len(t) == 0:
        return {}
    cm = [[int(((t == a) & (p == b)).sum()) for b in CLASSES] for a in CLASSES]
    per = {}
    for i, c in enumerate(CLASSES):
        tp = cm[i][i]
        fp = sum(cm[j][i] for j in range(3)) - tp
        fn = sum(cm[i]) - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per[c] = {"precision": prec, "recall": rec, "f1": f1, "support": int(sum(cm[i]))}
    present = [c for c in CLASSES if per[c]["support"] > 0]
    return {
        "accuracy": float((t == p).mean()),
        "precision_macro": float(np.mean([per[c]["precision"] for c in present])),
        "recall_macro": float(np.mean([per[c]["recall"] for c in present])),
        "f1_macro": float(np.mean([per[c]["f1"] for c in present])),
        "per_class": per,
        "confusion_matrix": {"labels": CLASSES, "matrix": cm},
        "n": int(len(t)),
    }


def diebold_mariano(e1: np.ndarray, e2: np.ndarray, h: int = 1, power: int = 1) -> dict:
    """DM test with the Harvey-Leybourne-Newbold small-sample correction.

    Negative statistic => model 1 has lower loss than model 2. Two-sided p-value.
    """
    e1, e2 = np.asarray(e1, float), np.asarray(e2, float)
    d = np.abs(e1) ** power - np.abs(e2) ** power
    n = len(d)
    if n < 5 or np.allclose(d, 0):
        return {"stat": None, "p_value": None, "n": n}
    dbar = d.mean()
    gamma = [np.mean((d[k:] - dbar) * (d[: n - k] - dbar)) for k in range(h)]
    var = (gamma[0] + 2 * sum(gamma[1:])) / n
    if var <= 0:
        return {"stat": None, "p_value": None, "n": n}
    dm = dbar / math.sqrt(var)
    k = math.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    stat = dm * k
    p = 2 * stats.t.sf(abs(stat), df=n - 1)
    return {"stat": float(stat), "p_value": float(p), "n": n}
