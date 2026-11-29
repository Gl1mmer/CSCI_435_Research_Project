# Sources

What each source in [links.md](links.md) is, where [proposal.md](proposal.md) cites it,
what it is cited for, and what it means for the testbed. Checked on 2026-11-17 against
Crossref, arXiv and the publishers' own pages (section 5 says how).

Notation: **[n]** is the reference number in proposal.md, **Ln** the entry number in
links.md. Line numbers are those of proposal.md on 2026-11-17 and move when it is edited.

## 1. Overview

- links.md has 43 entries and no duplicates. 30 are cited in proposal.md (section 2),
  13 are not (section 4).
- All 43 are real: title, authors, venue and year match the published record.
- Six fixes to proposal.md came out of the check. All were applied on 2026-11-17:
  1. **[3], line 10.** The median is US$0.0012 (90th percentile US$0.0057) over 432,913
     settlements on the x402 SettlementRouter on Base up to 1 Sep 2026, and the paper
     calls it a lower bound. Was "about US$0.001"; now "US$0.0012".
  2. **[1], line 19.** Xu does not use the word "unsolved". Section 5.1 ("The Oracle
     Problem 2.0") asks who attests that a task was completed and says new oracle
     primitives are needed. Was "calls ... an unsolved oracle problem"; now "treats ...
     as an open oracle problem".
  3. **[11], line 35.** From its abstract, Karim et al. list research challenges and
     future directions, but neither map threats nor propose benchmarks; only [10] does
     both. Now: "Surveys map the threats [10] and open challenges [11] of on-chain
     agents, and one proposes benchmarks [10], but they report no comparison of
     settlement rules."
  4. **[16], line 176.** The NeurIPS page only says "2025 Spotlight Poster", so the
     "Datasets and Benchmarks Track" label was dropped for a while. The OpenReview page,
     checked by hand on 2026-11-17, gives the venue as NeurIPS 2025 Datasets and
     Benchmarks Track (spotlight), so the label is back and the reference is as before.
  5. **[27], line 80.** Gudgeon et al. survey layer-two protocols; they give no gas
     prices. Now [27] is cited for rollups only, and the sentence says the prices come
     from a dated public snapshot saved with the results. That snapshot still has to be
     chosen and saved when the runner prices gas.
  6. **[4], line 24.** The paper has no empirical results and lists loss distributions
     under its research agenda, but never says "future work". Was "leave the
     measurement of losses to future work"; now "do not measure the losses".

## 2. Index of the cited sources

| Ref | Links | Source | Cited at (proposal.md) |
|-----|-------|--------|------------------------|
| [1] | L3 | Xu 2026, The Agent Economy (arXiv) | Intro l. 9; Related work l. 19-20 |
| [2] | L2 | Gong 2026, Agent-to-Agent Finance (arXiv) | Intro l. 9; Related work l. 22 |
| [3] | L41 | Shen et al. 2026, Web3 x AI Agents (arXiv) | Intro l. 10 |
| [4] | L15 | Hu & Chen 2025, Insured Agents (arXiv) | Intro l. 12; Related work l. 24 |
| [5] | L23 | Hu, Liu & Rong 2025, Trustless Autonomy (arXiv) | Intro l. 12 |
| [6] | L4 | Ouyang, Yuan & Wang 2022, Learning Markets (IEEE IoT J.) | Related work l. 27 |
| [7] | L10 | Leng et al. 2023, smart contract pyramid for Industry 5.0 (Int. J. Prod. Res.) | Related work l. 27 |
| [8] | L18 | Minarsch et al. 2022, Autonomous Economic Agent Framework (EMAS, LNCS) | Related work l. 28 |
| [9] | L14 | Li et al. 2026, ClawCoin (arXiv) | Related work l. 32 |
| [10] | L42 | Alqithami 2026, Autonomous Agents on Blockchains (arXiv) | Related work l. 35 |
| [11] | L7 | Karim et al. 2025, AI Agents Meet Blockchain (Future Internet) | Related work l. 35 |
| [12] | L43 | De Rossi et al. 2025, ERC-8004: Trustless Agents (draft) | Related work l. 37 |
| [13] | L6 | Peng, Wu & Zhou 2026, Re-Evaluating EVMBench (arXiv) | Limitations l. 123 |
| [14] | L24 | Greshake et al. 2023, indirect prompt injection (AISec) | Intro l. 12 |
| [15] | L25 | Debenedetti et al. 2024, AgentDojo (NeurIPS D&B) | Intro l. 12 |
| [16] | L26 | Cemri et al. 2025, Why Do Multi-Agent LLM Systems Fail? (NeurIPS D&B) | Intro l. 12 |
| [17] | L27 | Eskandari et al. 2021, SoK: Oracles (AFT) | Related work l. 20 |
| [18] | L28 | Li et al. 2019, CrowdBC (IEEE TPDS) | Related work l. 30 |
| [19] | L29 | Lu, Tang & Wang 2018, ZebraLancer (ICDCS) | Related work l. 30 |
| [20] | L30 | Lu, Tang & Wang 2020, Dragoon (ICDCS) | Related work l. 30 |
| [21] | L31 | Asokan, Schunter & Waidner 1997, Optimistic Protocols for Fair Exchange (CCS) | Methodology l. 58 |
| [22] | L32 | Dziembowski, Eckey & Faust 2018, FairSwap (CCS) | Methodology l. 58 |
| [23] | L33 | Eckey, Faust & Schlosser 2020, OptiSwap (ASIA CCS) | Methodology l. 58 |
| [24] | L34 | Kalodner et al. 2018, Arbitrum (USENIX Security) | Methodology l. 59 |
| [25] | L35 | Luu et al. 2015, Demystifying Incentives in the Consensus Computer (CCS) | Methodology l. 62 |
| [26] | L36 | Mamageishvili & Felten 2023, Incentive Schemes for Rollup Validators (MARBLE) | Methodology l. 62 |
| [27] | L37 | Gudgeon et al. 2020, SoK: Layer-Two Blockchain Protocols (FC) | Methodology l. 80 |
| [28] | L38 | Feist, Grieco & Groce 2019, Slither (WETSEB) | Methodology l. 87 |
| [29] | L39 | Zheng et al. 2023, Judging LLM-as-a-Judge (NeurIPS D&B) | Limitations l. 124 |
| [30] | L40 | Wang et al. 2024, Large Language Models are not Fair Evaluators (ACL) | Limitations l. 124 |

## 3. What each source does for the project

Grouped by the job it does. "Sandbox" means the testbed in this repository: the escrow
contracts in `contracts/src/`, the scripted agents in `src/agentpay/agents.py`, the
analytic model in `src/agentpay/model.py`, and the runner and LLM judge still to be built.

### 3.1 Why agents need a settlement rule (motivation)

**[1] Xu, The Agent Economy.**
- Cited for: blockchains suit agent payments (agents hold keys without a legal identity,
  contracts hold escrow, micropayments are possible). Its architecture releases escrow
  when the worker submits a proof of completion, while the same paper treats verifying
  agents' work as an open oracle problem.
- Checked: section 3.2 describes the proof-of-completion escrow but no mechanism for
  checking the proof; section 5.1 is the oracle problem.
- Sandbox: this is the problem the three escrows answer. The contracts store only a hash
  of the result and never know whether the work is right (docs/DESIGN.md section 1), so
  who judges the work is exactly what separates A, C and B.

**[2] Gong, Agent-to-Agent Finance.**
- Cited for: bounded autonomy is the central design question; spending limits belong
  at the wallet.
- Checked: the abstract names bounded autonomy as the decisive design question; section
  4.4 puts hard limits (spending caps, time limits, asset restrictions) as close to the
  wallet as possible, so they hold even if the orchestration layer misbehaves.
- Sandbox: the specification behind `BudgetGuard` (SQ3). Its per-task cap, per-epoch
  budget and escrow allowlist are Gong's spending cap, time limit and asset restriction.
  SQ3 tests Gong's argument: how much loss the guard prevents, and at what gas cost.

**[3] Shen et al., Web3 x AI Agents.**
- Cited for: agent payments are tiny in practice.
- Checked: section 5.5 (figures in section 1, fix 1).
- Sandbox: sets the payment scale. `MockUSD` has 6 decimals, so US$0.001 is 1,000 units
  (docs/DESIGN.md section 1). It anchors the low end of the task-value axis in SQ1 and
  the expectation that B fails for micro-tasks: a 10% bond on such a task is 100 units
  (US$0.0001), so whenever a challenge transaction costs more than that,
  `challenger_challenges` in agents.py never challenges and B pays every faulty
  submission (`k` false in model.py).

**[4] Hu & Chen, Insured Agents.**
- Cited for: insurers stake on behalf of agents; honesty is an equilibrium when the
  verifier is always correct; losses are not measured.
- Checked: insurer agents post stake for operational agents; Theorem 3.1 assumes the
  verifier is never wrong; the paper reports no experiments.
- Sandbox: B's bond and slashing is the stake idea. In B our arbiter is always right
  (`arbiter_rules_for_worker` in agents.py), as Hu & Chen's verifier is, but the
  challenger who has to notice the fault uses an imperfect judge; C puts the imperfect
  judge in the verifier's seat. The judge-accuracy axis (four FAR/FRR levels, one of
  them measured) is the part Hu & Chen assume away.

