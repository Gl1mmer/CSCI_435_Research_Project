"""Analytic model: the rates the experiment should find, worked out by hand.

The agents in agents.py follow fixed rules, so the expected outcome of a task can be
written down for every setting. Any measured rate outside its confidence interval
around these values is a bug in the contracts, the runner or this file, not a result.

Notation, for one setting:
    a = FAR, the judge's false-accept rate
    b = FRR, the judge's false-reject rate
    r = share of free-riding requesters
    q = share of absent workers among the faulty ones, the "no_show" share in fault_mix
    f = share of faulty workers
    k = whether a challenge pays in B (reward > cost)

Probability that a task is paid, by worker:

    worker                      A               C        B
    honest                      (1 - r)(1 - b)  1 - b    1
    faulty, submitted something (1 - r) a       a        a if k, else 1
    absent                      0               0        0

    A: an honest requester pays when its judge passes the work; a free rider never pays.
    C: the verifier pays when its judge passes the work.
    B: good work is always paid, because the arbiter rejects any challenge against it.
       Wrong work is paid when the challenger's judge passes it (a), or always when a
       challenge does not pay, because then nobody challenges.

The reported rates follow from that table:

    honest-loss rate                    1 - P(paid | honest)
    wrongful-payment rate, submitted    P(paid | faulty, submitted)
    wrongful-payment rate, all faulty   (1 - q) P(paid | faulty, submitted)   (SRS FR-11)
    wrongful payments per task          f (1 - q) P(paid | faulty, submitted)

Only the last one depends on f. The two rates are shares of faulty or honest tasks, and
no agent here changes its behaviour with the share of faulty workers.

simulate() runs the same agents without a chain, drawing in the same order as the
runner, so its counts can be compared with expected() and, for the same seed, with
the runner's results task by task.

The helpers at the end are for mechanism B and the break-even value (E3):
challenge_threshold(), challenge_share(), break_even_value(), b_beats_a() and
bond_aware_reward(). They take money in USD; the runner converts gas and token units.
"""

import math
from dataclasses import dataclass, replace

from agentpay.agents import (
    FAULT_MIX,
    JudgeRates,
    draw_requester_type,
    draw_worker_type,
    is_faulty,
    outcome_of,
    plan_task,
    task_rng,
    validate_shares,
)


@dataclass(frozen=True)
class Setting:
    """One cell of the experiment grid, apart from the mechanism and the seed.

    Every field is a number or a tuple, so a Setting cannot change after it is made and
    can be used as a dictionary key, for example to group results by setting.
    """

    faulty_share: float
    rates: JudgeRates
    free_rider_share: float = 0.0
    fault_mix: tuple = FAULT_MIX  # (type, share) pairs, see agents.FAULT_MIX
    challenge_reward: float = 0.0  # B only, see agents.challenger_challenges
    challenge_cost: float = 0.0

    def __post_init__(self):
        validate_shares(self.faulty_share, self.free_rider_share, self.fault_mix)

    @property
    def challenge_pays(self) -> bool:
        return self.challenge_reward > self.challenge_cost


@dataclass(frozen=True)
class Expected:
    honest_loss: float
    wpr_submitted: float
    wpr_all_faulty: float
    wrongful_per_task: float


def expected(mechanism: str, setting: Setting) -> Expected:
    """The expected rates of one mechanism in one setting (the table above)."""
    a, b = setting.rates.far, setting.rates.frr
    r = setting.free_rider_share
    q = dict(setting.fault_mix).get("no_show", 0.0)

    if mechanism == "A":
        paid_honest = (1 - r) * (1 - b)
        paid_faulty = (1 - r) * a
    elif mechanism == "C":
        paid_honest = 1 - b
        paid_faulty = a
    elif mechanism == "B":
        paid_honest = 1.0
        paid_faulty = a if setting.challenge_pays else 1.0
    else:
        raise ValueError(f"unknown mechanism {mechanism!r}")

    wpr_all_faulty = (1 - q) * paid_faulty
    return Expected(
        honest_loss=1 - paid_honest,
        wpr_submitted=paid_faulty,
        wpr_all_faulty=wpr_all_faulty,
        wrongful_per_task=setting.faulty_share * wpr_all_faulty,
    )


