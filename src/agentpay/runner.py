"""Experiment runner: plays every task of one run as real transactions and measures it.

One run is one mechanism, one setting, one seed and n tasks, on a fresh Anvil with
freshly deployed contracts. For task `index` the runner draws the task exactly as
model.simulate() does (task_rng, worker, requester, then plan_task), sends the planned
calls one by one, and records gas, blocks and the final state. Tasks run one at a
time: a task is settled before the next one is created, so the blocks of one task are
not stretched by transactions of another.

Output, in out_dir:
    <name>.csv.gz     one row per task (COLUMNS), gzip with a fixed header, so the same
                      run always gives the same bytes
    <name>.meta.json  every parameter, the versions of the tools, setup gas, the date

Anything the plan did not foresee stops the run with an error and writes nothing:
a reverted transaction, a final state that differs from outcome_of(), or tokens left
in the escrow at the end. Each of them is a bug in the contracts, the agents or here.
"""

import csv
import datetime
import gzip
import hashlib
import importlib.metadata
import io
import json
import platform
import subprocess
from pathlib import Path

from web3 import Web3

from agentpay.agents import (
    OUTPUT_OF,
    PASS_DEADLINE,
    draw_requester_type,
    draw_worker_type,
    is_faulty,
    outcome_of,
    plan_task,
    task_rng,
)
from agentpay.chain import REPO, Chain, load_artifact, local_anvil
from agentpay.model import Setting
from agentpay.tasks import load_tasks

TASKS_FILE = REPO / "data" / "tasks.jsonl"

# Contract parameters: the defaults of contracts/script/Deploy.s.sol.
WINDOW = 5  # blocks, for every window: accept, submit, review / challenge, arbiter
VERIFIER_FEE = 10_000  # units, 0.01 mUSD, mechanism C
BOND_BPS = 1_000  # 10% of the payment, mechanism B
PAYMENT = 1_000_000  # units, 1 mUSD, unless an experiment sweeps it

ESCROW = {"A": "RequesterApproveEscrow", "C": "VerifierAttestedEscrow", "B": "OptimisticStakeEscrow"}

# Every funded account gets this many token units at setup. It is far more than a run
# can spend, so no balance ever reaches zero, which would change the gas of the last
# tasks through storage refunds.
FUNDS = 10**30
MAX_APPROVAL = 2**256 - 1  # OpenZeppelin's ERC20 does not lower an allowance this large
PAID, REFUNDED = 5, 6
ROLES_WITH_GAS = ("requester", "worker", "verifier", "challenger", "arbiter")

COLUMNS = [
    "run_id", "experiment", "mechanism", "seed", "task_index", "task_id_onchain",
    "worker_type", "requester_type", "faulty", "submitted", "far", "frr",
    "faulty_share", "free_rider_share", "payment_units", "planned_outcome",
    "chain_state", "paid", "gas_total", "gas_requester", "gas_worker", "gas_verifier",
    "gas_challenger", "gas_arbiter", "n_tx", "n_reverted", "gas_reverted",
    "block_created", "block_submitted", "block_settled", "blocks_to_finality",
]


def run_name(mechanism: str, variant: str, setting: Setting, payment: int, seed: int) -> str:
    """File name of a run, for example B-pays_f0.2_far0.1_frr0.1_r0_p1000000_s3.

    variant tells apart runs of one mechanism that differ in something not in the other
    fields, such as B with and without profitable challenges. Empty for most runs.
    """
    label = f"{mechanism}-{variant}" if variant else mechanism
    return (
        f"{label}_f{setting.faulty_share:g}_far{setting.rates.far:g}_frr{setting.rates.frr:g}"
        f"_r{setting.free_rider_share:g}_p{payment}_s{seed}"
    )


