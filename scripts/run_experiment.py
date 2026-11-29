"""Run the runs of one experiment, several at a time, each on its own fresh Anvil.

    python scripts/run_experiment.py --experiment E1 --workers 4
    python scripts/run_experiment.py --experiment smoke          # a small grid, about a minute
    python scripts/run_experiment.py --experiment E1 --dry-run   # list the runs, run nothing

Runs whose meta file already exists are skipped, so an interrupted experiment carries
on where it stopped. Results go to results/<experiment>/. The experiments are defined in
runs_for() below; docs/RUNNER.md explains every choice.

Mechanism B's challenger acts only if the reward (the worker's bond, in USD) is larger
than its cost (the gas of one challenge transaction, priced with data/gas_prices.json).
E1 and E2 price that gas at the L2 gas price; E3 runs B at both the L1 and the L2 price.
"""

import argparse
import json
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentpay.agents import JudgeRates, Step
from agentpay.chain import REPO, Chain, free_port, local_anvil
from agentpay.model import Setting
from agentpay.runner import BOND_BPS, PAYMENT, deploy, play_task, run, run_name, sha256_file

SHARES = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5)  # faulty shares in E1, free-rider shares in E2
SYNTHETIC = {"j0": JudgeRates(0.0, 0.0), "j10": JudgeRates(0.10, 0.10), "j25": JudgeRates(0.25, 0.25)}
E3_PAYMENTS = (10**3, 10**4, 10**5, 10**6, 10**7, 10**8)  # units: US$0.001 to US$100
DEFAULT_SEEDS = {"E1": "0-9", "E2": "0-9", "E3": "0-4", "smoke": "0-1"}
JUDGE_RATES = REPO / "data" / "judge_rates.json"
GAS_PRICES = REPO / "data" / "gas_prices.json"


def measured_judge() -> JudgeRates:
    """The measured judge level of E1, from the LLM calibration (never the stub or llama files)."""
    with open(JUDGE_RATES) as f:
        rates = json.load(f)
    return JudgeRates(far=rates["far_mixed"], frr=rates["frr"])


def measure_challenge_gas() -> int:
    """Gas of one challenge transaction, measured on a fresh Anvil with the runner's setup."""
    with local_anvil(free_port()) as url:
        chain = Chain(url)
        _, escrow, _ = deploy(chain, "B", PAYMENT)
        steps = [
            Step("requester", "createTask"),
            Step("worker", "acceptTask"),
            Step("worker", "submitResult", ("correct",)),
            Step("challenger", "challenge"),
        ]
        return play_task(chain, escrow, steps, PAYMENT, {"correct": "x"})["gas"]["challenger"]


def load_prices() -> dict:
    if not GAS_PRICES.exists():
        sys.exit(f"{GAS_PRICES} is missing: run python scripts/fetch_gas_prices.py first")
    with open(GAS_PRICES) as f:
        return json.load(f)


def usd(gas: int, price_wei: int, eth_usd: float) -> float:
    return gas * price_wei * eth_usd / 1e18


def bond_usd(payment: int) -> float:
    # The contract's bond, payment * bondBps / 10000 rounded down, in units of US$0.000001.
    return payment * BOND_BPS // 10_000 / 1e6


