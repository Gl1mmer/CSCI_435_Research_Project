"""Metrics: from the runner's files to rates, gas and blocks with confidence intervals.

Two steps, both written next to the runs in results/<experiment>/:

    runs.csv     one row per run: its parameters, counts, rates and mean gas
    summary.csv  one row per setting and mechanism: the mean over seeds of every metric,
                 its 95% confidence interval and the number of seeds behind it

The rates are those of model.Counts (SRS FR-11 and model.py):
    honest_loss        unpaid honest tasks / honest tasks
    wpr_all_faulty     paid faulty tasks / all faulty tasks (the headline rate)
    wpr_submitted      paid faulty tasks / faulty tasks that submitted something
    wrongful_per_task  paid faulty tasks / all tasks
A rate over zero tasks, for example any wrongful-payment rate at faulty share 0, is NaN.
NaN seeds are left out of a mean, never counted as 0.

Every task is settled in every run, so gas per settled task is the mean gas per task.
"""

import gzip
import json
import math
from pathlib import Path

import pandas as pd

from agentpay.agents import JudgeRates
from agentpay.model import Counts, Setting

RATES = ("honest_loss", "wpr_all_faulty", "wpr_submitted", "wrongful_per_task")
GAS = ("gas_total", "gas_requester", "gas_worker", "gas_verifier", "gas_challenger", "gas_arbiter")
METRICS = RATES + GAS + ("blocks_to_finality", "n_tx")

# Columns that together name one setting and mechanism; the seed is what varies inside.
KEYS = [
    "experiment", "mechanism", "variant", "judge_level", "price_level", "faulty_share",
    "far", "frr", "free_rider_share", "payment_units", "challenge_pays",
]

# t(0.975, df) for df = number of seeds - 1, from a standard t table. 10 seeds give 2.262.
T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
         10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 19: 2.093, 29: 2.045}


def setting_of(meta: dict) -> Setting:
    """The model.Setting a run was made with, rebuilt from its meta file."""
    return Setting(
        faulty_share=meta["faulty_share"],
        rates=JudgeRates(meta["far"], meta["frr"]),
        free_rider_share=meta["free_rider_share"],
        fault_mix=tuple(tuple(pair) for pair in meta["fault_mix"]),
        challenge_reward=meta["challenge_reward_usd"],
        challenge_cost=meta["challenge_cost_usd"],
    )


def counts_of(rows: pd.DataFrame) -> Counts:
    honest, faulty = rows[rows["faulty"] == 0], rows[rows["faulty"] == 1]
    return Counts(
        tasks=len(rows),
        honest=len(honest),
        honest_paid=int(honest["paid"].sum()),
        faulty=len(faulty),
        faulty_submitted=int(faulty["submitted"].sum()),
        faulty_paid=int(faulty["paid"].sum()),
    )


def run_table(folder) -> pd.DataFrame:
    """One row per finished run in a results folder (a run is finished when its meta file exists)."""
    records = []
    for meta_path in sorted(Path(folder).glob("*.meta.json")):
        with open(meta_path) as f:
            meta = json.load(f)
        with gzip.open(meta_path.parent / f"{meta['run_id']}.csv.gz", "rt") as f:
            rows = pd.read_csv(f)
        counts = counts_of(rows)
        record = {
            "run_id": meta["run_id"],
            "experiment": meta["experiment"],
            "mechanism": meta["mechanism"],
            "variant": meta["variant"],
            "judge_level": meta["notes"].get("judge_level", ""),
            "price_level": meta["notes"].get("price_level", ""),
            "faulty_share": meta["faulty_share"],
            "far": meta["far"],
            "frr": meta["frr"],
            "free_rider_share": meta["free_rider_share"],
            "payment_units": meta["payment_units"],
            "challenge_pays": meta["challenge_pays"],
            "challenge_reward_usd": meta["challenge_reward_usd"],
            "challenge_cost_usd": meta["challenge_cost_usd"],
            "seed": meta["seed"],
            "tasks": counts.tasks,
            "honest": counts.honest,
            "honest_paid": counts.honest_paid,
            "faulty": counts.faulty,
            "faulty_submitted": counts.faulty_submitted,
            "faulty_paid": counts.faulty_paid,
            "challenged": int((rows["gas_challenger"] > 0).sum()),
        }
        record.update({rate: getattr(counts, rate) for rate in RATES})
        record.update({col: rows[col].mean() for col in GAS + ("blocks_to_finality", "n_tx")})
        records.append(record)
    return pd.DataFrame(records)


def mean_ci(values: pd.Series) -> tuple:
    """(mean, half-width of the 95% t interval, number of non-NaN values)."""
    values = values.dropna()
    n = len(values)
    if n == 0:
        return math.nan, math.nan, 0
    if n == 1:
        return values.iloc[0], math.nan, 1
    half = T_975[n - 1] * values.std(ddof=1) / math.sqrt(n)
    return values.mean(), half, n


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    """Mean, CI half-width and n over seeds, for every metric, per setting and mechanism."""
    records = []
    for key, group in runs.groupby(KEYS, sort=True, dropna=False):
        record = dict(zip(KEYS, key))
        record["seeds"] = len(group)
        for metric in METRICS:
            mean, half, n = mean_ci(group[metric])
            record[f"{metric}_mean"] = mean
            record[f"{metric}_ci"] = half
            record[f"{metric}_n"] = n
        records.append(record)
    return pd.DataFrame(records)


def write_tables(folder) -> tuple:
    """Write runs.csv and summary.csv into a results folder. Returns both tables."""
    folder = Path(folder)
    runs = run_table(folder)
    summary = summarize(runs)
    runs.to_csv(folder / "runs.csv", index=False, lineterminator="\n")
    summary.to_csv(folder / "summary.csv", index=False, lineterminator="\n")
    return runs, summary
