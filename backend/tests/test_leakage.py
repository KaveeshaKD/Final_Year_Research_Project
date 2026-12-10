"""The most important property of a forecasting backtest: nothing after the origin may be used."""
import numpy as np
import pandas as pd
import pytest

from forecasting.backtest import make_split
from forecasting.features import GROUP_FEATURES, FeatureBuilder
from forecasting.models.base import Context
from forecasting.models.ml import PooledTreeModel
from forecasting.models.statistical import StatModel


def _scramble_after(monthly: pd.DataFrame, origin: int) -> pd.DataFrame:
    m = monthly.copy()
    rng = np.random.default_rng(0)
    for col in ("y", "national", "cancel_rate", "foreign_share", "avg_group_size"):
        vals = m[col].to_numpy(float).copy()
        vals[origin + 1:] = vals[origin + 1:] * rng.uniform(0.2, 3.0, len(vals) - origin - 1)
        m[col] = vals
    return m


@pytest.mark.parametrize("origin", [30, 50, 65])
@pytest.mark.parametrize("group", ["G1", "G2", "G3"])
def test_features_ignore_future(monthly, origin, group):
    a, b = FeatureBuilder(monthly), FeatureBuilder(_scramble_after(monthly, origin))
    cols = GROUP_FEATURES[group]
    for h in range(1, 13):
        ra, rb = a.row(origin, h), b.row(origin, h)
        for c in cols:
            assert (np.isnan(ra[c]) and np.isnan(rb[c])) or ra[c] == pytest.approx(rb[c]), (c, h)


def test_training_frame_targets_not_after_cutoff(monthly):
    fb = FeatureBuilder(monthly)
    _, _, _, meta = fb.training_frame(40, 12, "G3")
    assert max(t for _, _, t in meta) <= 40
    assert all(t == o + h for o, h, t in meta)


@pytest.mark.parametrize("make", [lambda: PooledTreeModel("lgbm", "G3"), lambda: StatModel("ets", "G1")])
def test_model_forecast_ignores_future(monthly, make):
    origin = 55
    p1 = make().forecast(Context(monthly), origin, 6)
    p2 = make().forecast(Context(_scramble_after(monthly, origin)), origin, 6)
    np.testing.assert_allclose(p1, p2, rtol=1e-6)


def test_split_is_chronological(monthly):
    s = make_split(Context(monthly))
    assert 24 <= s.val_start < s.test_start <= s.last
    assert s.test_start - s.val_start == 12
    ctx = Context(monthly)
    assert ctx.dates[s.test_start].month == 1


def test_chronos_mask_only_completed_episodes():
    from forecasting.models.foundation import ChronosForecaster
    dis = np.array([0, 1, 1, 0, 0, 1, 1, 1])
    m = ChronosForecaster.ended_disruption_mask(dis, 7)      # second episode still running at the origin
    assert m.tolist() == [False, True, True, False, False, False, False, False]
    m = ChronosForecaster.ended_disruption_mask(np.append(dis, 0), 8)
    assert m.tolist() == [False, True, True, False, False, True, True, True, False]
