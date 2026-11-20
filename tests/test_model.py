import math

import pytest

from agentpay.agents import MECHANISMS, JudgeRates, draw_requester_type, draw_worker_type, plan_task, task_rng
from agentpay.model import (
    Setting,
    b_beats_a,
    bond_aware_reward,
    break_even_value,
    challenge_share,
    challenge_threshold,
    expected,
    simulate,
)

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


# --- mechanism B and the break-even value ------------------------------------
# NOISY is a = 0.25, b = 0.10. FAULT_MIX has q = 0.33 absent workers among the faulty.

NO_ABSENT = (("lazy", 0.5), ("plausible_wrong", 0.5))  # a fault mix with q = 0


def challenged(steps) -> bool:
    return any(step.function == "challenge" for step in steps)


def test_challenge_threshold():
    assert challenge_threshold(2500, 0.5) == pytest.approx(2.0)  # 0.5 × 10,000 / 2,500
    assert challenge_threshold(1000, 0.02) == pytest.approx(0.2)  # a 10% bond: 10 × the cost
    assert challenge_threshold(0, 0.5) == math.inf  # no bond, nothing to win
    with pytest.raises(ValueError):
        challenge_threshold(-1, 0.5)
    with pytest.raises(ValueError):
        challenge_threshold(1000, -0.5)


def test_challenge_threshold_matches_the_challenger():
    # Wrong work and a perfect judge, so the judge always fails it and only the money
    # decides. At v = 2.0 the bond (0.5) equals the cost and nobody challenges.
    for value, expect in ((2.0, False), (2.5, True)):
        bond = value * 2500 / 10_000
        steps = plan_task("B", "lazy", "honest", PERFECT, task_rng(0, 0), bond, 0.5)
        assert challenged(steps) == expect


def test_challenge_share():
    # 0.3 × 0.67 × (1 - 0.25) + 0.7 × 0.10
    assert challenge_share(Setting(0.3, NOISY, **PAYS)) == pytest.approx(0.22075)
    assert challenge_share(Setting(0.3, NOISY, **DOES_NOT_PAY)) == 0
    # No faulty workers: only correct work the judge fails is challenged.
    assert challenge_share(Setting(0.0, NOISY, **PAYS)) == pytest.approx(NOISY.frr)


def test_challenge_share_agrees_with_the_agents():
    setting = Setting(0.3, NOISY, **PAYS)
    n = 10_000
    count = 0
    for index in range(n):
        rng = task_rng(435, index)
        worker = draw_worker_type(rng, setting.faulty_share)
        requester = draw_requester_type(rng, setting.free_rider_share)
        steps = plan_task("B", worker, requester, NOISY, rng, setting.challenge_reward, setting.challenge_cost)
        count += challenged(steps)
    p = challenge_share(setting)
    assert abs(count / n - p) <= 4 * math.sqrt(p * (1 - p) / n)


def test_c_never_pays_off_without_free_riders():
    # Same judge, same rates: C avoids nothing that A does not.
    assert break_even_value("C", Setting(0.3, NOISY), 0.01, fee_usd=0.01) == math.inf


def test_break_even_of_c_with_free_riders():
    setting = Setting(0.5, NOISY, free_rider_share=0.2)
    # Wrongful payments per task: A 0.5 × 0.67 × 0.8 × 0.25 = 0.067, C 0.5 × 0.67 × 0.25 = 0.08375.
    # Honest losses per task: A 0.5 × (1 - 0.8 × 0.9) = 0.14, C 0.5 × 0.10 = 0.05.
    # Avoided: (0.067 - 0.08375) + (0.14 - 0.05) = 0.07325.
    # Cost: 0.01 gas + 0.01 fee × (1 - 0.5 × 0.33) = 0.01835.
    assert break_even_value("C", setting, 0.01, fee_usd=0.01) == pytest.approx(0.01835 / 0.07325)


def test_break_even_of_b_in_each_regime():
    # Challenges pay: B pays wrong work as often as A (r = 0) and loses no honest work.
    # Avoided: 0.7 × 0.10 = 0.07, so v* = 0.007 / 0.07.
    assert break_even_value("B", Setting(0.3, NOISY, **PAYS), 0.007) == pytest.approx(0.1)
    # Nobody challenges, so B pays all submitted wrong work.
    # Avoided: (0.3 × 0.67 × 0.25 - 0.3 × 0.67) + 0.07 = -0.08075, so never.
    assert break_even_value("B", Setting(0.3, NOISY, **DOES_NOT_PAY), 0.007) == math.inf
    # A judge that fails much correct work: A's honest losses outweigh that.
    # Avoided: (0.1 × 0.67 × 0.1 - 0.1 × 0.67) + 0.9 × 0.3 = 0.2097.
    rates = JudgeRates(far=0.1, frr=0.3)
    assert break_even_value("B", Setting(0.1, rates, **DOES_NOT_PAY), 0.02097) == pytest.approx(0.1)