def _ratio(part: int, whole: int) -> float:
    # A rate over zero tasks is undefined, for example the wrongful-payment rate at f = 0.
    return part / whole if whole else math.nan


@dataclass(frozen=True)
class Counts:
    """What one run produced, counted per task."""

    tasks: int
    honest: int
    honest_paid: int
    faulty: int
    faulty_submitted: int
    faulty_paid: int

    @property
    def honest_loss(self) -> float:
        return _ratio(self.honest - self.honest_paid, self.honest)

    @property
    def wpr_submitted(self) -> float:
        return _ratio(self.faulty_paid, self.faulty_submitted)

    @property
    def wpr_all_faulty(self) -> float:
        return _ratio(self.faulty_paid, self.faulty)

    @property
    def wrongful_per_task(self) -> float:
        return _ratio(self.faulty_paid, self.tasks)


def simulate(mechanism: str, setting: Setting, seed: int, n_tasks: int) -> Counts:
    """One run of n_tasks tasks without a chain: plan every task and settle it on paper."""
    honest = honest_paid = faulty = faulty_submitted = faulty_paid = 0
    for index in range(n_tasks):
        # Same order of draws as the runner, so the same seed gives the same tasks.
        rng = task_rng(seed, index)
        worker = draw_worker_type(rng, setting.faulty_share, setting.fault_mix)
        requester = draw_requester_type(rng, setting.free_rider_share)
        steps = plan_task(
            mechanism, worker, requester, setting.rates, rng,
            setting.challenge_reward, setting.challenge_cost,
        )
        paid = outcome_of(steps) == "paid"

        if is_faulty(worker):
            faulty += 1
            if worker != "no_show":
                faulty_submitted += 1
            if paid:
                faulty_paid += 1
        else:
            honest += 1
            if paid:
                honest_paid += 1
    return Counts(n_tasks, honest, honest_paid, faulty, faulty_submitted, faulty_paid)


# --- Mechanism B and the break-even value (E3) --------------------------------
# Money is in USD. A gas cost in USD is gas × gas price in wei × ETH/USD / 10**18.


def challenge_threshold(bond_bps: float, challenge_cost_usd: float) -> float:
    """The task value above which a challenge pays in B, for the basic challenger.

    An upheld challenge wins the worker's bond, value × bond_bps / 10,000, and
    agents.challenger_challenges() needs that to be larger than the cost. So a challenge
    pays above cost × 10,000 / bond_bps; at exactly this value nobody challenges. With
    no bond a challenge never pays. The contract rounds the bond down to whole token
    units, which this ignores. The bond-aware challenger has its own rule, see
    bond_aware_reward().
    """
    if bond_bps < 0 or challenge_cost_usd < 0:
        raise ValueError("bond_bps and challenge_cost_usd must not be negative")
    if bond_bps == 0:
        return math.inf
    return challenge_cost_usd * 10_000 / bond_bps


def challenge_share(setting: Setting) -> float:
    """B: the share of tasks that are challenged, where challenge + resolve replace finalize.

    When challenges pay, the challenger disputes the wrong work its judge fails,
    f (1 - q)(1 - a), and the correct work its judge fails, (1 - f) b. Absent workers
    submit nothing to dispute. Used for B's expected gas per task.
    """
    if not setting.challenge_pays:
        return 0.0
    a, b = setting.rates.far, setting.rates.frr
    f = setting.faulty_share
    q = dict(setting.fault_mix).get("no_show", 0.0)
    return f * (1 - q) * (1 - a) + (1 - f) * b


def _avoided_per_task(mechanism: str, setting: Setting) -> float:
    """How many wrong settlements per task mechanism C or B avoids, compared with A.

    Wrongful payments per task are f × the all-faulty rate (SRS FR-11), honest losses
    per task are (1 - f) × the honest-loss rate. Each costs one task value.
    """
    base, other = expected("A", setting), expected(mechanism, setting)
    wrongful = base.wrongful_per_task - other.wrongful_per_task
    honest = (1 - setting.faulty_share) * (base.honest_loss - other.honest_loss)
    return wrongful + honest


