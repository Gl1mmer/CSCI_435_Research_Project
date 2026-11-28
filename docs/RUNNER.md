# Experiment runner: decisions and parameters

How the Python side turns the agents' plans into measured transactions, and why it is
built this way. The contracts are in `docs/DESIGN.md`, the agents and the analytic model
in `docs/AGENTS.md`.

| File | What it holds |
|------|---------------|
| `src/agentpay/chain.py` | start a local Anvil, deploy, send a call, mine, read a task |
| `src/agentpay/runner.py` | `run()`: one run on a fresh chain, written to CSV and JSON |
| `src/agentpay/metrics.py` | rates, gas and blocks per run, means and intervals over seeds |
| `scripts/demo_one_task.py` | one task per mechanism, prints the gas of every transaction |
| `scripts/run_experiment.py` | the experiments E1, E2, E3 and a small `smoke` grid |
| `scripts/check_model.py` | compares every run with `model.simulate()` and `model.expected()` |
| `scripts/fetch_gas_prices.py` | the dated gas-price snapshot `data/gas_prices.json` |
| `scripts/make_figures.py` | every figure and table, from `results/` |
| `tests/test_chain.py`, `test_runner.py`, `test_metrics.py` | their tests |

## One run

A run is one mechanism, one setting, one seed and 200 tasks, on a fresh Anvil with freshly
deployed contracts. For task number `index`:

```python
rng = task_rng(seed, index)
worker = draw_worker_type(rng, faulty_share)
requester = draw_requester_type(rng, free_rider_share)
steps = plan_task(mechanism, worker, requester, rates, rng, challenge_reward, challenge_cost)
```

These are the same calls in the same order as `model.simulate()`. So the same seed gives
the same task, with the same worker, requester and judge draws, under A, C and B and in the
model. That answers the question in `docs/AGENTS.md`: the runner does draw this way, and
`tests/test_runner.py` and `scripts/check_model.py` check it task by task.

The runner then sends each step from its role's account and records gas, blocks and the
final state. After the last step it reads the task's state on chain and compares it with
`outcome_of(steps)`.

## Decisions

| Topic | Decision | Reason |
|-------|----------|--------|
| Fresh chain | a new `anvil` process per run, on a free port | addresses, nonces and gas are the same every time a run is repeated; runs cannot affect each other |
| Accounts | Anvil accounts 0 deployer, 1 requester, 2 worker, 3 verifier, 4 arbiter, 5 challenger | the convention of `Deploy.s.sol` and `gas_one_task.sh` |
| Windows | accept, submit, review/challenge and arbiter windows all 5 blocks | the deploy script's defaults |
| Verifier fee (C) | 10,000 units (0.01 mUSD) | the deploy script's default |
| Bond (B) | 1,000 bps (10% of the payment) | the deploy script's default |
| Payment | 1,000,000 units (1 mUSD, US$1) in E1 and E2; swept in E3 | the deploy script's default |
| Tasks one at a time | each task is settled before the next is created | on Anvil every transaction is one block, so interleaved tasks would add each other's blocks to blocks to finality |
| Setup | deploy token and escrow; mint 10^30 units to the requester, worker and challenger; each approves the escrow once for the maximum | all of this is setup, reported per run in `setup_gas` of the meta file and excluded from per-task gas |
| Same funding in every mechanism | the worker and challenger are funded in A and C too | token storage then starts in the same state in every mechanism |
| Funds never run out | 10^30 units per account | a balance that reached exactly 0 would change the gas of later tasks through storage refunds |
| Maximum approval | `approve(escrow, 2^256 - 1)` once per account | OpenZeppelin's ERC-20 does not lower an allowance this large, so no task pays for an allowance update. An exact approval before every task would add about 46,000 gas to the requester, and in B to the worker; a finite standing allowance adds the allowance update to each `transferFrom` (for `challenge`, 81,514 gas in the README against 78,277 here) |
| Per-task gas | sum of `gasUsed` of every transaction the task's plan sent, also split by role | SRS FR-09 |
| Reverted transactions | every call is sent with a fixed gas limit of 1,000,000, so a revert is mined with status 0 instead of failing in gas estimation; any revert stops the run with an error | `plan_task()` never plans a call the contract should refuse, so a revert is a bug, not data. The columns `n_reverted` and `gas_reverted` are therefore 0 in every written row |
| Chain disagrees with the plan | stops the run with an error | a bug in the contracts, the agents or the runner |
| Tokens left in the escrow | checked after the last task; stops the run if not 0 | every task is settled, so the escrow must be empty |
| Passing a deadline | `PASS_DEADLINE` mines `deadline - latest block` empty blocks, so the timeout transaction lands in block `deadline + 1`, the first block where it is allowed | the shortest possible wait, so blocks to finality is not inflated by the runner |
| Blocks to finality | block of the settling transaction minus block of `createTask` | SRS FR-11; the only definition that also covers no-show tasks, which never submit. `block_submitted` is recorded too |
| Result hash | `Web3.keccak(text=output)`, keccak-256 of the output's text, from row `index % 150` of `data/tasks.jsonl` | as in `docs/DESIGN.md`; the row only supplies the text, it cannot change any rate. The file's sha256 is in every meta file |
| Warm-up | the first task of each run is measured and kept like every other | it costs more gas, because the first `createTask` writes the task counter and the escrow's token balance for the first time. Over 200 tasks that adds roughly 100 gas to the mean |
| Raw results | `results/<E>/<name>.csv.gz`, one row per task, gzip with mtime 0 so the same run gives the same bytes; `<name>.meta.json` next to it | about 216,000 rows in all, too large as plain CSV for git |
| Meta file | every parameter, the seed, `forge`/`anvil`/`solc` and Python package versions, chain id, UTC times, setup gas, deposit and bond, the CSV's sha256, and the challenger economics with the snapshot's sha256 | everything needed to repeat or question one run |
| Run done | a run counts as done when its meta file exists; the meta file is written last | `run_experiment.py` skips finished runs, so an interrupted experiment carries on |
| Parallel runs | one Anvil per worker process, each on its own free port | runs are independent, so this changes nothing in the numbers |
| Confidence intervals | mean over seeds ± t(0.975, n − 1) × sd / √n, with t = 2.262 for 10 seeds and 2.776 for 5 | Student's t interval over seeds; a seed whose rate is 0/0 is left out, never counted as 0 |

