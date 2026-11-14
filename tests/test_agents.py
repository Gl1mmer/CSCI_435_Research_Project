import json
import random
from pathlib import Path

import pytest

from agentpay.agents import (
    FAULT_MIX,
    MECHANISMS,
    PASS_DEADLINE,
    WORKER_TYPES,
    JudgeRates,
    Step,
    draw_requester_type,
    draw_worker_type,
    is_faulty,
    judge_passes,
    outcome_of,
    plan_task,
    task_rng,
)

PERFECT = JudgeRates(far=0.0, frr=0.0)
ALWAYS_WRONG = JudgeRates(far=1.0, frr=1.0)
NOISY = JudgeRates(far=0.25, frr=0.10)

CONTRACT_OF = {"A": "RequesterApproveEscrow", "C": "VerifierAttestedEscrow", "B": "OptimisticStakeEscrow"}
FOUNDRY_OUT = Path(__file__).resolve().parents[1] / "contracts" / "out"


def functions(steps):
    return [step.function for step in steps]


# --- the judge ---------------------------------------------------------------


def test_perfect_judge_is_always_right():
    rng = random.Random(1)
    assert all(judge_passes(True, PERFECT, rng) for _ in range(1000))
    assert not any(judge_passes(False, PERFECT, rng) for _ in range(1000))


def test_always_wrong_judge_is_always_wrong():
    rng = random.Random(1)
    assert not any(judge_passes(True, ALWAYS_WRONG, rng) for _ in range(1000))
    assert all(judge_passes(False, ALWAYS_WRONG, rng) for _ in range(1000))


def test_judge_error_rates_match_the_settings():
    rng = random.Random(2)
    n = 20_000
    false_rejects = sum(not judge_passes(True, NOISY, rng) for _ in range(n)) / n
    false_accepts = sum(judge_passes(False, NOISY, rng) for _ in range(n)) / n
    assert abs(false_rejects - NOISY.frr) < 0.01
    assert abs(false_accepts - NOISY.far) < 0.01


def test_rates_outside_zero_to_one_are_refused():
    with pytest.raises(ValueError):
        JudgeRates(far=1.5, frr=0.0)
    with pytest.raises(ValueError):
        JudgeRates(far=0.0, frr=-0.1)


# --- drawing agent types -----------------------------------------------------


def test_same_seed_and_index_give_the_same_stream():
    assert task_rng(7, 3).random() == task_rng(7, 3).random()
    assert task_rng(7, 3).random() != task_rng(7, 4).random()
    assert task_rng(7, 3).random() != task_rng(8, 3).random()


def test_share_zero_gives_only_honest_workers_and_share_one_none():
    assert {draw_worker_type(task_rng(0, i), 0.0) for i in range(500)} == {"honest"}
    assert "honest" not in {draw_worker_type(task_rng(0, i), 1.0) for i in range(500)}


def test_fault_mix_is_followed():
    n = 20_000
    drawn = [draw_worker_type(task_rng(0, i), 1.0) for i in range(n)]
    for kind, share in FAULT_MIX:
        assert abs(drawn.count(kind) / n - share) < 0.015


def test_a_faulty_task_stays_faulty_with_the_same_type_at_a_higher_share():
    for i in range(1000):
        low = draw_worker_type(task_rng(5, i), 0.2)
        high = draw_worker_type(task_rng(5, i), 0.3)
        if low != "honest":
            assert high == low


@pytest.mark.parametrize(
    "bad_mix",
    [
        (("lazy", 0.5), ("no_show", 0.4)),  # adds up to 0.9
        (("lazy", 0.5), ("sleepy", 0.5)),  # not a faulty type
        (("lazy", 0.5), ("lazy", 0.5)),  # names a type twice
        (("lazy", 1.5), ("no_show", -0.5)),  # a negative share
    ],
)
def test_bad_fault_mix_is_refused(bad_mix):
    with pytest.raises(ValueError):
        draw_worker_type(random.Random(0), 0.5, bad_mix)


def test_fault_mix_must_be_pairs_not_a_dict():
    with pytest.raises(TypeError):
        draw_worker_type(random.Random(0), 0.5, {"lazy": 1.0})


@pytest.mark.parametrize(
    "bad_mix",
    [
        (["lazy", 0.5], ["no_show", 0.5]),  # lists, as json.load gives them
        (("lazy", 0.5, 1), ("no_show", 0.5)),  # a pair with three items
    ],
)
def test_fault_mix_items_must_be_two_item_tuples(bad_mix):
    with pytest.raises(TypeError):
        draw_worker_type(random.Random(0), 0.5, bad_mix)


def test_shares_outside_zero_to_one_are_refused():
    with pytest.raises(ValueError):
        draw_worker_type(random.Random(0), 1.2)
    with pytest.raises(ValueError):
        draw_requester_type(random.Random(0), -0.1)


def test_free_rider_share():
    assert {draw_requester_type(task_rng(0, i), 0.0) for i in range(500)} == {"honest"}
    assert {draw_requester_type(task_rng(0, i), 1.0) for i in range(500)} == {"free_rider"}


# --- plans: the common part --------------------------------------------------


@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_absent_worker_is_reclaimed_by_the_requester(mechanism):
    steps = plan_task(mechanism, "no_show", "honest", PERFECT, random.Random(0), 1.0, 0.1)
    assert steps == [
        Step("requester", "createTask"),
        Step("worker", "acceptTask"),
        Step("runner", PASS_DEADLINE),
        Step("requester", "reclaim"),
    ]
    assert outcome_of(steps) == "refunded"


