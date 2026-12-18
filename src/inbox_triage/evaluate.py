"""Score the latest triage run against the hand-written answers in data/emails.json."""
import json
import sys
from collections import Counter
from pathlib import Path

from .emails import demo_message_id, load_dataset

ROOT = Path(__file__).resolve().parents[2]


def latest_run() -> Path:
    runs = sorted((ROOT / "runs").glob("*.jsonl"))
    if not runs:
        sys.exit("No runs yet. Run: uv run python -m inbox_triage.triage")
    return runs[-1]


def main():
    gold = {demo_message_id(e["id"]): e["gold"] for e in load_dataset()}
    rows = [json.loads(l) for l in latest_run().read_text().splitlines()]
    rows = [r for r in rows if r["message_id"] in gold]
    n = len(rows)
    cat = sum(r["category"] == gold[r["message_id"]]["category"] for r in rows)
    urg = sum(r["urgency"] == gold[r["message_id"]]["urgency"] for r in rows)
    high = [r for r in rows if gold[r["message_id"]]["urgency"] == "high"]
    high_caught = sum(r["urgency"] == "high" for r in high)
    print(f"Emails scored: {n}")
    print(f"Category correct: {cat}/{n} ({cat / n:.0%})")
    print(f"Urgency correct:  {urg}/{n} ({urg / n:.0%})")
    print(f"High-urgency emails flagged high: {high_caught}/{len(high)}")
    print(f"Mean model time per email: {sum(r['seconds'] for r in rows) / n:.1f}s")
    misses = Counter(
        (gold[r["message_id"]]["category"], r["category"])
        for r in rows if r["category"] != gold[r["message_id"]]["category"]
    )
    if misses:
        print("Category mix-ups (expected -> got):")
        for (exp, got), k in misses.most_common():
            print(f"  {exp} -> {got}: {k}")


if __name__ == "__main__":
    main()