def deploy(chain: Chain, mechanism: str, payment: int):
    """Deploy the token and one escrow, fund the agents and approve the escrow.

    Returns (token, escrow, setup gas by item). All of this is setup: none of its gas
    is counted in any task. Each account approves the escrow once for the maximum,
    instead of approving the exact deposit before every task.
    """
    acct = chain.account
    token, gas_token = chain.deploy("MockUSD")
    if mechanism == "A":
        escrow, gas_escrow = chain.deploy(ESCROW["A"], token.address, WINDOW, WINDOW, WINDOW)
    elif mechanism == "C":
        escrow, gas_escrow = chain.deploy(
            ESCROW["C"], token.address, WINDOW, WINDOW, WINDOW, acct["verifier"], VERIFIER_FEE
        )
    elif mechanism == "B":
        escrow, gas_escrow = chain.deploy(
            ESCROW["B"], token.address, WINDOW, WINDOW, WINDOW, WINDOW, acct["arbiter"], BOND_BPS
        )
    else:
        raise ValueError(f"unknown mechanism {mechanism!r}")

    gas_mint = gas_approve = 0
    # The same three accounts are funded in every mechanism, even where the worker and
    # the challenger need no tokens (A, C), so token storage starts in the same state.
    for role in ("requester", "worker", "challenger"):
        gas, _, status = chain.send(token.functions.mint(acct[role], FUNDS), role)
        gas_mint += gas
        assert status == 1
        gas, _, status = chain.send(token.functions.approve(escrow.address, MAX_APPROVAL), role)
        gas_approve += gas
        assert status == 1
    setup_gas = {"deploy_token": gas_token, "deploy_escrow": gas_escrow, "mint": gas_mint, "approve": gas_approve}
    return token, escrow, setup_gas


def play_task(chain: Chain, escrow, steps: list, payment: int, outputs: dict) -> dict:
    """Send the planned steps of one task. Returns its measurements.

    outputs maps a label (correct, junk, plausible_wrong) to the text a worker submits;
    the contract gets the keccak-256 hash of that text.
    """
    gas = dict.fromkeys(ROLES_WITH_GAS, 0)
    n_tx = 0
    task_id = block_created = block_submitted = block_settled = None
    for step in steps:
        if step.function == PASS_DEADLINE:
            # Mine just enough empty blocks that the next transaction lands in block
            # deadline + 1, the first block where the timeout function is allowed.
            deadline = chain.task(escrow, task_id)[5]
            behind = deadline - chain.block()
            if behind > 0:
                chain.mine(behind)
            continue

        f = getattr(escrow.functions, step.function)
        if step.function == "createTask":
            call = f(chain.account["worker"], payment)
        elif step.function == "submitResult":
            call = f(task_id, Web3.keccak(text=outputs[step.args[0]]))
        else:
            call = f(task_id, *step.args)

        used, block, status = chain.send(call, step.role)
        if status != 1:
            raise RuntimeError(
                f"{step.function} by {step.role} reverted in task {task_id} "
                f"(block {block}, {used} gas); the plan was {steps}"
            )
        gas[step.role] += used
        n_tx += 1
        if step.function == "createTask":
            # Tasks are created one at a time on a fresh escrow, so the newest id is ours.
            task_id = escrow.functions.taskCount().call()
            block_created = block
        elif step.function == "submitResult":
            block_submitted = block
        block_settled = block  # the last transaction of a plan is the one that settles

    return {
        "task_id": task_id,
        "state": chain.task(escrow, task_id)[1],
        "gas": gas,
        "n_tx": n_tx,
        "block_created": block_created,
        "block_submitted": block_submitted,
        "block_settled": block_settled,
    }


