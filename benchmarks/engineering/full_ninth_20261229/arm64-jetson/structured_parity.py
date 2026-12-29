#!/usr/bin/env python3
"""Summarize semantic parity without treating timing/residual text as a decision."""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare import signatures


def load(path):
    return {
        row["case"]: row
        for row in map(
            json.loads,
            gzip.decompress((Path(path) / "runs.jsonl.gz").read_bytes()).splitlines(),
        )
    }


old, new = load(sys.argv[1]), load(sys.argv[2])
if old.keys() != new.keys():
    raise SystemExit("case sets differ")
counts = Counter()
score_differences = Counter()
for case in old:
    a, b = old[case], new[case]
    if a["target"] != b["target"] or a["sha"] != b["sha"]:
        raise SystemExit(f"input binding differs: {case}")
    for arm in sorted(a["runs"].keys() & b["runs"].keys()):
        x, y = a["runs"][arm], b["runs"][arm]
        if arm == "B":
            # Status, public work counters and returned expressions, omitting time.
            if x["raw"].split("\t")[:6] != y["raw"].split("\t")[:6]:
                counts["B/non_timing_signature"] += 1
        elif signatures(x) != signatures(y):
            counts[f"{arm}/structured_signature"] += 1
        if a.get("scores", {}).get(arm) != b.get("scores", {}).get(arm):
            score_differences[arm] += 1
print(
    json.dumps(
        {
            "cases": len(old),
            "arms": sorted({arm for row in old.values() for arm in row["runs"]}),
            "structured_differences": dict(counts),
            "score_differences": dict(score_differences),
        },
        sort_keys=True,
        indent=2,
    )
)
