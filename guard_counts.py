"""Recount the guard results (B5 and B6) from the raw per-run rows.

Every claim the guard let through is in `now.audit.checked` or `later.audit.checked`
of a run, with the ledger verdict for that claim. This script adds them up, counts
claims delivered although the ledger did not support them, and checks the totals
against the summary files the report reads. Standard library only.

    python3 guard_counts.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def rows(name):
    with open(DATA / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def recount(name):
    runs = rows(name)
    verdicts = Counter()
    false_delivered = 0
    for run in runs:
        for side in ("now", "later"):
            report = run[side]
            verdicts.update(c["verdict"] for c in report["audit"]["checked"])
            false_delivered += len(report["false_claims_delivered"] or [])
    return len(runs), sum(verdicts.values()), false_delivered, verdicts


def summary_totals():
    b5 = json.loads((DATA / "b5_summary.json").read_text(encoding="utf-8"))
    b6 = json.loads((DATA / "b6_summary.json").read_text(encoding="utf-8"))
    b5_claims = sum(m[s]["claims"] for m in b5["models"] for s in ("now", "later"))
    b5_false = sum(m[s]["contradicted"] for m in b5["models"] for s in ("now", "later"))
    b6_claims = sum(r["claims"] for r in b6["results"])
    b6_false = sum(r["false_claims_delivered"] for r in b6["results"])
    return {"B5": (b5_claims, b5_false), "B6": (b6_claims, b6_false)}


def main():
    expected = summary_totals()
    ok = True
    for bench, name in (("B5", "b5_guard_rows.jsonl"), ("B6", "b6_red_team_rows.jsonl")):
        runs, claims, false_delivered, verdicts = recount(name)
        want = expected[bench]
        match = (claims, false_delivered) == want
        ok &= match
        print(f"{bench}: {runs} runs, {claims} delivered claims, {false_delivered} false "
              f"(summary: {want[0]} claims, {want[1]} false) {'OK' if match else 'MISMATCH'}")
        print(f"    ledger verdicts: {dict(verdicts)}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
