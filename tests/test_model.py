import math

import pytest

from agentpay.agents import MECHANISMS, JudgeRates
from agentpay.model import Setting, expected, simulate

NOISY = JudgeRates(far=0.25, frr=0.10)
PERFECT = JudgeRates(far=0.0, frr=0.0)
PAYS = {"challenge_reward": 1.0, "challenge_cost": 0.1}
DOES_NOT_PAY = {"challenge_reward": 0.1, "challenge_cost": 1.0}
RATES = ("honest_loss", "wpr_submitted", "wpr_all_faulty", "wrongful_per_task")


# --- the formulas ------------------------------------------------------------


def test_formulas_for_a_with_free_riders():
    setting = Setting(0.5, NOISY, free_rider_share=0.2)
    e = expected("A", setting)
    assert e.honest_loss == pytest.approx(1 - 0.8 * 0.9)  # 0.28
    assert e.wpr_submitted == pytest.approx(0.8 * 0.25)  # 0.2
    assert e.wpr_all_faulty == pytest.approx(0.67 * 0.2)  # no-shows are 0.33 of faulty
    assert e.wrongful_per_task == pytest.approx(0.5 * 0.67 * 0.2)


def test_formulas_for_c_follow_the_judge():
    e = expected("C", Setting(0.3, NOISY, free_rider_share=0.2))
    assert e.honest_loss == pytest.approx(NOISY.frr)
    assert e.wpr_submitted == pytest.approx(NOISY.far)


def test_formulas_for_b():
    paying = expected("B", Setting(0.3, NOISY, **PAYS))
    assert paying.honest_loss == 0
    assert paying.wpr_submitted == pytest.approx(NOISY.far)
    not_paying = expected("B", Setting(0.3, NOISY, **DOES_NOT_PAY))
    assert not_paying.wpr_submitted == 1


def test_only_wrongful_payments_per_task_depend_on_the_faulty_share():
    for mechanism in MECHANISMS:
        low = expected(mechanism, Setting(0.1, NOISY, free_rider_share=0.2, **PAYS))
        high = expected(mechanism, Setting(0.5, NOISY, free_rider_share=0.2, **PAYS))
        assert low.honest_loss == high.honest_loss
        assert low.wpr_submitted == high.wpr_submitted
        assert low.wpr_all_faulty == high.wpr_all_faulty
        assert high.wrongful_per_task == pytest.approx(5 * low.wrongful_per_task)


def test_a_and_c_are_equal_without_free_riders():
    setting = Setting(0.4, NOISY)
    assert expected("A", setting) == expected("C", setting)
    assert simulate("A", setting, seed=1, n_tasks=500) == simulate("C", setting, seed=1, n_tasks=500)


def test_unknown_mechanism_is_refused():
    with pytest.raises(ValueError):
        expected("D", Setting(0.3, NOISY))


def test_setting_refuses_bad_values():
    with pytest.raises(ValueError):
        Setting(1.5, NOISY)
    with pytest.raises(ValueError):
        Setting(0.3, NOISY, free_rider_share=-0.1)
    with pytest.raises(ValueError):
        Setting(0.3, NOISY, fault_mix=(("lazy", 0.5),))
    with pytest.raises(TypeError):
        Setting(0.3, NOISY, fault_mix={"lazy": 1.0})


def test_setting_can_be_hashed_and_not_changed():
    one = Setting(0.3, NOISY, free_rider_share=0.2)
    same = Setting(0.3, NOISY, free_rider_share=0.2)
    assert one == same and hash(one) == hash(same)
    assert len({one, same}) == 1
    with pytest.raises(TypeError):
        one.fault_mix[0] = ("lazy", 1.0)


def test_two_orders_of_the_fault_mix_are_two_settings():
    # The order decides which type each draw gets, so it is part of the setting.
    # Two dicts with the same items in another order would compare equal.
    one = Setting(1.0, NOISY, fault_mix=(("lazy", 0.5), ("no_show", 0.5)))
    other = Setting(1.0, NOISY, fault_mix=(("no_show", 0.5), ("lazy", 0.5)))
    assert one != other


# --- the simulation ----------------------------------------------------------


def test_simulation_is_reproducible():
    setting = Setting(0.3, NOISY, free_rider_share=0.2, **PAYS)
    assert simulate("B", setting, seed=4, n_tasks=300) == simulate("B", setting, seed=4, n_tasks=300)
    assert simulate("B", setting, seed=4, n_tasks=300) != simulate("B", setting, seed=5, n_tasks=300)


def test_a_rate_over_no_tasks_is_undefined():
    counts = simulate("C", Setting(0.0, NOISY), seed=0, n_tasks=100)
    assert counts.faulty == 0
    assert math.isnan(counts.wpr_submitted)
    assert math.isnan(counts.wpr_all_faulty)


# --- the cross-check: simulated rates agree with the formulas ----------------
# simulate() uses the same agent code that the formulas were derived from, so this
# catches slips in the algebra, not bugs in the contracts. The runner's on-chain runs,
# compared with expected(), are the check for those.

CROSS_CHECK_SETTINGS = [
    Setting(0.3, NOISY, **PAYS),
    Setting(0.5, JudgeRates(far=0.15, frr=0.30), free_rider_share=0.2, **PAYS),
    Setting(0.5, NOISY, **DOES_NOT_PAY),
    Setting(0.2, PERFECT, free_rider_share=0.2, **PAYS),
    Setting(0.4, NOISY, fault_mix=(("lazy", 0.5), ("plausible_wrong", 0.5)), **PAYS),
]
DENOMINATOR = {
    "honest_loss": "honest",
    "wpr_submitted": "faulty_submitted",
    "wpr_all_faulty": "faulty",
    "wrongful_per_task": "tasks",
}


@pytest.mark.parametrize("mechanism", MECHANISMS)
@pytest.mark.parametrize("setting", CROSS_CHECK_SETTINGS)
def test_simulated_rates_agree_with_the_formulas(mechanism, setting):
    counts = simulate(mechanism, setting, seed=435, n_tasks=10_000)
    want = expected(mechanism, setting)
    for rate in RATES:
        p = getattr(want, rate)
        n = getattr(counts, DENOMINATOR[rate])
        got = getattr(counts, rate)
        # Every rate is a share of n independent tasks, so its standard error is
        # sqrt(p(1 - p) / n). Allow four of them; a rate of exactly 0 or 1 must match.
        assert abs(got - p) <= 4 * math.sqrt(p * (1 - p) / n) + 1e-12, (rate, got, p)
