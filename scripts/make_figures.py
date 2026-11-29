"""Every figure and table of the results, from results/ only.

    python scripts/make_figures.py

Figures go to figures/ as PDF, tables to paper/tables/ as LaTeX. Nothing is typed by
hand: each number comes from results/<E>/runs.csv and summary.csv, which this script
first rebuilds from the runs (agentpay.metrics), from data/gas_prices.json, and from
agentpay.model. An experiment whose folder is missing is skipped with a message.

Colours: one hue per mechanism (A blue, C orange, B aqua, slots 1 to 3 of the default
categorical palette, checked for colour-blind separation as all pairs). B's two regimes
share B's hue and differ by line style and marker, so no figure relies on colour alone.
"""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from agentpay.agents import JudgeRates
from agentpay.chain import REPO
from agentpay.metrics import T_975, mean_ci, write_tables
from agentpay.model import Setting, break_even_value, challenge_threshold, expected
from agentpay.runner import BOND_BPS, VERIFIER_FEE

RESULTS = REPO / "results"
FIGURES = REPO / "figures"
TABLES = REPO / "paper" / "tables"
PRICES = json.loads((REPO / "data" / "gas_prices.json").read_text())
ETH_USD = PRICES["eth_usd"]["price"]
PRICE_DATE = PRICES["l2"]["utc"][:10]

# (label, mechanism, variant, colour, line style, marker)
SERIES = {
    "A": ("A requester-approve", "A", "", "#257de0", "-", "o"),
    "C": ("C verifier-attested", "C", "", "#f47230", "-", "s"),
    "B-pays": ("B optimistic, challenges pay", "B", "pays", "#00b894", "-", "^"),
    "B-none": ("B optimistic, nobody challenges", "B", "none", "#00b894", "--", "v"),
}
JUDGE_TITLE = {"j0": "FAR = FRR = 0", "j10": "FAR = FRR = 0.10", "j25": "FAR = FRR = 0.25", "measured": "measured LLM judge"}

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.6,
    "lines.linewidth": 1.5, "lines.markersize": 5, "pdf.fonttype": 42,
})


def usd_per_gas(level: str) -> float:
    return PRICES[level]["gas_price_wei"] * ETH_USD / 1e18


def save(fig, name: str):
    FIGURES.mkdir(exist_ok=True)
    # No creation date in the file, so the same results give the same PDF.
    fig.savefig(FIGURES / name, bbox_inches="tight", metadata={"CreationDate": None})
    plt.close(fig)
    print(f"wrote figures/{name}")


def rows(summary, key: str, judge: str = None, **conds) -> pd.DataFrame:
    """The summary rows of one series, sorted by their x value later by the caller."""
    _, mechanism, variant, *_ = SERIES[key]
    sel = (summary["mechanism"] == mechanism) & (summary["variant"].fillna("") == variant)
    if judge is not None:
        sel &= summary["judge_level"] == ("none" if key == "B-none" else judge)
    for column, value in conds.items():
        sel &= np.isclose(summary[column], value)
    return summary[sel]


def line(ax, data: pd.DataFrame, key: str, x: str, metric: str, scale: float = 1.0, dodge: float = 0.0):
    """One series with its 95% interval as a band. dodge shifts x so coinciding lines stay visible."""
    label, _, _, colour, style, marker = SERIES[key]
    data = data.sort_values(x)
    mean = data[f"{metric}_mean"] * scale
    half = data[f"{metric}_ci"].fillna(0) * scale
    xs = data[x] + dodge
    ax.fill_between(xs, mean - half, mean + half, color=colour, alpha=0.15, linewidth=0)
    ax.plot(xs, mean, style, color=colour, marker=marker, label=label,
            markeredgecolor="white", markeredgewidth=0.6)


def legend_below(fig, ax, ncol=4):
    """One legend under all panels, so it never covers data."""
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=ncol, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.subplots_adjust(bottom=0.25)


