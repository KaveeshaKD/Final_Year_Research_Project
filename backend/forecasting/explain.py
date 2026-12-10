"""Explainability with SHAP (NFR09).

Uses TreeSHAP on the LightGBM-G3 model fitted on all history: global importance (mean |SHAP|
over the training rows) and, for each future month, the factors that push that forecast up or
down relative to the company's current level.
"""
from __future__ import annotations

import math

import numpy as np

from .features import FEATURE_LABELS


def shap_explain(model, ctx, origin: int, H: int, group: str = "G3", top_k: int = 6) -> dict:
    import shap

    X_train, _, _, _ = ctx.fb.training_frame(origin, max(H, 12), group)
    X_pred, lvl = ctx.fb.predict_frame(origin, H, group)
    explainer = shap.TreeExplainer(model.model)
    sv_train = np.asarray(explainer.shap_values(X_train))
    imp = np.abs(sv_train).mean(axis=0)
    order = np.argsort(-imp)
    global_imp = [{"feature": X_train.columns[i], "label": FEATURE_LABELS.get(X_train.columns[i], X_train.columns[i]),
                   "importance": float(imp[i])} for i in order]

    sv = np.asarray(explainer.shap_values(X_pred))
    base = float(np.ravel(explainer.expected_value)[0])
    per_month = []
    for i in range(len(X_pred)):
        idx = np.argsort(-np.abs(sv[i]))[:top_k]
        per_month.append({
            "h": i + 1,
            "base_log_ratio": base,
            "factors": [{"feature": X_pred.columns[j], "label": FEATURE_LABELS.get(X_pred.columns[j], X_pred.columns[j]),
                         "value": None if (isinstance(X_pred.iloc[i, j], float) and math.isnan(X_pred.iloc[i, j]))
                         else float(X_pred.iloc[i, j]),
                         "effect_pct": float((math.exp(sv[i, j]) - 1) * 100)} for j in idx],
        })
    return {"model": f"lgbm_{group.lower()}", "global": global_imp, "per_month": per_month}