@pytest.mark.parametrize("mechanism", MECHANISMS)
@pytest.mark.parametrize("worker", ["honest", "lazy", "plausible_wrong"])
def test_every_submitting_worker_starts_the_same_way(mechanism, worker):
    steps = plan_task(mechanism, worker, "honest", NOISY, random.Random(0), 1.0, 0.1)
    assert functions(steps)[:3] == ["createTask", "acceptTask", "submitResult"]
    assert steps[2].role == "worker"


@pytest.mark.parametrize("mechanism", MECHANISMS)
@pytest.mark.parametrize("worker", WORKER_TYPES)
def test_with_a_perfect_judge_only_honest_work_is_paid(mechanism, worker):
    steps = plan_task(mechanism, worker, "honest", PERFECT, random.Random(0), 1.0, 0.1)
    assert outcome_of(steps) == ("refunded" if is_faulty(worker) else "paid")


# --- plans: each mechanism ---------------------------------------------------


def test_a_honest_requester_approves_good_work_and_rejects_junk():
    good = plan_task("A", "honest", "honest", PERFECT, random.Random(0))
    junk = plan_task("A", "lazy", "honest", PERFECT, random.Random(0))
    assert good[-1] == Step("requester", "approve")
    assert junk[-1] == Step("requester", "reject")


def test_a_free_rider_rejects_good_work():
    steps = plan_task("A", "honest", "free_rider", PERFECT, random.Random(0))
    assert steps[-1] == Step("requester", "reject")


def test_c_verifier_decides_and_a_free_rider_changes_nothing():
    for worker in ["honest", "lazy", "plausible_wrong"]:
        honest = plan_task("C", worker, "honest", NOISY, task_rng(1, 9))
        free_rider = plan_task("C", worker, "free_rider", NOISY, task_rng(1, 9))
        assert honest == free_rider
        assert honest[-1].role == "verifier"
        assert honest[-1].function == "attest"


def test_b_faulty_work_is_challenged_when_it_pays():
    steps = plan_task("B", "plausible_wrong", "honest", PERFECT, random.Random(0), 1.0, 0.1)
    assert steps[3:] == [Step("challenger", "challenge"), Step("arbiter", "resolve", (False,))]
    assert outcome_of(steps) == "refunded"


def test_b_faulty_work_is_paid_when_a_challenge_does_not_pay():
    for cost in (1.0, 2.0):  # cost equal to or above the reward
        steps = plan_task("B", "lazy", "honest", PERFECT, random.Random(0), 1.0, cost)
        assert steps[3:] == [Step("runner", PASS_DEADLINE), Step("worker", "finalize")]
        assert outcome_of(steps) == "paid"


def test_b_wrong_challenge_against_good_work_is_lost_by_the_challenger():
    steps = plan_task("B", "honest", "honest", ALWAYS_WRONG, random.Random(0), 1.0, 0.1)
    assert steps[-1] == Step("arbiter", "resolve", (True,))
    assert outcome_of(steps) == "paid"


# --- comparing mechanisms on the same tasks ----------------------------------


def test_a_and_c_get_the_same_verdict_on_the_same_task():
    # Same seed and index means the same judge draw, so an honest requester in A and
    # the verifier in C reach the same verdict when their error rates are equal.
    for i in range(500):
        rng_a, rng_c = task_rng(3, i), task_rng(3, i)
        worker = draw_worker_type(rng_a, 0.5)
        assert draw_worker_type(rng_c, 0.5) == worker
        draw_requester_type(rng_a, 0.0)
        draw_requester_type(rng_c, 0.0)
        a = plan_task("A", worker, "honest", NOISY, rng_a)
        c = plan_task("C", worker, "honest", NOISY, rng_c)
        assert outcome_of(a) == outcome_of(c)


# --- input checks ------------------------------------------------------------


def test_unknown_names_are_refused():
    with pytest.raises(ValueError):
        plan_task("D", "honest", "honest", PERFECT, random.Random(0))
    with pytest.raises(ValueError):
        plan_task("A", "sleepy", "honest", PERFECT, random.Random(0))
    with pytest.raises(ValueError):
        plan_task("A", "honest", "greedy", PERFECT, random.Random(0))
    with pytest.raises(ValueError):
        outcome_of([Step("worker", "acceptTask")])


# --- the plans match the real contracts --------------------------------------


@pytest.mark.skipif(not FOUNDRY_OUT.exists(), reason="run forge build in contracts/ first")
@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_every_planned_function_exists_in_the_contract(mechanism):
    name = CONTRACT_OF[mechanism]
    abi = json.loads((FOUNDRY_OUT / f"{name}.sol" / f"{name}.json").read_text())["abi"]
    in_abi = {entry["name"] for entry in abi if entry["type"] == "function"}

    planned = set()
    for worker in WORKER_TYPES:
        for requester in ("honest", "free_rider"):
            for rates in (PERFECT, ALWAYS_WRONG):
                for cost in (0.1, 2.0):
                    steps = plan_task(mechanism, worker, requester, rates, random.Random(0), 1.0, cost)
                    planned |= {step.function for step in steps}
    planned.discard(PASS_DEADLINE)
    assert planned <= in_abi
