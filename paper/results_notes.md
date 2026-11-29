# Notes for the results section: experiments E1 to E3

Facts about the runs, for the team to write the results section from. These are notes,
not paper text. Every number here is read from `results/<E>/summary.csv` or
`results/<E>/runs.csv`, which `scripts/check_model.py` and `scripts/make_figures.py`
rebuild from the raw runs. How the runner works and why: `docs/RUNNER.md`.

## What was run

| | Runs | Tasks | Wall time | Date (UTC) |
|---|---:|---:|---:|---|
| E1 | 780 | 156,000 | 11.0 min | 2026-11-29 |
| E2 | 180 | 36,000 | 2.8 min | 2026-11-29 |
| E3 | 120 | 24,000 | 2.0 min | 2026-11-29 |

- Command: `python scripts/run_experiment.py --experiment E1 --workers 8` (E2 and E3 the same).
- Machine: Apple silicon Mac, 10 cores, macOS; 8 runs at a time, one Anvil each.
- Versions (in every meta file): Foundry 1.9.0 (forge, anvil), solc 0.8.30, Python 3.13.18,
  web3 8.0.0, numpy 2.5.4, pandas 3.1.1, matplotlib 3.11.2. Chain id 31337.
- Task file sha256 `ee0ac5b2…` (as in `data/judge_rates.json`). Gas-price snapshot
  `data/gas_prices.json`, taken 2026-11-29 08:22 UTC.
- 200 tasks per run. Seeds 0–9 in E1 and E2, 0–4 in E3. Means are over seeds with 95% t
  intervals (t = 2.262 for 10 seeds, 2.776 for 5).
- Contract parameters: every window 5 blocks, verifier fee 10,000 units (US$0.01), bond
  10%, payment 1,000,000 units (US$1) except in E3. `FAULT_MIX` lazy 0.34,
  plausible-wrong 0.33, no-show 0.33.
- No run failed. No transaction reverted. Every task's final state on chain matched its
  plan, and every escrow was empty at the end of its run.

## Model check

`python scripts/check_model.py`:

| | Runs equal to `simulate()` | Means checked | Outside their 95% interval | Confirmed as sampling |
|---|---:|---:|---:|---:|
| E1 | 780 of 780 | 286 | 12 (4.2%) | 12 |
| E2 | 180 of 180 | 72 | 1 (1.4%) | 1 |
| E3 | 120 of 120 | 96 | 0 | 0 |

- Every run's counts equal `model.simulate()` with the same mechanism, setting and seed,
  task by task. So the chain, the contracts and the runner settle every task exactly as
  the agents planned it.
- 13 of 454 means lie outside their interval around `model.expected()`, about the 5%
  expected by chance. For each, `simulate()` over 400 other seeds agrees with
  `expected()` within 4 standard errors, so none is a bug.
- The 12 cases in E1 are 5 distinct sets of draws: A, C and B-pays use the same tasks
  and the same judge draws, so one unlucky seed shows up in all three.
- Table: `paper/tables/model_vs_measured.tex` (E1, measured judge level).

## Figure 2 (`figures/fig2_wrongful_vs_faulty.pdf`)

E1 at the measured judge level (`qwen2.5:7b`: FAR 0.2857, FRR 0.3733), no free riders,
US$1 tasks. B-pays prices the challenge at the L2 gas price. B-none has no profitable
challenge, so nobody challenges.

**(a) Wrongful-payment rate over all faulty tasks**
- A, C and B-pays give the same value in every run, because all three ask the same judge
  once per task with the same draws (`docs/RUNNER.md`, "One run").
- Their mean is 0.164 to 0.188 across faulty shares 0.1–0.5. At share 0.2 it is
  0.187 ± 0.034; the model gives 0.67 × 0.2857 = 0.191.
- B-none is 0.648 to 0.674 across shares; the model gives 0.67. Absent workers never
  submit, so they are never paid, and that is why the rate is 0.67 and not 1.
- The lines are flat: no agent reacts to the faulty share.
- There is no point at share 0: no faulty tasks, so the rate is 0/0.
- For the caption: at the measured level, the wrongful payments stand for
  plausible-wrong work being paid.
  - FAR 0.2857 is `far_mixed`, which blends the judge's 0.000 on junk with its 0.580 on
    plausible-wrong outputs.
  - In the calibration every wrong output the judge passed was plausible-wrong: 87 of
    150. It passed 0 of 150 junk outputs (`data/judge_rates.json`, `counts`).
  - The runner applies far_mixed to lazy and plausible-wrong workers alike, so only the
    total over all faulty work is right in expectation. The split by type is not.

