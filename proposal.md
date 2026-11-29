CSCI 435 Blockchain and Cryptocurrencies, Research Track Project, Stage 3
Topic: Decentralized payments and coordination for agent economies

INTRODUCTION
AI agents built on large language models (LLMs) are starting to buy services from each
other. An orchestrating agent splits a job into subtasks, hires specialised agents to
complete them, and pays them on delivery. Blockchains suit this well, because agents can
hold keys without a legal identity, smart contracts can hold payments in escrow, and very
small payments are possible [1], [2]. These payments are tiny in practice: on one x402
settlement router on Base, the median agent payment was US$0.0012 [3]. The agents on
both sides are unreliable, however. They hallucinate, can be prompt-injected, and may
never deliver [4], [5], [14]–[16]. A settlement mechanism must therefore decide cheaply, and without
a trusted intermediary, whether delegated work deserves payment. This project measures how
well different on-chain mechanisms make that decision, and what it costs.

RELATED WORK AND RESEARCH GAP
Proposals for an agent economy call for escrow, stake and verification but do not test
them. Xu's architecture releases escrowed payment when the worker submits a proof of
completion, yet the same paper treats the verification of agents' work as an open oracle
problem [1] (for oracle designs in general, see [17]). Gong identifies bounded autonomy as
the central design question and argues
for spending limits enforced at the wallet [2]. Hu and Chen let insurers stake on behalf
of agents, prove that honesty is an equilibrium when the verifier is always correct, and
do not measure the losses [4].

Implemented systems use smart contracts to coordinate and reward multi-agent work, for
example in AI model training [6], manufacturing control [7] and economic agent frameworks
[8]. However, they were designed for cooperative participants. Blockchain crowdsourcing
systems do escrow rewards between requesters and workers and guard against cheating on
both sides [18]–[20], but each proposes one design for human crowd work rather than
comparing settlement rules. ClawCoin, the closest
system, settles multi-hop delegations between LLM agents atomically [9], but it addresses
the unit of account. Its escrow pays out on the worker's own receipt, and its authors note
that their token cannot resolve uncertainty about service quality. Surveys map the threats
[10] and open challenges [11] of on-chain agents, and one proposes benchmarks [10], but they report no comparison of
settlement rules. Emerging standards define registries for posting validations of agent
work [12], but leave the settlement rule open.

Research gap. Agent-economy proposals argue that escrow, stake and verification are needed
because LLM agents are unreliable, and implemented smart-contract coordination systems
assume cooperative participants or propose a single design, yet no study has measured on
one testbed how alternative
on-chain settlement mechanisms trade gas cost against wrongful payments and honest-party
losses when hired agents fail or misbehave.

RESEARCH QUESTION
RQ: When AI agents hire other AI agents on-chain, how do requester-approve,
verifier-attested and optimistic-stake settlement compare on wrongful payments,
honest-party losses and gas cost as the share of faulty agents grows?

SQ1 (cost): What gas does each mechanism use per settled task, and how many blocks does it take to reach finality? At dated L1 and L2 gas prices, above what task value is each mechanism's extra cost worth paying?
SQ2 (trust): How do the wrongful-payment and honest-loss rates change with the share of faulty workers (0-50%) and with verifier accuracy, when that accuracy is set to the error rates measured for a real LLM judge?
SQ3 (bounded autonomy): How much loss from a compromised orchestrator does a contract-level spending guard prevent, and at what gas overhead?
METHODOLOGY Testbed. We write Solidity contracts with Foundry and OpenZeppelin. All three mechanisms share one task life-cycle: created, accepted, submitted, then paid or refunded. Payment is in a mock ERC-20 stablecoin. Python agents built with web3.py act as the orchestrator, the workers, a verifier and challengers. Every task runs as real transactions on a local Anvil chain, so gas is measured, not modelled. Time windows are counted in blocks, which keeps runs deterministic.
Mechanisms. (A) Requester-approve, the baseline: the hiring agent approves or rejects the
work, and a worker whose requester stays silent past a deadline can claim payment. (C)
Verifier-attested: a designated verifier agent passes or fails the work and is paid a fee.
(B) Optimistic stake, which follows optimistic fair exchange [21]–[23] and challenge-based
rollups [24]: the worker posts a bond, and payment is released after a challenge
window unless someone challenges it. A fixed arbiter settles challenges, and the loser's
bond is slashed. Challengers act only when they detect a fault and expect a reward larger
than their gas cost, because rational verifiers skip checks that do not pay [25], [26].
For SQ3, a BudgetGuard contract holds the orchestrator's funds and
enforces a per-task cap, a per-epoch budget and an allowlist of escrow contracts. We
compare losses in scripted compromise scenarios with and without it.