**[5] Hu, Liu & Rong, Trustless Autonomy.**
- Cited for: agents are unreliable.
- Checked: an interview study of builders of decentralized AI agents; the abstract names
  LLM reliability problems such as hallucination as being in tension with trustless
  autonomy.
- Sandbox: motivation only. It supports having faulty worker types at all, qualitatively;
  it gives no failure rates.

**[14] Greshake et al., indirect prompt injection.**
- Cited for: agents can be prompt-injected.
- Sandbox: the threat behind SQ3's compromised orchestrator, whose everyday key
  `BudgetGuard` assumes is at risk (docs/DESIGN.md section 7). Injection through content
  the agent reads is a realistic way an orchestrator ends up paying an attacker.

**[15] Debenedetti et al., AgentDojo.**
- Cited for: prompt injection against tool-using agents is measurable and common.
- Sandbox: same role as [14]. Its attack tasks are a possible source for the scripted
  compromise scenarios in SQ3, so that they are not invented by us.

**[16] Cemri et al., Why Do Multi-Agent LLM Systems Fail?**
- Cited for: multi-agent LLM systems fail often, in recurring ways.
- Checked: a taxonomy of 14 failure modes in 3 categories (one of them task
  verification), built from more than 1,600 annotated traces across 7 frameworks.
  OpenReview lists it in the NeurIPS 2025 Datasets and Benchmarks Track (spotlight).