**(b) Wrongful payments per 100 tasks**
- These rise linearly with the share.
- A, C and B-pays: 1.65 at share 0.1 and 9.10 at 0.5.
- B-none: 6.55 at share 0.1 and 31.70 at 0.5.

**(c) Gas per settled task, mean over all tasks of a run**

| Faulty share | A | C | B-pays | B-none |
|---|---:|---:|---:|---:|
| 0 | 297,179 | 307,698 | 351,740 | 320,872 |
| 0.5 | 287,141 | 295,951 | 346,830 | 310,902 |

- Gas falls as the share grows because absent workers never submit, so their tasks send
  fewer transactions.
- B-pays is the most expensive. At this judge level 39–43% of B tasks are challenged,
  mostly correct work that the judge fails (FRR 0.37). The arbiter rejects those
  challenges, but `challenge` and `resolve` are still paid for.

**Honest-loss rate, same runs (`fig_e1_judge_levels.pdf`, bottom right)**
- A and C: 0.392 to 0.400. The model gives the FRR, 0.373; all 12 means are inside
  their intervals except share 0.1, which is confirmed as sampling.
- B (both regimes): 0. The arbiter always rules by the ground truth.

## E1 across judge levels (`figures/fig_e1_judge_levels.pdf`)

Faulty share 0.2, mean ± 95% CI:

| Judge (FAR = FRR) | WPR, A = C = B-pays | HLR, A = C | HLR, B | Gas A | Gas C | Gas B-pays | B tasks challenged |
|---|---|---|---|---:|---:|---:|---:|
| 0 | 0.000 | 0.000 | 0 | 294,022 | 303,914 | 328,461 | 13.0% |
| 0.10 | 0.058 ± 0.033 | 0.097 ± 0.015 | 0 | 293,884 | 303,774 | 333,552 | 19.6% |
| 0.25 | 0.161 ± 0.036 | 0.257 ± 0.022 | 0 | 293,652 | 303,538 | 342,125 | 30.7% |
| measured (0.286 / 0.373) | 0.187 ± 0.034 | 0.395 ± 0.026 | 0 | 293,429 | 303,311 | 350,463 | 41.4% |

B-none at share 0.2 has WPR 0.674 ± 0.056 at every judge level, because no judge is asked.

Gas by role at the measured level, share 0.2 (`paper/tables/gas_by_role.tex`):
- A: requester 203,796, worker 89,633.
- C: requester 159,083, worker 89,655, verifier 54,574.
- B-pays: requester 159,097, worker 136,994, challenger 32,368, arbiter 22,004.
- B-none: requester 159,097, worker 158,062.

These are means over all tasks, including those where a role sent nothing.

Blocks to finality, mean at share 0.2:
- A and C: 3.25.
- B-pays: 6.28.
- B-none: 7.94.

The challenge window has to pass before `finalize`; a challenge ends B earlier.

Setup gas per run, excluded from all of the above:
- MockUSD deploy: 507,896.
- Escrow deploy: A 911,455, C 1,010,761, B 1,248,718.
- 3 mints: 171,177.
- 3 maximum approvals: 140,034.

## E2: free-riding requesters (`figures/fig_e2_free_riders.pdf`)

Faulty share 0.2, FAR = FRR = 0.10, US$1, B-pays at the L2 price.

| Free-rider share | HLR A | HLR C | HLR B | WPR A | WPR C = B |
|---|---|---|---|---|---|
| 0 | 0.097 ± 0.015 | 0.097 ± 0.015 | 0 | 0.058 ± 0.033 | 0.058 ± 0.033 |
| 0.1 | 0.198 ± 0.016 | 0.097 | 0 | 0.054 | 0.058 |
| 0.3 | 0.394 ± 0.017 | 0.097 | 0 | 0.044 | 0.058 |
| 0.5 | 0.575 ± 0.032 | 0.097 | 0 | 0.032 ± 0.015 | 0.058 |

- A's honest-loss rate rises with the free-rider share: the model gives
  1 − (1 − r)(1 − b), which is 0.55 at r = 0.5. A's wrongful-payment rate falls, because
  free riders refuse to pay anyone.
- C and B do not change with r: the requester has no say in them. Their runs are
  identical for every r, because the requester draw does not change any of their steps.
- Gas: A 293,884 to 293,065, C 303,774, B 333,552.

