# Settlement mechanisms for agent-to-agent payments

CSCI 435 Blockchain and Cryptocurrencies, Research Track Project.

AI agents that hire other AI agents need a rule for deciding when delegated work gets paid.
This repository is a testbed that measures three on-chain rules on the same task life-cycle:

- **A, requester-approve:** the hiring agent approves or rejects the work.
- **C, verifier-attested:** a fixed verifier passes or fails the work and is paid a fee.
- **B, optimistic stake:** the worker posts a bond and is paid after a challenge window
  unless someone challenges; an arbiter settles challenges.

We compare them on wrongful payments, honest-party losses and gas cost as the share of
faulty agents grows. The research question and plan are in `proposal.md`, the requirements
in `SRS.md`.

## Layout

```
contracts/        Foundry project: Solidity contracts, tests, deploy script
src/agentpay/     Python package: chain client, runner, metrics, agents, analytic model,
                  task set, LLM judge
scripts/          experiment, figure and calibration scripts
data/             task set, judge cache, gas-price snapshot
results/          CSV and JSON written by the runner
figures/          written by scripts only
paper/            LaTeX source of the paper, and notes for the method section
docs/             design decisions and parameters, Slither report
```

The contracts, in `contracts/src/`:

| File | What it is |
|------|------------|
| `MockUSD.sol` | test ERC-20 with 6 decimals that anyone can mint |
| `EscrowBase.sol` | the task life-cycle all mechanisms share |
| `RequesterApproveEscrow.sol` | mechanism A |
| `VerifierAttestedEscrow.sol` | mechanism C |
| `OptimisticStakeEscrow.sol` | mechanism B |
| `BudgetGuard.sol` | spending limits for the orchestrator (SQ3) |

`docs/DESIGN.md` describes every function, event and parameter and explains how to call
the contracts from Python. `docs/AGENTS.md` describes the agents, the analytic model, the
task set and the LLM judge.

## Install

### Foundry (contracts)

The contracts are built and tested with Foundry **v1.9.0** (`forge`, `anvil`, `cast`).

Linux, macOS or WSL:

```bash
curl -L https://foundry.paradigm.xyz | bash
# open a new terminal, then
foundryup --install v1.9.0
```

Windows (Git Bash), without the installer script:

```bash
mkdir -p ~/.foundry/bin && cd ~/.foundry
curl -L -o foundry.zip https://github.com/foundry-rs/foundry/releases/download/v1.9.0/foundry_v1.9.0_win32_amd64.zip
unzip -o foundry.zip -d ~/.foundry/bin
export PATH="$HOME/.foundry/bin:$PATH"    # add this line to ~/.bashrc to keep it
```

Check the install:

```bash
forge --version    # forge Version: 1.9.0
```

### Solidity dependencies

Dependencies are pinned in `contracts/foundry.toml` and `contracts/soldeer.lock` and are
not stored in git. Restore them with:

```bash
cd contracts
forge soldeer install
```

### Python

Python 3.13. The versions in `requirements.txt` are exact.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
```

## Build and test the contracts

```bash
cd contracts
forge build
forge test -vv
```

All 140 tests pass on Windows 11 (Git Bash) and in the Linux container
`ghcr.io/foundry-rs/foundry:v1.9.0`, both from a fresh clone, with identical gas.

`forge test` runs three kinds of test, all in `contracts/test/`:

- unit tests (`*.t.sol`): every path, forbidden transition and wrong caller of each
  contract, and a re-entrancy attack with a hostile token (`Reentrancy.t.sol`);
- fuzz tests (`fuzz/`): random amounts, windows and call order, 500 runs per test;
- invariant tests (`invariant/`): 50 random sequences of 100 calls per mechanism, checking
  after every call that the escrow holds exactly the open deposits, that no task is
  settled twice, and that no token leaves the system.

The fuzz seed is fixed in `foundry.toml`, so every run tests the same inputs.

`forge test --gas-report` adds a gas table per function. `forge snapshot --check` compares
the gas of every test with the tracked baseline in `contracts/.gas-snapshot`.

## Static analysis

Slither 0.11.6 needs `web3 < 8`, which conflicts with `requirements.txt`, so it gets a
virtual environment of its own. From the repository root:

```bash
python -m venv .venv-slither
source .venv-slither/bin/activate      # Windows Git Bash: source .venv-slither/Scripts/activate
pip install slither-analyzer==0.11.6
cd contracts
slither .
```

Slither exits with an error code whenever it reports something, including the
informational notes about OpenZeppelin's code. The saved output and what it means are
in `docs/slither-report.md`.

## Deploy and settle one task on a local chain

This sends real transactions to a local Anvil chain: deploy, then one task through
mechanism A (create, accept, submit, approve). The interface is described in
`docs/DESIGN.md`.

Terminal 1, the chain:

```bash
anvil
```

Terminal 2, from `contracts/`. The addresses are Anvil's fixed test accounts 0, 1 and 2,
which Anvil signs for itself, so no private key is needed.

```bash
export ETH_RPC_URL=http://127.0.0.1:8545
DEPLOYER=0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
REQUESTER=0x70997970C51812dc3A010C7d01b50e0d17dc79C8
WORKER=0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC

