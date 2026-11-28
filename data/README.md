Input data (Amangeldi, Yernur): the task set, the LLM judge cache and the dated gas-price snapshot.

`tasks.jsonl` is the task set: 150 short tasks, 30 in each of five families
(multiplication, date arithmetic, letter counting, sorting, making change). Each line holds
a question, its answer, and the three outputs a worker can submit: `correct`,
`plausible_wrong` (the answer with one typical slip) and `junk` (no answer at all).
`python scripts/make_tasks.py` writes it from seed 435, and the same seed always gives the
same file. The tasks are generated, not taken from a dataset. Every answer is computed
exactly, and `tests/test_tasks.py` works each one out again from the question text.

`judge_cache.jsonl` holds every reply of the LLM judge, one JSON line per call. Each line
gives:
- the task id and the output judged (`label`);
- the model, its Ollama ID (`model_digest`) and the server;
- the sha256 of the full prompt;
- the UTC time and the raw reply.

Lines are only ever appended. A reply is reused only when the model, ID, server, task,
output and prompt hash all match. A changed task, prompt or model is therefore asked
again, and the old replies stay as a record. The file has 915 lines:
- 15 replies of `llama3.2:3b` to the first prompt (its first pilot);
- 450 replies of `llama3.2:3b` to the current prompt;
- 450 replies of `qwen2.5:7b` to the current prompt.

`scripts/calibrate_judge.py` rebuilds both rates files from the cache without calling a
model (see the README).

`judge_rates.json` is the main judge's measurement (`qwen2.5:7b`). It holds:
- the error rates with their 95% intervals;
- the verdict counts per output type and per family;
- the model, its ID and the date;
- the hashes of the prompt template and the task file.

Aman's runner is to read it as `JudgeRates(far=far_mixed, frr=frr)`, the measured judge
level in E1. `judge_rates.llama3.2-3b.json` is the same record for `llama3.2:3b`, which
failed every output. It is kept as a negative result, and the runner is not to read it. A
`judge_rates.stub.json` comes from `--stub`, a fake judge for testing the pipeline, and is
never a measurement.
