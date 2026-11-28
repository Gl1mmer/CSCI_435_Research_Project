"""The runner against a real Anvil: a 20-task run per mechanism.

- the same run twice gives the same CSV, byte for byte;
- the paid column equals the plan's outcome_of() on every task;
- the counts equal model.simulate() for the same seed and setting, task by task.
"""

import shutil

import pandas as pd
import pytest

from agentpay.agents import JudgeRates
from agentpay.chain import ARTIFACTS, free_port
from agentpay.model import Setting, simulate
from agentpay.runner import COLUMNS, run

pytestmark = [
    pytest.mark.skipif(shutil.which("anvil") is None, reason="anvil is not on PATH (install Foundry 1.9.0)"),
    pytest.mark.skipif(not ARTIFACTS.exists(), reason="run forge build in contracts/ first"),
]

N, SEED = 20, 7
# A high faulty share and noisy judge, so that 20 tasks reach every kind of step:
# no-shows, approvals and rejections, passes and fails, challenges and finalizes.
RATES = JudgeRates(far=0.3, frr=0.3)
SETTINGS = {
    "A": Setting(0.5, RATES, free_rider_share=0.2),
    "C": Setting(0.5, RATES),
    "B": Setting(0.5, RATES, challenge_reward=0.1, challenge_cost=0.001),
}


@pytest.fixture(scope="module", params=["A", "C", "B"])
def two_runs(request, tmp_path_factory):
    mechanism = request.param
    paths = [
        run(mechanism, SETTINGS[mechanism], SEED, N, tmp_path_factory.mktemp(f"{mechanism}{i}"), free_port())
        for i in range(2)
    ]
    return mechanism, paths


def test_same_run_gives_same_bytes(two_runs):
    _, (first, second) = two_runs
    assert first.read_bytes() == second.read_bytes()


def test_paid_equals_plan(two_runs):
    _, (path, _) = two_runs
    rows = pd.read_csv(path)
    assert list(rows.columns) == COLUMNS
    assert len(rows) == N
    assert (rows["paid"] == (rows["planned_outcome"] == "paid")).all()
    assert set(rows["chain_state"]) <= {5, 6}
    assert (rows["n_reverted"] == 0).all()
    assert (rows["gas_total"] == rows[[c for c in COLUMNS if c.startswith("gas_") and c not in ("gas_total", "gas_reverted")]].sum(axis=1)).all()


def test_counts_equal_model(two_runs):
    mechanism, (path, _) = two_runs
    rows = pd.read_csv(path)
    counts = simulate(mechanism, SETTINGS[mechanism], SEED, N)
    honest, faulty = rows[rows["faulty"] == 0], rows[rows["faulty"] == 1]
    assert len(honest) == counts.honest
    assert honest["paid"].sum() == counts.honest_paid
    assert len(faulty) == counts.faulty
    assert faulty["submitted"].sum() == counts.faulty_submitted
    assert faulty["paid"].sum() == counts.faulty_paid


def test_run_reaches_every_path(two_runs):
    """Guards the test itself: the 20 tasks must include both outcomes and a no-show."""
    _, (path, _) = two_runs
    rows = pd.read_csv(path)
    assert set(rows["planned_outcome"]) == {"paid", "refunded"}
    assert "no_show" in set(rows["worker_type"])