# Deploy the token, the three escrows and the BudgetGuard. Defaults: every window 5
# blocks, verifier = Anvil account 3, verifier fee 10,000 units, arbiter = Anvil
# account 4, bond 10%; guard: orchestrator = Anvil account 1, 2 mUSD per task, 10 mUSD
# per epoch of 100 blocks. To change them set ACCEPT_WINDOW, SUBMIT_WINDOW,
# REVIEW_WINDOW, CHALLENGE_WINDOW, ARBITER_WINDOW, VERIFIER, VERIFIER_FEE, ARBITER,
# BOND_BPS, ORCHESTRATOR, PER_TASK_CAP, EPOCH_BUDGET or EPOCH_LENGTH in the environment.
forge script script/Deploy.s.sol --rpc-url $ETH_RPC_URL --broadcast --unlocked --sender $DEPLOYER

# On a fresh Anvil the script always prints the same addresses. These are the token
# and the mechanism A escrow.
TOKEN=0x5FbDB2315678afecb367f032d93F642f64180aa3
ESCROW=0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512

# Setup: give the requester 1 mUSD (1,000,000 units) and let the escrow pull it.
cast send $TOKEN "mint(address,uint256)" $REQUESTER 1000000 --unlocked --from $REQUESTER
cast send $TOKEN "approve(address,uint256)" $ESCROW 1000000 --unlocked --from $REQUESTER

# The task. Each command prints a receipt; the gas is the gasUsed line.
cast send $ESCROW "createTask(address,uint256)" $WORKER 1000000 --unlocked --from $REQUESTER
cast send $ESCROW "acceptTask(uint256)" 1 --unlocked --from $WORKER
cast send $ESCROW "submitResult(uint256,bytes32)" 1 $(cast keccak "result") --unlocked --from $WORKER
cast send $ESCROW "approve(uint256)" 1 --unlocked --from $REQUESTER

# Check: the worker holds the payment and the escrow holds nothing.
cast call $TOKEN "balanceOf(address)(uint256)" $WORKER
cast call $TOKEN "balanceOf(address)(uint256)" $ESCROW
```

Gas measured with these commands on 2026-11-06 (Foundry 1.9.0, solc 0.8.30, optimizer
200 runs, EVM version cancun, fresh Anvil):

| Transaction | Sender | Gas used |
|-------------|--------|---------:|
| deploy `MockUSD` | deployer | 507,896 |
| deploy `RequesterApproveEscrow` | deployer | 911,455 |
| deploy `VerifierAttestedEscrow` | deployer | 1,010,761 |
| deploy `OptimisticStakeEscrow` | deployer | 1,248,718 |
| deploy `BudgetGuard` | deployer | 774,223 |
| `setEscrowAllowed`, three times | deployer | 45,678 each |
| `mint` | requester | 68,379 |
| `approve` (token) | requester | 46,330 |
| `createTask` | requester | 166,696 |
| `acceptTask` | worker | 35,163 |
| `submitResult` | worker | 58,071 |
| `approve` (task) | requester | 65,823 |
| **the task: create to approve** | | **325,753** |

This is the first task on a new deployment. Its `createTask` is more expensive than
later ones because it writes the task counter and the escrow's token balance for the
first time.

### One task through each mechanism

`script/gas_one_task.sh` does the same for all three mechanisms and prints the gas of
every transaction. It ends by creating the same task directly and through the
`BudgetGuard`, to show what the guard adds. With `anvil` running, from `contracts/`:

```bash
bash script/gas_one_task.sh
```

Output on 2026-11-06 with the same toolchain (payment 1 mUSD, verifier fee 0.01 mUSD,
bond 10%, every window 5 blocks):

```
A requester-approve: approved
  createTask     requester     176296
  acceptTask     worker         35163
  submitResult   worker         58071
  approve        requester      48723
  total for the task           318253

