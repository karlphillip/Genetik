#!/usr/bin/env python3
"""Aggregate frozen successor selections, held-out scores, and bounded exact checks."""
from __future__ import annotations
import hashlib
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(os.environ.get("GENETIK_CAMPAIGN_ROOT", pathlib.Path(__file__).resolve().parents[1]))
STUDY = json.loads((ROOT / "study.json").read_text())
ASSESSMENT = json.loads((ROOT / "assessment_plan.json").read_text())
SLOTS = ASSESSMENT["slots"]
TASKS = ("feynman_I_13_12", "feynman_I_12_11")
SEEDS = (202612061, 202612062, 202612063)


def sha(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    payload = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with temporary.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_json(path: pathlib.Path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def trace_records(path: pathlib.Path):
    records, malformed = [], 0
    if not path.is_file():
        return records, malformed
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                malformed += 1
    return records, malformed


def ancestry(run_id: str, candidate_id):
    trace = ROOT / "captures" / run_id / "lineage.jsonl"
    records, malformed = trace_records(trace)
    by_id, donor_sources = {}, {}
    for row in records:
        if row.get("stage") == "donor_archived":
            donor_sources[str(row.get("donor_id"))] = {
                "source_parent_id": row.get("parent_id"),
                "source_parent_expression": row.get("source_parent_expression"),
                "source_parent_training_mse": row.get("training_mse"),
                "donor_expression": row.get("expression"),
                "generation": row.get("generation")}
        if row.get("candidate_id") is not None:
            by_id.setdefault(str(row["candidate_id"]), []).append(row)
    chain, seen, current = [], set(), str(candidate_id)
    preferred = ("final_selected", "committed", "scored", "before_fit", "donor_child_proposed")
    while current not in {"0", "None"} and current not in seen and current in by_id and len(chain) < 100:
        seen.add(current)
        candidates = by_id[current]
        row = next((candidate for candidate in reversed(candidates)
                    if candidate.get("stage") in preferred), candidates[-1])
        step = {key: row.get(key) for key in (
            "candidate_id", "stage", "sequence", "generation", "parent_id", "donor_id", "expression", "training_mse")}
        donor_id = str(row.get("donor_id", 0))
        if donor_id != "0":
            step["donor_source"] = donor_sources.get(donor_id, "missing_donor_archive_record")
        chain.append(step)
        current = str(row.get("parent_id", 0))
    unresolved = sum(str(row.get("parent_id", 0)) not in {"0", "None"}
                     and str(row.get("parent_id")) not in by_id for row in chain)
    return {"candidate_id": str(candidate_id), "chain": chain,
            "unresolved_parent_links": unresolved, "malformed_trace_lines": malformed}


def summarize_slot(slot, inventory, scores, exact_by_run):
    run_id = slot["run_id"]
    inv = next(row for row in inventory["slots"] if row["run_id"] == run_id)
    score = scores[run_id]
    exact = exact_by_run.get(run_id, {})
    trace = pathlib.Path(inv["trace_path"]) if inv.get("trace_path") else None
    records, malformed = trace_records(trace) if trace else ([], 0)
    proposed = [row for row in records if row.get("stage") == "donor_child_proposed"]
    proposed_ids = {str(row.get("candidate_id")) for row in proposed}
    scored_ids = {str(row.get("candidate_id")) for row in records
                   if row.get("stage") == "scored" and row.get("fitness_state") == "valid"}
    committed_ids = {str(row.get("candidate_id")) for row in records if row.get("stage") == "committed"}
    archives = [row for row in records if row.get("stage") == "donor_archived"]
    selected_exact = None
    for observation in exact.get("first_observations", []):
        if (observation.get("stage") == "candidate_export"
                and observation.get("expression") == score.get("expression")):
            selected_exact = observation.get("exact_status")
            break
    return {
        **slot,
        "termination_status": (read_json(ROOT / "captures" / run_id / "selection.json", {}) or {}).get("termination_status", "unknown"),
        "gate_receipt_status": (read_json(ROOT / "runs" / run_id / "result.json", {}) or {}).get("status", "unknown"),
        "export_available": inv["export_status"] == "verified",
        "export_type": inv["export_type"],
        "returned_winner_available": inv["returned_winner_available"],
        "candidate_id": score.get("candidate_id"),
        "equation": score.get("expression"),
        "expression_nodes": inv.get("nodes"),
        "training_mse": score.get("training_mse"),
        "heldout_mse": score.get("heldout_mse"),
        "heldout_nrmse": score.get("heldout_nrmse"),
        "score_status": score.get("score_status"),
        "numerical_recovery": score.get("numerical_recovery"),
        "trace_coverage": inv["trace_coverage"],
        "cutoff_evidence": inv.get("cutoff_evidence"),
        "whole_law_trace_discovery": exact.get("exact_discovery", "unresolved"),
        "selected_equation_exact_status": selected_exact or "not_proved_or_uninspected",
        "exact_pool": {key: exact.get(key) for key in (
            "pool_status", "observations", "unique_equations", "inspected", "proved", "disproved",
            "unresolved", "uninspected", "checker_errors", "timeouts", "malformed_trace_lines")},
        "trace_records": len(records),
        "trace_malformed_lines": malformed,
        "trace_dropped_records": (read_json(ROOT / "captures" / run_id / "selection.json", {}) or {}).get("runner_lineage_dropped"),
        "donor_child_proposal_events": len(proposed),
        "donor_child_proposed_ids": len(proposed_ids),
        "donor_proposed_ids_scored_valid": len(proposed_ids & scored_ids),
        "donor_proposed_ids_committed": len(proposed_ids & committed_ids),
        "donor_archive_insertions_observed": len(archives),
        "selected_candidate_ancestry": ancestry(run_id, score.get("candidate_id")) if score.get("candidate_id") is not None else None,
    }


def criterion_status(confirmed: int, possible: int, required: int) -> str:
    if confirmed >= required:
        return "pass"
    if confirmed + possible < required:
        return "fail"
    return "not_evaluable"


def main() -> None:
    inventory = json.loads((ROOT / "assessment" / "export-freeze.json").read_text())
    scores_doc = json.loads((ROOT / "assessment" / "selected-equation-scores.json").read_text())
    scores = {row["run_id"]: row for row in scores_doc["slots"]}
    exact_doc = read_json(ROOT / "assessment" / "exact-law-results.json")
    exact_by_run = {row["run_id"]: row for row in exact_doc["pool_results"]} if exact_doc else {}
    slot_rows = [summarize_slot(slot, inventory, scores, exact_by_run) for slot in SLOTS]
    paired = []
    for task in TASKS:
        for seed in SEEDS:
            baseline_id = f"successor-20261212-{task}-{seed}-baseline"
            donor_id = f"successor-20261212-{task}-{seed}-subtree-donor"
            base, donor = scores[baseline_id], scores[donor_id]
            finite_pair = base.get("score_status") == "finite" and donor.get("score_status") == "finite"
            delta = donor["heldout_nrmse"] - base["heldout_nrmse"] if finite_pair else None
            b_rec = base.get("numerical_recovery") if base.get("score_status") in {"finite", "nonfinite"} else None
            d_rec = donor.get("numerical_recovery") if donor.get("score_status") in {"finite", "nonfinite"} else None
            if b_rec is None or d_rec is None:
                recovery_outcome = "unavailable"
            elif d_rec and not b_rec:
                recovery_outcome = "gain"
            elif b_rec and not d_rec:
                recovery_outcome = "loss"
            else:
                recovery_outcome = "no_recovery_count_change"
            if delta is None:
                error_direction = "unavailable"
            elif delta < 0:
                error_direction = "opt_in_lower_nrmse"
            elif delta > 0:
                error_direction = "baseline_lower_nrmse"
            else:
                error_direction = "equal_nrmse"
            def side(row):
                return {key: row.get(key) for key in (
                    "run_id", "score_status", "export_type", "returned_winner_available", "export_available",
                    "candidate_id", "expression", "training_mse", "heldout_mse", "heldout_nrmse",
                    "numerical_recovery")}
            paired.append({"task": task, "seed": seed, "baseline": side(base), "opt_in": side(donor),
                           "delta_opt_in_minus_baseline_nrmse": delta,
                           "continuous_error_direction": error_direction,
                           "numerical_recovery_outcome": recovery_outcome,
                           "baseline_recovery": b_rec, "opt_in_recovery": d_rec,
                           "paired_scores_finite": finite_pair})
    criteria = []
    for task in TASKS:
        donor_rows = [row for row in slot_rows if row["task"] == task and row["arm"] == "subtree-donor"]
        proved = sum(row["whole_law_trace_discovery"] == "proved" for row in donor_rows)
        possible_exact = sum(row["whole_law_trace_discovery"] == "unresolved" for row in donor_rows)
        recovered = sum(row["numerical_recovery"] is True for row in donor_rows)
        missing_score = sum(row["score_status"] == "missing" for row in donor_rows)
        exact_status = criterion_status(proved, possible_exact, 2)
        numeric_status = criterion_status(recovered, missing_score, 2)
        criteria.append({"task": task, "opt_in_exact_proved": proved, "exact_possible_unknown_or_missing": possible_exact,
                         "exact_required": 2, "exact_status": exact_status,
                         "opt_in_numerical_recoveries": recovered, "missing_scores_that_could_change_count": missing_score,
                         "numerical_required": 2, "numerical_status": numeric_status})
    finite_pairs = [row for row in paired if row["paired_scores_finite"]]
    incomplete_pairs = len(paired) - len(finite_pairs)
    gains = sum(row["numerical_recovery_outcome"] == "gain" for row in finite_pairs)
    losses = sum(row["numerical_recovery_outcome"] == "loss" for row in finite_pairs)
    no_decrease = all(
        sum(row["opt_in_recovery"] is True for row in finite_pairs if row["task"] == task)
        >= sum(row["baseline_recovery"] is True for row in finite_pairs if row["task"] == task)
        for task in TASKS)
    paired_status = ("not_evaluable" if incomplete_pairs else
                     "pass" if gains - losses >= 2 and no_decrease else "fail")
    paired_criterion = {"gains": gains, "losses": losses, "net_gains": gains-losses,
                        "gain_requirement": 2, "complete_pairs": len(finite_pairs),
                        "incomplete_pairs": incomplete_pairs,
                        "per_task_recovery_decrease": not no_decrease if not incomplete_pairs else None,
                        "status": paired_status}
    all_statuses = [item["exact_status"] for item in criteria] + [item["numerical_status"] for item in criteria] + [paired_status]
    recommendation = ("supports separate follow-up review; production default remains all-or-nothing"
                      if all(status == "pass" for status in all_statuses) else
                      "does not support changing the production default; one or more frozen criteria failed"
                      if "fail" in all_statuses else
                      "not evaluable for all frozen criteria; keep production default all-or-nothing")
    result = {"schema": "subtree-donor-successor-results/1",
              "label": "development pilot successor on previously inspected tasks",
              "source_revision": STUDY["source_revision"], "target_run_count": 12,
              "exports_verified": sum(row["export_available"] for row in slot_rows),
              "returned_winners_available": sum(row["returned_winner_available"] for row in slot_rows),
              "paired_outcomes": paired, "slots": slot_rows,
              "absolute_criteria": criteria, "paired_benefit_criterion": paired_criterion,
              "recommendation": recommendation,
              "assessment_input_sha256": {
                  "export_freeze": sha(ROOT / "assessment" / "export-freeze.json"),
                  "selected_equation_scores": sha(ROOT / "assessment" / "selected-equation-scores.json"),
                  "exact_law_results": sha(ROOT / "assessment" / "exact-law-results.json") if exact_doc else None}}
    write_json(ROOT / "assessment" / "RESULTS.json", result)
    print(json.dumps({"status": "aggregated", "slots": len(slot_rows), "pairs": len(paired),
                      "finite_pairs": len(finite_pairs), "gains": gains, "losses": losses,
                      "recommendation": recommendation}, sort_keys=True))


if __name__ == "__main__":
    main()