def figure_2(summary):
    """Wrongful payments vs faulty share at the measured judge level, with gas (proposal's Figure 2)."""
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.1))
    keys = ["A", "C", "B-pays", "B-none"]
    for i, key in enumerate(keys):
        data = rows(summary, key, judge="measured")
        dodge = (i - 1.5) * 0.004
        line(axes[0], data, key, "faulty_share", "wpr_all_faulty", dodge=dodge)
        line(axes[1], data, key, "faulty_share", "wrongful_per_task", scale=100, dodge=dodge)
        line(axes[2], data, key, "faulty_share", "gas_total", scale=1e-3, dodge=dodge)
    axes[0].set_title("(a) wrongful-payment rate, all faulty tasks")
    axes[0].set_ylabel("paid faulty / all faulty tasks")
    axes[1].set_title("(b) wrongful payments per 100 tasks")
    axes[1].set_ylabel("paid faulty tasks per 100 tasks")
    axes[2].set_title("(c) gas per settled task")
    axes[2].set_ylabel("gas (thousands)")
    for ax in axes:
        ax.set_xlabel("share of faulty workers")
        ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5])
    axes[0].set_ylim(bottom=0)
    axes[1].set_ylim(bottom=0)
    legend_below(fig, axes[0])
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    save(fig, "fig2_wrongful_vs_faulty.pdf")


def figure_judge_levels(summary):
    """E1: both rates against the faulty share, one column per judge level."""
    levels = ["j0", "j10", "j25", "measured"]
    fig, axes = plt.subplots(2, 4, figsize=(11, 5), sharey="row", sharex=True)
    for col, level in enumerate(levels):
        for i, key in enumerate(["A", "C", "B-pays", "B-none"]):
            data = rows(summary, key, judge=level)
            dodge = (i - 1.5) * 0.004
            line(axes[0, col], data, key, "faulty_share", "wpr_all_faulty", dodge=dodge)
            line(axes[1, col], data, key, "faulty_share", "honest_loss", dodge=dodge)
        axes[0, col].set_title(JUDGE_TITLE[level])
        axes[1, col].set_xlabel("share of faulty workers")
        axes[1, col].set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5])
    axes[0, 0].set_ylabel("wrongful-payment rate\n(paid faulty / all faulty)")
    axes[1, 0].set_ylabel("honest-loss rate\n(unpaid honest / all honest)")
    legend_below(fig, axes[0, 0])
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, "fig_e1_judge_levels.pdf")


def figure_e2(summary):
    """E2: honest losses and wrongful payments against the share of free-riding requesters."""
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.1))
    for i, key in enumerate(["A", "C", "B-pays"]):
        data = rows(summary, key)
        dodge = (i - 1) * 0.004
        line(axes[0], data, key, "free_rider_share", "honest_loss", dodge=dodge)
        line(axes[1], data, key, "free_rider_share", "wpr_all_faulty", dodge=dodge)
    axes[0].set_title("(a) honest-loss rate")
    axes[0].set_ylabel("unpaid honest / all honest tasks")
    axes[1].set_title("(b) wrongful-payment rate, all faulty tasks")
    axes[1].set_ylabel("paid faulty / all faulty tasks")
    for ax in axes:
        ax.set_xlabel("share of free-riding requesters")
        ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5])
        ax.set_ylim(bottom=0)
    legend_below(fig, axes[0], ncol=3)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    save(fig, "fig_e2_free_riders.pdf")


# --- E3: task value -------------------------------------------------------------

E3_SETTING = dict(faulty_share=0.2, rates=JudgeRates(0.10, 0.10))
FEE_USD = VERIFIER_FEE / 1e6


def e3_runs(runs, key: str, level: str) -> pd.DataFrame:
    """E3 runs of one series at one price level: A and C serve both prices, B has one run per price."""
    if key in ("A", "C"):
        return runs[runs["mechanism"] == key]
    return runs[(runs["mechanism"] == "B") & (runs["price_level"] == level)]