C verifier-attested: passed
  createTask     requester     176416
  acceptTask     worker         35185
  submitResult   worker         58071
  attest         verifier       76128
  total for the task           345800

B optimistic stake: not challenged
  createTask     requester     176296
  acceptTask     worker         58955
  submitResult   worker         58160
  finalize       worker         50950
  total for the task           344361

B optimistic stake: challenged, challenge upheld
  createTask     requester     159196
  acceptTask     worker         58955
  submitResult   worker         58160
  challenge      challenger     81514
  resolve        arbiter        59612
  total for the task           417437

BudgetGuard: gas of createTask on escrow A
  direct                               159196
  through guard, first task            192704  (+33508)
  through guard, next task             175604  (+16408)

all escrows are empty
```

Gas depends on the state of the token's storage, so these are examples, not constants.
Mechanism A costs 318,253 here and 325,753 in the walk-through above for the same four
calls: in the walk-through the requester's balance and allowance drop to exactly zero in
`createTask` (two storage refunds, 9,600 gas less) and the worker's balance is written
for the first time in `approve` (17,100 gas more). The second task on escrow B has a
cheaper `createTask` because the task counter is already set. The guard's first task
costs more than its later ones because it writes the guard's spending counter for the
first time. The numbers for the paper come from the experiment runner, which measures
every task.

## LLM judge calibration

In every mechanism, whoever checks the work decides with a judge: A's requester, C's
verifier, B's challenger. The experiments simulate that judge from two error rates. One
judge level in E1 is measured here, with a real LLM on the 150 tasks in
`data/tasks.jsonl`. The judge sees a task's question and one output, never the answer,
and has to reply PASS or FAIL. Each task is judged with each of its three outputs, so a
run is 450 calls. `src/agentpay/judge.py` defines the rates and explains why a reply that
is neither PASS nor FAIL counts as FAIL.

Rebuild both rates files from the committed cache. No model or server is needed:

```bash
python scripts/calibrate_judge.py --model qwen2.5:7b --model-digest 845dbda0ea48
python scripts/calibrate_judge.py --model llama3.2:3b --model-digest a80c4f17acd5 \
    --out data/judge_rates.llama3.2-3b.json
```

Each command prints the verdict counts per family and the rates, then reports
"0 new calls, 450 from the cache". It writes the same file byte for byte. The cache, not
a new run, is the record. Temperature 0 makes the model pick its most likely reply, but a
run on another Ollama version or other hardware may still give different replies.

To measure a judge again, install [Ollama](https://ollama.com), pull the model, and copy
its ID from `ollama list`:

```bash
ollama pull qwen2.5:7b
python scripts/calibrate_judge.py --stub        # tests the pipeline with a fake judge, no model
python scripts/calibrate_judge.py --model qwen2.5:7b --model-digest 845dbda0ea48 --per-family 1
```

The `--per-family 1` pilot judges the first task of each family (15 calls) and prints
every reply; the full run is the same command without it. A new model, a new ID or a
changed prompt is asked again, and the old replies stay in the cache. For a hosted
OpenAI-style API, pass `--base-url` and set its key in the environment variable
`JUDGE_API_KEY`.

Results from 2026-11-28, with n = 150 tasks and 95% intervals. The prompt template's
sha256 starts `d32031da` and the task file's starts `ee0ac5b2`; the rates files hold
both in full.

| | `qwen2.5:7b`, the main judge | `llama3.2:3b` |
|---|---|---|
| Rates file | `data/judge_rates.json` | `data/judge_rates.llama3.2-3b.json` |
| FRR: correct outputs failed | 0.373 [0.300, 0.453] | 1.000 [0.975, 1.000] |
| FAR: junk outputs passed | 0.000 [0.000, 0.025] | 0.000 [0.000, 0.025] |
| FAR: plausible-wrong outputs passed | 0.580 [0.500, 0.656] | 0.000 [0.000, 0.025] |
| `far_mixed`, the FAR used in E1 | 0.286 [0.241, 0.345] | 0.000 [0.000, 0.032] |

- `qwen2.5:7b` is the measured level for E1, `JudgeRates(far=far_mixed, frr=frr)`. It
  rejects every junk output. It passed 94 of the 150 correct outputs and 87 of the 150
  plausible-wrong ones, so given an answer it barely tells right from slightly wrong.
- `llama3.2:3b` failed every output, correct ones included. That happened in two 15-call
  pilots, before and after the one revision of the prompt, and again in the full run.
  Because it passes nothing, its FAR of 0 says nothing about how well it rejects wrong
  work. It is kept as a negative result, and the runner is not to read its file. The
  first prompt is recorded in a comment next to `PROMPT` in `judge.py`.

The models, as `ollama list` and Ollama's `/api/tags` report them:

- `qwen2.5:7b`: ID `845dbda0ea48`, digest
  `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, 7.6B parameters,
  Q4_K_M.
