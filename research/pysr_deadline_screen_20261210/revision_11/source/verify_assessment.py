#!/usr/bin/env python3
"""Validate and publish a compact report from the saved r11 assessment outputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = HERE.parent
STUDY = REVISION.parent
OUTPUT = REVISION / "outputs/assessment-r08"
SCORES = OUTPUT / "selected-equation-scores.json"
EXACT = OUTPUT / "exact-law-assessment.json"
CHECKPOINT = OUTPUT / "exact-law-checkpoint.jsonl"
AGGREGATE = OUTPUT / "aggregate.json"
INVENTORY = REVISION / "inputs/verified-captures.json"
BASELINE = REVISION / "ACCOUNTING_BASELINE.json"
LEDGER_STATE = REVISION / "outputs/ledger-final/process-budget.json"
LEDGER_EVENTS = REVISION / "outputs/ledger-final/process-events.jsonl"
PACKAGE = REVISION / "outputs/package-assessment-r11"
RUNTIME_SOURCE = REVISION / "inputs/pinned-runtime"
PINNED_RUNTIME_SHA256 = {
    "Manifest.toml": "d5a286d5926b088ed4a3935c59750ab6fbedd7b57486c33cfee16c9e2605140d",
    "SymbolicRegression.jl": "6af0073d8307f2827eb01b02573a2399d4d103719b3a477dde1655c70c94fb7e",
    "SearchUtils.jl": "4f2af0569f076c0c411ebd615f6d2771d4f3b3e68107d5089634dd215514fd57",
}
ASSESSMENT_HISTORY = [
    ("r08", STUDY / "revision_08/outputs/package-assessment-r08/runs/assessment-numeric-r08/receipt.json",
     "used a verified-capture inventory document where the binding document was required"),
    ("r09", STUDY / "revision_09/outputs/package-assessment-r09/runs/assessment-combined-r09/receipt.json",
     "required six runner receipts although the archived r07 package contains nine pipeline receipts"),
    ("r10", STUDY / "revision_10/outputs/package-assessment-r10/runs/assessment-combined-r10/receipt.json",
     "expected a target column instead of the frozen CSV y column"),
]
SLOTS = [
    ("feynman_I_13_12", 202612061),
    ("feynman_I_13_12", 202612062),
    ("feynman_I_13_12", 202612063),
    ("feynman_I_12_11", 202612061),
    ("feynman_I_12_11", 202612062),
    ("feynman_I_12_11", 202612063),
]
TARGETS = {
    "feynman_I_13_12": "x4*x0*x1*(1/x3 - 1/x2)",
    "feynman_I_12_11": "x0*(x1 + x2*x3*sin(x4))",
}
DOMAIN = "all five inputs in [1,5]"
SOURCE_DIVISOR_RULE = (
    "Every source divisor must be proven nonzero over the task's frozen domain; "
    "invalid divisors are rejected and uncertain proofs do not establish a witness."
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text())


def validate_classification_partition(proved: int, disproved: int,
                                      unresolved: int, inspected: int) -> None:
    counts = (proved, disproved, unresolved, inspected)
    if any(not isinstance(value, int) or value < 0 for value in counts):
        raise ValueError("symbolic classification counts must be nonnegative integers")
    if proved + disproved + unresolved != inspected:
        raise ValueError("symbolic classifications do not sum to inspected equations")


def validate_checkpoint(exact: dict, checkpoint_path: Path) -> None:
    if exact["checkpoint_sha256"] != sha(checkpoint_path):
        raise ValueError("symbolic comparison checkpoint digest differs")
    checkpoint_rows = [json.loads(line) for line in checkpoint_path.read_text().splitlines() if line]
    domains = {row["domain_sha256"] for row in checkpoint_rows}
    if len(domains) != 1:
        raise ValueError("symbolic checkpoint does not use one frozen domain")
    domain_sha256 = next(iter(domains))
    checkpoint_by_key = {}
    for row in checkpoint_rows:
        key = (row["task"], row["domain_sha256"], row["expression_sha256"])
        if key in checkpoint_by_key:
            raise ValueError("symbolic checkpoint contains a duplicate comparison key")
        checkpoint_by_key[key] = row

    referenced = set()
    for slot in exact["slots"]:
        for candidate in slot["candidates"]:
            key = (slot["task"], domain_sha256, candidate["expression_sha256"])
            checkpoint = checkpoint_by_key.get(key)
            if checkpoint is None:
                raise ValueError("exact result has no matching checkpoint comparison")
            if candidate["exact_discovery_status"] != checkpoint["exact_discovery_status"]:
                raise ValueError("exact result status differs from comparison checkpoint")
            if candidate["cache_reused"]:
                # A cached result must be a repeated comparison with the same task,
                # domain and expression binding.
                if sum(1 for row in exact["slots"] if row["task"] == slot["task"]
                       for item in row["candidates"]
                       if item["expression_sha256"] == candidate["expression_sha256"]) < 2:
                    raise ValueError("cached symbolic result has no repeated expression")
            else:
                referenced.add(key)
    if referenced != set(checkpoint_by_key):
        raise ValueError("comparison checkpoint and noncached result inventory differ")


def build() -> dict:
    scores, exact, aggregate = load(SCORES), load(EXACT), load(AGGREGATE)
    validate_checkpoint(exact, CHECKPOINT)
    expected_ids = [f"{task}-{seed}" for task, seed in SLOTS]
    score_rows = scores["slots"]
    exact_rows = exact["slots"]
    agg_rows = aggregate["slots"]
    if [row["run_id"] for row in score_rows] != expected_ids:
        raise ValueError("score rows do not follow the six frozen slots")
    if [row["run_id"] for row in exact_rows] != expected_ids:
        raise ValueError("exact-law rows do not follow the six frozen slots")
    if [row["run_id"] for row in agg_rows] != expected_ids:
        raise ValueError("aggregate rows do not follow the six frozen slots")
    if aggregate["selected_equation_scores_sha256"] != sha(SCORES):
        raise ValueError("aggregate is not bound to the saved score file")
    if aggregate["exact_law_assessment_sha256"] != sha(EXACT):
        raise ValueError("aggregate is not bound to the saved exact-law file")
    if exact["selected_equation_scores_sha256"] != sha(SCORES):
        raise ValueError("exact-law results are not bound to the saved scores")
    if exact["target_equations"] != TARGETS:
        raise ValueError("frozen target equations changed")
    if {name: sha(RUNTIME_SOURCE / name) for name in PINNED_RUNTIME_SHA256} != PINNED_RUNTIME_SHA256:
        raise ValueError("pinned SymbolicRegression source evidence changed")
    runtime_manifest = (RUNTIME_SOURCE / "Manifest.toml").read_text()
    if ('version = "2.7.2"' not in runtime_manifest
            or 'git-tree-sha1 = "8e0d7abcac61502142da0e66ee500eef27df49be"' not in runtime_manifest):
        raise ValueError("runtime manifest does not bind the reviewed SymbolicRegression source")

    rows = []
    for score, check, summary in zip(score_rows, exact_rows, agg_rows):
        task, seed = score["task"], score["seed"]
        if (task, seed) not in SLOTS:
            raise ValueError("unexpected slot")
        if score["termination_status"] != "timed_out":
            raise ValueError("archived search outcome changed")
        if score["returned_runner_export_available"] is not False:
            raise ValueError("a runner export was incorrectly marked available")
        if score["eligible_captured_equations_available"] is not True:
            raise ValueError("deadline-qualified equation capture is missing")
        if check["invalid_source_divisor_count"] != 0:
            raise ValueError("reported exact witness pool has invalid source divisors")
        witnesses = check["witnesses"]
        if check["slot_exact_discovery"] != "proved" or not witnesses:
            raise ValueError("a slot-level exact witness is not proved")
        if summary["exact_discovery"] != check["slot_exact_discovery"]:
            raise ValueError("aggregate exact status differs")
        if summary["heldout_nrmse"] != score["heldout_nrmse"]:
            raise ValueError("aggregate score differs")
        pool = check["pool_coverage"]
        validate_classification_partition(
            check["proved_witness_count"], check["disproved_candidate_count"],
            check["unresolved_candidate_count"], check["unique_equations_assessed"])
        rows.append({
            "run_id": score["run_id"], "task": task, "seed": seed,
            "termination_status": score["termination_status"],
            "returned_runner_export_available": score["returned_runner_export_available"],
            "eligible_captured_equations_available": score["eligible_captured_equations_available"],
            "training_frozen_selected_equation": score["training_frozen_selected_equation"],
            "training_mse": score["independently_recomputed_training_mse"],
            "heldout_mse_diagnostic": score["heldout_mse_diagnostic"],
            "heldout_nrmse": score["heldout_nrmse"],
            "numerical_recovery_1e_6": score["numerical_recovery_1e_6"],
            "exact_discovery": check["slot_exact_discovery"],
            "smallest_verified_exact_witness": min(witnesses, key=lambda row: (row["complexity"], row["equation"])),
            "domain_checked_witnesses": witnesses,
            "pool_coverage": {
                "captures": pool["capture_count"],
                "candidate_observations_including_repeats": pool["candidate_observations_including_repeats"],
                "unique_equations_inspected": check["unique_equations_assessed"],
                "proved": check["proved_witness_count"],
                "disproved": check["disproved_candidate_count"],
                "invalid_source_divisor": check["invalid_source_divisor_count"],
                "unresolved": check["unresolved_candidate_count"],
            },
        })

    baseline = load(BASELINE)
    r07_results = load(STUDY / "revision_07/RESULTS.json")
    r07_accounting = r07_results["budget_reconciliation"]
    r07_scorer = next(row for row in r07_results["receipts"] if row["run_id"] == "campaign-scorer")
    ledger = load(LEDGER_STATE)
    receipts = []
    for run_id in ("assessment-combined-r11", "assessment-aggregate-r11"):
        receipt_path = PACKAGE / "runs" / run_id / "receipt.json"
        receipt = load(receipt_path)
        receipts.append({
            "run_id": run_id, "status": receipt["status"],
            "charged_cpu_seconds": receipt["charged_cpu_seconds"],
            "charged_elapsed_seconds": receipt["charged_wall_seconds"],
            "receipt_sha256": sha(receipt_path),
        })
    r11_cpu = ledger["cpu_seconds_charged"]
    r11_elapsed = ledger["wall_seconds_charged"]
    prospective_cpu = baseline["prior_prospective_metered_cpu_seconds"] + r11_cpu
    prospective_elapsed = baseline["prior_prospective_metered_elapsed_seconds"] + r11_elapsed
    cap_cpu = baseline["approved_prospective_caps_cpu_seconds"]
    cap_elapsed = baseline["approved_prospective_caps_elapsed_seconds"]
    reserve_cpu = baseline["orchestration_reserve_cpu_seconds"]
    reserve_elapsed = baseline["orchestration_reserve_elapsed_seconds"]
    classification_counts = {
        "proved": sum(row["proved_witness_count"] for row in exact_rows),
        "disproved": sum(row["disproved_candidate_count"] for row in exact_rows),
        "unresolved": sum(row["unresolved_candidate_count"] for row in exact_rows),
        "inspected": sum(row["unique_equations_assessed"] for row in exact_rows),
    }
    validate_classification_partition(**classification_counts)
    return {
        "schema": 1,
        "revision": "r11 assessment-only continuation of the r07 six-search campaign",
        "searches_repeated": 0,
        "selection": "unchanged r07 training-only frozen HOF selection; held-out rows read only afterward",
        "normalization": scores["normalization"],
        "symbolic_domain": DOMAIN,
        "source_divisor_rule": SOURCE_DIVISOR_RULE,
        "exact_assessment": {
            "per_unique_candidate_wall_limit_seconds": exact["per_candidate_wall_deadline_seconds"],
            "stage_wall_seconds": exact["stage_wall_seconds"],
            "cache_key": exact["cache_key"],
            "total_unique_equations_inspected": sum(row["unique_equations_assessed"] for row in exact_rows),
            "classification_counts": classification_counts,
            "total_repeated_observations_retained_in_coverage": sum(row["pool_coverage"]["candidate_observations_including_repeats"] for row in exact_rows),
            "slot_level_exact_discovery": f"{aggregate['slot_level_exact_discovery_count']}/6",
            "slot_level_numerical_recovery_at_1e-6": f"{aggregate['slot_level_numerical_recovery_count']}/6",
        },
        "assessment_artifacts": {
            SCORES.name: sha(SCORES), EXACT.name: sha(EXACT), AGGREGATE.name: sha(AGGREGATE),
            INVENTORY.name: sha(INVENTORY),
        },
        "pinned_runtime_source_evidence": {
            "symbolic_regression_version": "2.7.2",
            "symbolic_regression_git_tree_sha1": "8e0d7abcac61502142da0e66ee500eef27df49be",
            "sha256": PINNED_RUNTIME_SHA256,
        },
        "accounting": {
            "historical_metered_cpu_seconds_separate": r07_accounting["historic_metered_cpu_seconds_separate"],
            "historical_metered_elapsed_seconds_separate": r07_accounting["historic_metered_elapsed_seconds_separate"],
            "historical_lifetime_total_certified": False,
            "standalone_probe_cpu_seconds": None,
            "standalone_probe_elapsed_lower_bound_seconds": baseline["standalone_probe_elapsed_lower_bound_seconds"],
            "approved_prospective_caps_cpu_seconds": cap_cpu,
            "approved_prospective_caps_elapsed_seconds": cap_elapsed,
            "prior_prospective_metered_cpu_seconds_including_failed_r08_to_r10": baseline["prior_prospective_metered_cpu_seconds"],
            "prior_prospective_metered_elapsed_seconds_including_failed_r08_to_r10": baseline["prior_prospective_metered_elapsed_seconds"],
            "r11_invocations": receipts,
            "assessment_history": [
                {"revision": "r07", "run_id": "campaign-scorer", "status": r07_scorer["status"],
                 "charged_cpu_seconds": r07_scorer["charged_cpu_seconds"],
                 "charged_elapsed_seconds": r07_scorer["charged_wall_seconds"],
                 "receipt_sha256": r07_scorer["receipt_sha256"],
                 "receipt_path": "revision_07/outputs/package-r07/runs/campaign-scorer/receipt.json"},
                *[{
                    "revision": revision, "run_id": load(path)["run_id"],
                    "status": load(path)["status"],
                    "charged_cpu_seconds": load(path)["charged_cpu_seconds"],
                    "charged_elapsed_seconds": load(path)["charged_wall_seconds"],
                    "receipt_sha256": sha(path),
                    "receipt_path": path.relative_to(STUDY).as_posix(),
                    "failure_reason": reason,
                } for revision, path, reason in ASSESSMENT_HISTORY],
            ],
            "r11_cpu_seconds_charged": r11_cpu,
            "r11_elapsed_seconds_charged": r11_elapsed,
            "r11_program_budget": {
                "program_id": ledger["program_id"],
                "protocol_sha256": ledger["frozen_protocol_sha256"],
                "protocol_file_sha256": sha(PACKAGE / "PROGRAM.sha256"),
                "maximum_cpu_seconds": ledger["max_lifetime_cpu_seconds"],
                "maximum_elapsed_seconds": ledger["max_lifetime_wall_seconds"],
                "maximum_invocations": ledger["max_lifetime_invocations"],
                "invocations_reserved": ledger["invocations_reserved"],
                "pending": ledger["pending"],
                "ledger_head": ledger["ledger_head"],
                "ledger_events_sha256": sha(LEDGER_EVENTS),
                "status": "valid",
            },
            "prospective_metered_cpu_seconds_after_r11": prospective_cpu,
            "prospective_metered_elapsed_seconds_after_r11": prospective_elapsed,
            "orchestration_reserve_cpu_seconds": reserve_cpu,
            "orchestration_reserve_elapsed_seconds": reserve_elapsed,
            "prospective_cpu_plus_reserve": prospective_cpu + reserve_cpu,
            "prospective_elapsed_plus_reserve": prospective_elapsed + reserve_elapsed,
            "remaining_cpu_after_reserve": cap_cpu - prospective_cpu - reserve_cpu,
            "remaining_elapsed_after_reserve": cap_elapsed - prospective_elapsed - reserve_elapsed,
            "r11_reserved_max_cpu_seconds": 74,
            "r11_reserved_max_elapsed_seconds": 47.4,
        },
        "slots": rows,
    }


def main() -> None:
    result = build()
    destination = REVISION / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"status": "valid", "slots": len(result["slots"]),
                      "exact": result["exact_assessment"]["slot_level_exact_discovery"],
                      "numerical_recovery": result["exact_assessment"]["slot_level_numerical_recovery_at_1e-6"],
                      "results_sha256": sha(destination)}, sort_keys=True))


if __name__ == "__main__":
    main()
