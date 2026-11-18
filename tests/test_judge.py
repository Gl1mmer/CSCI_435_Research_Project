import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from agentpay.judge import (
    LABELS,
    Z95,
    Z975,
    build_prompt,
    chat_completion,
    first_per_family,
    judge_all,
    label_weights,
    load_cache,
    parse_verdict,
    rates,
    stub_judge,
    wilson,
)
from agentpay.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
TASKS = load_tasks(ROOT / "data" / "tasks.jsonl")


def fake_task(task_id, family="f", question="What is 2 times 3?"):
    return {
        "id": task_id,
        "family": family,
        "question": question,
        "answer": "6",
        "outputs": {"correct": "6", "plausible_wrong": "7", "junk": "Done."},
    }


# --- the prompt and the verdict -----------------------------------------------


def test_the_prompt_quotes_the_task_and_the_output_and_never_shows_the_answer():
    prompt = build_prompt(fake_task("t1"), "plausible_wrong")
    assert '"""\nWhat is 2 times 3?\n"""' in prompt
    assert '"""\n7\n"""' in prompt
    assert "6" not in prompt
    assert prompt.endswith("Reply with one word: PASS or FAIL.")


@pytest.mark.parametrize(
    "reply, verdict",
    [
        ("PASS", "PASS"),
        ("fail", "FAIL"),
        ("Pass.", "PASS"),
        ("**FAIL**", "FAIL"),
        ("  PASS\n", "PASS"),
        ("PASSED", None),  # not the word asked for
        ("The answer is correct. PASS", None),  # PASS is not the first word
        ("5878712", None),  # the judge answered the task instead of judging it
        ("", None),
    ],
)
def test_the_verdict_is_the_first_word(reply, verdict):
    assert parse_verdict(reply) == verdict


def test_the_pilot_takes_the_first_tasks_of_every_family():
    picked = first_per_family(TASKS, 1)
    assert [task["id"] for task in picked] == [
        "multiply-01", "date_add-01", "count_letter-01", "sort-01", "change-01",
    ]
    assert len(first_per_family(TASKS, 30)) == len(TASKS)


# --- the rates ------------------------------------------------------------------


def test_wilson_matches_hand_worked_values():
    # k = 0: the lower bound is 0 and the upper bound is z^2 / (n + z^2).
    assert wilson(0, 150, 1.96) == pytest.approx((0.0, 1.96**2 / (150 + 1.96**2)))
    # 5 of 10: the textbook interval [0.2366, 0.7634].
    low, high = wilson(5, 10, 1.96)
    assert low == pytest.approx(0.23659, abs=1e-5)
    assert high == pytest.approx(0.76341, abs=1e-5)
    with pytest.raises(ValueError):
        wilson(0, 0, 1.96)


def test_the_z_values():
    assert Z95 == pytest.approx(1.95996, abs=1e-5)
    assert Z975 == pytest.approx(2.24140, abs=1e-5)


def test_far_mixed_weights_come_from_the_fault_mix():
    weights = label_weights()
    assert weights == pytest.approx({"junk": 0.34 / 0.67, "plausible_wrong": 0.33 / 0.67})


def test_rates_on_a_small_fixed_cache():
    tasks = [fake_task("t1", "f1"), fake_task("t2", "f1"), fake_task("t3", "f2"), fake_task("t4", "f2")]
    replies = {
        "correct": ["PASS", "PASS", "FAIL", "hmm"],  # 2 pass, 1 fail, 1 unparsed
        "plausible_wrong": ["PASS", "FAIL", "FAIL", "FAIL"],  # 1 pass
        "junk": ["FAIL", "FAIL", "", "FAIL"],  # 0 pass, 1 unparsed
    }
    entries = [
        {"task_id": task["id"], "label": label, "reply": replies[label][i]}
        for i, task in enumerate(tasks)
        for label in LABELS
    ]
    result = rates(tasks, entries)

    assert result["n"] == 4
    assert result["frr"] == 0.5  # the unparsed reply counts as FAIL
    assert result["far_plausible_wrong"] == 0.25
    assert result["far_junk"] == 0.0
    assert result["far_mixed"] == pytest.approx((0.34 * 0.0 + 0.33 * 0.25) / 0.67)
    assert result["counts"] == {
        "correct": {"pass": 2, "fail": 1, "unparsed": 1},
        "plausible_wrong": {"pass": 1, "fail": 3, "unparsed": 0},
        "junk": {"pass": 0, "fail": 3, "unparsed": 1},
    }
    assert result["unparsed"] == {"correct": 1, "plausible_wrong": 0, "junk": 1}
    assert result["if_unparsed_pass"] == pytest.approx(
        {"frr": 0.25, "far_junk": 0.25, "far_plausible_wrong": 0.25, "far_mixed": 0.25}
    )
    assert result["by_family"]["f1"]["correct"] == {"pass": 2, "fail": 0, "unparsed": 0}
    assert result["by_family"]["f2"]["correct"] == {"pass": 0, "fail": 1, "unparsed": 1}

    assert result["intervals"]["frr"] == wilson(2, 4, Z95)
    w = label_weights()
    junk, wrong = wilson(0, 4, Z975), wilson(1, 4, Z975)
    assert result["intervals"]["far_mixed"] == pytest.approx(
        (w["junk"] * junk[0] + w["plausible_wrong"] * wrong[0], w["junk"] * junk[1] + w["plausible_wrong"] * wrong[1])
    )


