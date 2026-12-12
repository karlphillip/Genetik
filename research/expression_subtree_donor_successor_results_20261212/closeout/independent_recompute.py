#!/usr/bin/env python3
"""Independently recompute successor donor and paired-score summaries."""
from __future__ import annotations

import gzip
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
CAPTURES = EVIDENCE / "captures"
SEEDS = (202612061, 202612062, 202612063)
TASKS = ("feynman_I_13_12", "feynman_I_12_11")


def read_json(path: Path):
    return json.loads(path.read_text())


def trace_rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def summarize_run(run_id: str) -> dict:
    rows = trace_rows(CAPTURES / run_id / "lineage.jsonl.gz")
    proposals = [row for row in rows if row.get("stage") == "donor_child_proposed"]
    proposed_ids = {row["candidate_id"] for row in proposals}
    scored = [row for row in rows if row.get("stage") == "scored" and row.get("candidate_id") in proposed_ids]
    committed = [row for row in rows if row.get("stage") == "committed" and row.get("candidate_id") in proposed_ids]
    scored_ids = {row["candidate_id"] for row in scored}
    valid_rows = [row for row in scored if row.get("fitness_state") == "valid"]
    valid_ids = {row["candidate_id"] for row in valid_rows}
    invalid_rows = [row for row in scored if row.get("fitness_state") != "valid"]
    committed_ids = {row["candidate_id"] for row in committed}

    # A committed row carries the parent and donor identity of that child.
    committed_by_id = {}
    for row in rows:
        if row.get("stage") == "committed":
            committed_by_id[row["candidate_id"]] = row
    selection = read_json(CAPTURES / run_id / "selection.json")
    candidate_id = selection["candidate_id"]
    chain = []
    visited = set()
    current = candidate_id
    missing_parent = None
    while current:
        if current in visited:
            raise ValueError(f"parent cycle in {run_id} at {current}")
        visited.add(current)
        row = committed_by_id.get(current)
        if row is None:
            missing_parent = current
            break
        chain.append(row)
        current = row.get("parent_id", 0)
    donor_ids = [row["donor_id"] for row in chain if row.get("donor_id", 0)]
    return {
        "run_id": run_id,
        "proposal_events": len(proposals),
        "proposed_candidate_ids": len(proposed_ids),
        "scored_event_records": len(scored),
        "scored_candidate_ids": len(scored_ids),
        "valid_score_event_records": len(valid_rows),
        "valid_scored_candidate_ids": len(valid_ids),
        "invalid_score_event_records": len(invalid_rows),
        "invalid_scored_candidate_ids": len({row["candidate_id"] for row in invalid_rows}),
        "proposed_ids_without_scored_record": len(proposed_ids - scored_ids),
        "committed_event_records": len(committed),
        "committed_candidate_ids": len(committed_ids),
        "valid_scored_ids_without_commit": len(valid_ids - committed_ids),
        "selected_ancestry_donor_ids": donor_ids,
        "selected_ancestry_donor_links": len(donor_ids),
        "selected_ancestry_missing_parent_id": missing_parent,
    }


def main() -> None:
    runs = {}
    for task in TASKS:
        for seed in SEEDS:
            for arm, suffix in (("baseline", "baseline"), ("subtree-donor", "subtree-donor")):
                run_id = f"successor-20261212-{task}-{seed}-{suffix}"
                runs[run_id] = summarize_run(run_id)

    donor_runs = [row for row in runs.values() if "-subtree-donor" in row["run_id"]]
    pooled = Counter()
    for row in donor_runs:
        for key in (
            "proposal_events", "proposed_candidate_ids", "scored_event_records",
            "scored_candidate_ids", "valid_score_event_records", "valid_scored_candidate_ids",
            "invalid_score_event_records", "invalid_scored_candidate_ids",
            "proposed_ids_without_scored_record", "committed_event_records",
            "committed_candidate_ids", "valid_scored_ids_without_commit",
            "selected_ancestry_donor_links",
        ):
            pooled[key] += row[key]

    scores = read_json(EVIDENCE / "assessment/selected-equation-scores.json")["slots"]
    score_map = {(row["task"], row["seed"], row["arm"]): row for row in scores}
    pairs = []
    means = {}
    for task in TASKS:
        differences = []
        for seed in SEEDS:
            baseline = score_map[(task, seed, "baseline")]["heldout_nrmse"]
            opt_in = score_map[(task, seed, "subtree-donor")]["heldout_nrmse"]
            if not (math.isfinite(baseline) and math.isfinite(opt_in)):
                raise ValueError(f"nonfinite paired score: {task}/{seed}")
            difference = opt_in - baseline
            differences.append(difference)
            pairs.append({
                "task": task,
                "seed": seed,
                "baseline_heldout_nrmse": baseline,
                "subtree_donor_heldout_nrmse": opt_in,
                "difference_opt_in_minus_baseline": difference,
                "numerical_recovery_baseline": baseline <= 1e-6,
                "numerical_recovery_subtree_donor": opt_in <= 1e-6,
            })
        means[task] = math.fsum(differences) / len(differences)

    recoveries = sum(
        row["numerical_recovery_subtree_donor"] - row["numerical_recovery_baseline"]
        for row in pairs
    )
    if pooled["proposal_events"] != 767 or pooled["valid_scored_candidate_ids"] != 725 or pooled["committed_candidate_ids"] != 699:
        raise ValueError(f"donor aggregate mismatch: {dict(pooled)}")
    if len(pairs) != 6 or recoveries != 0:
        raise ValueError("paired outcome mismatch")

    out = {
        "schema": "subtree-donor-independent-closeout/1",
        "source": "archived #121 traces and frozen selected-equation-scores.json",
        "counts_by_run": runs,
        "pooled_opt_in_trace_counts": dict(pooled),
        "paired_outcomes": pairs,
        "per_law_mean_paired_difference": means,
        "recovery_count_change": recoveries,
        "notes": {
            "candidate_counts_are_identity_sets": True,
            "stage_event_records_can_repeat_candidate_ids": True,
            "proposal_to_score_and_commit_stages_overlap_and_are_not_additive": True,
            "baseline_donor_counts_are_zero": True,
        },
    }
    path = ROOT / "closeout/INDEPENDENT-RECOMPUTATION.json"
    path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "verified",
        "proposal_events": pooled["proposal_events"],
        "valid_scored_candidate_ids": pooled["valid_scored_candidate_ids"],
        "committed_candidate_ids": pooled["committed_candidate_ids"],
        "selected_ancestry_donor_links": pooled["selected_ancestry_donor_links"],
        "paired_rows": len(pairs),
        "per_law_mean_paired_difference": means,
        "recovery_count_change": recoveries,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
