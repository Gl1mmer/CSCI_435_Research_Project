"""The confidence interval and the rates of agentpay.metrics, without a chain."""

import math

import pandas as pd
import pytest

from agentpay.metrics import counts_of, mean_ci


def test_mean_ci_ten_seeds():
    values = pd.Series([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    mean, half, n = mean_ci(values)
    assert n == 10
    assert mean == pytest.approx(0.55)
    assert half == pytest.approx(2.262 * values.std(ddof=1) / math.sqrt(10))


def test_mean_ci_drops_nan():
    mean, half, n = mean_ci(pd.Series([math.nan, 0.2, 0.4]))
    assert n == 2 and mean == pytest.approx(0.3)
    assert half == pytest.approx(12.706 * pd.Series([0.2, 0.4]).std() / math.sqrt(2))


def test_mean_ci_all_nan():
    mean, half, n = mean_ci(pd.Series([math.nan, math.nan]))
    assert n == 0 and math.isnan(mean) and math.isnan(half)


def test_counts_of():
    rows = pd.DataFrame({
        "faulty":    [0, 0, 1, 1, 1],
        "submitted": [1, 1, 1, 0, 1],
        "paid":      [1, 0, 1, 0, 0],
    })
    c = counts_of(rows)
    assert (c.tasks, c.honest, c.honest_paid, c.faulty, c.faulty_submitted, c.faulty_paid) == (5, 2, 1, 3, 2, 1)
    assert c.wpr_all_faulty == pytest.approx(1 / 3)
    assert c.wpr_submitted == pytest.approx(1 / 2)
    assert c.honest_loss == pytest.approx(1 / 2)
