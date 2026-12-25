#!/usr/bin/env python3
"""Deterministic summaries for the published Jetson solver-contract records."""
from __future__ import annotations
import csv, hashlib, json, statistics, sys
sys.dont_write_bytecode = True
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PANEL = ROOT / "results/jetson-20261225/fresh"
runs = [json.loads(x) for x in (PANEL / "runs.jsonl").read_text().splitlines()]
scores = [json.loads(x) for x in (PANEL / "scores.jsonl").read_text().splitlines()]
assert len(runs) == 288 and len(scores) == 288
assert len({(x["seed"], x["arm"]) for x in runs}) == 288
assert len({x["seed"] for x in runs}) == 144
assert all(0 < x["cpu"] <= 6 and x["raw"] for x in runs)
from qualify import plan
expected = [(seed, family, arm) for seed, family, order in plan() for arm in order]
assert [(x["seed"], x["family"], x["arm"]) for x in runs] == expected
assert all(hashlib.sha256(x["raw"].encode()).hexdigest() == x["output_sha"] for x in runs)
by = defaultdict(dict)
for x in scores:
    by[x["seed"]][x["arm"]] = x
assert all(set(x) == {"A", "S"} for x in by.values())
run_by = defaultdict(dict)
for x in runs:
    run_by[x["seed"]][x["arm"]] = x
assert all(run_by[seed]["A"]["input_sha"] == run_by[seed]["S"]["input_sha"] for seed in by)
assert all(x["status"] == "accepted" or x["expression"] == "." for x in scores if x["arm"] == "A")
assert all(not x["strict"] or x["loose"] for x in scores)
assert all(x["raw"].strip() and x["output_sha"] for x in runs)
assert all(x["proof"]["status"] == "disproved" for x in scores if "proof" in x)

families = defaultdict(list)
for x in scores:
    families[x["family"]].append(x)
rows = []
def median_present(rs, key):
    vals = [float(x[key]) for x in rs if key in x]
    return statistics.median(vals) if vals else None
summary = {"dataset_count": len(by), "policy_calls": len(runs), "families": {},
           "paired_strict": {"A_wins": 0, "A_losses": 0, "ties": 0},
           "accepted_A_expression_matches_S": 0, "accepted_A": 0,
           "strict_A": 0, "loose_A": 0, "invalid_A": 0,
           "witness_dispositions": dict(Counter(x["proof"]["status"] for x in scores if "proof" in x)),
           "max_call_cpu_seconds": max(x["cpu"] for x in runs)}
for seed, pair in by.items():
    a, s = pair["A"], pair["S"]
    summary["paired_strict"]["A_wins" if a["strict"] and not s["strict"] else
                             "A_losses" if s["strict"] and not a["strict"] else "ties"] += 1
    if a["status"] == "accepted":
        summary["accepted_A"] += 1
        summary["accepted_A_expression_matches_S"] += a["expression"] == s["expression"]
        summary["strict_A"] += a["strict"]
        summary["loose_A"] += a["loose"]
        summary["invalid_A"] += a["invalid"]

for family in sorted(families):
    group = {"datasets": 12}
    for arm in ("A", "S"):
        rs = [x for x in families[family] if x["arm"] == arm]
        group[arm] = {
            "accepted": sum(x["status"] == "accepted" for x in rs),
            "strict": sum(x["strict"] for x in rs),
            "loose": sum(x["loose"] for x in rs),
            "invalid": sum(x["invalid"] for x in rs),
            "cpu_seconds": sum(x["cpu"] for x in rs),
            "median_train_mse": median_present(rs, "train"),
            "median_interpolation_mse": median_present(rs, "interpolation"),
            "median_wide_mse": median_present(rs, "wide"),
        }
        if arm == "A":
            group[arm]["stage_counts_accepted"] = dict(Counter(x["meta"]["stage"] for x in runs if x["arm"] == "A" and x["seed"] in {r["seed"] for r in rs} and x["meta"]["status"] == "accepted"))
    summary["families"][family] = group
    rows.append([family, 12, group["A"]["accepted"], group["A"]["strict"], group["A"]["loose"],
                 group["S"]["strict"], group["S"]["loose"], f'{group["A"]["cpu_seconds"]:.6f}',
                 f'{group["S"]["cpu_seconds"]:.6f}', 'NA' if group['A']['median_train_mse'] is None else f'{group["A"]["median_train_mse"]:.17g}',
                 'NA' if group['A']['median_interpolation_mse'] is None else f'{group["A"]["median_interpolation_mse"]:.17g}', 'NA' if group['A']['median_wide_mse'] is None else f'{group["A"]["median_wide_mse"]:.17g}'])
summary["A_cpu_seconds"] = sum(x["cpu"] for x in runs if x["arm"] == "A")
summary["S_cpu_seconds"] = sum(x["cpu"] for x in runs if x["arm"] == "S")
summary["A_to_S_cpu_ratio"] = summary["A_cpu_seconds"] / summary["S_cpu_seconds"]
summary["strict_recoveries_per_process_cpu_second"] = {
    "A": summary["strict_A"] / summary["A_cpu_seconds"],
    "S": sum(x["strict"] for x in scores if x["arm"] == "S") / summary["S_cpu_seconds"],
}
meta = [x["meta"] for x in runs if x["arm"] == "A"]
summary["work"] = {key: {"total": sum(int(x[key]) for x in meta), "maximum_per_call": max(int(x[key]) for x in meta)}
                   for key in ("pairs", "starts", "attempts", "qr", "rejected", "features")}
summary["strict_A"] = sum(x["strict"] for x in scores if x["arm"] == "A")
summary["loose_A"] = sum(x["loose"] for x in scores if x["arm"] == "A")
summary["strict_S"] = sum(x["strict"] for x in scores if x["arm"] == "S")
summary["loose_S"] = sum(x["loose"] for x in scores if x["arm"] == "S")

(PANEL / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
with (PANEL / "per-family.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(("family", "datasets", "A_accepted", "A_strict", "A_loose", "S_strict", "S_loose",
                "A_cpu_seconds", "S_cpu_seconds", "A_median_train_mse", "A_median_interpolation_mse", "A_median_wide_mse"))
    w.writerows(rows)
print(json.dumps(summary, indent=2, sort_keys=True))