def run(
    mechanism: str,
    setting: Setting,
    seed: int,
    n_tasks: int,
    out_dir,
    port: int,
    payment: int = PAYMENT,
    experiment: str = "",
    variant: str = "",
    notes: dict = None,
) -> Path:
    """Play one run on a fresh Anvil and write its CSV and meta file. Returns the CSV path.

    notes is copied into the meta file, for anything the caller wants on record, such as
    the gas price behind the challenger's cost.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = run_name(mechanism, variant, setting, payment, seed)
    tasks = load_tasks(TASKS_FILE)
    started = datetime.datetime.now(datetime.timezone.utc)

    rows = []
    with local_anvil(port) as url:
        chain = Chain(url)
        token, escrow, setup_gas = deploy(chain, mechanism, payment)
        for index in range(n_tasks):
            # The same draws in the same order as model.simulate(), so the same seed
            # gives the same tasks under every mechanism and in the model.
            rng = task_rng(seed, index)
            worker = draw_worker_type(rng, setting.faulty_share, setting.fault_mix)
            requester = draw_requester_type(rng, setting.free_rider_share)
            steps = plan_task(
                mechanism, worker, requester, setting.rates, rng,
                setting.challenge_reward, setting.challenge_cost,
            )
            planned = outcome_of(steps)
            task = tasks[index % len(tasks)]  # the row only supplies the text that is hashed
            m = play_task(chain, escrow, steps, payment, task["outputs"])

            if (m["state"], planned) not in ((PAID, "paid"), (REFUNDED, "refunded")):
                raise RuntimeError(
                    f"task {index}: the chain says state {m['state']} but the plan says {planned}; {steps}"
                )
            rows.append({
                "run_id": name,
                "experiment": experiment,
                "mechanism": mechanism,
                "seed": seed,
                "task_index": index,
                "task_id_onchain": m["task_id"],
                "worker_type": worker,
                "requester_type": requester,
                "faulty": int(is_faulty(worker)),
                "submitted": int(OUTPUT_OF[worker] is not None),
                "far": setting.rates.far,
                "frr": setting.rates.frr,
                "faulty_share": setting.faulty_share,
                "free_rider_share": setting.free_rider_share,
                "payment_units": payment,
                "planned_outcome": planned,
                "chain_state": m["state"],
                "paid": int(m["state"] == PAID),
                "gas_total": sum(m["gas"].values()),
                **{f"gas_{role}": m["gas"][role] for role in ROLES_WITH_GAS},
                "n_tx": m["n_tx"],
                "n_reverted": 0,  # a revert stops the run above, so a written row has none
                "gas_reverted": 0,
                "block_created": m["block_created"],
                "block_submitted": m["block_submitted"] if m["block_submitted"] is not None else "",
                "block_settled": m["block_settled"],
                "blocks_to_finality": m["block_settled"] - m["block_created"],
            })

        left = token.functions.balanceOf(escrow.address).call()
        if left != 0:
            raise RuntimeError(f"every task is settled but the escrow still holds {left} units")
        chain_id = chain.w3.eth.chain_id
        bond = escrow.functions.workerBond(payment).call()
        deposit = escrow.functions.requesterDeposit(payment).call()

    csv_path = out_dir / f"{name}.csv.gz"
    write_csv_gz(csv_path, rows)
    meta = {
        "run_id": name,
        "experiment": experiment,
        "mechanism": mechanism,
        "variant": variant,
        "seed": seed,
        "n_tasks": n_tasks,
        "faulty_share": setting.faulty_share,
        "far": setting.rates.far,
        "frr": setting.rates.frr,
        "free_rider_share": setting.free_rider_share,
        "fault_mix": [list(pair) for pair in setting.fault_mix],
        "challenge_reward_usd": setting.challenge_reward,
        "challenge_cost_usd": setting.challenge_cost,
        "challenge_pays": setting.challenge_pays,
        "payment_units": payment,
        "requester_deposit_units": deposit,
        "worker_bond_units": bond,
        "windows_blocks": {"accept": WINDOW, "submit": WINDOW, "review_or_challenge": WINDOW, "arbiter": WINDOW},
        "verifier_fee_units": VERIFIER_FEE if mechanism == "C" else 0,
        "bond_bps": BOND_BPS if mechanism == "B" else 0,
        "setup_gas": setup_gas,
        "chain_id": chain_id,
        "tasks_file": "data/tasks.jsonl",
        "tasks_sha256": sha256_file(TASKS_FILE),
        "task_row": "task_index % 150",
        "result_hash": "keccak-256 of the output text, Web3.keccak(text=...)",
        "csv_sha256": sha256_file(csv_path),
        "versions": versions(),
        "started_utc": started.isoformat(timespec="seconds"),
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "notes": notes or {},
    }
    # The meta file is written last: a run counts as done only when it exists.
    with open(out_dir / f"{name}.meta.json", "w") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return csv_path


def write_csv_gz(path: Path, rows: list) -> None:
    """Write rows as a gzip CSV whose bytes depend only on the rows."""
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    # mtime=0 and no file name in the gzip header, so writing the same rows twice gives
    # the same file.
    with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        gz.write(text.getvalue().encode())


def sha256_file(path) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def versions() -> dict:
    """Versions of everything that can change a measurement."""

    def first_line(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.splitlines()[0]
        except (OSError, subprocess.CalledProcessError):
            return "unknown"

    return {
        "forge": first_line(["forge", "--version"]),
        "anvil": first_line(["anvil", "--version"]),
        "solc": load_artifact("MockUSD")["metadata"]["compiler"]["version"],
        "python": platform.python_version(),
        **{pkg: importlib.metadata.version(pkg) for pkg in ("web3", "numpy", "pandas", "matplotlib")},
    }