## Mechanism B: the challenger's economics

The challenger challenges only if its reward is larger than its cost
(`agents.challenger_challenges()`), both in US dollars:

- reward = the worker's bond, `payment × bondBps / 10,000` units, at US$0.000001 a unit;
- cost = challenge gas × gas price in wei × ETH/USD / 10^18.

The challenge gas is measured by `run_experiment.py` at the start of each invocation, on a
fresh Anvil with the runner's setup: 78,277 gas. The gas prices and the ETH price come from
`data/gas_prices.json`, taken on 2026-11-29 (UTC) by `scripts/fetch_gas_prices.py`:

| | Source | Value |
|---|---|---|
| L1 gas price | `eth_gasPrice`, Ethereum mainnet, `ethereum-rpc.publicnode.com`, block 26,519,687 | 0.0386 gwei |
| L2 gas price | `eth_gasPrice`, Base, `mainnet.base.org`, block 63,750,984 | 0.00746 gwei |
| ETH/USD | CoinGecko simple price API | 1,643.40 |

So one challenge costs US$0.00496 at the L1 price and US$0.00096 at the L2 price, and a
challenge pays above a task value of 10 × that: US$0.050 at L1, US$0.0096 at L2.

Every B run records its reward, its cost, whether a challenge pays, the challenge gas and
the snapshot's sha256 in its meta file.

| Run | Challenger's cost | Regime |
|-----|-------------------|--------|
| E1, E2 `B-pays` | at the L2 price | challenges pay (bond US$0.10 against US$0.00096); `run_experiment.py` stops if they would not |
| E1 `B-none` | reward and cost set to 0 | nobody challenges. The judge is never asked, so one run per faulty share and seed stands for every judge level; its file names carry FAR = FRR = 0 |
| E3 `B-l1`, `B-l2` | at the L1 or the L2 price | follows from the task value: a challenge pays above US$0.050 (L1) or US$0.0096 (L2) |

At this snapshot a challenge pays for a US$1 task at the L1 price too, because the L1 gas
price was very low (0.039 gwei). The plan expected that a 10% bond on a US$1 task would not
cover a challenge at L1. That no longer holds at this snapshot, so in E1 `B-none` is a
regime, not a price: it shows B wherever the bond does not cover a challenge, and E3 shows
at which task values that happens.

## The experiments

| | Mechanisms | Grid | Seeds | Runs | Tasks |
|---|---|---|---|---:|---:|
| E1 | A, C, B-pays | faulty share {0, .1, .2, .3, .4, .5} × judge {FAR = FRR = 0, 0.10, 0.25, measured}; free riders 0; US$1 | 0–9 | 720 | 144,000 |
| E1 | B-none | faulty share {0, .1, .2, .3, .4, .5} | 0–9 | 60 | 12,000 |
| E2 | A, C, B-pays | free-rider share {0, .1, .2, .3, .4, .5}; faulty share 0.2; judge 0.10; US$1 | 0–9 | 180 | 36,000 |
| E3 | A, C, B-l1, B-l2 | payment {10^3, …, 10^8} units (US$0.001 to US$100); faulty share 0.2; judge 0.10 | 0–4 | 120 | 24,000 |

The measured judge level is `JudgeRates(far=far_mixed, frr=frr)` from
`data/judge_rates.json` (`qwen2.5:7b`): FAR 0.2857, FRR 0.3733. The stub and the
`llama3.2:3b` rates files are never read.

In E3, gas in A and C does not depend on the gas price, so one run of each serves both
prices; only B's challenger decides differently, so B runs once per price.

## Model check

`scripts/check_model.py` compares the results with `model.py` in two ways:

1. **Task by task.** For every run, `simulate()` with the same mechanism, setting and seed
   must give exactly the same counts (honest, honest paid, faulty, faulty submitted,
   faulty paid). A difference is a bug.
2. **Against `expected()`.** For every setting and mechanism, the mean of each rate over
   seeds should lie within its 95% interval around `expected()`. About 1 in 20 correct
   settings falls outside by chance, so every case outside is checked again with
   `simulate()` over 400 seeds that no experiment uses (80,000 tasks). If that agrees with
   `expected()` within 4 standard errors, the case is sampling; otherwise it is a bug.

## Limitations

- The L2 cost covers the execution gas price only. A real L2 transaction also pays an L1
  data fee, which is left out, so L2 costs here are lower bounds.
- One snapshot of gas and ETH prices. Prices change by orders of magnitude over months; the
  E3 figures say which snapshot they use.
- The intervals are over seeds only. They leave out the uncertainty of the judge's measured
  rates, because the grid uses the point estimates.
- Anvil has no mempool, no competition for block space and no latency. Blocks to finality
  counts blocks, not time.
