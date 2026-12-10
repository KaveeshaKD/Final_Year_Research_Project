"""Pretrained time-series foundation model: Amazon Chronos-3 (zero-shot, in-context learning).

Chronos-3 (released December 2026) is the successor of Chronos-2 and is state-of-the-art for
zero-shot forecasting on GIFT-Eval, fev-bench and TIME. It forecasts any series without training
and natively accepts past-only and known-future covariates. With only ~80 monthly observations
this is the main "modern" alternative to fitting a model from scratch: the network brings
forecasting knowledge learnt from a very large corpus of time series. The CPU-friendly
``chronos-3-small`` (156M parameters) is the default; set CHRONOS_MODEL to change it.

    G1  target only
    G2  + SLTDA national arrivals (past covariate - future values unknown)
    G3  + disruption state (past covariate) + month/season (known-future covariates), and
        disruption-aware context: months of disruption episodes that had *ended* by the forecast origin
        (e.g. COVID-19, the 2022 economic crisis) are given to the model as missing values. Their extreme
        levels say nothing about normal demand and otherwise distort the level/seasonality the model infers
        in context. An episode still running at the origin is kept, because it is informative about the next
        months. This choice was made on the 2024 validation window (MAE 139 -> 82), never on the test window.

All origins of a backtest window are sent as one batch, so evaluation stays fast on CPU.
"""
from __future__ import annotations

import logging
import math
import os
from functools import lru_cache

import numpy as np

from ..monthly import SEASON_BY_MONTH, SEASON_CODE
from .base import Context

log = logging.getLogger(__name__)
MODEL_ID = os.environ.get("CHRONOS_MODEL", "amazon/chronos-3-small")
FALLBACK_IDS = ["amazon/chronos-3-mini", "amazon/chronos-2"]


def chronos_available() -> bool:
    if os.environ.get("DISABLE_FOUNDATION", "").lower() in ("1", "true", "yes"):
        return False
    try:
        import chronos  # noqa: F401
        import torch  # noqa: F401
        return _pipeline() is not None
    except Exception as exc:  # pragma: no cover
        log.warning("Foundation model unavailable: %s", exc)
        return False


@lru_cache(maxsize=1)
def _pipeline():
    import torch
    from chronos import BaseChronosPipeline
    torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))
    for mid in [MODEL_ID] + [m for m in FALLBACK_IDS if m != MODEL_ID]:
        try:
            pipe = BaseChronosPipeline.from_pretrained(mid, device_map="cpu")
            pipe.model_id = mid
            log.info("Loaded foundation model %s", mid)
            return pipe
        except Exception as exc:
            log.warning("Could not load %s: %s", mid, exc)
    return None


def model_name() -> str:
    p = _pipeline()
    return getattr(p, "model_id", MODEL_ID) if p is not None else MODEL_ID


def _calendar(dates, start: int, length: int) -> dict[str, np.ndarray]:
    months = [(dates[0].month - 1 + start + i) % 12 + 1 for i in range(length)]
    return {
        "month_sin": np.array([math.sin(2 * math.pi * m / 12) for m in months], dtype=np.float32),
        "month_cos": np.array([math.cos(2 * math.pi * m / 12) for m in months], dtype=np.float32),
        "season": np.array([SEASON_CODE[SEASON_BY_MONTH[m]] for m in months], dtype=np.float32),
    }


class ChronosForecaster:
    quantiles = [0.1, 0.5, 0.9]

    def __init__(self, group: str = "G1"):
        self.group = group

    @staticmethod
    def ended_disruption_mask(dis: np.ndarray, origin: int) -> np.ndarray:
        """True for months <= origin that belong to a disruption episode which ended before the origin."""
        d = np.asarray(dis[: origin + 1]).astype(bool)
        mask = np.zeros(len(d), dtype=bool)
        i = 0
        while i < len(d):
            if d[i]:
                j = i
                while j + 1 < len(d) and d[j + 1]:
                    j += 1
                if j < origin:          # the episode is over at the forecast origin
                    mask[i: j + 1] = True
                i = j + 1
            else:
                i += 1
        return mask

    def _task(self, ctx: Context, origin: int, H: int) -> dict:
        y = np.log1p(np.maximum(ctx.y[: origin + 1], 0)).astype(np.float32)
        if self.group == "G3":
            y = y.copy()
            y[self.ended_disruption_mask(ctx.fb.dis["dis_any"], origin)] = np.nan
        task: dict = {"target": y}
        if self.group in ("G2", "G3"):
            past = {"national": np.log1p(np.maximum(ctx.nat[: origin + 1], 0)).astype(np.float32)}
            if self.group == "G3":
                past["disruption"] = ctx.fb.dis["dis_any"][: origin + 1].astype(np.float32)
                hist_cal = _calendar(ctx.dates, 0, origin + 1)
                fut_cal = _calendar(ctx.dates, origin + 1, H)
                past.update(hist_cal)
                task["future_covariates"] = fut_cal
            task["past_covariates"] = past
        return task

    def forecast_many(self, ctx: Context, origins: list[int], H: int) -> dict[int, np.ndarray]:
        pipe = _pipeline()
        if pipe is None:
            raise RuntimeError("Foundation model not loaded")
        tasks = [self._task(ctx, o, H) for o in origins]
        # cross_learning=False is essential: the batch holds the *same* series cut at different origins, and
        # sharing information across them would leak later data into earlier forecasts.
        quantiles, _mean = pipe.predict_quantiles(tasks, prediction_length=H, quantile_levels=self.quantiles,
                                                  cross_learning=False)
        out = {}
        for o, q in zip(origins, quantiles):
            arr = np.asarray(q.detach().cpu().numpy() if hasattr(q, "detach") else q)
            # shape: (n_variates, H, n_quantiles) -> target variate, median
            med = arr.reshape(-1, H, len(self.quantiles))[0, :, 1]
            out[o] = np.expm1(med).clip(min=0)
        return out

    def forecast(self, ctx: Context, origin: int, H: int) -> np.ndarray:
        return self.forecast_many(ctx, [origin], H)[origin]
