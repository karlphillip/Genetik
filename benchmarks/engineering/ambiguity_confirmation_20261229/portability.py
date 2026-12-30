"""Report changes to upstream fit traces separately from the downstream guard."""

import json
import sys
from pathlib import Path

from compare import decode
from dataset import HERE, check
from score import read_closed


def load(folder):
    plain = folder / "proposals.jsonl"
    return (
        list(map(json.loads, plain.read_bytes().splitlines()))
        if plain.exists()
        else decode(folder, "proposals")
    )


def signature(row):
    b = row["runs"]["B"]["raw"].rstrip().split("\t")
    out = {
        "route": row["source"],
        "incumbent": row["expression"],
        "base_status": b[1],
        "B_work": b[2:5],
        "B_expressions": b[5:7],
        "vetoes": row.get("proposal", {}).get("guarded"),
        "proposal_trace": row.get("proposal"),
    }
    if "N" in row["runs"]:
        parts = [x.split("\t") for x in row["runs"]["N"]["raw"].splitlines()]
        trials = parts[2:-1]
        out.update(
            pools=parts[:2],
            starts=[(t[1], t[2], t[10], t[13]) for t in trials],
            fitted=[(t[11], t[12]) for t in trials],
            diagnostics=[(t[3], t[4], t[6], t[7], t[8]) for t in trials],
            N_work=[(t[5], t[9], t[14]) for t in trials],
            N_end=parts[-1][1:6],
        )
    return out


def compare(ref, training, analysis):
    read_closed(ref)
    read_closed(training)
    before, after = load(ref), load(training)
    diffs = {}
    for x, y, s, t in zip(
        before, after, decode(ref, "scores"), decode(analysis, "scores"), strict=True
    ):
        case = x["case"]
        check(case == y["case"] == s["case"] == t["case"] and x["sha"] == y["sha"], "ordering")
        a, b = signature(x), signature(y)
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                diffs.setdefault(k, []).append(case)
        for key in ["expression", "status", "proof", "strict", "mse", "bits", "disposition"]:
            if any(
                s["arms"].get(arm, {}).get(key) != t["arms"].get(arm, {}).get(key) for arm in "OUGH"
            ):
                diffs.setdefault("selected_" + key, []).append(case)
        for key in ["target_bits", "control", "collisions", "alternatives"]:
            if s.get(key) != t.get(key):
                diffs.setdefault("score_" + key, []).append(case)
    return {
        "cases": len(before),
        "changed_ids": diffs,
        "witnesses_equal": decode(ref, "witnesses") == decode(analysis, "witnesses"),
        "criteria_equal": json.loads((ref / "summary.json").read_text())["criteria"]
        == json.loads((analysis / "summary.json").read_text())["criteria"],
    }


if __name__ == "__main__":
    print(
        json.dumps(compare(HERE / "evidence", *map(Path, sys.argv[1:])), indent=2, sort_keys=True)
    )
