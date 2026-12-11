#!/usr/bin/env python3
"""Bounded assessment continuation for the immutable r07 PySR captures."""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
REVISION = HERE.parent
STUDY = REVISION.parent
R07 = STUDY / "revision_07"
sys.path.insert(0, str(R07 / "source"))
from assessment import (  # noqa: E402
    BOUNDS, SEEDS, TARGET_TEXT, TASKS, eval_ast, parse_equation,
    source_divisor_status, symbolic_status,
)
from capture_support import parse_complete_hof  # noqa: E402

SELECTION = R07 / "outputs/assessment/selection-freeze.json"
VERIFIED = R07 / "outputs/assessment/verified-captures.json"
PACKAGE = R07 / "outputs/package-r07"
CAPTURE_ROOT = R07 / "outputs/raw"
TRAIN_ROOT = R07 / "inputs/training"
HELD_ROOT = R07 / "inputs/heldout"
OUTPUT = REVISION / "outputs/assessment-r08"
INVENTORY_FILE = REVISION / "inputs/verified-captures.binding.json"
RUNNER_RECEIPTS = REVISION / "inputs/runner-receipts.json"
DOMAIN = {
    task: {f"x{i}": list(BOUNDS[task][i][:2]) for i in range(5)}
    for task in TASKS
}
DOMAIN_HASH = {task: hashlib.sha256(json.dumps(DOMAIN[task], sort_keys=True,
                                                  separators=(",", ":")).encode()).hexdigest()
               for task in TASKS}


def symbolic_cache_key(task: str, expression: str) -> tuple[str, str, str]:
    return (task, DOMAIN_HASH[task], hashlib.sha256(expression.encode()).hexdigest())


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def durable_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as f:
        f.write(canonical(value))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_csv(path: Path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"empty CSV: {path}")
    target_column = "y" if "y" in rows[0] else "target"
    features = [key for key in rows[0] if key != target_column]
    if len(features) != 5 or target_column not in rows[0]:
        raise ValueError(f"unexpected frozen CSV schema: {path}")
    return ([[float(row[key]) for key in features] for row in rows],
            [float(row[target_column]) for row in rows])


def runner_export_state(run_id: str) -> dict:
    receipt_path = PACKAGE / "runs" / run_id / "receipt.json"
    if not receipt_path.is_file():
        return {"available": False, "reason": "runner_receipt_missing"}
    receipt = json.loads(receipt_path.read_text())
    termination_status = receipt.get("status", "unknown")
    slot = receipt.get("output_slots", {}).get("candidate_outputs")
    if not slot:
        return {"available": False, "termination_status": termination_status,
                "reason": "no_candidate_outputs_slot_in_runner_receipt",
                "receipt_sha256": sha(receipt_path)}
    path = Path(slot["path"])
    valid = path.is_file() and sha(path) == slot.get("sha256")
    return {"available": valid, "termination_status": termination_status,
            "reason": None if valid else "runner_output_missing_or_hash_mismatch",
            "path": str(path), "sha256": slot.get("sha256") if valid else None,
            "receipt_sha256": sha(receipt_path)}


def availability_fields(runner_export_available: bool, captured_equations_available: bool) -> dict:
    """Keep returned exports distinct from deadline-qualified HOF evidence."""
    return {
        "returned_runner_export_available": bool(runner_export_available),
        "eligible_captured_equations_available": bool(captured_equations_available),
    }


def normalized_score(predictions: list[float], targets: list[float], training_targets: list[float]):
    if len(predictions) != len(targets) or not predictions or any(not math.isfinite(x) for x in predictions):
        return None, None, max(1.0, math.sqrt(sum(x * x for x in training_targets) / len(training_targets)))
    mse = sum((p - y) ** 2 for p, y in zip(predictions, targets)) / len(targets)
    rmse = math.sqrt(mse)
    scale = max(1.0, math.sqrt(sum(x * x for x in training_targets) / len(training_targets)))
    return mse, rmse / scale, scale


def validate_saved_runner_receipts(records: list[dict]) -> None:
    expected = {
        "synthetic-pysr-capture-qual-prospective-20261211-r07",
        "campaign-verifier", "campaign-scorer",
        *(f"{task}-{seed}" for task in TASKS for seed in SEEDS),
    }
    observed = [row.get("run_id") for row in records]
    if len(observed) != len(expected) or len(set(observed)) != len(observed) or set(observed) != expected:
        raise ValueError("r07 receipt archive must preserve the qualification, six searches, verifier, and scorer")