## E3: task value (`figures/fig_e3_task_value.pdf`, `paper/tables/e3_break_even.tex`)

Faulty share 0.2, FAR = FRR = 0.10, no free riders, payments from 10^3 to 10^8 units
(US$0.001 to US$100), seeds 0–4. Prices: L1 0.0386 gwei, L2 (Base) 0.00746 gwei,
ETH US$1,643.40. Challenge gas 78,277, so a challenge costs US$0.00496 at L1 and
US$0.00096 at L2.

**Gas cost per settled task**

| | A | C | B, nobody challenges | B, challenges |
|---|---:|---:|---:|---:|
| L1 | US$0.01863 | US$0.01926 | US$0.02011 | US$0.02111 |
| L2 | US$0.00360 | US$0.00372 | US$0.00389 | US$0.00408 |

C also pays the verifier fee of US$0.01 on every task that reaches `attest`.

**B's wrongful-payment rate against task value**
- Nobody challenges below the threshold: US$0.050 at L1, US$0.0096 at L2.
  - Faulty work is then always paid when submitted: WPR 0.664 ± 0.056 (all faulty).
  - That covers US$0.001 and US$0.01 at L1, and US$0.001 at L2.
- Above the threshold, B's rate equals A's and C's: 0.048 ± 0.068.

**Break-even** (`model.break_even_value()` with the measured mean gas of E3)
- C never beats A at r = 0: they settle the same tasks the same way, and C costs more gas
  plus the fee.
- B with nobody challenging never beats A: it pays more faulty work than A saves in
  honest losses.
- B with challenges beats A above US$0.031 at L1 and US$0.0060 at L2. But challenges
  happen only above US$0.050 at L1 and US$0.0096 at L2.
- So B beats A above US$0.050 at the L1 price and above US$0.0096 at the L2 price.

## Against the proposal's three expectations

1. **"Requester-approve will be cheapest but will expose honest workers to free-riding
   requesters."** Holds.
   - A uses the least gas in every setting: at US$1 and share 0.2, about 10,000 less than
     C and 24,000 to 57,000 less than B.
   - A's honest-loss rate rises from 0.10 to 0.58 as free riders go from 0 to 50% (E2),
     while C and B do not move.
2. **"Verifier-attested settlement will track the judge's error rates, at the price of a
   fee."** Holds.
   - C's wrongful-payment rate over submitted faulty work equals the judge's FAR, and its
     honest-loss rate equals the FRR, in expectation (model check).
   - It costs about 10,000 gas per task over A plus the fee.
   - With no free riders C settles every task exactly as A does, so it never pays off
     against A in E3. It only helps where requesters free-ride (E2).
3. **"Optimistic stake will work for valuable tasks but fail for micro-tasks, where a
   challenge costs more gas than it can recover."** Holds, at much lower values than
   planned.
   - Below US$0.050 (L1) or US$0.0096 (L2) nobody challenges, and B pays 100% of
     submitted faulty work.
   - Above that, B has A's wrongful-payment rate and no honest losses.
   - The plan expected a US$1 task to fall below the threshold at L1 prices. At this
     snapshot's L1 price (0.039 gwei) it does not, so in E1 "nobody challenges" is shown
     as a regime (B-none), not as the L1 price.

## Limitations to state

- The L2 cost leaves out the L1 data fee, so L2 costs are lower bounds and the L2
  threshold for B is too low by that fee. The team still has to decide whether to add
  it; `docs/RUNNER.md` records the choice made here.
- One gas-price snapshot, on one day.
- The intervals are over seeds only. They leave out the uncertainty of the judge's
  measured rates.
- One judge shared by requester, verifier and challenger, so A, C and B-pays coincide at
  r = 0 by construction.
- The arbiter is always right.
- At the measured level the runner applies one FAR to every faulty type. Wrongful
  payments must not be split by worker type or task family (`docs/AGENTS.md`).
- Anvil has no mempool and no latency. Blocks to finality counts blocks, not time.
- Not run: the Sepolia replication and the BudgetGuard compromise scenarios.
- Not shown: the bond-aware challenger (`model.bond_aware_reward()`).
  - Its decision depends on the task value through the bond, so it has no place in
    Figure 2, where the value is fixed. In E3 it was left out for time.
  - It needs no runs of its own. It makes one fixed decision per setting, so each of its
    points equals either the B-pays or the B-none run of that setting.
  - Every figure shows the basic challenger only, which challenges whenever the bond
    exceeds its gas cost and ignores the risk of losing its own bond.