def test_break_even_with_no_faulty_workers():
    # f = 0: nothing is paid wrongly, and B avoids A's honest losses, 0.10 per task.
    assert break_even_value("B", Setting(0.0, NOISY, **PAYS), 0.01) == pytest.approx(0.1)


def test_break_even_edge_cases():
    setting = Setting(0.3, NOISY, **PAYS)
    assert break_even_value("B", setting, 0.0) == 0  # no extra cost: B wins at any value
    with pytest.raises(ValueError):
        break_even_value("A", setting, 0.01)  # A against itself
    with pytest.raises(ValueError):
        break_even_value("B", setting, 0.01, fee_usd=0.01)  # B has no fee
    with pytest.raises(ValueError):
        break_even_value("C", setting, 0.01, fee_usd=-0.01)
    with pytest.raises(ValueError):
        break_even_value("C", setting, -0.02)  # cheaper than A: not what v* describes


def test_b_beats_a_above_the_threshold_even_when_its_break_even_is_below_it():
    # A 10% bond and a challenge cost of 0.1: challenges pay above v_c = 1.0.
    # Challenges pay: avoided 0.07, extra cost 0.035, so v* = 0.5, below v_c.
    # Nobody challenges: avoided -0.08075, so B never wins there.
    setting = Setting(0.3, NOISY)

    def beats(value):
        return b_beats_a(value, setting, 1000, 0.1, extra_cost_none_usd=0.03, extra_cost_pays_usd=0.035)

    assert not beats(0.9)
    assert not beats(1.0)  # at v_c nobody challenges yet
    assert beats(1.1)


def test_b_can_win_lose_and_win_again_as_the_value_grows():
    # a 0.1, b 0.3, f 0.1. A 10% bond and a challenge cost of 0.05: v_c = 0.5.
    # Nobody challenges: avoided 0.2097, extra cost 0.02097, so B wins on (0.1, 0.5].
    # Challenges pay: avoided 0.9 × 0.3 = 0.27, extra cost 0.27, so B wins above 1.0.
    setting = Setting(0.1, JudgeRates(far=0.1, frr=0.3))

    def beats(value):
        return b_beats_a(value, setting, 1000, 0.05, extra_cost_none_usd=0.02097, extra_cost_pays_usd=0.27)

    assert [beats(v) for v in (0.05, 0.3, 0.5, 0.7, 1.5)] == [False, True, True, False, True]
    with pytest.raises(ValueError):
        beats(-1.0)


def test_bond_aware_reward():
    even = JudgeRates(far=0.25, frr=0.25)
    # NO_ABSENT, so s = f. f 0.5: P = 0.5 × 0.75 / (0.5 × 0.75 + 0.5 × 0.25) = 0.75,
    # and the reward is (2 × 0.75 - 1) × 2.
    assert bond_aware_reward(2.0, Setting(0.5, even, fault_mix=NO_ABSENT)) == pytest.approx(1.0)
    # NO_ABSENT, f 0.1: P = 0.075 / (0.075 + 0.9 × 0.25) = 0.25, so it expects to lose half a bond.
    assert bond_aware_reward(2.0, Setting(0.1, even, fault_mix=NO_ABSENT)) == pytest.approx(-1.0)
    # FAULT_MIX, f 0.5: s = 0.5 × 0.67 / (1 - 0.5 × 0.33) = 0.335 / 0.835.
    s = 0.335 / 0.835
    p = s * 0.75 / (s * 0.75 + (1 - s) * 0.25)
    assert bond_aware_reward(2.0, Setting(0.5, even)) == pytest.approx((2 * p - 1) * 2.0)


def test_bond_aware_reward_when_no_challenge_can_happen():
    # The judge fails nothing: no faulty work and no false alarms ...
    assert bond_aware_reward(2.0, Setting(0.0, PERFECT)) == 0
    # ... or it passes all wrong work and fails no correct work.
    assert bond_aware_reward(2.0, Setting(0.5, JudgeRates(far=1.0, frr=0.0))) == 0
    # Every worker is absent, so nothing is submitted.
    assert bond_aware_reward(2.0, Setting(1.0, NOISY, fault_mix=(("no_show", 1.0),))) == 0
    with pytest.raises(ValueError):
        bond_aware_reward(-1.0, Setting(0.5, NOISY))