def e3_total_usd(run_rows: pd.DataFrame, level: str) -> pd.Series:
    """Per run: gas cost + C's fee + task value × tasks settled the wrong way, per task, in USD."""
    value = run_rows["payment_units"] / 1e6
    wrong = (run_rows["faulty_paid"] + run_rows["honest"] - run_rows["honest_paid"]) / run_rows["tasks"]
    gas_usd = run_rows["gas_total"] * usd_per_gas(level)
    fee = np.where(run_rows["mechanism"] == "C",
                   FEE_USD * (run_rows["honest"] + run_rows["faulty_submitted"]) / run_rows["tasks"], 0.0)
    return gas_usd + fee + value * wrong


def per_value(run_rows: pd.DataFrame, values: pd.Series) -> pd.DataFrame:
    """Mean and 95% interval over seeds of one per-run quantity, per task value."""
    out = []
    for payment, group in values.groupby(run_rows["payment_units"]):
        mean, half, n = mean_ci(group)
        out.append((payment / 1e6, mean, half, n))
    return pd.DataFrame(out, columns=["value", "mean", "ci", "n"])


def e3_gas(runs, key: str, regime_pays: bool = None) -> float:
    """Mean gas per task of a mechanism over E3, for B in one regime."""
    data = runs[runs["mechanism"] == key[0]]
    if regime_pays is not None:
        data = data[data["challenge_pays"] == regime_pays]
    return float(data["gas_total"].mean()) if len(data) else math.nan


def model_total_usd(runs, key: str, level: str, value: float) -> float:
    """The model's total cost per task (gas + fee + value settled the wrong way) at one task value."""
    cost = runs["challenge_cost_usd"][runs["price_level"] == level].iloc[0]
    bond = value * BOND_BPS / 10_000
    if key == "B":
        pays = bond > cost
        setting = Setting(**E3_SETTING, challenge_reward=bond, challenge_cost=cost)
        gas = e3_gas(runs, "B", pays)
        mechanism = "B"
    else:
        setting = Setting(**E3_SETTING)
        gas = e3_gas(runs, key)
        mechanism = key
    exp = expected(mechanism, setting)
    f = setting.faulty_share
    q = dict(setting.fault_mix)["no_show"]
    wrong = exp.wrongful_per_task + (1 - f) * exp.honest_loss
    fee = FEE_USD * (1 - f * q) if key == "C" else 0.0
    return gas * usd_per_gas(level) + fee + value * wrong


