import datetime
import re
from pathlib import Path

import pytest

from agentpay.agents import OUTPUT_OF
from agentpay.tasks import FAMILIES, WORDS, grade, load_tasks, make_tasks

TASKS = make_tasks()
TASK_FILE = Path(__file__).resolve().parents[1] / "data" / "tasks.jsonl"


# --- an independent solver: works the answer out from the question text alone ---------


def solve(question):
    """The answer to a question, read off its text, without the generator's numbers."""
    if m := re.fullmatch(r"What is (\d+) times (\d+)\? Reply with the number only\.", question):
        return str(int(m[1]) * int(m[2]))
    if m := re.fullmatch(
        r"What date is (\d+) days after (\d{4}-\d\d-\d\d)\? Reply in the form YYYY-MM-DD\.", question
    ):
        start = datetime.date.fromisoformat(m[2])
        return (start + datetime.timedelta(days=int(m[1]))).isoformat()
    if m := re.fullmatch(
        r'How many times does the letter "([a-z])" appear in "([a-z ]+)"\? Reply with the number only\.',
        question,
    ):
        return str(sum(1 for c in m[2] if c == m[1]))  # counted by hand, not with str.count
    if m := re.fullmatch(
        r"Sort these numbers from smallest to largest: ([\d, ]+)\. "
        r"Reply with the numbers separated by commas\.",
        question,
    ):
        return ", ".join(str(n) for n in sorted(int(n) for n in m[1].split(", ")))
    if m := re.fullmatch(
        r"Pens cost (\d+) cents each and notebooks cost (\d+) cents each\. "
        r"Mia buys (\d+) pens and (\d+) notebooks and pays with a (\d+)-dollar note\. "
        r"How much change does she get, in cents\? Reply with the number only\.",
        question,
    ):
        pen, notebook, pens, notebooks, note = (int(g) for g in m.groups())
        return str(100 * note - pens * pen - notebooks * notebook)
    raise ValueError(f"no family matches {question!r}")


@pytest.mark.parametrize(
    "question, answer",
    [  # worked out by hand
        ("What is 347 times 286? Reply with the number only.", "99242"),
        ("What date is 30 days after 2024-02-15? Reply in the form YYYY-MM-DD.", "2024-03-16"),
        ('How many times does the letter "r" appear in "strawberry mirror"? '
         "Reply with the number only.", "6"),
        ("Sort these numbers from smallest to largest: 30, 5, 120. "
         "Reply with the numbers separated by commas.", "5, 30, 120"),
        ("Pens cost 35 cents each and notebooks cost 120 cents each. Mia buys 3 pens and "
         "2 notebooks and pays with a 10-dollar note. How much change does she get, in cents? "
         "Reply with the number only.", "655"),
    ],
)
def test_the_solver_agrees_with_hand_worked_examples(question, answer):
    assert solve(question) == answer


# --- the set -------------------------------------------------------------------------


def test_the_set_has_150_tasks_30_per_family():
    assert len(TASKS) == 150
    for family in FAMILIES:
        assert sum(task["family"] == family for task in TASKS) == 30


def test_ids_and_questions_are_unique():
    assert len({task["id"] for task in TASKS}) == len(TASKS)
    assert len({task["question"] for task in TASKS}) == len(TASKS)


def test_a_larger_set_still_asks_nothing_twice():
    # Large enough that some letter-counting question comes up twice and is drawn again.
    tasks = make_tasks(per_family=500)
    assert len({task["question"] for task in tasks}) == len(tasks) == 2500


def test_same_seed_gives_the_same_set_and_another_seed_another():
    assert make_tasks(435) == TASKS
    assert make_tasks(436) != TASKS


def test_outputs_carry_the_labels_the_agents_use():
    labels = {label for label in OUTPUT_OF.values() if label is not None}
    assert all(set(task["outputs"]) == labels for task in TASKS)


def test_every_answer_follows_from_its_question():
    for task in TASKS:
        assert solve(task["question"]) == task["answer"], task["id"]


def test_only_the_correct_output_passes_the_grader():
    for task in TASKS:
        outputs = task["outputs"]
        assert grade(task, outputs["correct"]), task["id"]
        assert not grade(task, outputs["plausible_wrong"]), task["id"]
        assert not grade(task, outputs["junk"]), task["id"]


def test_the_wrong_output_is_one_slip_away_from_the_answer():
    for task in TASKS:
        answer, wrong = task["answer"], task["outputs"]["plausible_wrong"]
        family = task["family"]
        if family == "multiply":
            assert len(wrong) == len(answer) and wrong[0] == answer[0]
            assert sum(x != y for x, y in zip(answer, wrong)) == 1
            # Nor the last digit, which can be checked without multiplying.
            assert wrong[-1] == answer[-1]
        elif family == "date_add":
            gap = datetime.date.fromisoformat(wrong) - datetime.date.fromisoformat(answer)
            assert abs(gap.days) == 1
        elif family == "count_letter":
            assert abs(int(wrong) - int(answer)) == 1 and int(wrong) >= 1
        elif family == "sort":
            right, swapped = answer.split(", "), wrong.split(", ")
            assert len(set(right)) == 8  # distinct, or a swap could leave the list unchanged
            assert sorted(right) == sorted(swapped)
            assert sum(x != y for x, y in zip(right, swapped)) == 2
        else:  # change: one pen's price too much
            pen = int(re.match(r"Pens cost (\d+) cents", task["question"])[1])
            assert int(answer) > 0  # the note covers the bill
            assert int(wrong) - int(answer) == pen


def test_every_word_has_a_repeated_letter():
    assert all(any(word.count(c) >= 2 for c in word) for word in WORDS)


def test_the_grader_ignores_spaces_and_case():
    task = {"answer": "12, 30"}
    assert grade(task, "12,30") and grade(task, " 12 ,  30 ")
    assert not grade(task, "12, 31")
    assert grade({"answer": "N/A"}, "n/a")


def test_the_file_in_the_repository_is_what_the_script_writes():
    assert TASK_FILE.exists(), "run python scripts/make_tasks.py"
    assert load_tasks(TASK_FILE) == TASKS