Agents and faults. Workers are honest, lazy, plausible-but-wrong, or absent. Requesters
are honest or free-riding: a free-rider rejects good work to get its payment back. Each
judge (the requester in A, the verifier in C) has a false-accept rate and a false-reject
rate. We measure both rates for one real LLM judge (Anthropic API or a local Ollama model)
on about 150 tasks with known answers, and cache every response so the result can be
reproduced.

Metrics and design. We measure:
- the wrongful-payment rate: paid faulty tasks divided by all faulty tasks
- the honest-loss rate: unpaid honest tasks divided by all honest tasks
- gas per settled task, summed over all of that task's transactions
- blocks to finality

Gas is priced at L1 and L2 (rollup [27]) gas prices taken from a dated public snapshot, which is saved with the results. The experiment crosses 3 mechanisms, 6
faulty-worker shares, 4 judge-accuracy levels (one of them the measured level) and 10
seeds, with 200 tasks per run. We report means with 95% confidence intervals. About 30
tasks per mechanism are repeated on Sepolia to confirm the gas figures and to observe real
latency.

Validation. Foundry fuzz and invariant tests check that tokens are conserved and that no
task is paid twice. Slither [28] scans the contracts. An analytic model predicts the expected
rate for every setting, and any on-chain result outside its confidence interval is treated
as a bug.

EXPECTED RESULTS
The main result is the following figure, whose caption we fix before any data exist:

Figure 2. Wrongful-payment rate vs. share of faulty workers (0-50%) for
requester-approve (A), verifier-attested (C) and optimistic-stake (B) settlement. 200
tasks per point on a local Anvil chain with fixed seeds; mean and 95% CI over 10
seeds; verifier accuracy set to the rate measured for the LLM judge. Inset: gas per
settled task.

We expect three things:
- Requester-approve will be cheapest but will expose honest workers to free-riding
requesters.
- Verifier-attested settlement will track the judge's error rates, at the price of a
fee.
- Optimistic stake will work for valuable tasks but fail for micro-tasks, where a
challenge costs more gas than it can recover.

All results, including negative ones, are reported against the baseline.

FEASIBILITY AND PLAN
All tools are on the course list. We implement no cryptography. [Week 6 spike: we settled
one task through a toy escrow from Python on Anvil, on Windows (WSL) and macOS, using ___
gas in total. Replace this with what actually happened.]

Roles. M1 (backend) builds the agents and the LLM calibration. M2 (backend) builds the
chain client, the runner and the metrics. M3 builds and tests the contracts.
Schedule. We build and measure in Weeks 8-12, start writing in Week 11, finish the full
draft at the end of Week 13, and submit in Week 14. If mechanism B is not working by Week
10, the paper compares A and C only. If time runs short, SQ3 is dropped.

LIMITATIONS
Scripted agents with set fault rates stand in for real LLM agents. Only the judge is a
real model, and its error rates may depend on the model, prompt and scaffold [13]. LLM
judges are also sensitive to answer order and other biases [29], [30].
Mechanism B relies on one trusted arbiter. Anvil has no network latency or mempool
competition, so latency comes only from the small Sepolia replication, and L2 costs are
estimates. Delegation is mainly one level deep.

REFERENCES