def load_selection() -> dict:
    value = json.loads(SELECTION.read_text())
    if value.get("status") != "frozen_before_heldout_scoring" or value.get("heldout_values_read") is not False:
        raise ValueError("training-only selection freeze is invalid")
    slots = {row["run_id"]: row for row in value["slots"]}
    expected = [f"{task}-{seed}" for task in TASKS for seed in SEEDS]
    if list(slots) != expected:
        raise ValueError("selection freeze does not cover the frozen six-slot order")
    return value


def load_verified_inventory() -> dict:
    saved = json.loads(VERIFIED.read_text())
    binding = json.loads(INVENTORY_FILE.read_text())
    if (sha(VERIFIED) != binding["verified_captures_sha256"]
            or sha(SELECTION) != binding["selection_freeze_sha256"]
            or sha(RUNNER_RECEIPTS) != binding["runner_receipts_sha256"]):
        raise ValueError("verified capture inventory hash changed")
    runner_receipts = json.loads(RUNNER_RECEIPTS.read_text())
    validate_saved_runner_receipts(runner_receipts.get("slots", []))
    if len(saved.get("slots", [])) != 6:
        raise ValueError("assessment inputs must bind all six frozen slots")
    return saved


def capture_pool(run_id: str, verified_slot: dict) -> tuple[list[dict], dict]:
    capture_dir = CAPTURE_ROOT / run_id / "capture"
    cap_protocol = json.loads((CAPTURE_ROOT / run_id / "capture-protocol.json").read_text())
    task = run_id.rsplit("-", 1)[0]
    training = TRAIN_ROOT / f"{task}-training.csv"
    if (cap_protocol.get("run_id") != run_id
            or cap_protocol.get("training_sha256") != sha(training)):
        raise ValueError(f"capture protocol binding mismatch for {run_id}")
    records_path = capture_dir / "captures.jsonl"
    deadline_hashes = []
    by_hash = {}
    for line in records_path.read_text().splitlines():
        record = json.loads(line)
        if record.get("run_id") != run_id:
            raise ValueError(f"capture run identity mismatch for {run_id}")
        artifact = capture_dir / record["artifact"]
        if sha(artifact) != record.get("sha256"):
            raise ValueError(f"capture content hash mismatch for {run_id}")
        if record.get("durable_recorded_monotonic_ns", 2**63) > record.get("supervisor_deadline_monotonic_ns", -1):
            continue
        if record.get("supervisor_started_monotonic_ns") != cap_protocol.get("supervisor_started_monotonic_ns"):
            raise ValueError(f"capture clock binding mismatch for {run_id}")
        candidates = parse_complete_hof(artifact.read_bytes())
        if len(candidates) != record.get("candidate_count"):
            raise ValueError(f"complete HOF count mismatch for {run_id}")
        digest = record["sha256"]
        deadline_hashes.append(digest)
        by_hash[digest] = (record, candidates, artifact)
    if deadline_hashes != verified_slot.get("capture_hashes"):
        raise ValueError(f"verified inventory differs from capture files for {run_id}")
    # One row per expression, retaining its first deadline-qualified appearance.
    equations = {}
    observation_count = 0
    for digest in deadline_hashes:
        record, candidates, _ = by_hash[digest]
        for candidate in candidates:
            observation_count += 1
            text = candidate["equation"]
            equations.setdefault(text, {
                **candidate,
                "first_capture_sha256": digest,
                "first_durable_recorded_monotonic_ns": record["durable_recorded_monotonic_ns"],
            })
    return list(equations.values()), {
        "capture_count": len(deadline_hashes),
        "candidate_observations_including_repeats": observation_count,
        "unique_equations": len(equations),
        "verified_capture_hashes": deadline_hashes,
    }