- `llama3.2:3b`: ID `a80c4f17acd5`, digest
  `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`, 3.2B parameters,
  Q4_K_M.

Cost: no money and no API key. Both models ran locally with Ollama 0.40.19 on one laptop
with an NVIDIA GeForce RTX 3050 Laptop GPU (4 GB), 15.2 GB of RAM and an AMD Ryzen 5
6600H. In each full run, 435 calls were new and the other 15 came from a pilot. From
the first to the last new reply in the cache, those 435 calls took about 17 minutes for
`llama3.2:3b` and 20 minutes for `qwen2.5:7b`.

## Run the experiments

Every task runs as real transactions on a fresh local Anvil chain: the runner plans each
task with the agents of `src/agentpay/agents.py`, sends the calls, and records gas,
blocks and the final state. `docs/RUNNER.md` explains every parameter and decision.

You need Foundry 1.9.0 on `PATH`, the contracts built (`cd contracts && forge soldeer
install && forge build`), and the Python environment from "Install". All commands run
from the repository root with the virtual environment active.

### Check the setup

```bash
python -m pytest -q                  # all Python tests, including against a real Anvil
python scripts/demo_one_task.py      # one task through A, C and B; prints the gas of each call
```

The demo repeats `contracts/script/gas_one_task.sh` and prints the same gas as the table
above, transaction for transaction.

### A small grid in under a minute

```bash
python scripts/run_experiment.py --experiment smoke
python scripts/check_model.py smoke
```

This runs 24 runs of 200 tasks (seeds 0 and 1) into `results/smoke/` (not tracked). It is a check of the
pipeline, not a result.

### The experiments

```bash
python scripts/fetch_gas_prices.py                         # only to take a NEW snapshot, see below
python scripts/run_experiment.py --experiment E1 --workers 8
python scripts/run_experiment.py --experiment E2 --workers 8
python scripts/run_experiment.py --experiment E3 --workers 8
python scripts/check_model.py
```

| | What varies | Seeds | Runs | Tasks | Time on 8 workers |
|---|---|---|---:|---:|---:|
| E1 | faulty share 0–50% × judge FAR = FRR ∈ {0, 0.10, 0.25, measured}; A, C, B (challenges pay), B (nobody challenges) | 0–9 | 780 | 156,000 | 11.0 min |
| E2 | free-rider share 0–50%, faulty share 20%, judge 0.10 | 0–9 | 180 | 36,000 | 2.8 min |
| E3 | task value US$0.001 to US$100, B at the L1 and the L2 gas price | 0–4 | 120 | 24,000 | 2.0 min |

The times were measured on a 10-core Apple silicon Mac on 2026-11-29. A run is 200
tasks on its own Anvil and takes 3 to 9 seconds. `--workers` sets how many run at once;
the numbers do not depend on it. `--seeds 0-2` or `--tasks 50` make a grid smaller,
and `--dry-run` lists the runs without running them. Runs that already finished are
skipped, so an interrupted experiment carries on where it stopped. A reverted
transaction, a final state that differs from the plan, or tokens left in an escrow stop
the experiment with an error.

Each run writes `results/<E>/<name>.csv.gz`, one row per task, and `<name>.meta.json`,
with every parameter, the seed, the tool versions (Foundry, solc, Python packages), the
chain id, the date and the setup gas. The same run always writes the same CSV, byte for
byte. `scripts/check_model.py` checks every run against the analytic model task by task
and writes `runs.csv` and `summary.csv` next to the runs. On the committed results all
1,080 runs agree with `model.simulate()` exactly.

Means are reported with 95% confidence intervals over seeds:
mean ± t(0.975, n − 1) × sd / √n, with t = 2.262 for 10 seeds and 2.776 for 5.

Data sources:

