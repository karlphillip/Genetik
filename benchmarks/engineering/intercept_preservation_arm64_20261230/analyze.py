#!/usr/bin/env python3
"""Frozen descriptive and paired analysis; no fitting or candidate selection."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def exact_mcnemar(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def holm(values: dict[str, float]) -> dict[str, float]:
    ordered = sorted(values.items(), key=lambda item: item[1])
    out = {}
    running = 0.0
    count = len(ordered)
    for i, (name, p) in enumerate(ordered):
        adjusted = min(1.0, (count - i) * p)
        running = max(running, adjusted)
        out[name] = running
    return out


def bootstrap(rows, arm, base, reps=10000, seed=139900):
    strata = defaultdict(list)
    for r in rows:
        strata[(r["family"], bool(r["grid"]))].append(r)
    rng = random.Random(seed)
    samples = []
    for _ in range(reps):
        total = 0
        for stratum in strata.values():
            total += sum(int(r[arm]) - int(r[base]) for r in (rng.choice(stratum) for _ in stratum))
        samples.append(total)
    samples.sort()
    return {"resamples": reps, "seed": seed,
            "lower_95": samples[int(0.025 * reps)],
            "upper_95": samples[min(reps - 1, int(0.975 * reps))],
            "median": samples[reps // 2]}


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def compare_subset(rows, a, b, metric):
    wins = sum(r[a + "_" + metric] > r[b + "_" + metric] for r in rows)
    losses = sum(r[a + "_" + metric] < r[b + "_" + metric] for r in rows)
    return {"wins": wins, "losses": losses, "ties": len(rows)-wins-losses,
            "net": wins-losses, "exact_two_sided_mcnemar_p": exact_mcnemar(wins, losses)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("training", type=Path)
    ap.add_argument("scores", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("cases_csv", type=Path)
    ap.add_argument("--disposable", action="store_true")
    args = ap.parse_args()
    analysis_cpu_start = time.process_time()
    analysis_wall_start = time.monotonic()
    train_records = load_jsonl(args.training)
    score_records = load_jsonl(args.scores)
    train_meta = [r for r in train_records if r.get("type") == "metadata"]
    score_meta = [r for r in score_records if r.get("type") == "metadata"]
    if len(train_meta) != 1 or len(score_meta) != 1:
        raise SystemExit("missing/duplicate measurement metadata")
    runs = {(int(r["case"]), r["policy"]): r for r in train_records if r.get("type") == "run"}
    scores = {(int(r["case"]), r["policy"]): r for r in score_records if r.get("case") is not None}
    cases = sorted({case for case, _ in runs})
    if len(runs) != 3 * len(cases) or len(scores) != 4 * len(cases):
        raise SystemExit(f"wrong run/score cardinality: {len(runs)}/{len(scores)}")
    if len(cases) != (18 if args.disposable else 256):
        raise SystemExit("wrong case count")
    case_rows = []
    for case in cases:
        by = {p: scores[(case, p)] for p in ("N", "S", "U", "N_prefix8")}
        families = {r.get("family") for r in by.values() if r.get("family")}
        grids = {r.get("grid") for r in by.values() if r.get("grid") is not None}
        if len(families) > 1 or len(grids) > 1:
            raise SystemExit("case metadata inconsistent")
        fam = next(iter(families), next(r["family"] for r in runs.values() if int(r["case"]) == case))
        grid = next(iter(grids), next(bool(r["grid"]) for r in runs.values() if int(r["case"]) == case))
        row = {"case": case, "family": fam, "grid": bool(grid),
               "nonzero_root_offset": bool(by["N"].get("nonzero_root_offset", False))}
        for p in ("N", "S", "U", "N_prefix8"):
            s = by[p]
            row[p + "_returned"] = int(s["status"] == "scored")
            row[p + "_strict"] = int(s.get("strict_numerical_recovery", False))
            row[p + "_proof"] = int(s.get("restricted_identity", False))
            row[p + "_invalid"] = sum(s.get("invalid_rows", {}).values()) if s.get("status") == "scored" else 0
            row[p + "_invalid_by_split"] = s.get("invalid_rows", {})
            row[p + "_status"] = s["status"]
            row[p + "_expression"] = s.get("expression", ".")
            row[p + "_mse"] = s.get("mse", {})
            row[p + "_nodes"] = s.get("nodes")
            row[p + "_depth"] = s.get("depth")
            row[p + "_binary64_equal_rows"] = s.get("binary64_equal_rows", {})
            row[p + "_disposition"] = s.get("mathematical_disposition", "refused")
        for policy in "NSU":
            run = runs[(case, policy)]
            row[policy + "_attempts"] = run.get("attempts")
            row[policy + "_starts"] = run.get("starts")
            row[policy + "_cpu_seconds"] = run.get("process_cpu_seconds", 0.0)
            row[policy + "_elapsed_seconds"] = run.get("elapsed_seconds", 0.0)
            row[policy + "_rss_kib"] = run.get("peakrss_kib")
            row[policy + "_prefix_expression"] = run.get("prefix_expression", ".")
            if policy in "SU":
                row[policy + "_route"] = next((r for r in train_records if r.get("type") == "case_validation" and int(r["case"]) == case), {}).get(policy, {})
        case_rows.append(row)
    # The target root-offset class is derived only after all training decisions are frozen.
    for r in case_rows:
        # The scorer already computed proof against exact synthetic target; family/grid strata are primary.
        pass

    def compare(a, b, metric):
        wins = sum(r[a + "_" + metric] > r[b + "_" + metric] for r in case_rows)
        losses = sum(r[a + "_" + metric] < r[b + "_" + metric] for r in case_rows)
        ties = len(case_rows) - wins - losses
        return {"wins": wins, "losses": losses, "ties": ties,
                "net": wins - losses, "exact_two_sided_mcnemar_p": exact_mcnemar(wins, losses)}

    paired = {f"{a}_vs_{b}_{m}": compare(a, b, m)
              for a, b in (("S", "N"), ("S", "U"), ("U", "N"))
              for m in ("proof", "strict", "returned")}
    proof_ps = {"S_vs_N": paired["S_vs_N_proof"]["exact_two_sided_mcnemar_p"],
                "S_vs_U": paired["S_vs_U_proof"]["exact_two_sided_mcnemar_p"]}
    # Resource values are the measured worker-child CPU, never attempt-derived.
    cpu = {p: sum(float(runs[(c, p)].get("process_cpu_seconds", 0.0)) for c in cases) for p in "NSU"}
    group = {}
    for key in sorted({(r["family"], r["grid"]) for r in case_rows}):
        fam, is_grid = key
        subset = [r for r in case_rows if (r["family"], r["grid"]) == key]
        group[f"{fam}/{'grid' if is_grid else 'continuous'}"] = {
            "cases": len(subset),
            **{p: {"returns": sum(r[p+"_returned"] for r in subset),
                   "strict": sum(r[p+"_strict"] for r in subset),
                   "proofs": sum(r[p+"_proof"] for r in subset),
                   "invalid_rows": sum(r[p+"_invalid"] for r in subset),
                   "median_cpu_seconds": statistics.median(r[p+"_cpu_seconds"] for r in subset)}
               for p in "NSU"}}
    group_family = {}
    for fam in sorted({r["family"] for r in case_rows}):
        subset = [r for r in case_rows if r["family"] == fam]
        group_family[fam] = {"cases": len(subset),
            **{p: {"returns": sum(r[p+"_returned"] for r in subset),
                   "strict": sum(r[p+"_strict"] for r in subset),
                   "proofs": sum(r[p+"_proof"] for r in subset),
                   "invalid_rows": sum(r[p+"_invalid"] for r in subset),
                   "median_cpu_seconds": statistics.median(r[p+"_cpu_seconds"] for r in subset)}
               for p in "NSU"}}
    prefixes = {
        "N_final_versus_first_eight": {
            "cases_where_expression_changed": sum(r["N_expression"] != r["N_prefix8_expression"] for r in case_rows),
            "first_eight_proofs": sum(r["N_prefix8_proof"] for r in case_rows),
            "first_eight_strict": sum(r["N_prefix8_strict"] for r in case_rows),
            "N_final_proofs": sum(r["N_proof"] for r in case_rows),
            "N_final_strict": sum(r["N_strict"] for r in case_rows),
            "first_eight_to_final_new_proofs": sum(r["N_proof"] > r["N_prefix8_proof"] for r in case_rows),
            "first_eight_to_final_new_strict": sum(r["N_strict"] > r["N_prefix8_strict"] for r in case_rows)},
        "S_retries": sum(int(bool(r["S_route"]) and r["S_route"].get("selected_slot_zero_based", -1) >= 0) for r in case_rows),
        "U_retries": sum(int(bool(r["U_route"]) and r["U_route"].get("selected_slot_zero_based", -1) >= 0) for r in case_rows)}
    preservation = {p: {"lost_N_proofs": sum(r["N_proof"] and not r[p+"_proof"] for r in case_rows),
                        "lost_N_strict": sum(r["N_strict"] and not r[p+"_strict"] for r in case_rows),
                        "new_invalid_rows": sum(max(0, r[p+"_invalid"] - r["N_invalid"]) for r in case_rows),
                        "all_prefixes_intact": all(r[p + "_prefix_expression"] == r["N_prefix_expression"] for r in case_rows) if p != "N" else True}
                      for p in ("S", "U")}
    genuine = [r for r in case_rows if r["nonzero_root_offset"]]
    zero_offset = [r for r in case_rows if not r["nonzero_root_offset"]]
    genuine_pair = {"cases": len(genuine),
                    "N_strict": sum(r["N_strict"] for r in genuine),
                    "S_strict": sum(r["S_strict"] for r in genuine),
                    "U_strict": sum(r["U_strict"] for r in genuine),
                    "S_vs_N": compare_subset(genuine, "S", "N", "strict")}
    zero_pair = {"cases": len(zero_offset),
                 "S_vs_N_strict": compare_subset(zero_offset, "S", "N", "strict"),
                 "S_vs_N_proof": compare_subset(zero_offset, "S", "N", "proof")}
    distributions = {}
    for p in ("N", "S", "U", "N_prefix8"):
        for split in ("train", "interpolation", "outside", "boundary"):
            vals = [r[p + "_mse"].get(split) for r in case_rows if isinstance(r[p + "_mse"].get(split), (int, float)) and math.isfinite(r[p + "_mse"].get(split))]
            distributions[f"{p}_{split}_mse"] = {"n_finite": len(vals), "median": statistics.median(vals) if vals else None,
                                                   "p90": sorted(vals)[min(len(vals)-1, int(0.9*len(vals)))] if vals else None}
        sizes = [r[p + "_nodes"] for r in case_rows if r[p + "_nodes"] is not None]
        depths = [r[p + "_depth"] for r in case_rows if r[p + "_depth"] is not None]
        distributions[p + "_complexity"] = {"n": len(sizes), "median_nodes": statistics.median(sizes) if sizes else None,
                                              "max_nodes": max(sizes) if sizes else None,
                                              "median_depth": statistics.median(depths) if depths else None,
                                              "max_depth": max(depths) if depths else None}
    witness_counts = {p: {d: sum(r[p + "_disposition"] == d for r in case_rows)
                          for d in ("proved", "disproved", "unresolved", "refused")}
                      for p in ("N", "S", "U", "N_prefix8")}
    bitwise = {p: {split: {"equal_rows": sum(r[p + "_binary64_equal_rows"].get(split, 0) for r in case_rows),
                           "invalid_rows": sum(r[p + "_invalid_by_split"].get(split, 0) for r in case_rows)}
                   for split in ("train", "interpolation", "outside", "boundary")}
               for p in ("N", "S", "U", "N_prefix8")}
    work = {}
    for policy in "NSU":
        selected = [runs[(case, policy)] for case in cases]
        profiled = []
        for rec in selected:
            if rec.get("returncode") == 0:
                profiled.extend([line.split("\t") for line in rec["stdout"].splitlines() if line.startswith("pwork\t")])
        work[policy] = {
            "total_loss_attempts": sum(int(r.get("attempts", 0)) for r in selected),
            "total_fit_starts": sum(int(r.get("starts", 0)) for r in selected),
            "worker_process_cpu_seconds": cpu[policy],
            "worker_elapsed_seconds_sum": sum(float(r.get("elapsed_seconds",0)) for r in selected),
            "worker_elapsed_seconds_median": statistics.median(float(r.get("elapsed_seconds",0)) for r in selected),
            "peak_rss_kib_max": max((int(r.get("peakrss_kib",0)) for r in selected), default=0),
            "peak_rss_kib_median": statistics.median(int(r.get("peakrss_kib",0)) for r in selected),
            "retry_count": sum(r[policy + "_route"].get("selected_slot_zero_based", -1) >= 0
                               for r in case_rows) if policy in "SU" else 0,
            "profiled_retry_work": {
                "objective_evaluations": sum(int(r[2]) for r in profiled),
                "jacobian_evaluations": sum(int(r[3]) for r in profiled),
                "forward_evaluations": sum(int(r[4]) for r in profiled),
                "derivative_evaluations": sum(int(r[5]) for r in profiled),
                "rows_processed": sum(int(r[6]) for r in profiled),
                "mathematical_operations": sum(int(r[7]) for r in profiled),
                "linear_algebra_operations": sum(int(r[8]) for r in profiled),
                "peak_workspace_bytes_max": max((int(r[9]) for r in profiled), default=0),
                "profile_rows": sum(int(r[10]) for r in profiled),
                "profile_operations": sum(int(r[11]) for r in profiled),
                "centered_rows": sum(int(r[12]) for r in profiled),
                "centered_columns": sum(int(r[13]) for r in profiled)} }
    summary = {
        "panel": {"cases": len(case_rows), "families": len(group_family), "policies": ["N", "S", "U"], "disposable": args.disposable,
                  "incomplete": bool(train_meta[0].get("incomplete") or score_meta[0].get("incomplete")),
                  "proof_definition": "restricted exact-rational algebra checker",
                  "strict_definition": "finite training/interpolation/outside MSE <= 1e-24; boundary reported separately",
                  "binary64_definition": "bitwise equal predictions from the pinned Genetik evaluator over each split",
                  "attempt_ceiling_per_fit": 128, "attempt_ceiling_per_case": 1152},
        "counts": {p: {"returns": sum(r[p+"_returned"] for r in case_rows),
                       "strict": sum(r[p+"_strict"] for r in case_rows),
                       "proofs": sum(r[p+"_proof"] for r in case_rows),
                       "invalid_rows": sum(r[p+"_invalid"] for r in case_rows)} for p in "NSU"},
        "paired": paired,
        "holm_proof_p_values_S_comparisons": holm(proof_ps),
        "stratified_bootstrap_proof_difference": {"S_vs_N": bootstrap(case_rows, "S_proof", "N_proof"),
                                                   "S_vs_U": bootstrap(case_rows, "S_proof", "U_proof")},
        "work": work,
        "cpu": {"worker_child_cpu_seconds": cpu,
                "ratios": {"S_over_N": cpu["S"] / cpu["N"] if cpu["N"] else None,
                           "U_over_N": cpu["U"] / cpu["N"] if cpu["N"] else None,
                           "S_over_U": cpu["S"] / cpu["U"] if cpu["U"] else None},
                "net_proofs_per_incremental_S_cpu_second": (sum(r["S_proof"]-r["N_proof"] for r in case_rows)/(cpu["S"]-cpu["N"]) if cpu["S"] != cpu["N"] else None)},
        "by_family_and_grid": group, "by_family": group_family,
        "genuine_nonzero_root_offset": genuine_pair,
        "zero_root_offset": zero_pair,
        "mathematical_dispositions": witness_counts,
        "binary64_execution_equality": bitwise,
        "recovery_per_worker_cpu_second": {p: {"strict": sum(r[p+"_strict"] for r in case_rows)/cpu[p] if cpu[p] else None,
                                                "restricted_proofs": sum(r[p+"_proof"] for r in case_rows)/cpu[p] if cpu[p] else None}
                                             for p in "NSU"},
        "accuracy_and_complexity_distributions": distributions,
        "retry_and_prefix": prefixes, "preservation": preservation,
        "decision": {
            "at_least_4_new_strict_on_genuine_nonzero_root_offset": compare_subset(genuine, "S", "N", "strict")["net"] >= 4,
            "positive_net_restricted_proofs": paired["S_vs_N_proof"]["net"] > 0,
            "cpu_ratio_at_most_1_15": cpu["S"] / cpu["N"] <= 1.15 if cpu["N"] else False,
            "no_lost_N_proofs_or_strict_hits": preservation["S"]["lost_N_proofs"] == 0 and preservation["S"]["lost_N_strict"] == 0,
            "no_new_invalid_output": preservation["S"]["new_invalid_rows"] == 0,
            "experimental_acceptance": "exploratory criteria evaluated on the frozen panel"},
        "training_measurement": train_meta[0], "scoring_measurement": score_meta[0],
        "analysis_process_cpu_seconds": time.process_time() - analysis_cpu_start,
        "analysis_elapsed_seconds": time.monotonic() - analysis_wall_start}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    import csv
    with args.cases_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(case_rows[0].keys()), lineterminator="\n")
        writer.writeheader(); writer.writerows(case_rows)
    print(json.dumps({"counts": summary["counts"], "paired": {k: v for k,v in paired.items() if k.endswith("_proof")},
                      "cpu": summary["cpu"], "preservation": preservation}, sort_keys=True))


if __name__ == "__main__":
    main()
