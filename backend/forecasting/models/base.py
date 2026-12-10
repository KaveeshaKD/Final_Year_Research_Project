"""Shared model plumbing and the experiment registry."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol

import numpy as np
import pandas as pd

from ..features import FeatureBuilder


class Context:
    """Everything a model may look at. Models must only read indices <= origin."""

    def __init__(self, monthly: pd.DataFrame):
        self.monthly = monthly.reset_index(drop=True)
        self.fb = FeatureBuilder(self.monthly)
        self.y = self.fb.y
        self.nat = self.fb.nat
        self.dates = self.fb.dates
        self.n = len(self.monthly)


class Forecaster(Protocol):
    def forecast(self, ctx: Context, origin: int, H: int) -> np.ndarray: ...


@dataclass
class ModelSpec:
    key: str                     # unique id, e.g. "lgbm_g3"
    label: str                   # display name
    family: str                  # Statistical / Machine learning / Foundation model / Ensemble
    group: str                   # G1 / G2 / G3 (proposal experimental groups)
    make: Callable[[], Forecaster]
    baseline: bool = False
    description: str = ""
    tags: list[str] = field(default_factory=list)


def build_model_specs(include_foundation: bool = True, tuned_lgbm_params: dict | None = None) -> list[ModelSpec]:
    from .foundation import ChronosForecaster, chronos_available
    from .ml import PooledTreeModel
    from .statistical import StatModel

    specs = [
        ModelSpec("snaive", "Seasonal Naïve", "Statistical", "G1", lambda: StatModel("snaive"), baseline=True,
                  description="Same month last year - the simplest seasonal benchmark."),
        ModelSpec("ets", "AutoETS", "Statistical", "G1", lambda: StatModel("ets"),
                  description="Automatically selected exponential-smoothing (error/trend/season) state-space model."),
        ModelSpec("theta", "AutoTheta", "Statistical", "G1", lambda: StatModel("theta"),
                  description="Optimised Theta method (M3/M4 competition benchmark)."),
        ModelSpec("sarima", "SARIMA (auto)", "Statistical", "G1", lambda: StatModel("arima"),
                  description="Seasonal ARIMA with automatic order selection (proposal baseline)."),
        ModelSpec("sarimax_g2", "SARIMAX + national", "Statistical", "G2", lambda: StatModel("arimax", "G2"),
                  description="Seasonal ARIMA with SLTDA national arrivals as exogenous input."),
        ModelSpec("sarimax_g3", "SARIMAX + national + context", "Statistical", "G3",
                  lambda: StatModel("arimax", "G3"),
                  description="SARIMAX with national arrivals and an external-disruption indicator."),
        ModelSpec("rf_g3", "Random Forest", "Machine learning", "G3", lambda: PooledTreeModel("rf", "G3"),
                  description="Random-forest regression on the leakage-safe multi-horizon features (proposal model)."),
        ModelSpec("xgb_g3", "XGBoost", "Machine learning", "G3", lambda: PooledTreeModel("xgb", "G3"),
                  description="Gradient-boosted trees (proposal model) on the multi-horizon features."),
        ModelSpec("lgbm_g1", "LightGBM · company only", "Machine learning", "G1",
                  lambda: PooledTreeModel("lgbm", "G1", tuned_lgbm_params),
                  description="Direct multi-horizon LightGBM using company history only."),
        ModelSpec("lgbm_g2", "LightGBM · + national", "Machine learning", "G2",
                  lambda: PooledTreeModel("lgbm", "G2", tuned_lgbm_params),
                  description="Direct multi-horizon LightGBM adding lagged SLTDA national arrivals."),
        ModelSpec("lgbm_g3", "LightGBM · + national + seasonal", "Machine learning", "G3",
                  lambda: PooledTreeModel("lgbm", "G3", tuned_lgbm_params),
                  description="Direct multi-horizon LightGBM with national, seasonal and disruption context."),
    ]
    if include_foundation and chronos_available():
        specs += [
            ModelSpec("chronos_g1", "Chronos-3 · zero-shot", "Foundation model", "G1",
                      lambda: ChronosForecaster("G1"),
                      description="Amazon Chronos-3 pretrained time-series foundation model (Dec 2026), univariate, zero-shot."),
            ModelSpec("chronos_g2", "Chronos-3 · + national", "Foundation model", "G2",
                      lambda: ChronosForecaster("G2"),
                      description="Chronos-3 with SLTDA national arrivals as a past covariate (in-context learning)."),
            ModelSpec("chronos_g3", "Chronos-3 · + national + seasonal & context", "Foundation model", "G3",
                      lambda: ChronosForecaster("G3"),
                      description="Chronos-3 with national arrivals, disruption state and known-future calendar "
                                  "covariates; months of completed disruption episodes (COVID-19, 2022 crisis) are "
                                  "passed as missing values so they do not distort the learnt level and seasonality."),
        ]
    return specs