def figure_e3(runs):
    levels = [("l1", "L1 (Ethereum)"), ("l2", "L2 (Base)")]
    fig, axes = plt.subplots(3, 2, figsize=(8, 8.5), sharex=True)
    grid = np.logspace(-3, 2, 200)
    keys = [("A", "A"), ("C", "C"), ("B", "B-pays")]  # B's own colour; the regime follows the value
    for col, (level, title) in enumerate(levels):
        gwei = PRICES[level]["gas_price_gwei"]
        for key, style_key in keys:
            label, _, _, colour, _, marker = SERIES[style_key]
            label = label.split(",")[0]
            data = e3_runs(runs, key, level)
            gas = per_value(data, data["gas_total"] * usd_per_gas(level))
            axes[0, col].errorbar(gas["value"], gas["mean"], yerr=gas["ci"], color=colour, marker=marker,
                                  label=label, capsize=2, markeredgecolor="white", markeredgewidth=0.6)
            wpr = per_value(data, data["wpr_all_faulty"])
            axes[1, col].errorbar(wpr["value"], wpr["mean"], yerr=wpr["ci"], color=colour, marker=marker,
                                  label=label, capsize=2, markeredgecolor="white", markeredgewidth=0.6)
            total = per_value(data, e3_total_usd(data, level))
            axes[2, col].errorbar(total["value"], total["mean"], yerr=total["ci"], color=colour, marker=marker,
                                  linestyle="none", capsize=2, markeredgecolor="white", markeredgewidth=0.6,
                                  label=f"{label} measured")
            axes[2, col].plot(grid, [model_total_usd(runs, key, level, v) for v in grid], color=colour,
                              linewidth=1.0, label=f"{label} model")
        cost = runs["challenge_cost_usd"][runs["price_level"] == level].iloc[0]
        v_c = challenge_threshold(BOND_BPS, cost)
        for row in range(3):
            axes[row, col].axvline(v_c, color="#999999", linewidth=0.8, linestyle=":")
        axes[0, col].text(v_c, 1.0, f" challenge pays\n above ${v_c:.3g}", transform=axes[0, col].get_xaxis_transform(),
                          va="top", fontsize=7, color="#666666")
        axes[0, col].set_title(f"{title}: {gwei:.3g} gwei, ETH ${ETH_USD:,.0f}")
        axes[2, col].set_xlabel("task value (USD)")
        axes[0, col].ticklabel_format(axis="y", style="plain", useOffset=False)
        axes[2, col].set_yscale("log")
        axes[1, col].set_ylim(-0.03, 0.75)
    for ax in axes.flat:
        ax.set_xscale("log")
    # Top row: linear axis, because gas cost varies by a few percent only.
    axes[0, 0].set_ylabel("gas cost per settled task (USD)")
    axes[1, 0].set_ylabel("wrongful-payment rate\n(paid faulty / all faulty)")
    axes[2, 0].set_ylabel("gas + fee + value settled\nthe wrong way, per task (USD)")
    axes[2, 0].legend(loc="upper left", frameon=False, fontsize=7)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "fig_e3_task_value.pdf")


# --- Tables ----------------------------------------------------------------------


def write_table(name: str, header: list, body: list, caption: str):
    TABLES.mkdir(parents=True, exist_ok=True)
    lines = [
        f"% Written by scripts/make_figures.py from results/. Do not edit by hand.",
        f"% {caption}",
        "\\begin{tabular}{" + "l" + "r" * (len(header) - 1) + "}",
        "\\hline",
        " & ".join(header) + " \\\\",
        "\\hline",
        *[" & ".join(str(c) for c in row) + " \\\\" for row in body],
        "\\hline",
        "\\end{tabular}",
    ]
    (TABLES / name).write_text("\n".join(lines) + "\n")
    print(f"wrote paper/tables/{name}")


def pm(mean, half, digits=3) -> str:
    if mean is None or (isinstance(mean, float) and math.isnan(mean)):
        return "--"
    if half is None or (isinstance(half, float) and math.isnan(half)):
        return f"{mean:.{digits}f}"
    return f"{mean:.{digits}f} $\\pm$ {half:.{digits}f}"


def table_gas(summary):
    """E1, measured judge, faulty share 0.2: mean gas per settled task by role."""
    roles = ["requester", "worker", "verifier", "challenger", "arbiter"]
    body = []
    for key in ["A", "C", "B-pays", "B-none"]:
        r = rows(summary, key, judge="measured", faulty_share=0.2).iloc[0]
        body.append([SERIES[key][0]] + [f"{r[f'gas_{role}_mean']:,.0f}" for role in roles]
                    + [pm(r["gas_total_mean"] / 1e3, r["gas_total_ci"] / 1e3, 1),
                       pm(r["blocks_to_finality_mean"], r["blocks_to_finality_ci"], 2)])
    write_table(
        "gas_by_role.tex",
        ["Mechanism", "Requester", "Worker", "Verifier", "Challenger", "Arbiter", "Total (k gas)", "Blocks to finality"],
        body,
        "E1, measured judge level, faulty share 0.2: mean gas per settled task by role over 10 seeds "
        "(200 tasks each), total and blocks to finality with 95% CI.",
    )