- **Judge:** the measured judge level is read from `data/judge_rates.json` (see "LLM
  judge calibration").
- **Gas prices:** B's challenger and the costs in USD use `data/gas_prices.json`, taken
  on 2026-11-29 08:22 UTC by `scripts/fetch_gas_prices.py`:
  - Ethereum mainnet: `eth_gasPrice` from `ethereum-rpc.publicnode.com`, 0.0386 gwei.
  - Base: `eth_gasPrice` from `mainnet.base.org`, 0.00746 gwei.
  - ETH/USD from the CoinGecko API: 1,643.40.

  Running the fetch script again overwrites the snapshot with today's prices, which
  changes E1 to E3. To reproduce the committed results, keep the committed file. The L2
  price leaves out the L1 data fee of an L2 transaction.

Gas per task excludes setup: deploying the contracts, minting tokens and one maximum
token approval per account. With an exact `approve` before every task, the requester
(and in B the worker) would pay about 46,000 gas more per task.

## Regenerate the figures

```bash
python scripts/make_figures.py
```

It reads `results/`, `data/gas_prices.json` and, for the median agent payment drawn in
`fig_gas_sensitivity.pdf`, `paper/numbers.tex`. It writes:

| File | What it shows |
|------|---------------|
| `figures/fig2_wrongful_vs_faulty.pdf` | E1, measured judge level: (a) wrongful-payment rate over all faulty tasks, (b) wrongful payments per 100 tasks, (c) gas per settled task, against the share of faulty workers |
| `figures/fig_e1_judge_levels.pdf` | E1: wrongful-payment and honest-loss rates at each of the four judge levels |
| `figures/fig_e2_free_riders.pdf` | E2: honest-loss and wrongful-payment rates against the share of free-riding requesters |
| `figures/fig_e3_task_value.pdf` | E3: gas cost per task in USD, B's wrongful-payment rate, and gas + fee + value settled the wrong way, against task value at L1 and L2 prices |
| `figures/fig_gas_sensitivity.pdf` | the task value above which a challenge pays, and above which B beats A, against the gas price; from the measured gas of E3 and the model, no new runs |
| `figures/fig_architecture.pdf` | diagram of the testbed (no data) |
| `figures/fig_states.pdf` | diagram of the task life-cycle (no data) |
| `paper/tables/gas_by_role.tex` | E1: gas per settled task by role, and blocks to finality |
| `paper/tables/model_vs_measured.tex` | E1: measured rates against the analytic model |
| `paper/tables/e3_break_even.tex` | E3: the task value above which C or B beats A |
| `paper/tables/bond_aware.tex` | model only: the expected reward of a challenge for a challenger that weighs its own bond (`model.bond_aware_reward()`), by judge level and faulty share |
| `paper/results_numbers.tex` | every measured number the paper quotes, as LaTeX macros read by `paper/numbers.tex` (needs E1, E2 and E3, and `model_check.json` from `scripts/check_model.py`) |

The same results always give the same files, byte for byte. Missing experiments are
skipped. `paper/results_notes.md` lists what was run and every number behind the
figures. The tables use only `\hline`, so they need no LaTeX package.

## Reused code

| Library | Version | Used for | Licence |
|---------|---------|----------|---------|
| [OpenZeppelin Contracts](https://github.com/OpenZeppelin/openzeppelin-contracts) | 5.7.0 | ERC-20 token, `SafeERC20`, `ReentrancyGuard` | MIT |
| [forge-std](https://github.com/foundry-rs/forge-std) | 1.17.0 | test and script helpers | MIT or Apache-2.0 |

Both are downloaded by `forge soldeer install` and are not copied into this repository.
Everything under `contracts/src`, `contracts/test` and `contracts/script` is written by
the team.

### LLM judge

| Software or model | Version | Used for | Licence |
|-------------------|---------|----------|---------|
| [Ollama](https://github.com/ollama/ollama) | 0.40.19 | serves the judge models locally | MIT |
| [`qwen2.5:7b`](https://ollama.com/library/qwen2.5) | Ollama ID `845dbda0ea48` | the main LLM judge | Apache License 2.0 |
| [`llama3.2:3b`](https://ollama.com/library/llama3.2) | Ollama ID `a80c4f17acd5` | the first LLM judge, kept as a negative result | Llama 3.2 Community License Agreement, with its Acceptable Use Policy |

None of them is copied into this repository. Only the judges' replies are, in
`data/judge_cache.jsonl`.

Built with Llama: the first judge, `llama3.2:3b`, is Llama 3.2. It is kept as a negative
result, and no judge level in E1 uses it. Llama 3.2 is licensed under the Llama 3.2
Community License, Copyright © Meta Platforms, Inc. All Rights Reserved.

## AI use

AI assistance (Claude, Anthropic) was used to write and debug code and to improve wording
in this repository; the team has reviewed all of it and is responsible for it.

## Licence

MIT, see `LICENSE`.
