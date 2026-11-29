"""Compare the measured runs with the analytic model, in two ways.

    python scripts/check_model.py              # every experiment folder in results/
    python scripts/check_model.py E1 E2        # only these

1. Task by task. model.simulate() plays the same agents with the same draws and no
   chain, so for the same seed and setting its counts must equal the run's exactly.
   Any difference is a bug in the contracts, the agents or the runner.
2. Means against expected(). For every setting and mechanism, the mean over seeds of
   each rate should lie within its 95% confidence interval around model.expected().
   About 5% of correct settings fall outside by chance, so each case outside is
   checked again with simulate() over 400 other seeds: if the model's own simulation
   agrees with expected(), the case is sampling, not a bug.

It also writes runs.csv, summary.csv (agentpay.metrics) and model_check.json, the counts
printed below, into each folder.
Exit code 1 if any check finds a bug.
"""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentpay.chain import REPO
from agentpay.metrics import RATES, setting_of, write_tables
from agentpay.model import expected, simulate

RESULTS = REPO / "results"
EXTRA_SEEDS = range(1000, 1400)  # never used by an experiment


def check_folder(folder: Path) -> bool:
    runs, summary = write_tables(folder)
    meta = {}
    for path in folder.glob("*.meta.json"):
        with open(path) as f:
            m = json.load(f)
        meta[m["run_id"]] = m
    ok = True

    # 1. Task by task, through the counts of every run.
    mismatched = 0
    for row in runs.itertuples():
        m = meta[row.run_id]
        c = simulate(m["mechanism"], setting_of(m), m["seed"], m["n_tasks"])
        mine = (row.tasks, row.honest, row.honest_paid, row.faulty, row.faulty_submitted, row.faulty_paid)
        theirs = (c.tasks, c.honest, c.honest_paid, c.faulty, c.faulty_submitted, c.faulty_paid)
        if mine != theirs:
            mismatched += 1
            print(f"  MISMATCH {row.run_id}: run {mine}, simulate {theirs}")
    print(f"{folder.name}: {len(runs)} runs, {mismatched} differ from simulate()")
    ok &= mismatched == 0

    # 2. Means against expected(), with a second look at every case outside its interval.
    run_ids = runs.groupby(["mechanism", "variant", "judge_level", "price_level", "faulty_share",
                            "far", "frr", "free_rider_share", "payment_units"])["run_id"].first()
    checked = outside = sampling = 0
    for row in summary.itertuples():
        run_id = run_ids[(row.mechanism, row.variant, row.judge_level, row.price_level, row.faulty_share,
                          row.far, row.frr, row.free_rider_share, row.payment_units)]
        m = meta[run_id]
        setting = setting_of(m)
        exp = expected(m["mechanism"], setting)
        for rate in RATES:
            mean, half, n = getattr(row, f"{rate}_mean"), getattr(row, f"{rate}_ci"), getattr(row, f"{rate}_n")
            if n < 2:
                continue  # no interval: no faulty (or honest) tasks in at least n - 1 seeds
            checked += 1
            target = getattr(exp, rate)
            if abs(mean - target) <= half + 1e-12:
                continue
            outside += 1
            # Pool 400 other seeds of the model's own simulation: with about 80,000 tasks
            # its rate should be within 4 standard errors of expected() unless expected()
            # or simulate() is wrong.
            pooled = [simulate(m["mechanism"], setting, seed, m["n_tasks"]) for seed in EXTRA_SEEDS]
            part, whole = pooled_counts(pooled, rate)
            p = part / whole
            se = math.sqrt(max(target * (1 - target), 1e-12) / whole)
            agrees = abs(p - target) <= 4 * se
            sampling += agrees
            print(
                f"  outside: {run_id[:-3]} {rate}: mean {mean:.4f} ± {half:.4f} over {n} seeds, "
                f"expected {target:.4f}; simulate() over 400 other seeds {p:.4f} "
                f"({'agrees, sampling' if agrees else 'DISAGREES'})"
            )
            ok &= agrees
    share = outside / checked if checked else 0
    print(f"{folder.name}: {checked} means checked, {outside} outside their 95% interval ({share:.1%}), "
          f"{sampling} of them confirmed as sampling by simulate()")
    # Kept next to the runs, so make_figures.py can put these counts into the paper.
    summary_counts = {"runs": len(runs), "runs_differing_from_simulate": mismatched,
                      "means_checked": checked, "means_outside_ci": outside, "confirmed_sampling": sampling}
    with open(folder / "model_check.json", "w") as f:
        json.dump(summary_counts, f, indent=2)
        f.write("\n")
    return ok


def pooled_counts(counts: list, rate: str) -> tuple:
    """(numerator, denominator) of a rate summed over several runs."""
    if rate == "honest_loss":
        return sum(c.honest - c.honest_paid for c in counts), sum(c.honest for c in counts)
    if rate == "wpr_all_faulty":
        return sum(c.faulty_paid for c in counts), sum(c.faulty for c in counts)
    if rate == "wpr_submitted":
        return sum(c.faulty_paid for c in counts), sum(c.faulty_submitted for c in counts)
    return sum(c.faulty_paid for c in counts), sum(c.tasks for c in counts)


def main():
    names = sys.argv[1:] or sorted(p.name for p in RESULTS.iterdir() if p.is_dir() and any(p.glob("*.meta.json")))
    ok = True
    for name in names:
        ok &= check_folder(RESULTS / name)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
