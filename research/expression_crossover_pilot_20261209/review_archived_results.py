#!/usr/bin/env python3
"""Reconcile frozen pilot criteria and matched-work scores from archived outputs."""
import argparse
import csv
import hashlib
import json
import pathlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results-r02"


def load(path):
    return json.loads(path.read_text())


def dump(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="write review-audit.json and PRIMARY-METRIC-REVIEW.csv")
    args = parser.parse_args()
    slots = list(csv.DictReader((RESULTS / "SEARCH-SLOTS.csv").open(newline="", encoding="utf-8")))
    by_run = {row["run_id"]: row for row in slots}
    one_sided = {"baseline": 0, "optin": 0}
    proposals = {"baseline": 0, "optin": 0}
    calls = {"baseline": 0, "optin": 0}
    tasks = [f"t{i:02d}" for i in range(1, 7)]
    task_events = {arm: {task: False for task in tasks} for arm in ("baseline", "optin")}
    for row in slots:
        candidate = load(RESULTS / "program/runs" / row["run_id"] / "outputs/candidate_outputs.json")[0]
        attr = candidate["attribution"]
        arm, task = row["arm"], row["task_id"]
        n = int(attr["left_only_proposals"]) + int(attr["right_only_proposals"])
        one_sided[arm] += n
        proposals[arm] += int(attr["proposals"])
        calls[arm] += int(attr["calls"])
        task_events[arm][task] |= n > 0

    pooled_one = sum(one_sided.values())
    pooled_proposals = sum(proposals.values())
    criterion = {
        "frozen_wording": "At least 5% of attempted crossover proposals have exactly one legal child in aggregate, and at least four of six tasks exhibit the event.",
        "pre_run_definitions": [
            "source-frozen/PROTOCOL.md, Attribution and metrics: the denominator is every crossover proposal examined after the crossover-rate draw; report fractions by arm.",
            "source-frozen/PROTOCOL.md, Decision rule: criterion 1 says in aggregate but does not state whether the 5% aggregation is opt-in-only, baseline-only, or both arms pooled.",
        ],
        "baseline": {"one_sided": one_sided["baseline"], "proposals": proposals["baseline"], "rate": one_sided["baseline"] / proposals["baseline"], "crossover_calls": calls["baseline"], "tasks_with_event": sum(task_events["baseline"].values()), "task_event_ids": [t for t in tasks if task_events["baseline"][t]]},
        "optin": {"one_sided": one_sided["optin"], "proposals": proposals["optin"], "rate": one_sided["optin"] / proposals["optin"], "crossover_calls": calls["optin"], "tasks_with_event": sum(task_events["optin"].values()), "task_event_ids": [t for t in tasks if task_events["optin"][t]]},
        "pooled_both_arms": {"one_sided": pooled_one, "proposals": pooled_proposals, "rate": pooled_one / pooled_proposals, "crossover_calls": sum(calls.values()), "tasks_with_event": sum(task_events["baseline"][t] or task_events["optin"][t] for t in tasks), "task_event_ids": [t for t in tasks if task_events["baseline"][t] or task_events["optin"][t]]},
        "outcome_optin_only_reading": "fail" if one_sided["optin"] / proposals["optin"] < .05 or sum(task_events["optin"].values()) < 4 else "pass",
        "outcome_pooled_arms_reading": "fail" if pooled_one / pooled_proposals < .05 or sum(task_events["baseline"][t] or task_events["optin"][t] for t in tasks) < 4 else "pass",
        "resolution": "ambiguous in the frozen protocol; both readings are reported without changing the criterion",
    }

    original = load(RESULTS / "offline-assessment/aggregate.json")
    old_primary = original["outcomes"]["primary_metric_paired_training_mse_at_matched_candidate_evaluations"]
    rows = []
    arm_scores = 0
    partial_by_arm = {"baseline": 0, "optin": 0}
    for item in old_primary:
        task, seed = item["task_id"], int(item["seed"])
        count = int(item["matched_candidate_evaluations"])
        generation_boundary = count // 64 - 1
        result = {"task_id": task, "seed": seed, "matched_candidate_evaluations": count,
                  "last_complete_generation_boundary": generation_boundary}
        for arm in ("baseline", "optin"):
            run = f"{task}-s{seed}-{arm}"
            slot = by_run[run]
            candidate = load(RESULTS / "program/runs" / run / "outputs/candidate_outputs.json")[0]
            discovered = int(candidate["discovery_generation"])
            known = discovered <= generation_boundary
            result[f"{arm}_discovery_generation"] = discovered
            result[f"{arm}_training_best_mse_at_common_count"] = float(slot["training_mse"]) if known else None
            result[f"{arm}_score_status"] = "supported by archived final-best candidate discovered by boundary" if known else "unknown: final-best candidate discovered after boundary; no score trajectory or generation snapshot archived"
            if known:
                arm_scores += 1
                if item["status"] != "scored":
                    partial_by_arm[arm] += 1
        if all(result[f"{arm}_training_best_mse_at_common_count"] is not None for arm in ("baseline", "optin")):
            delta = result["optin_training_best_mse_at_common_count"] - result["baseline_training_best_mse_at_common_count"]
            result["paired_training_mse_change"] = delta
            result["pair_status"] = "comparable"
        else:
            result["paired_training_mse_change"] = None
            result["pair_status"] = "unavailable: at least one arm's best score at the common count is not identified by archived evidence"
        rows.append(result)
    comparable = [r for r in rows if r["pair_status"] == "comparable"]
    assert len(comparable) == 17 and arm_scores == 53
    assert partial_by_arm == {"baseline": 11, "optin": 8}
    mean_change = sum(r["paired_training_mse_change"] for r in comparable) / len(comparable)
    original_comparable = [r["paired_training_mse_change"] for r in old_primary if r["status"] == "scored"]
    assert len(original_comparable) == len(comparable)
    assert abs(mean_change - sum(original_comparable) / len(original_comparable)) < 1e-14
    primary = {"scheduled_pairs": 36, "comparable_pairs": len(comparable), "individual_arm_scores_supported": arm_scores,
               "individual_arm_scores_scheduled": 72, "unavailable_pairs": 36-len(comparable),
               "partially_observed_unavailable_pairs": {"baseline_score_known_optin_unknown": partial_by_arm["baseline"], "optin_score_known_baseline_unknown": partial_by_arm["optin"]},
               "mean_paired_training_mse_change_comparable_pairs_only": mean_change,
               "mean_scope": "applies only to comparable pairs, not all scheduled pairs",
               "unavailable_reason": "The archive has terminal candidate exports and final stdout summaries but no per-generation score trajectory or snapshots for the 19 pairs where at least one final-best candidate was discovered after the common evaluation boundary.",
               "pairs": rows}

    heldout = original["outcomes"]
    pairs = heldout["paired_rows"]
    assert len(slots) == 72 and len(pairs) == 36
    assert sum(r["paired_nrmse_change"] < 0 for r in pairs) == 5
    assert sum(r["paired_nrmse_change"] > 0 for r in pairs) == 9
    assert sum(r["paired_nrmse_change"] == 0 for r in pairs) == 22
    assert sum(r["baseline_recovered"] for r in pairs) == 27 and sum(r["optin_recovered"] for r in pairs) == 28
    recovery_gains = sum(r["recovery_change"] == "gain" for r in pairs)
    recovery_losses = sum(r["recovery_change"] == "loss" for r in pairs)
    net_recovery_change = sum(bool(r["optin_recovered"]) for r in pairs) - sum(bool(r["baseline_recovered"]) for r in pairs)
    assert (recovery_gains, recovery_losses, net_recovery_change) == (3, 2, 1)
    task_means = np.array([next(t["mean_paired_nrmse_change"] for t in heldout["per_task"] if t["task_id"] == task) for task in tasks], dtype=np.float64)
    rng = np.random.Generator(np.random.PCG64(202612110))
    draws = np.array([float(np.mean(task_means[rng.integers(0, 6, size=6)])) for _ in range(10000)])
    bootstrap = {"numpy_version": np.__version__, "bit_generator": "PCG64", "seed": 202612110, "replicates": 10000,
                 "task_order": tasks, "percentile_method": "linear", "point_estimate_equal_task_weighted_mean": float(task_means.mean()),
                 "lower_2_5_percentile": float(np.percentile(draws, 2.5, method="linear")),
                 "upper_97_5_percentile": float(np.percentile(draws, 97.5, method="linear")),
                 "complete_pairs": len(pairs), "scheduled_pairs": 36}
    assert bootstrap["numpy_version"] == heldout["task_cluster_bootstrap"]["numpy_version"]
    for key in ("point_estimate_equal_task_weighted_mean", "lower_2_5_percentile", "upper_97_5_percentile"):
        assert abs(bootstrap[key] - heldout["task_cluster_bootstrap"][key]) < 1e-14, (key, bootstrap[key], heldout["task_cluster_bootstrap"][key])
    audit = {"schema": 1, "source": "archived results-r02 candidate exports, saved held-out scores, and original aggregate; no search, fit, or ledger write",
             "criterion_1": criterion, "primary_metric_audit": primary,
             "verified_headlines": {"exports": len(slots), "heldout_pairs": len(pairs), "heldout_improvements": 5, "heldout_regressions": 9,
                                    "heldout_ties": 22, "baseline_recoveries": 27, "optin_recoveries": 28,
                                    "recovery_gains": recovery_gains, "recovery_losses": recovery_losses,
                                    "net_recovery_change": net_recovery_change,
                                    "criterion_3_recovery_requirement": {
                                        "frozen_wording": "improves the count of 1e-6 recoveries by at least three without losing more recoveries than it gains",
                                        "required_net_increase": 3,
                                        "observed_net_increase": net_recovery_change,
                                        "passed": net_recovery_change >= 3,
                                        "historical_aggregator_check": "pipeline_stage.py tested gross recovery_gains >= 3 and recovery_losses <= recovery_gains; this is retained in the historical aggregate output and does not implement a net increase of three"
                                    },
                                    "bootstrap": bootstrap}}
    if args.write:
        dump(RESULTS / "offline-assessment/review-audit.json", audit)
        columns = list(rows[0])
        with (RESULTS / "PRIMARY-METRIC-REVIEW.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
    print(json.dumps({"audit_sha256": hashlib.sha256(json.dumps(audit, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                      "criterion1_optin": criterion["outcome_optin_only_reading"], "criterion1_pooled": criterion["outcome_pooled_arms_reading"],
                      "primary_comparable_pairs": len(comparable), "arm_scores_supported": arm_scores, "partial_unavailable": partial_by_arm,
                      "primary_mean_comparable_pairs": mean_change, "bootstrap": bootstrap}, sort_keys=True))


if __name__ == "__main__":
    main()
