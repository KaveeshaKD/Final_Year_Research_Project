"""Forecasting model zoo.

Every model implements ``forecast(ctx, origin, H) -> np.ndarray`` using data up to
``origin`` only; models that can batch many origins at once (the foundation model)
additionally implement ``forecast_many``.
"""
from .base import Context, Forecaster, ModelSpec, build_model_specs

__all__ = ["Context", "Forecaster", "ModelSpec", "build_model_specs"]