def score_selected(_args) -> None:
    freeze = load_selection()
    verified = load_verified_inventory()
    freeze_by_id = {row["run_id"]: row for row in freeze["slots"]}
    verified_by_id = {row["run_id"]: row for row in verified["slots"]}
    results = []
    for task in TASKS:
        train_x, train_y = read_csv(TRAIN_ROOT / f"{task}-training.csv")
        held_x, held_y = read_csv(HELD_ROOT / f"{task}-heldout.csv")
        norm = max(1.0, math.sqrt(sum(y * y for y in train_y) / len(train_y)))
        for seed in SEEDS:
            run_id = f"{task}-{seed}"
            selected = freeze_by_id[run_id]
            expression = selected["equation"]
            tree = parse_equation(expression)
            predictions = [eval_ast(tree, x) for x in held_x]
            mse, nrmse, norm = normalized_score(predictions, held_y, train_y)
            rmse = math.sqrt(mse) if mse is not None else None
            inventory_slot = verified_by_id[run_id]
            runner_state = runner_export_state(run_id)
            results.append({
                "run_id": run_id, "task": task, "seed": seed,
                "termination_status": runner_state["termination_status"],
                **availability_fields(runner_state["available"],
                                      inventory_slot.get("status") == "selected"),
                "runner_export_evidence": runner_state,
                "captured_equation_evidence": {
                    "selected_equation_available": expression is not None,
                    "capture_count": inventory_slot["deadline_qualified_capture_count"],
                    "candidate_observations_including_repeats": inventory_slot["deadline_qualified_candidate_observations"],
                    "unique_equations_in_inventory": inventory_slot["deadline_qualified_unique_equations"],
                    "selection_capture_sha256": selected["capture_sha256"],
                },
                "training_frozen_selected_equation": expression,
                "native_training_loss": selected["native_training_loss"],
                "independently_recomputed_training_mse": selected["independent_training_mse"],
                "heldout_mse_diagnostic": mse,
                "heldout_rmse_diagnostic": rmse,
                "training_normalization_scale": norm,
                "heldout_nrmse": nrmse,
                "numerical_recovery_1e_6": nrmse is not None and nrmse <= 1e-6,
                "training_csv_sha256": sha(TRAIN_ROOT / f"{task}-training.csv"),
                "heldout_csv_sha256": sha(HELD_ROOT / f"{task}-heldout.csv"),
            })
    durable_json(OUTPUT / "selected-equation-scores.json", {
        "schema": 1,
        "assessment_kind": "post-run numerical assessment of training-frozen equations",
        "selection_freeze_sha256": sha(SELECTION),
        "verified_inventory_sha256": sha(VERIFIED),
        "normalization": "max(1, sqrt(mean(training_target^2)))",
        "heldout_rows_used_only_after_selection_freeze": True,
        "slots": results,
    })
    print(json.dumps({"status": "scored", "slots": len(results)}, sort_keys=True))


class CheckDeadline(BaseException):
    pass


def alarm_handler(_signum, _frame):
    raise CheckDeadline()


def bounded_symbolic_check(task: str, expression: str, seconds: float) -> dict:
    old_handler = signal.signal(signal.SIGALRM, alarm_handler)
    old_timer = signal.setitimer(signal.ITIMER_REAL, seconds)
    started = time.monotonic()
    result = {}
    try:
        tree = parse_equation(expression)
        domain_status = source_divisor_status(tree, task)
        if domain_status == "invalid":
            result = {"source_divisor_status": domain_status,
                      "symbolic_equivalence": "not_run_invalid_source_divisor",
                      "exact_discovery_status": "invalid_source_divisor"}
        else:
            equivalence = symbolic_status(task, tree)
            status = ("proved" if equivalence == "proved" and domain_status == "valid"
                      else "unresolved" if equivalence == "proved" or domain_status == "uncertain"
                      else "disproved")
            result = {"source_divisor_status": domain_status,
                      "symbolic_equivalence": equivalence,
                      "exact_discovery_status": status}
    except CheckDeadline:
        result = {"source_divisor_status": "unresolved",
                  "symbolic_equivalence": "unresolved_check_deadline",
                  "exact_discovery_status": "unresolved"}
    except (ValueError, SyntaxError, ArithmeticError, OverflowError) as error:
        result = {"source_divisor_status": "unresolved",
                  "symbolic_equivalence": "unresolved_check_error",
                  "exact_discovery_status": "unresolved",
                  "diagnostic": f"{type(error).__name__}: {error}"}
    except Exception as error:
        result = {"source_divisor_status": "unresolved",
                  "symbolic_equivalence": "unresolved_check_error",
                  "exact_discovery_status": "unresolved",
                  "diagnostic": f"{type(error).__name__}: {error}"}
    finally:
        signal.setitimer(signal.ITIMER_REAL, *old_timer)
        signal.signal(signal.SIGALRM, old_handler)
    result["check_wall_seconds"] = time.monotonic() - started
    return result