def break_even_value(mechanism: str, setting: Setting, extra_cost_usd: float, fee_usd: float = 0.0) -> float:
    """The task value above which mechanism C or B beats A.

    Per task, X costs extra_cost_usd more than A in gas (the difference in mean gas per
    task × the USD price of gas; on L2 also the difference in L1 data fees), plus C's
    fee. In return it avoids some value settled the wrong way, _avoided_per_task() × the
    task value v. X beats A when v × avoided > cost, so above v* = cost / avoided.

    - C's fee is fee_usd × (1 - f q), because an absent worker's task gets its fee back
      (reclaim, docs/DESIGN.md). B has no fee.
    - If X avoids nothing (avoided <= 0), it never beats A: math.inf. That includes a
      tie, where X and A come out equal at every value.
    - A cost of 0 with avoided > 0 gives 0: X beats A at every value.
    - B: the setting's challenge_pays fixes the regime, so this is one regime's curve.
      But the regime depends on v itself (challenge_threshold() gives v_c): B with
      nobody challenging beats A on (v*, v_c], B with challenges on (max(v*, v_c), inf).
      b_beats_a() applies that switch at one value.
    """
    if mechanism not in ("C", "B"):
        raise ValueError("break_even_value compares C or B with A")
    if fee_usd < 0:
        raise ValueError("fee_usd must not be negative")
    if mechanism == "B" and fee_usd != 0:
        raise ValueError("B has no fee")
    q = dict(setting.fault_mix).get("no_show", 0.0)
    cost = extra_cost_usd + fee_usd * (1 - setting.faulty_share * q)
    if cost < 0:
        # Every measured gas so far has C and B costing more than A. A cheaper X would
        # beat A everywhere or below some value, which a single v* cannot describe.
        raise ValueError("X costs less than A, and break_even_value assumes it costs more")
    avoided = _avoided_per_task(mechanism, setting)
    if avoided <= 0:
        return math.inf
    return cost / avoided


def b_beats_a(
    value_usd: float,
    setting: Setting,
    bond_bps: float,
    challenge_cost_usd: float,
    extra_cost_none_usd: float,
    extra_cost_pays_usd: float,
) -> bool:
    """Does B beat A at this task value, for the basic challenger?

    The bond, and with it the regime, depends on the value: challenges pay only above
    challenge_threshold(). Each regime has its own extra gas cost over A, because on
    challenged tasks challenge + resolve replace finalize. The setting's own challenge
    reward and cost are replaced by the ones that follow from this value.
    """
    if value_usd < 0 or bond_bps < 0 or challenge_cost_usd < 0:
        raise ValueError("value_usd, bond_bps and challenge_cost_usd must not be negative")
    bond = value_usd * bond_bps / 10_000
    # Setting.challenge_pays then decides the regime the same way the challenger does.
    regime = replace(setting, challenge_reward=bond, challenge_cost=challenge_cost_usd)
    extra = extra_cost_pays_usd if regime.challenge_pays else extra_cost_none_usd
    return value_usd * _avoided_per_task("B", regime) > extra


def bond_aware_reward(bond_usd: float, setting: Setting) -> float:
    """B: what a challenger that weighs its own bond expects to gain from a challenge.

    It wins the worker's bond when the arbiter upholds the challenge and loses its own,
    equal bond when not (docs/DESIGN.md). So it expects (2P - 1) × bond, where P is its
    chance of being right about work its judge fails:

        s = f (1 - q) / (1 - f q)                 share of submitted work that is wrong
        P = s (1 - a) / (s (1 - a) + (1 - s) b)   wrong, given that its judge failed it

    The runner passes this as challenge_reward, so agents.challenger_challenges()
    challenges when (2P - 1) × value × bond_bps / 10,000 > cost; challenge_threshold()
    is for the basic challenger only. Assumption, to state in the paper: the challenger
    knows f, q and its judge's error rates. The result is 0 when nothing is submitted or
    the judge never fails anything, and negative when the challenger is wrong more often
    than right.
    """
    if bond_usd < 0:
        raise ValueError("bond_usd must not be negative")
    a, b = setting.rates.far, setting.rates.frr
    f = setting.faulty_share
    q = dict(setting.fault_mix).get("no_show", 0.0)
    submitted = 1 - f * q
    if submitted == 0:
        return 0.0  # every worker is absent
    s = f * (1 - q) / submitted
    flagged = s * (1 - a) + (1 - s) * b
    if flagged == 0:
        return 0.0  # the judge fails nothing, so there is nothing to challenge
    p_right = s * (1 - a) / flagged
    return (2 * p_right - 1) * bond_usd
