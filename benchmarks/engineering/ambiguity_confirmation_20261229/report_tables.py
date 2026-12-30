"""Descriptive cross-tabs from bound raw calls and the completed scorer."""

import json
import sys
from collections import Counter
from pathlib import Path

from compare import decode
from dataset import check
from portability import load
from score import read_closed


def count(panel):
    hits = [v for v in panel if v["arms"]]
    g = [v for v in hits if v["arms"]["G"]["status"] == "matched"]
    return {
        "n": len(panel),
        "returned": len(hits),
        "support": sum(v["arms"]["O"]["support"] for v in hits),
        "proof": {a: sum(v["arms"][a]["proof"] for v in hits) for a in "OUGH"},
        "strict": {a: sum(v["arms"][a]["strict"] for v in hits) for a in "OUGH"},
        "G_changes": len(g),
        "G_all_bits": sum(v["arms"]["G"]["bits"] == [128, 256, 256, 27] for v in g),
        "G_true_new": sum(v["arms"]["G"]["proof"] and not v["arms"]["O"]["proof"] for v in g),
        "G_vetoes": sum(v["arms"]["G"]["status"] == "veto" for v in hits),
        "G_inherited_approx": sum(
            not v["arms"]["G"]["proof"] and v["arms"]["G"]["status"] != "matched" for v in hits
        ),
    }


def table(training, analysis):
    read_closed(training)
    runs = load(training)
    scores = decode(analysis, "scores")
    check([v["case"] for v in runs] == [v["case"] for v in scores], "case order")
    result = {"overall": count(scores)}
    for key in ["name", "panel", "kind"]:
        result[key] = {
            v: count([r for r in scores if r[key] == v]) for v in sorted({r[key] for r in scores})
        }
    result["by_family_continuous"] = {
        v: count([r for r in scores if r["name"] == v and r["kind"] == "continuous"])
        for v in result["name"]
    }
    result["G_veto"] = dict(
        Counter(
            ("prior proof" if row["arms"]["O"]["proof"] else "prior miss")
            + (" / U proof" if row["arms"]["U"]["proof"] else " / U miss")
            for row in scores
            if row["arms"] and row["arms"]["G"]["status"] == "veto"
        )
    )
    result["target_bit_mismatch"] = [
        r["case"] for r in scores if r["target_bits"] != [128, 256, 256, 27]
    ]
    result["G_proved_incomplete_bits"] = [
        r["case"]
        for r in scores
        if r["arms"] and r["arms"]["G"]["proof"] and r["arms"]["G"]["bits"] != [128, 256, 256, 27]
    ]
    result["U_errors"] = [
        {
            "case": s["case"],
            "name": s["name"],
            "kind": s["kind"],
            "prior": s["arms"]["O"]["disposition"],
            "bits": s["arms"]["U"]["bits"],
            "G": s["arms"]["G"]["status"],
            "H": s["arms"]["H"]["status"],
        }
        for s in scores
        if s["arms"] and s["arms"]["U"]["status"] == "matched" and not s["arms"]["U"]["proof"]
    ]
    by_arm = {arm: [x["runs"][arm] for x in runs if arm in x["runs"]] for arm in "BN"}
    ns = [r["raw"].splitlines() for r in by_arm["N"]]
    work = [int(r[-1].split("\t")[3]) for r in ns]
    result["work"] = {
        "B_calls": len(by_arm["B"]),
        "N_calls": len(ns),
        "B_attempts": sum(int(r["raw"].split("\t")[4]) for r in by_arm["B"]),
        "N_attempts": sum(work),
        "N_max": max(work, default=0),
        "N_extra": sum(v > 1024 for v in work),
        "N_retries": sum(len(v) == 12 for v in ns),
        "U_calls": sum("worker" in r for r in runs),
        "N_reconstruction_evals": sum(int(t.split("\t")[9]) for trial in ns for t in trial[2:-1]),
    }
    result["CPU"] = {arm: sum(x["cpu"] for x in sub) for arm, sub in by_arm.items()}
    result["CPU"]["worker"] = sum(r.get("worker", {}).get("cpu", 0) for r in runs)
    result["CPU"]["max_case"] = max(
        sum(v["cpu"] for v in r["runs"].values()) + r.get("worker", {}).get("cpu", 0) for r in runs
    )
    return result


if __name__ == "__main__":
    print(json.dumps(table(*map(Path, sys.argv[1:])), allow_nan=False, indent=2, sort_keys=True))