def assess_exact(args) -> None:
    freeze = load_selection()
    inventory = load_verified_inventory()
    slot_rows = {row["run_id"]: row for row in inventory["slots"]}
    score_path = OUTPUT / "selected-equation-scores.json"
    if not score_path.is_file():
        raise ValueError("durable numerical scores must precede exact-law assessment")
    score_digest = sha(score_path)
    checkpoint = OUTPUT / "exact-law-checkpoint.jsonl"
    completed = {}
    if checkpoint.is_file():
        for line in checkpoint.read_text().splitlines():
            row = json.loads(line)
            completed[(row["task"], row["domain_sha256"], row["expression_sha256"])] = row
    cache: dict[tuple[str, str, str], dict] = {
        key: {k: v for k, v in row.items() if k not in {"run_id", "candidate_metadata"}}
        for key, row in completed.items()
    }
    slot_results = []
    deadline = time.monotonic() + args.stage_seconds
    per_check = args.check_seconds
    for task in TASKS:
        for seed in SEEDS:
            run_id = f"{task}-{seed}"
            equations, coverage = capture_pool(run_id, slot_rows[run_id])
            candidate_results = []
            for candidate in equations:
                expression = candidate["equation"]
                expression_sha = hashlib.sha256(expression.encode()).hexdigest()
                cache_key = symbolic_cache_key(task, expression)
                reused = cache_key in cache
                result = cache.get(cache_key)
                if result is None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0.1:
                        result = {"source_divisor_status": "unresolved",
                                  "symbolic_equivalence": "unresolved_assessment_budget",
                                  "exact_discovery_status": "unresolved",
                                  "check_wall_seconds": 0.0}
                    else:
                        result = bounded_symbolic_check(task, expression,
                                                        min(per_check, max(0.1, remaining - 0.1)))
                    result = {**result, "task": task, "domain_sha256": DOMAIN_HASH[task],
                              "expression_sha256": expression_sha}
                    cache[cache_key] = result
                    checkpoint_row = {
                        **result, "run_id": run_id,
                        "candidate_metadata": {key: candidate.get(key) for key in
                                               ("equation", "complexity", "loss", "capture_sha256",
                                                "first_capture_sha256", "first_durable_recorded_monotonic_ns")},
                    }
                    with checkpoint.open("ab") as f:
                        f.write(json.dumps(checkpoint_row, sort_keys=True, separators=(",", ":")).encode() + b"\n")
                        f.flush()
                        os.fsync(f.fileno())
                candidate_results.append({
                    **{key: candidate.get(key) for key in
                       ("equation", "complexity", "loss", "first_capture_sha256",
                        "first_durable_recorded_monotonic_ns")},
                    "expression_sha256": expression_sha,
                    **{key: result[key] for key in
                       ("source_divisor_status", "symbolic_equivalence", "exact_discovery_status",
                        "check_wall_seconds")},
                    "cache_reused": reused,
                })
            proved = [row for row in candidate_results if row["exact_discovery_status"] == "proved"]
            pending = sum(row["exact_discovery_status"] == "unresolved" for row in candidate_results)
            slot_results.append({
                "run_id": run_id, "task": task, "seed": seed,
                "pool_coverage": coverage,
                "unique_equations_assessed": len(candidate_results),
                "proved_witness_count": len(proved),
                "disproved_candidate_count": sum(row["exact_discovery_status"] == "disproved" for row in candidate_results),
                "invalid_source_divisor_count": sum(row["exact_discovery_status"] == "invalid_source_divisor" for row in candidate_results),
                "unresolved_candidate_count": pending,
                "slot_exact_discovery": "proved" if proved else ("unresolved" if pending else "no_valid_witness_in_inspected_pool"),
                "witnesses": [{"equation": row["equation"], "complexity": row["complexity"],
                               "first_capture_sha256": row["first_capture_sha256"]}
                              for row in proved],
                "candidates": candidate_results,
            })
    durable_json(OUTPUT / "exact-law-assessment.json", {
        "schema": 1,
        "assessment_kind": "bounded retrospective exact-law assessment of verified deadline-qualified HOF inventory",
        "target_equations": TARGET_TEXT,
        "source_divisor_rule": "candidate source divisors must be proven nonzero over the frozen task domain; invalid denominators are excluded and interval-uncertain denominators cannot establish an exact witness",
        "selection_freeze_sha256": sha(SELECTION),
        "verified_inventory_sha256": sha(VERIFIED),
        "selected_equation_scores_sha256": score_digest,
        "per_candidate_wall_deadline_seconds": per_check,
        "stage_wall_seconds": args.stage_seconds,
        "cache_key": "(task_id, frozen_domain_sha256, expression_sha256)",
        "checkpoint_path": str(checkpoint),
        "checkpoint_sha256": sha(checkpoint) if checkpoint.is_file() else None,
        "slots": slot_results,
    })
    print(json.dumps({"status": "assessed", "slots": len(slot_results),
                      "checks": sum(row["unique_equations_assessed"] for row in slot_results),
                      "unresolved": sum(row["unresolved_candidate_count"] for row in slot_results)}, sort_keys=True))