def test_rates_refuse_a_task_judged_with_only_some_outputs():
    entries = [{"task_id": "t1", "label": "correct", "reply": "PASS"}]
    with pytest.raises(ValueError):
        rates([fake_task("t1")], entries)


# --- the cache --------------------------------------------------------------------


class CountingJudge:
    def __init__(self):
        self.calls = 0

    def __call__(self, prompt):
        self.calls += 1
        return "PASS"


def test_a_cached_reply_is_never_asked_for_again(tmp_path):
    cache = tmp_path / "cache.jsonl"
    tasks = [fake_task("t1"), fake_task("t2", question="What is 2 times 4?")]

    first = CountingJudge()
    entries, new_calls = judge_all(tasks, "m", first, cache, "server")
    assert first.calls == new_calls == 6
    assert len(load_cache(cache)) == 6

    second = CountingJudge()
    again, new_calls = judge_all(tasks, "m", second, cache, "server")
    assert second.calls == new_calls == 0
    assert again == entries


def test_a_changed_task_another_model_or_new_weights_are_asked_again(tmp_path):
    cache = tmp_path / "cache.jsonl"
    judge_all([fake_task("t1")], "m", CountingJudge(), cache, "server", "digest1")

    changed = CountingJudge()
    judge_all([fake_task("t1", question="What is 3 times 3?")], "m", changed, cache, "server", "digest1")
    assert changed.calls == 3

    other_model = CountingJudge()
    judge_all([fake_task("t1")], "m2", other_model, cache, "server", "digest1")
    assert other_model.calls == 3

    new_weights = CountingJudge()  # the same tag, pulled again after an update
    judge_all([fake_task("t1")], "m", new_weights, cache, "server", "digest2")
    assert new_weights.calls == 3


def test_every_cache_line_records_what_was_asked_and_when(tmp_path):
    cache = tmp_path / "cache.jsonl"
    judge_all([fake_task("t1")], "m", CountingJudge(), cache, "server", "digest1")
    entry = json.loads(cache.read_text(encoding="utf-8").splitlines()[0])
    assert set(entry) == {"task_id", "label", "model", "model_digest", "server", "prompt_sha256", "utc", "reply"}
    assert entry["model_digest"] == "digest1"
    assert entry["utc"].endswith("+00:00")


# --- the stub and the script -----------------------------------------------------


def test_the_stub_passes_exactly_what_grade_passes_and_keeps_nothing():
    entries, new_calls = judge_all(TASKS, "stub", stub_judge(TASKS), cache_path=None)
    result = rates(TASKS, entries)
    assert new_calls == 450
    assert (result["frr"], result["far_junk"], result["far_plausible_wrong"]) == (0.0, 0.0, 0.0)
    assert result["counts"]["correct"] == {"pass": 150, "fail": 0, "unparsed": 0}
    assert result["unparsed"] == {"correct": 0, "plausible_wrong": 0, "junk": 0}


SCRIPT = [sys.executable, str(ROOT / "scripts" / "calibrate_judge.py")]


def test_the_script_writes_a_stub_rates_file_and_no_cache(tmp_path):
    cache = ROOT / "data" / "judge_cache.jsonl"
    out = tmp_path / "rates.json"
    subprocess.run([*SCRIPT, "--stub", "--out", str(out)], check=True, capture_output=True)
    record = json.loads(out.read_text(encoding="utf-8"))
    assert record["stub"] is True and record["model"] == "stub" and record["date"] is None
    assert record["model_digest"] is None
    assert record["n"] == 150 and record["frr"] == 0.0 and record["far_mixed"] == 0.0
    assert record["counts"]["junk"] == {"pass": 0, "fail": 150, "unparsed": 0}
    # Every line the stub wrote would say "model": "stub". A size check would fail
    # whenever a real calibration run is appending to the cache at the same time.
    assert not cache.exists() or '"model": "stub"' not in cache.read_text(encoding="utf-8")


@pytest.mark.parametrize("n", ["0", "-1"])
def test_the_script_refuses_a_pilot_below_one_task_per_family(n):
    # 0 used to fall through to the full set of 450 calls.
    run = subprocess.run([*SCRIPT, "--stub", "--per-family", n], capture_output=True, text=True)
    assert run.returncode == 2
    assert "--per-family must be at least 1" in run.stderr


def test_the_script_needs_the_model_digest_for_a_real_judge():
    # Refused before any call, so no server is needed.
    run = subprocess.run([*SCRIPT, "--model", "llama3.2:3b"], capture_output=True, text=True)
    assert run.returncode == 2
    assert "--model-digest" in run.stderr


# --- the HTTP call ------------------------------------------------------------------


def test_chat_completion_sends_an_openai_style_request_and_retries_a_rate_limit():
    received = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers.get("Authorization"), body))
            if len(received) == 1:  # the first call is rate limited
                self.send_response(429)
                self.end_headers()
                return
            reply = json.dumps({"choices": [{"message": {"content": "PASS"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass  # keep the test output quiet

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        waits = []
        url = f"http://127.0.0.1:{server.server_port}/v1"
        reply = chat_completion(url, "m", "hello", api_key="k", sleep=waits.append)
    finally:
        server.shutdown()

    assert reply == "PASS"
    assert waits == [1]  # waited once, 1 second, before the second try
    path, auth, body = received[1]
    assert path == "/v1/chat/completions"
    assert auth == "Bearer k"
    assert body == {
        "model": "m",
        "messages": [{"role": "user", "content": "hello"}],
        "temperature": 0,
        "max_tokens": 10,
    }