- Sandbox: grounds the faulty worker types (`lazy`, `plausible_wrong`, `no_show` in
  agents.py). The split between them (`FAULT_MIX`, roughly a third each) has no source
  yet; the taxonomy's failure-mode frequencies could justify or replace it.

### 3.2 What exists already (related work and the gap)

**[6] Ouyang et al., [7] Leng et al., [8] Minarsch et al.**
- Cited for: implemented systems that coordinate and reward multi-agent work with smart
  contracts (AI model training, manufacturing control, economic agents), designed for
  cooperative participants.
- Checked: read in full by the authors. The paper does not keep the "cooperative
  participants" reading; it describes each system in its own terms.
- Sandbox: contrast. The free-riding requester and the three faulty worker types are what
  these systems do not model.

**[9] Li et al., ClawCoin.**
- Cited for: the closest system. It settles multi-hop delegations atomically, its escrow
  pays out on the worker's own signed receipt, and its authors say the token cannot
  resolve uncertainty about service quality.
- Checked: all three points, in the paper's own terms.
- Sandbox: an escrow that pays on the worker's receipt pays every worker that submits.
  That is what B turns into when no challenge pays (`k` false in model.py), so
  ClawCoin's settlement rule is one cell of our grid and the paper can say what it costs.

**[10] Alqithami, [11] Karim et al.**
- Cited for: surveys that map the threats [10] and open challenges [11] of on-chain
  agents, one of which proposes benchmarks [10], but neither compares settlement rules.
- Checked: [10] has a threat model for agent transaction pipelines (prompt injection,
  policy misuse, key compromise, collusion) and proposes an evaluation suite and
  benchmarks without results. [11] covers challenges and future directions (see fix 3).
  Neither compares settlement rules.