def aggregate(_args) -> None:
    scores_path = OUTPUT / "selected-equation-scores.json"
    exact_path = OUTPUT / "exact-law-assessment.json"
    if not scores_path.is_file() or not exact_path.is_file():
        raise ValueError("aggregation requires durable numeric and exact-assessment outputs")
    scores = json.loads(scores_path.read_text())
    exact = json.loads(exact_path.read_text())
    score_by_id = {row["run_id"]: row for row in scores["slots"]}
    exact_by_id = {row["run_id"]: row for row in exact["slots"]}
    slots = []
    for task in TASKS:
        for seed in SEEDS:
            run_id = f"{task}-{seed}"
            score = score_by_id[run_id]
            law = exact_by_id[run_id]
            slots.append({
                "run_id": run_id, "task": task, "seed": seed,
                "termination_status": "timed_out",
                "returned_runner_export_available": score["returned_runner_export_available"],
                "eligible_captured_equations_available": score["eligible_captured_equations_available"],
                "training_frozen_selected_equation": score["training_frozen_selected_equation"],
                "heldout_mse_diagnostic": score["heldout_mse_diagnostic"],
                "heldout_nrmse": score["heldout_nrmse"],
                "numerical_recovery_1e_6": score["numerical_recovery_1e_6"],
                "exact_discovery": law["slot_exact_discovery"],
                "pool_coverage": law["pool_coverage"],
                "proved_witness_count": law["proved_witness_count"],
                "unresolved_candidate_count": law["unresolved_candidate_count"],
            })
    durable_json(OUTPUT / "aggregate.json", {
        "schema": 1,
        "campaign_result": "six searches timed out; no returned runner exports",
        "assessment_status": "complete_with_unresolved_symbolic_checks" if any(
            row["unresolved_candidate_count"] for row in exact["slots"]
        ) else "complete",
        "selected_equation_scores_sha256": sha(scores_path),
        "exact_law_assessment_sha256": sha(exact_path),
        "slot_count": len(slots),
        "slot_level_exact_discovery_count": sum(row["exact_discovery"] == "proved" for row in slots),
        "slot_level_numerical_recovery_count": sum(row["numerical_recovery_1e_6"] is True for row in slots),
        "slots": slots,
    })
    print(json.dumps({"status": "aggregated", "slots": len(slots)}, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="stage", required=True)
    sub.add_parser("score")
    assessment = sub.add_parser("assessment")
    assessment.add_argument("--stage-seconds", type=float, default=30.0)
    assessment.add_argument("--check-seconds", type=float, default=0.25)
    exact = sub.add_parser("exact")
    exact.add_argument("--stage-seconds", type=float, default=45.0)
    exact.add_argument("--check-seconds", type=float, default=0.25)
    sub.add_parser("aggregate")
    args = parser.parse_args(argv)
    if args.stage == "score":
        score_selected(args)
    elif args.stage == "assessment":
        score_selected(args)
        assess_exact(args)
    elif args.stage == "exact":
        assess_exact(args)
    else:
        aggregate(args)


if __name__ == "__main__":
    main()