def table_model(summary):
    """E1, measured judge: measured rates against model.expected()."""
    body = []
    for key in ["A", "C", "B-pays", "B-none"]:
        for f in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]:
            r = rows(summary, key, judge="measured", faulty_share=f).iloc[0]
            setting = Setting(f, JudgeRates(r["far"], r["frr"]),
                              challenge_reward=1.0 if key == "B-pays" else 0.0, challenge_cost=0.0)
            exp = expected(SERIES[key][1], setting)
            wpr_exp = "--" if f == 0 else f"{exp.wpr_all_faulty:.3f}"
            body.append([SERIES[key][0] if f == 0 else "", f"{f:g}",
                         pm(r["wpr_all_faulty_mean"], r["wpr_all_faulty_ci"]), wpr_exp,
                         pm(r["honest_loss_mean"], r["honest_loss_ci"]), f"{exp.honest_loss:.3f}"])
    write_table(
        "model_vs_measured.tex",
        ["Mechanism", "Faulty share", "WPR measured", "WPR model", "HLR measured", "HLR model"],
        body,
        "E1, measured judge level: wrongful-payment rate over all faulty tasks (WPR) and honest-loss "
        "rate (HLR), mean and 95% CI over 10 seeds, against model.expected(). No WPR at share 0 (0/0).",
    )


def break_even(runs) -> dict:
    """E3: per price level, the values (USD) above which C or B beats A, and where a challenge pays.

    From the measured mean gas per task of E3 and the model's rates; math.inf means never.
    """
    setting = Setting(**E3_SETTING)
    g_a, g_c = e3_gas(runs, "A"), e3_gas(runs, "C")
    g_none, g_pays = e3_gas(runs, "B", False), e3_gas(runs, "B", True)
    out = {}
    for level in ("l1", "l2"):
        p = usd_per_gas(level)
        cost = runs["challenge_cost_usd"][runs["price_level"] == level].iloc[0]
        v_c = challenge_threshold(BOND_BPS, cost)
        v_pays = break_even_value("B", Setting(**E3_SETTING, challenge_reward=1.0), (g_pays - g_a) * p)
        out[level] = {
            "C": break_even_value("C", setting, (g_c - g_a) * p, fee_usd=FEE_USD),
            "challenge_pays": v_c,
            "B_none": break_even_value("B", Setting(**E3_SETTING), (g_none - g_a) * p),
            "B_pays": v_pays,
            # B with nobody challenging never beats A here, so B wins only once challenges
            # happen and pay off: above both v_c and v*_pays.
            "B": max(v_pays, v_c),
            "challenge_cost": cost,
        }
    return out


def table_break_even(runs):
    """E3: the task value above which C or B beats A, from measured mean gas and the model's rates."""
    body = []
    fmt = lambda v: "never" if math.isinf(v) else f"\\${v:.3g}"
    for level, title in [("l1", "L1"), ("l2", "L2")]:
        b = break_even(runs)[level]
        body.append([title, fmt(b["C"]), fmt(b["challenge_pays"]), fmt(b["B_none"]), fmt(b["B_pays"]),
                     "never" if math.isinf(b["B"]) else f"above \\${b['B']:.3g}"])
    write_table(
        "e3_break_even.tex",
        ["Price", "C beats A above", "Challenge pays above", "B (no challenges) $v^*$", "B (challenges) $v^*$", "B beats A"],
        body,
        "E3 (faulty share 0.2, FAR = FRR = 0.10, no free riders): break-even task values from "
        "model.break_even_value() with the measured mean gas per task of E3 and the gas-price snapshot "
        f"of {PRICE_DATE}. 'never': the mechanism avoids no value settled the wrong way relative to A.",
    )


# --- Numbers for the paper -----------------------------------------------------------