[1] M. Xu, "The Agent Economy: A Blockchain-Based Foundation for Autonomous AI Agents,"
arXiv preprint arXiv:2602.14219, Feb. 2026.
[2] H. Gong, "Agent-to-Agent Finance: Blockchain Payments and Trust Infrastructure for
Autonomous AI Agents," arXiv preprint arXiv:2607.00245, v2, Sep. 2026.
[3] Y. Shen, J. Zhang, Z. Shao, W. Luo, Y. Wang, T. Chen, L. Bao, and J. Chen, "Web3 x AI
Agents: Landscape, Integrations, and Foundational Challenges," arXiv preprint
arXiv:2508.02773, v4, Oct. 2026.
[4] B. Hu and B. Chen, "Insured Agents: A Decentralized Trust Insurance Mechanism for
Agentic Economy," arXiv preprint arXiv:2512.08737, Dec. 2025.
[5] B. Hu, Y. Liu, and H. Rong, "Trustless Autonomy: Understanding Motivations, Benefits,
and Governance Dilemmas in Self-Sovereign Decentralized AI Agents," arXiv preprint
arXiv:2505.09757, v2, Sep. 2025.
[6] L. Ouyang, Y. Yuan, and F.-Y. Wang, "Learning Markets: An AI Collaboration Framework
Based on Blockchain and Smart Contracts," IEEE Internet Things J., vol. 9, no. 16, pp.
14273-14286, Aug. 2022, doi: 10.1109/JIOT.2020.3032706.
[7] J. Leng, W. Sha, Z. Lin, J. Jing, Q. Liu, and X. Chen, "Blockchained smart contract
pyramid-driven multi-agent autonomous process control for resilient individualised
manufacturing towards Industry 5.0," Int. J. Prod. Res., vol. 61, no. 13, pp.
4302-4321, 2023, doi: 10.1080/00207543.2022.2089929.
[8] D. Minarsch, M. Favorito, S. A. Hosseini, Y. Turchenkov, and J. Ward, "Autonomous
Economic Agent Framework," in Engineering Multi-Agent Systems (Lecture Notes in
Computer Science). Springer, 2022, pp. 237-253, doi: 10.1007/978-3-030-97457-2_14.
[9] S. Li, C. Zhang, H. Yu, Y. T. Hou, and W. Lou, "ClawCoin: An Agentic AI-Native
Cryptocurrency for Decentralized Agent Economies," arXiv preprint arXiv:2604.19026,
Apr. 2026.
[10] S. Alqithami, "Autonomous Agents on Blockchains: Standards, Execution Models, and
Trust Boundaries," arXiv preprint arXiv:2601.04583, Jan. 2026.
[11] M. M. Karim, D. H. Van, S. Khan, Q. Qu, and Y. Kholodov, "AI Agents Meet Blockchain:
A Survey on Secure and Scalable Collaboration for Multi-Agents," Future Internet, vol.
17, no. 2, Art. no. 57, Feb. 2025, doi: 10.3390/fi17020057.
[12] M. De Rossi, D. Crapis, J. Ellis, and E. Reppel, "ERC-8004: Trustless Agents,"
Ethereum Request for Comments (Draft), Aug. 2025. [Online]. Available:
https://github.com/ethereum/ERCs/blob/master/ERCS/erc-8004.md (accessed Oct. 16,
2026).
[13] C. Peng, L. Wu, and Y. Zhou, "Re-Evaluating EVMBench: Are AI Agents Ready for Smart
Contract Security?," arXiv preprint arXiv:2603.10795, Mar. 2026.
[14] K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz, "Not What
You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect
Prompt Injection," in Proc. 16th ACM Workshop Artif. Intell. Secur. (AISec), 2023, pp.
79-90, doi: 10.1145/3605764.3623985.
[15] E. Debenedetti, J. Zhang, M. Balunovic, L. Beurer-Kellner, M. Fischer, and F. Tramer,
"AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for
LLM Agents," in Adv. Neural Inf. Process. Syst. (NeurIPS), Datasets and Benchmarks Track,
vol. 37, 2024.
[16] M. Cemri et al., "Why Do Multi-Agent LLM Systems Fail?," in Adv. Neural Inf. Process.
Syst. (NeurIPS), Datasets and Benchmarks Track, 2025.
[17] S. Eskandari, M. Salehi, W. C. Gu, and J. Clark, "SoK: Oracles from the Ground Truth to
Market Manipulation," in Proc. 3rd ACM Conf. Adv. Financial Technol. (AFT), 2021, pp.
127-141, doi: 10.1145/3479722.3480994.
[18] M. Li, J. Weng, A. Yang, W. Lu, Y. Zhang, L. Hou, J.-N. Liu, Y. Xiang, and R. H. Deng,
"CrowdBC: A Blockchain-Based Decentralized Framework for Crowdsourcing," IEEE Trans.
Parallel Distrib. Syst., vol. 30, no. 6, pp. 1251-1266, Jun. 2019, doi:
10.1109/TPDS.2018.2881735.
[19] Y. Lu, Q. Tang, and G. Wang, "ZebraLancer: Private and Anonymous Crowdsourcing System
atop Open Blockchain," in Proc. IEEE 38th Int. Conf. Distrib. Comput. Syst. (ICDCS),
2018, pp. 853-865, doi: 10.1109/ICDCS.2018.00087.
[20] Y. Lu, Q. Tang, and G. Wang, "Dragoon: Private Decentralized HITs Made Practical," in
Proc. IEEE 40th Int. Conf. Distrib. Comput. Syst. (ICDCS), 2020, pp. 910-920, doi:
10.1109/ICDCS47774.2020.00084.
[21] N. Asokan, M. Schunter, and M. Waidner, "Optimistic Protocols for Fair Exchange," in
Proc. 4th ACM Conf. Comput. Commun. Secur. (CCS), 1997, pp. 7-17, doi:
10.1145/266420.266426.
[22] S. Dziembowski, L. Eckey, and S. Faust, "FairSwap: How To Fairly Exchange Digital
Goods," in Proc. ACM SIGSAC Conf. Comput. Commun. Secur. (CCS), 2018, pp. 967-984, doi:
10.1145/3243734.3243857.
[23] L. Eckey, S. Faust, and B. Schlosser, "OptiSwap: Fast Optimistic Fair Exchange," in
Proc. 15th ACM Asia Conf. Comput. Commun. Secur. (ASIA CCS), 2020, pp. 543-557, doi:
10.1145/3320269.3384749.
[24] H. Kalodner, S. Goldfeder, X. Chen, S. M. Weinberg, and E. W. Felten, "Arbitrum:
Scalable, Private Smart Contracts," in Proc. 27th USENIX Secur. Symp., 2018, pp.
1353-1370.
[25] L. Luu, J. Teutsch, R. Kulkarni, and P. Saxena, "Demystifying Incentives in the
Consensus Computer," in Proc. 22nd ACM SIGSAC Conf. Comput. Commun. Secur. (CCS), 2015,
pp. 706-719, doi: 10.1145/2810103.2813659.
[26] A. Mamageishvili and E. W. Felten, "Incentive Schemes for Rollup Validators," in
Mathematical Research for Blockchain Economy (MARBLE 2023) (Lecture Notes in Operations
Research). Springer, 2023, pp. 48-61, doi: 10.1007/978-3-031-48731-6_3.
[27] L. Gudgeon, P. Moreno-Sanchez, S. Roos, P. McCorry, and A. Gervais, "SoK: Layer-Two
Blockchain Protocols," in Financial Cryptography and Data Security (FC 2020) (Lecture
Notes in Computer Science, vol. 12059). Springer, 2020, pp. 201-226, doi:
10.1007/978-3-030-51280-4_12.
[28] J. Feist, G. Grieco, and A. Groce, "Slither: A Static Analysis Framework for Smart
Contracts," in Proc. IEEE/ACM 2nd Int. Workshop Emerg. Trends Softw. Eng. Blockchain
(WETSEB), 2019, pp. 8-15, doi: 10.1109/WETSEB.2019.00008.
[29] L. Zheng et al., "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena," in Adv.
Neural Inf. Process. Syst. (NeurIPS), Datasets and Benchmarks Track, vol. 36, 2023.
[30] P. Wang et al., "Large Language Models are not Fair Evaluators," in Proc. 62nd Annu.
Meeting Assoc. Comput. Linguistics (ACL), 2024, pp. 9440-9450, doi:
10.18653/v1/2024.acl-long.511.