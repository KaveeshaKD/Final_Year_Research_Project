import numpy as np
import pytest

from forecasting.classify import class_probabilities, classify, suggest_thresholds
from forecasting.hierarchy import disaggregate, largest_remainder
from forecasting.intervals import ConformalCalibrator
from forecasting.metrics import classification_metrics, diebold_mariano, interval_metrics, point_metrics


def test_point_metrics_known_values():
    m = point_metrics([100, 200, 300], [110, 190, 330], mase_scale=20)
    assert m["mae"] == pytest.approx(50 / 3)
    assert m["rmse"] == pytest.approx(np.sqrt((100 + 100 + 900) / 3))
    assert m["bias"] == pytest.approx(10)
    assert m["mase"] == pytest.approx(50 / 3 / 20)


def test_interval_metrics_coverage():
    r = interval_metrics([10, 20, 30, 40], [5, 25, 25, 35], [15, 30, 35, 45], alpha=0.2)
    assert r["coverage"] == pytest.approx(0.75)


def test_classification_and_thresholds():
    assert classify(499, 500, 700) == "Low"
    assert classify(500, 500, 700) == "Medium"
    assert classify(700, 500, 700) == "High"
    cm = classification_metrics(["Low", "High", "Medium", "High"], ["Low", "High", "High", "High"])
    assert cm["accuracy"] == pytest.approx(0.75)
    assert sum(map(sum, cm["confusion_matrix"]["matrix"])) == 4
    p = class_probabilities(600, 500, 720, 500, 700)
    assert sum(p.values()) == pytest.approx(1, abs=1e-6)
    s = suggest_thresholds(np.arange(1, 301), "tertile")
    assert s["low_upper"] < s["high_lower"]


def test_dm_identical_errors_is_undefined():
    e = np.array([1.0, -2, 3, -1, 2, 1])
    assert diebold_mariano(e, e)["p_value"] is None


def test_conformal_width_grows_with_horizon():
    rng = np.random.default_rng(1)
    h = np.repeat(np.arange(1, 13), 20)
    y = rng.uniform(300, 900, len(h))
    p = y * np.exp(rng.normal(0, 0.05 * np.sqrt(h)))
    cal = ConformalCalibrator(0.8).fit(h, y, p)
    widths = [cal.half_width(k) for k in (1, 3, 6, 12, 18)]
    assert all(a <= b + 1e-9 for a, b in zip(widths, widths[1:]))
    lo, hi = cal.interval(500, 3)
    assert lo < 500 < hi


def test_country_split_sums_to_total():
    assert largest_remainder(np.array([1.4, 2.4, 3.2]), 7).sum() == 7
    base = np.abs(np.random.default_rng(2).normal(50, 20, (6, 5)))
    out = disaggregate([100, 250, 0, 13, 999, 1], base)
    assert out.sum(axis=1).tolist() == [100, 250, 0, 13, 999, 1]
