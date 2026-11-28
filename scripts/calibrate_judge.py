"""Measure an LLM judge's error rates on the task set and write data/judge_rates.json.

    python scripts/calibrate_judge.py --stub                         test the pipeline, no model
    python scripts/calibrate_judge.py --model llama3.2:3b --model-digest ID --per-family 1
                                                                     pilot: 15 calls
    python scripts/calibrate_judge.py --model llama3.2:3b --model-digest ID    all 450 calls

ID is the model's ID from `ollama list`. It is stored with every reply and in the rates
file, because a tag such as llama3.2:3b can later point to other weights.
The default server is a local Ollama. For a hosted OpenAI-style API pass --base-url and
set its key in the environment variable JUDGE_API_KEY. Every reply goes into
data/judge_cache.jsonl, so a second run makes no calls and writes the same rates file.
The pilot prints every reply and writes no rates file. How the rates are defined:
src/agentpay/judge.py.
"""

import argparse
import hashlib
import json
import os
import sys
import urllib.error
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
# So the script runs from a clean clone without installing the package.
sys.path.insert(0, str(ROOT / "src"))

from agentpay.judge import (  # noqa: E402  (needs the line above)
    LABELS,
    PROMPT,
    chat_completion,
    first_per_family,
    judge_all,
    parse_verdict,
    rates,
    sha256_text,
    stub_judge,
)
from agentpay.tasks import load_tasks  # noqa: E402

TASK_FILE = ROOT / "data" / "tasks.jsonl"
CACHE_FILE = ROOT / "data" / "judge_cache.jsonl"


def print_counts(result: dict) -> None:
    print("verdicts per family, as pass/fail/unparsed:")
    print(f"{'family':<14}" + "".join(f"{label:>18}" for label in LABELS))
    for family, counts in [*result["by_family"].items(), ("total", result["counts"])]:
        cells = ["{pass}/{fail}/{unparsed}".format(**counts[label]) for label in LABELS]
        print(f"{family:<14}" + "".join(f"{cell:>18}" for cell in cells))
    for name in ("frr", "far_junk", "far_plausible_wrong", "far_mixed"):
        low, high = result["intervals"][name]
        print(f"{name:<20} {result[name]:.3f}   [{low:.3f}, {high:.3f}]")


def main():
    parser = argparse.ArgumentParser(description="Measure an LLM judge's error rates on the task set.")
    parser.add_argument("--model", help="model id, for example llama3.2:3b; not needed with --stub")
    parser.add_argument(
        "--model-digest",
        help="the model's ID as `ollama list` shows it (a tag can later point to other weights); "
        "for a hosted API, the provider's model version",
    )
    parser.add_argument(
        "--base-url", default="http://localhost:11434/v1", help="OpenAI-style API (default: a local Ollama)"
    )
    parser.add_argument(
        "--per-family", type=int, metavar="N",
        help="pilot: only the first N tasks of each family; prints every reply, writes no rates file",
    )
    parser.add_argument(
        "--stub", action="store_true",
        help="a fake judge that passes exactly what grade() passes; no calls, no cache",
    )
    parser.add_argument(
        "--out", type=Path,
        help="rates file (default: data/judge_rates.json, or data/judge_rates.stub.json with --stub)",
    )
    args = parser.parse_args()
    if not args.stub and not (args.model and args.model_digest):
        parser.error("--model and --model-digest are required unless --stub is given")
    # 0 must not mean "no limit": a typo in the pilot would then make all 450 calls.
    if args.per_family is not None and args.per_family < 1:
        parser.error("--per-family must be at least 1")

    tasks = load_tasks(TASK_FILE)
    if args.per_family is not None:
        tasks = first_per_family(tasks, args.per_family)

    if args.stub:
        model, digest, server, ask, cache = "stub", None, "", stub_judge(tasks), None
    else:
        model, digest, server, cache = args.model, args.model_digest, urlsplit(args.base_url).netloc, CACHE_FILE
        api_key = os.environ.get("JUDGE_API_KEY")  # hosted APIs only; Ollama needs none

        def ask(prompt):
            return chat_completion(args.base_url, model, prompt, api_key)

    try:
        entries, new_calls = judge_all(tasks, model, ask, cache, server, digest)
    except urllib.error.HTTPError as error:
        sys.exit(f"the server refused a call: HTTP {error.code} {ascii(error.read()[:300])}")
    except urllib.error.URLError as error:
        # The error's name, not its text: Windows gives the text in the system language,
        # which the console may not print.
        reason = type(error.reason).__name__ if isinstance(error.reason, OSError) else ascii(str(error.reason))
        sys.exit(f"cannot reach {args.base_url} ({reason}); is Ollama running?")

    result = rates(tasks, entries)
    # ascii(): a Windows console cannot print every character a model may reply with.
    if args.per_family is not None:
        for entry in entries:
            verdict = parse_verdict(entry["reply"]) or "unparsed"
            print(f"{entry['task_id']:<16} {entry['label']:<16} {verdict:<9} {ascii(entry['reply'])}")
    print_counts(result)
    print(f"{new_calls} new calls, {len(entries) - new_calls} from the cache")
    if args.per_family is not None:
        return

    record = {
        "model": model,
        "model_digest": digest,
        "server": server,
        "stub": args.stub,
        # The day of the newest reply, not today, so a rerun from the cache writes the same file.
        "date": None if args.stub else max(entry["utc"] for entry in entries)[:10],
        "prompt_sha256": sha256_text(PROMPT),
        "tasks_sha256": hashlib.sha256(TASK_FILE.read_bytes()).hexdigest(),
        **result,
    }
    out = args.out or ROOT / "data" / ("judge_rates.stub.json" if args.stub else "judge_rates.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, indent=2) + "\n")
    # Only the file name: a Windows console cannot always print the full path.
    print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
