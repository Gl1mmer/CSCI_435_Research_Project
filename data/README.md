Input data (Amangeldi, Yernur): the task set, the LLM judge cache and the dated gas-price snapshot.

`tasks.jsonl` is the task set: 150 short tasks, 30 in each of five families
(multiplication, date arithmetic, letter counting, sorting, making change). Each line holds
a question, its answer, and the three outputs a worker can submit: `correct`,
`plausible_wrong` (the answer with one typical slip) and `junk` (no answer at all).
`python scripts/make_tasks.py` writes it from seed 435, and the same seed always gives the
same file. The tasks are generated, not taken from a dataset. Every answer is computed
exactly, and `tests/test_tasks.py` works each one out again from the question text.
