"""Derived descriptive comparisons only. Reads closed records and scores."""

import json
import sys
from collections import Counter
from pathlib import Path

from compare import decode
from dataset import check
from score import sections


def report(training, analysis):
    runs = (
        decode(training, "proposals")
        if (training / "proposals.jsonl.gz").exists()
        else [json.loads(v) for v in (training / "proposals.jsonl").read_text().splitlines()]
    )
    scores = decode(analysis, "scores")
    check([v["case"] for v in runs] == [v["case"] for v in scores], "case order")
    result = {}
    for name, panel in sections(scores).items():
        values = [r for r in panel if r["arms"]]
        changed = [r for r in values if r["arms"]["G"]["status"] == "matched"]
        vetoed = [r for r in values if r["arms"]["G"]["status"] == "veto"]
        gained = [r for r in changed if r["arms"]["G"]["proof"] and not r["arms"]["O"]["proof"]]
        metrics = {}
        for i, k in enumerate(["train", "interpolation", "outside", "boundary"]):
            d = Counter()
            for row in changed:
                a, b = (row["arms"][arm]["mse"][i] for arm in ["G", "O"])
                d["improved" if a < b else "worsened" if a > b else "equal"] += 1
            metrics[k] = d
        result[name] = {
            "gain_by_family": Counter(r["name"] for r in gained),
            "gain_by_source": Counter(r["source"] for r in gained),
            "G_changes": len(changed),
            "G_changed_proved": sum(r["arms"]["G"]["proof"] for r in changed),
            "G_changed_all_bits": sum(
                r["arms"]["G"]["bits"] == [128, 256, 256, 27] for r in changed
            ),
            "G_changed_mse": metrics,
            "vetoes": [
                {
                    "case": r["case"],
                    "O": r["arms"]["O"]["disposition"],
                    "U": r["arms"]["U"]["disposition"],
                    "U_bits": r["arms"]["U"]["bits"],
                    "G": r["arms"]["G"]["disposition"],
                    "any_true_neighbor": any(c["is_truth"] for c in r["collisions"]),
                }
                for r in vetoed
            ],
            "H_extra_vetoes": [
                {
                    "case": r["case"],
                    "G": r["arms"]["G"]["disposition"],
                    "H": r["arms"]["H"]["disposition"],
                }
                for r in changed
                if r["arms"]["H"]["status"] == "veto"
            ],
            "no_policy_hit_changes": all(
                r["arms"][a]["strict"] == r["arms"]["O"]["strict"]
                for a in ["U", "G", "H"]
                for r in values
            ),
        }
    result["cpu"] = {
        key: {"max": max(v.get(key, 0) for v in runs), "sum": sum(v.get(key, 0) for v in runs)}
        for key in ("cpu", "guard_cpu", "solve_cpu")
    }
    result["peak_screen_rows"] = max(
        v["proposal"][mode]["checks"]
        for v in runs
        for mode in ("ind", "tied")
        if mode in v.get("proposal", {})
    )
    return result


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), allow_nan=False, sort_keys=True, indent=2))
