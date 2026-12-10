"""Gradient-boosted / tree ensembles trained as direct, pooled multi-horizon regressors.

Target: log1p(tourists at t) - log1p(12-month level at origin). Rows are recency-weighted
(half-life 24 months) so the model adapts after structural breaks such as COVID-19.
"""
from __future__ import annotations

import warnings

import numpy as np

from ..features import GROUP_FEATURES
from .base import Context

DEFAULT_LGBM = dict(n_estimators=500, learning_rate=0.03, num_leaves=7, min_child_samples=8,
                    subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, max_depth=-1)


def make_regressor(kind: str, params: dict | None = None, seed: int = 42):
    if kind == "lgbm":
        import lightgbm as lgb
        p = {**DEFAULT_LGBM, **(params or {})}
        return lgb.LGBMRegressor(**p, random_state=seed, verbose=-1, n_jobs=1)
    if kind == "xgb":
        import xgboost as xgb
        return xgb.XGBRegressor(n_estimators=400, learning_rate=0.03, max_depth=3, subsample=0.8,
                                colsample_bytree=0.8, reg_lambda=1.0, min_child_weight=3,
                                random_state=seed, n_jobs=1, verbosity=0)
    if kind == "rf":
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.pipeline import make_pipeline
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(n_estimators=400, min_samples_leaf=3, max_features=0.6,
                                                   random_state=seed, n_jobs=-1))
    raise ValueError(kind)


class PooledTreeModel:
    def __init__(self, kind: str, group: str, params: dict | None = None, train_h: int = 12):
        self.kind, self.group, self.params, self.train_h = kind, group, params, train_h
        self.model = None
        self.features = GROUP_FEATURES[group]

    def fit(self, ctx: Context, last_idx: int, H: int):
        X, z, w, _ = ctx.fb.training_frame(last_idx, max(H, self.train_h), self.group)
        self.model = make_regressor(self.kind, self.params)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if self.kind == "rf":
                self.model.fit(X, z, randomforestregressor__sample_weight=w)
            else:
                self.model.fit(X, z, sample_weight=w)
        return self

    def predict(self, ctx: Context, origin: int, H: int) -> np.ndarray:
        X, lvl = ctx.fb.predict_frame(origin, H, self.group)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            z = self.model.predict(X)
        return np.expm1(lvl + z).clip(min=0)

    def forecast(self, ctx: Context, origin: int, H: int) -> np.ndarray:
        return self.fit(ctx, origin, H).predict(ctx, origin, H)


def tune_lgbm(ctx: Context, origins: list[int], max_target: int, H: int, n_trials: int = 25,
              group: str = "G3", seed: int = 42) -> dict:
    """Optuna (TPE) search over LightGBM hyper-parameters on the *validation* origins only."""
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    y = ctx.y

    def objective(trial):
        p = dict(n_estimators=trial.suggest_int("n_estimators", 150, 900, step=50),
                 learning_rate=trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                 num_leaves=trial.suggest_int("num_leaves", 4, 15),
                 min_child_samples=trial.suggest_int("min_child_samples", 4, 20),
                 colsample_bytree=trial.suggest_float("colsample_bytree", 0.5, 1.0),
                 reg_lambda=trial.suggest_float("reg_lambda", 1e-3, 10, log=True))
        errs = []
        for o in origins:
            m = PooledTreeModel("lgbm", group, p).fit(ctx, o, H)
            pred = m.predict(ctx, o, H)
            for h in range(1, H + 1):
                if o + h <= max_target:
                    errs.append(abs(pred[h - 1] - y[o + h]))
        return float(np.mean(errs))

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.enqueue_trial({k: DEFAULT_LGBM[k] for k in ("n_estimators", "learning_rate", "num_leaves",
                                                     "min_child_samples", "colsample_bytree", "reg_lambda")})
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return {"params": study.best_params, "val_mae": study.best_value, "trials": len(study.trials)}