- Sandbox: positioning only. The key-compromise and policy-misuse threats in [10] are the
  ones SQ3 scripts.

**[12] ERC-8004: Trustless Agents.**
- Cited for: standards define registries for posting validations of agent work but leave
  the settlement rule open.
- Checked: Draft, created 2025-08-13. The Validation Registry records validators'
  responses and puts incentives and slashing outside its scope.
- Sandbox: C's verifier is the role ERC-8004 calls a validator. Our escrows are the
  settlement rule the standard leaves open; a verifier in C could later post its verdict
  to an ERC-8004 registry. No code depends on it.

**[17] Eskandari et al., SoK: Oracles.**
- Cited for: oracle designs in general.
- Sandbox: the requester in A, the verifier in C and the arbiter in B are all oracles that
  bring an off-chain fact (was the work good?) on-chain. The SoK's trust models frame the
  limitation that C trusts one verifier and B one arbiter.

**[18] CrowdBC, [19] ZebraLancer, [20] Dragoon.**
- Cited for: blockchain crowdsourcing escrows rewards between requesters and workers and
  guards against cheating on both sides, but each paper proposes one design for human
  crowd work.
- Checked: ZebraLancer guarantees that a worker who submits is paid under the announced
  policy and that a requester pays no more than the data deserve; Dragoon aims at the
  same fairness between requesters and workers and compares its on-chain cost with
  Mechanical Turk's fee.
- Sandbox: the nearest prior art for the requester-worker escrow. A requester that
  refuses to pay for good work is our `free_rider` (agents.py), and mechanism A is the
  plain escrow these designs protect against. Dragoon's cost comparison is a precedent
  for SQ1's question of when the extra gas is worth paying.

### 3.3 Where mechanism B comes from

**[21] Asokan et al., [22] FairSwap, [23] OptiSwap.**
- Cited for: B follows optimistic fair exchange.
- Sandbox: B's structure. Settle without a third party when nobody objects, and call the
  arbiter only on a dispute: `finalize` is the optimistic path, `challenge` then
  `resolve` the dispute path (`OptimisticStakeEscrow.sol`). FairSwap and OptiSwap settle
  disputes with proofs of misbehaviour instead of a trusted party; we use one fixed
  arbiter, which is the limitation on proposal line 125.