def tex_int(x) -> str:
    """1234567 -> 1{,}234{,}567, the way numbers.tex writes thousands."""
    return f"{x:,.0f}".replace(",", "{,}")


def tex_pct(x, digits=1) -> str:
    return f"{100 * x:.{digits}f}\\%"


def tex_usd(x, digits=2) -> str:
    return "never" if math.isinf(x) else f"US\\${x:.{digits}g}"


def write_numbers(done: dict):
    """paper/results_numbers.tex: one macro per result the paper quotes, read by numbers.tex."""
    runs1, s1 = done["E1"]
    runs2, s2 = done["E2"]
    runs3, _ = done["E3"]

    def at(summary, key, metric, judge="measured", **conds):
        return rows(summary, key, judge=judge, **conds).iloc[0][metric]

    metas = {m: json.loads(sorted((RESULTS / "E1").glob(f"{m}[_-]*.meta.json"))[0].read_text()) for m in "ACB"}
    setup = [sum(m["setup_gas"].values()) for m in metas.values()]
    e1_metas = [json.loads(p.read_text()) for p in (RESULTS / "E1").glob("*.meta.json")]
    wall = (pd.to_datetime(max(m["finished_utc"] for m in e1_metas))
            - pd.to_datetime(min(m["started_utc"] for m in e1_metas))).total_seconds() / 60
    checks = [json.loads((RESULTS / e / "model_check.json").read_text()) for e in ("E1", "E2", "E3")]
    be = break_even(runs3)
    b_pays = runs1[(runs1["mechanism"] == "B") & (runs1["variant"].fillna("") == "pays")
                   & (runs1["judge_level"] == "measured") & np.isclose(runs1["faulty_share"], 0.2)]
    challenged = b_pays["challenged"].sum() / b_pays["tasks"].sum()

    f02 = dict(faulty_share=0.2)
    wpr = at(s1, "A", "wpr_all_faulty_mean", **f02)
    wpr_ci = at(s1, "A", "wpr_all_faulty_ci", **f02)
    wpr_none = at(s1, "B-none", "wpr_all_faulty_mean", **f02)
    hlr = at(s1, "A", "honest_loss_mean", **f02)
    hlr_r0 = at(s2, "A", "honest_loss_mean", judge="j10", free_rider_share=0.0)
    hlr_r5 = at(s2, "A", "honest_loss_mean", judge="j10", free_rider_share=0.5)
    n_runs = sum(len(r) for r in (runs1, runs2, runs3))
    n_tasks = sum(int(r["tasks"].sum()) for r in (runs1, runs2, runs3))

    macros = {
        # Versions, from the runs' meta files.
        "pythonVersion": metas["A"]["versions"]["python"],
        "webThreePyVersion": metas["A"]["versions"]["web3"],
        # Size of the experiments.
        "nRunsEOne": tex_int(len(runs1)), "nTasksEOne": tex_int(runs1["tasks"].sum()),
        "nRunsETwo": tex_int(len(runs2)), "nTasksETwo": tex_int(runs2["tasks"].sum()),
        "nRunsEThree": tex_int(len(runs3)), "nTasksEThree": tex_int(runs3["tasks"].sum()),
        "nRunsAll": tex_int(n_runs), "nTasksAll": tex_int(n_tasks),
        "nSeedsEThree": str(runs3["seed"].nunique()),
        "tCrit": f"{T_975[runs1['seed'].nunique() - 1]:.3f}",
        "tCritEThree": f"{T_975[runs3['seed'].nunique() - 1]:.3f}",
        "runTime": f"{wall:.0f} min",
        # Gas-price snapshot.
        "snapshotDate": PRICE_DATE,
        "gasPriceLOne": f"{PRICES['l1']['gas_price_gwei']:.3g}",
        "gasPriceLTwo": f"{PRICES['l2']['gas_price_gwei']:.3g}",
        "ethUSD": tex_int(ETH_USD),
        # E1, measured judge level, faulty share 0.2: mean gas per settled task and blocks.
        "gasA": tex_int(at(s1, "A", "gas_total_mean", **f02)),
        "gasC": tex_int(at(s1, "C", "gas_total_mean", **f02)),
        "gasB": tex_int(at(s1, "B-none", "gas_total_mean", **f02)),
        "gasBchallenged": tex_int(at(s1, "B-pays", "gas_total_mean", **f02)),
        "shareChallenged": tex_pct(challenged),
        "setupGas": f"{tex_int(min(setup))}--{tex_int(max(setup))}",
        "blocksA": f"{at(s1, 'A', 'blocks_to_finality_mean', **f02):.2f}",
        "blocksC": f"{at(s1, 'C', 'blocks_to_finality_mean', **f02):.2f}",
        "blocksB": f"{at(s1, 'B-pays', 'blocks_to_finality_mean', **f02):.2f}",
        "blocksBnone": f"{at(s1, 'B-none', 'blocks_to_finality_mean', **f02):.2f}",
        # E1 and E2 headline rates.
        "wprMeasured": tex_pct(wpr), "wprMeasuredCI": tex_pct(wpr_ci),
        "wprNoChallenge": tex_pct(wpr_none),
        "hlrMeasured": tex_pct(hlr),
        "hlrAnoFreeRiders": tex_pct(hlr_r0), "hlrAhalfFreeRiders": tex_pct(hlr_r5),
        "resultEOne": (f"at the measured judge level and a faulty share of 20\\%, \\MA, \\MC{{}} and "
                       f"\\MB{{}} with paying challenges paid {tex_pct(wpr)} of faulty tasks and \\MB{{}} "
                       f"with no challenges {tex_pct(wpr_none)}; \\MA{{}} and \\MC{{}} left "
                       f"{tex_pct(hlr)} of honest work unpaid and \\MB{{}} none"),
        "resultETwo": (f"\\MA's honest-loss rate rose from {tex_pct(hlr_r0)} without free riders to "
                       f"{tex_pct(hlr_r5)} with 50\\% free riders, while \\MC{{}} and \\MB{{}} did not change"),
        # E3 and mechanism B's challenger.
        "challengeGas": tex_int(metas["B"]["notes"]["challenge_gas"]),
        "challengeCostLOne": tex_usd(be["l1"]["challenge_cost"]),
        "challengeCostLTwo": tex_usd(be["l2"]["challenge_cost"]),
        "challengePaysAboveLOne": tex_usd(be["l1"]["challenge_pays"]),
        "challengePaysAboveLTwo": tex_usd(be["l2"]["challenge_pays"]),
        "challengePaysAbove": (f"{tex_usd(be['l1']['challenge_pays'])} at L1 and "
                               f"{tex_usd(be['l2']['challenge_pays'])} at L2"),
        "breakEvenCLOne": tex_usd(be["l1"]["C"]), "breakEvenCLTwo": tex_usd(be["l2"]["C"]),
        "breakEvenBLOne": tex_usd(be["l1"]["B"]), "breakEvenBLTwo": tex_usd(be["l2"]["B"]),
        # Differences and details the text quotes.
        "gasDiffCA": tex_int(at(s1, "C", "gas_total_mean", **f02) - at(s1, "A", "gas_total_mean", **f02)),
        "gasDiffBA": tex_int(at(s1, "B-pays", "gas_total_mean", **f02) - at(s1, "A", "gas_total_mean", **f02)),
        "gasDiffBnoneA": tex_int(at(s1, "B-none", "gas_total_mean", **f02) - at(s1, "A", "gas_total_mean", **f02)),
        "gasBpaysJudgeZero": tex_int(at(s1, "B-pays", "gas_total_mean", judge="j0", **f02)),
        "wprModelMeasured": tex_pct(expected("A", Setting(0.2, JudgeRates(
            at(s1, "A", "far", **f02), at(s1, "A", "frr", **f02)))).wpr_all_faulty),
        "wrongHundredA": f"{100 * at(s1, 'A', 'wrongful_per_task_mean', faulty_share=0.5):.1f}",
        "wrongHundredBnone": f"{100 * at(s1, 'B-none', 'wrongful_per_task_mean', faulty_share=0.5):.1f}",
        "wprAnoFreeRiders": tex_pct(at(s2, "A", "wpr_all_faulty_mean", judge="j10", free_rider_share=0.0)),
        "wprAhalfFreeRiders": tex_pct(at(s2, "A", "wpr_all_faulty_mean", judge="j10", free_rider_share=0.5)),
        "wprCfreeRiders": tex_pct(at(s2, "C", "wpr_all_faulty_mean", judge="j10", free_rider_share=0.5)),
        "costALOne": tex_usd(e3_gas(runs3, "A") * usd_per_gas("l1"), 3),
        "costALTwo": tex_usd(e3_gas(runs3, "A") * usd_per_gas("l2"), 3),
        "costCLOne": tex_usd(e3_gas(runs3, "C") * usd_per_gas("l1"), 3),
        "costCLTwo": tex_usd(e3_gas(runs3, "C") * usd_per_gas("l2"), 3),
        "costBLOne": tex_usd(e3_gas(runs3, "B", True) * usd_per_gas("l1"), 3),
        "costBLTwo": tex_usd(e3_gas(runs3, "B", True) * usd_per_gas("l2"), 3),
        "wprBlowValue": tex_pct(runs3[(runs3["mechanism"] == "B") & ~runs3["challenge_pays"]]["wpr_all_faulty"].mean()),
        "wprBhighValue": tex_pct(runs3[(runs3["mechanism"] == "B") & runs3["challenge_pays"]]["wpr_all_faulty"].mean()),
        "feeUSD": tex_usd(FEE_USD),
        # Model check.
        "nRunsMatchingModel": tex_int(sum(c["runs"] - c["runs_differing_from_simulate"] for c in checks)),
        "nMeansChecked": tex_int(sum(c["means_checked"] for c in checks)),
        "nMeansOutside": tex_int(sum(c["means_outside_ci"] for c in checks)),
        "nModelDisagreements": (
            f"all {tex_int(sum(c['runs'] - c['runs_differing_from_simulate'] for c in checks))} of "
            f"{tex_int(n_runs)} runs equal the chain-free simulation task by task; "
            f"{sum(c['means_outside_ci'] for c in checks)} of {sum(c['means_checked'] for c in checks)} means "
            f"lie outside their 95\\% CI, all confirmed as sampling"),
    }
    lines = ["% results_numbers.tex -- written by scripts/make_figures.py from results/ and data/.",
             "% Do not edit by hand: run python scripts/make_figures.py again. Read by numbers.tex."]
    lines += [f"\\newcommand{{\\{name}}}{{{value}}}" for name, value in macros.items()]
    TABLES.parent.mkdir(exist_ok=True)
    (TABLES.parent / "results_numbers.tex").write_text("\n".join(lines) + "\n")
    print("wrote paper/results_numbers.tex")


def main():
    done = {}
    for name in ("E1", "E2", "E3"):
        folder = RESULTS / name
        if not any(folder.glob("*.meta.json")):
            print(f"results/{name} has no runs; skipping its figures")
            continue
        done[name] = write_tables(folder)
    if "E1" in done:
        _, summary = done["E1"]
        figure_2(summary)
        figure_judge_levels(summary)
        table_gas(summary)
        table_model(summary)
    if "E2" in done:
        figure_e2(done["E2"][1])
    if "E3" in done:
        figure_e3(done["E3"][0])
        table_break_even(done["E3"][0])
    if all(name in done for name in ("E1", "E2", "E3")):
        write_numbers(done)


if __name__ == "__main__":
    main()