def runs_for(experiment: str, seeds: list, n_tasks: int) -> list:
    """Every run of one experiment, as keyword arguments for runner.run()."""
    runs = []

    def add(mechanism, setting, seed, variant="", payment=PAYMENT, notes=None):
        runs.append(dict(
            mechanism=mechanism, setting=setting, seed=seed, n_tasks=n_tasks, payment=payment,
            experiment=experiment, variant=variant, notes=notes or {},
        ))

    if experiment == "smoke":
        # A pipeline check, not a result: B's challenger is given a cost of 0.
        for f in (0.0, 0.2, 0.5):
            for seed in seeds:
                rates = SYNTHETIC["j10"]
                add("A", Setting(f, rates, free_rider_share=0.2), seed)
                add("C", Setting(f, rates), seed)
                add("B", Setting(f, rates, challenge_reward=bond_usd(PAYMENT)), seed, "pays")
                add("B", Setting(f, JudgeRates(0, 0)), seed, "none")
        return runs

    prices = load_prices()
    eth_usd = prices["eth_usd"]["price"]
    challenge_gas = measure_challenge_gas()
    cost = {level: usd(challenge_gas, prices[level]["gas_price_wei"], eth_usd) for level in ("l1", "l2")}
    economics = {
        "challenge_gas": challenge_gas,
        "gas_prices_file": "data/gas_prices.json",
        "gas_prices_sha256": sha256_file(GAS_PRICES),
        "challenge_cost_usd_l1": cost["l1"],
        "challenge_cost_usd_l2": cost["l2"],
    }

    def b_pays(setting_args, payment=PAYMENT):
        """B with the challenger's cost at the L2 price. Stops if a challenge would not pay."""
        reward = bond_usd(payment)
        if reward <= cost["l2"]:
            sys.exit(f"at the L2 price a challenge costs {cost['l2']} USD, not less than the bond {reward}")
        return Setting(**setting_args, challenge_reward=reward, challenge_cost=cost["l2"])

    if experiment == "E1":
        levels = dict(SYNTHETIC, measured=measured_judge())
        for f in SHARES:
            for seed in seeds:
                for level, rates in levels.items():
                    notes = dict(economics, judge_level=level, price_level="l2")
                    add("A", Setting(f, rates), seed, notes=notes)
                    add("C", Setting(f, rates), seed, notes=notes)
                    add("B", b_pays(dict(faulty_share=f, rates=rates)), seed, "pays", notes=notes)
                # B with nobody challenging. The judge is never asked, so one run per
                # share and seed serves every judge level; its rates are recorded as 0.
                notes = dict(economics, judge_level="none", price_level="none")
                add("B", Setting(f, JudgeRates(0, 0)), seed, "none", notes=notes)
    elif experiment == "E2":
        rates = SYNTHETIC["j10"]
        notes = dict(economics, judge_level="j10", price_level="l2")
        for r in SHARES:
            for seed in seeds:
                add("A", Setting(0.2, rates, free_rider_share=r), seed, notes=notes)
                add("C", Setting(0.2, rates, free_rider_share=r), seed, notes=notes)
                add("B", b_pays(dict(faulty_share=0.2, rates=rates, free_rider_share=r)), seed, "pays", notes=notes)
    elif experiment == "E3":
        rates = SYNTHETIC["j10"]
        for payment in E3_PAYMENTS:
            for seed in seeds:
                # Gas in A and C does not depend on the gas price, so one run serves both
                # prices; B's challenger decides differently at each price, so B runs twice.
                notes = dict(economics, judge_level="j10", price_level="any")
                add("A", Setting(0.2, rates), seed, payment=payment, notes=notes)
                add("C", Setting(0.2, rates), seed, payment=payment, notes=notes)
                for level in ("l1", "l2"):
                    setting = Setting(0.2, rates, challenge_reward=bond_usd(payment), challenge_cost=cost[level])
                    notes = dict(economics, judge_level="j10", price_level=level)
                    add("B", setting, seed, level, payment=payment, notes=notes)
    else:
        sys.exit(f"unknown experiment {experiment!r}")
    return runs


def parse_seeds(text: str) -> list:
    """'0-9' or '0,3,5'."""
    if "-" in text:
        low, high = text.split("-")
        return list(range(int(low), int(high) + 1))
    return [int(s) for s in text.split(",")]


def one_run(spec: dict, out_dir: str) -> tuple:
    start = time.monotonic()
    path = run(**spec, out_dir=out_dir, port=free_port())
    return path.name, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--experiment", required=True, choices=["E1", "E2", "E3", "smoke"])
    parser.add_argument("--seeds", help="for example 0-9 or 0,1,2 (default: 0-9, E3 0-4, smoke 0-1)")
    parser.add_argument("--tasks", type=int, help="tasks per run (default 200, smoke 20)")
    parser.add_argument("--workers", type=int, default=4, help="runs at the same time, one Anvil each")
    parser.add_argument("--out", default=str(REPO / "results"), help="results folder")
    parser.add_argument("--dry-run", action="store_true", help="list the runs and stop")
    args = parser.parse_args()

    seeds = parse_seeds(args.seeds or DEFAULT_SEEDS[args.experiment])
    n_tasks = args.tasks or (20 if args.experiment == "smoke" else 200)
    out_dir = Path(args.out) / args.experiment
    runs = runs_for(args.experiment, seeds, n_tasks)

    def done(spec):
        name = run_name(spec["mechanism"], spec["variant"], spec["setting"], spec["payment"], spec["seed"])
        return (out_dir / f"{name}.meta.json").exists()

    todo = [spec for spec in runs if not done(spec)]
    print(f"{args.experiment}: {len(runs)} runs of {n_tasks} tasks, {len(runs) - len(todo)} already done, {len(todo)} to run")
    if args.dry_run:
        for spec in todo:
            print(" ", run_name(spec["mechanism"], spec["variant"], spec["setting"], spec["payment"], spec["seed"]))
        return

    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(one_run, spec, str(out_dir)) for spec in todo]
        finished = 0
        pending = set(futures)
        while pending:
            complete, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in complete:
                if future.exception() is not None:
                    # A revert or a disagreement with the plan is a bug: stop everything.
                    for other in pending:
                        other.cancel()
                    print(f"run failed: {future.exception()}", file=sys.stderr)
                    sys.exit(1)
                finished += 1
                name, seconds = future.result()
                elapsed = time.monotonic() - start
                print(f"[{finished}/{len(todo)}] {name} {seconds:.1f}s, {elapsed / 60:.1f} min so far", flush=True)
    print(f"done in {(time.monotonic() - start) / 60:.1f} min")


if __name__ == "__main__":
    main()