**[24] Kalodner et al., Arbitrum.**
- Cited for: challenge-based rollups.
- Sandbox: the challenge window, the bonds and the slashing of the loser
  (`challengeWindow_`, `bondBps_`, loser's bond to the winner; docs/DESIGN.md section 6).

**[25] Luu et al., [26] Mamageishvili & Felten.**
- Cited for: rational verifiers skip checks that do not pay (Luu et al. call it the
  verifier's dilemma; Mamageishvili & Felten study it for rollup validators).
- Sandbox: the challenger rule `challenger_challenges` in agents.py, which challenges only
  when its judge flags the work and the reward (the worker's bond) exceeds its gas cost,
  and the `k` switch in model.py. This is what drives the expectation that B fails on
  micro-tasks.

### 3.4 Measuring cost and checking the testbed

**[27] Gudgeon et al., SoK: Layer-Two Blockchain Protocols.**
- Cited for: what a rollup (L2) is, in the sentence on pricing gas at L1 and L2.
- Sandbox: background on rollups for the L1 versus L2 comparison in SQ1. It gives no gas
  prices; those come from a dated snapshot still to be chosen (fix 5).

**[28] Feist et al., Slither.**
- Cited for: static analysis of the contracts.
- Sandbox: run on all contracts; the output is in docs/slither-report.md, with no
  findings in this project's own code (docs/DESIGN.md section 10). Covers SRS NFR-03.

### 3.5 The LLM judge

**[13] Peng et al., Re-Evaluating EVMBench.**
- Cited for: a judge's error rates may depend on model, prompt and scaffold.
- Checked: extends EVMBench to 26 configurations over 4 model families and 3 scaffolds,
  and the results change with the scaffold. The evidence is about auditing agents, not
  judges, so it supports the sentence by analogy.
- Sandbox: the reason to sweep four judge-accuracy levels besides the measured one,
  instead of treating one model's FAR and FRR as fixed (`JudgeRates` in agents.py).

**[29] Zheng et al., [30] Wang et al.**
- Cited for: LLM judges are sensitive to answer order and other biases.
- Sandbox: the judge calibration (SRS FR-08: about 150 labelled tasks, cached responses;
  not built yet). [29] is the standard way to measure agreement between an LLM judge and
  a ground truth. [30] shows position bias: if the judge's prompt shows a reference
  answer next to the submission, fix or randomise their order, and keep the prompt in the
  cache with each response.

## 4. Entries in links.md that proposal.md does not cite

| Links | Source | Relevance | Suggestion |
|-------|--------|-----------|------------|
| L5 | Jin, Ye, Lee & Qiao 2024, DeCoAgent (IEEE Access, vol. 12) | High | Cite in related work next to [6]-[8]. LLM agents register, discover each other and receive tasks through Ethereum smart contracts, and the paper argues that earlier multi-agent systems assume honest participants. Its Verificator module checks the agent's own LLM-generated workflow (with RAG), not work delivered by another agent, and the text read has no escrow or payment rule. It supports the gap, but "designed for cooperative participants" does not describe it, so it needs its own sentence. |
| L19 | Tan & Huang 2025, The AI Agent Economy (Agentic AI, Progress in IS, Springer) | Medium | Background for the introduction. Metadata only. |
| L20 | Ante 2026, Autonomous AI agents in decentralized finance (Technol. Forecast. Soc. Change) | Medium | Background for the introduction or related work. Metadata only. |
| L8 | Hughes et al. 2025, AI Agents and Agentic Systems: A Multi-Expert Analysis (J. Comput. Inf. Syst.) | Low | Only if the paper needs a definition of an AI agent. |
| L9 | Sapkota, Roumeliotis & Karkee 2026, AI Agents vs. Agentic AI (Information Fusion) | Low | Same as L8. |
| L22 | Yu et al. 2024, Blockchain-based AI Agent and Autonomous World Infrastructure (IEEE CAI) | Low | Agents in on-chain virtual worlds; tangential. |
| L21 | Calvaresi et al. 2019, Explainable Multi-Agent Systems Through Blockchain (EXTRAAMAS, LNCS) | Low | Pre-LLM agents; tangential. |
| L17 | Sadykhov et al. 2023, DeTEcT: token pricing and governance (Frontiers in Blockchain) | Low | Token economics, not settlement. |
| L1 | Eymann 2001, Decentralized Economic Coordination in Multi-Agent Systems (Information Age Economy) | Not relevant | No blockchain, pre-LLM. At most a historical note on agent markets. |
| L11 | Zhabelova et al. 2013, consensus for decentralized economic dispatch in a smart grid (IECON) | Not relevant | Power systems. |
| L12 | Adeyanju & Canha 2021, multi-area economic dispatch (Electr. Power Syst. Res.) | Not relevant | Power systems. |
| L13 | Agent-based model of economic inclusiveness in decentralized economies (Research Square preprint) | Not relevant | Unreviewed preprint; the page shows no authors or date. |
| L16 | Riccetti, Russo & Gallegati 2014, agent-based macroeconomic model (J. Econ. Interact. Coord.) | Not relevant | Macroeconomics. |

The five "not relevant" entries and the low ones can be dropped from links.md or moved
under a heading such as "read, not used"; that is the team's call.

## 5. How the check was done

- DOIs: looked up in the Crossref REST API (`api.crossref.org/works/<doi>`). ScienceDirect
  links were resolved to their DOIs through Crossref's `alternative-id` filter.
- arXiv IDs: the arXiv export API. The claims made about [1], [2], [3], [4] and [9] were
  checked against the papers' full HTML text.
- IEEE Xplore, NeurIPS, USENIX, MDPI, Research Square and GitHub pages were opened
  directly. One ScienceDirect page showed a captcha, so that entry (L20) was identified
  through Crossref only.
- Full texts: this first pass compared some entries with their metadata or abstracts
  only. The authors have since opened and read every source the paper cites.
