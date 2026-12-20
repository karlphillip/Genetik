#!/usr/bin/env python3
"""Rebuild sanitized competitive results from the frozen package and ledger.

Assessment-row predictions and machine-specific receipt paths are deliberately
excluded from the generated evidence files. Process-tree timings are joined
only after checking the hash-bound receipts in the active execution ledger.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import pathlib
import subprocess
import sys
from collections import Counter, defaultdict


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def as_bool(value: object) -> bool:
    """Parse native booleans and their CSV spellings without truthy strings."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False
    raise ValueError(f"not a boolean value: {value!r}")


def exact_sign_p(wins: int, losses: int) -> float:
    """Two-sided exact sign test, conditional on discordant recovery pairs."""
    n = wins + losses
    if not n:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def median(values: list[float]) -> float | None:
    if not values:
        return None
    values = sorted(values)
    n = len(values)
    if n & 1:
        return values[n // 2]
    return (values[n // 2 - 1] + values[n // 2]) / 2.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--program-dir", type=pathlib.Path, required=True)
    parser.add_argument("--output-dir", type=pathlib.Path, required=True)
    parser.add_argument("--repo", type=pathlib.Path, required=True)
    args = parser.parse_args()
    program_dir = args.program_dir.resolve()
    output_dir = args.output_dir.resolve()
    repo = args.repo.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    # Ask the production gate to verify the complete active ledger and all
    # immutable receipts before doing any joins.
    gate = repo / "scripts/research_execution.py"
    completed = subprocess.run(
        [sys.executable, str(gate), "verify-program", "--protocol-dir", str(program_dir)],
        text=True, capture_output=True, check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"production ledger verifier failed: {completed.stderr[-2000:]}")
    gate_verification = json.loads(completed.stdout)
    if gate_verification.get("status") != "valid":
        raise RuntimeError(f"production ledger verifier returned {gate_verification.get('status')}")

    protocol_bytes = (program_dir / "program.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    protocol_sha = sha256(program_dir / "program.json")
    if protocol_sha != (program_dir / "PROGRAM.sha256").read_text().split()[0]:
        raise RuntimeError("active protocol digest mismatch")
    search_ids = protocol["phase_plan"][1]["run_ids"]
    if len(search_ids) != 255:
        raise RuntimeError("frozen search matrix is not 255 invocations")

    ledger_dir = pathlib.Path(protocol["program_budget"]["ledger_dir"])
    events = [json.loads(line) for line in (ledger_dir / "process-events.jsonl").read_text().splitlines()]
    completion_by_id = {
        event["run_id"]: event for event in events
        if event.get("event") == "completed" and event.get("protocol_sha256") == protocol_sha
    }
    scores_path = program_dir / "runs/score-heldout/outputs/scores_output.json"
    verified_path = program_dir / "runs/verify-candidates/outputs/verified_receipts.json"
    aggregate_path = program_dir / "runs/aggregate-results/outputs/report_output.json"
    scores = json.loads(scores_path.read_text())
    verified = json.loads(verified_path.read_text())
    frozen_aggregate = json.loads(aggregate_path.read_text())
    if len(scores) != 255 or len(verified) != 255 or frozen_aggregate.get("rows") != 255:
        raise RuntimeError("final outputs do not cover the complete scheduled matrix")
    if len({row.get("run_id") for row in scores}) != 255 or len({row.get("run_id") for row in verified}) != 255:
        raise RuntimeError("duplicate or missing scored/verified run identity")
    score_by_id = {row["run_id"]: row for row in scores}
    verified_by_id = {row["run_id"]: row for row in verified}

    # Verify score and verifier artifacts against their stage receipts.
    for run_id, expected in (
        ("score-heldout", scores_path),
        ("verify-candidates", verified_path),
        ("aggregate-results", aggregate_path),
    ):
        receipt = json.loads((program_dir / "runs" / run_id / "receipt.json").read_text())
        slot = {"score-heldout": "scores_output", "verify-candidates": "verified_receipts",
                "aggregate-results": "report_output"}[run_id]
        record = receipt.get("output_slots", {}).get(slot)
        if not record or pathlib.Path(record["path"]).resolve() != expected.resolve() or sha256(expected) != record["sha256"]:
            raise RuntimeError(f"{run_id} output is not bound to its authenticated receipt")

    run_rows: list[dict] = []
    timing_missing: list[str] = []
    for run_id in search_ids:
        event = completion_by_id.get(run_id)
        if not event:
            raise RuntimeError(f"missing ledger completion for {run_id}")
        receipt_path = pathlib.Path(event["receipt_path"])
        if sha256(receipt_path) != event["receipt_sha256"]:
            raise RuntimeError(f"receipt hash mismatch for {run_id}")
        receipt = json.loads(receipt_path.read_text())
        if (receipt.get("run_id") != run_id or receipt.get("protocol_sha256") != protocol_sha
                or receipt.get("status") != "completed" or event.get("status") != "completed"):
            raise RuntimeError(f"receipt/ledger identity mismatch for {run_id}")
        cpu = receipt.get("worker_process_tree_cpu_seconds")
        elapsed = receipt.get("total_invocation_wall_seconds", receipt.get("wall_seconds"))
        charged_cpu = receipt.get("charged_cpu_seconds")
        if not all(finite_number(value) for value in (cpu, elapsed, charged_cpu)):
            timing_missing.append(run_id)

        score = score_by_id[run_id]
        verification = verified_by_id[run_id]
        candidate_path = program_dir / "runs" / run_id / "outputs/candidate_outputs.json"
        if not candidate_path.is_file():
            raise RuntimeError(f"missing immutable runner output for {run_id}")
        runner_candidate = json.loads(candidate_path.read_text())
        output_record = receipt.get("output_slots", {}).get("candidate_outputs")
        if not output_record or sha256(candidate_path) != output_record.get("sha256"):
            raise RuntimeError(f"runner output is not receipt-bound for {run_id}")
        for source in (score, verification, runner_candidate):
            if source.get("run_id") != run_id:
                raise RuntimeError(f"candidate association mismatch for {run_id}")
        for key in ("task", "seed", "configuration"):
            if score.get(key) != verification.get(key) or score.get(key) != runner_candidate.get(key):
                raise RuntimeError(f"candidate {key} mismatch for {run_id}")
        if score.get("expression") != verification.get("expression"):
            raise RuntimeError(f"scored expression mismatch for {run_id}")
        run_rows.append({
            "run_id": run_id,
            "task": score.get("task"),
            "task_family": score.get("task_family"),
            "configuration": score.get("configuration"),
            "seed": score.get("seed"),
            "verification_status": score.get("verification_status"),
            "dispatch_status": score.get("dispatch_status"),
            "candidate_status": score.get("candidate_status"),
            "heldout_status": score.get("heldout_status"),
            "training_mse": score.get("training_mse"),
            "heldout_mse": score.get("heldout_mse"),
            "normalized_rmse": score.get("normalized_rmse"),
            "recovered_historical_nrmse": score.get("recovered_historical_nrmse"),
            "recovered_recent_mse": score.get("recovered_recent_mse"),
            "primary_recovery": score.get("primary_recovery"),
            "expression": score.get("expression"),
            "nodes": verification.get("nodes"),
            "depth": verification.get("depth"),
            "operators": json.dumps(verification.get("operators", {}), sort_keys=True, separators=(",", ":")),
            "candidate_evaluations": runner_candidate.get("candidate_evaluations"),
            "native_candidate_evaluations": runner_candidate.get("native_candidate_evaluations"),
            "candidate_evaluation_metric": (
                "Genetik candidate evaluations" if runner_candidate.get("candidate_evaluations") is not None
                else "PyOperon native evaluation_count" if runner_candidate.get("native_candidate_evaluations") is not None
                else "not exposed (PySR candidate_count is Hall-of-Fame rows)"
            ),
            "attempted_generations": runner_candidate.get("attempted_generations"),
            "published_generations": runner_candidate.get("published_generations"),
            "unpublished_loss_attempts": runner_candidate.get("unpublished_loss_attempts"),
            "initializer_status": runner_candidate.get("initializer_status"),
            "initializer_called": runner_candidate.get("initializer_called"),
            "initializer_fallback": runner_candidate.get("initializer_fallback"),
            "constructed_expressions": runner_candidate.get("constructed_expressions"),
            "initializer_work_units": runner_candidate.get("initializer_work_units"),
            "adapter_cpu_seconds": score.get("adapter_cpu_seconds"),
            "adapter_elapsed_seconds": score.get("adapter_elapsed_seconds"),
            "startup_seconds": score.get("startup_seconds"),
            "search_and_fit_seconds": score.get("search_and_fit_seconds"),
            # Authenticated full-process timings reconstructed offline.
            "process_tree_cpu_seconds": cpu,
            "process_tree_elapsed_seconds": elapsed,
            "charged_cpu_seconds": charged_cpu,
            "process_tree_peak_rss_bytes": receipt.get("worker_process_tree_peak_rss_bytes"),
            "receipt_sha256": event["receipt_sha256"],
            "candidate_output_sha256": output_record["sha256"],
        })

    if timing_missing:
        raise RuntimeError(f"missing process-tree CPU/elapsed accounting for {len(timing_missing)} searches")

    # Sanitized per-run results: no prediction vectors, assessment rows, host
    # paths or adapter stdout/stderr are emitted.
    csv_path = output_dir / "per-run-results.csv"
    fields = list(run_rows[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(run_rows)

    by_task_config: dict[tuple[str, str], list[dict]] = defaultdict(list)
    by_config: dict[str, list[dict]] = defaultdict(list)
    for row in run_rows:
        by_task_config[(row["task"], row["configuration"])].append(row)
        by_config[row["configuration"]].append(row)
    summary = []
    for (task, configuration), rows in sorted(by_task_config.items()):
        scored = [row for row in rows if row["heldout_status"] == "scored" and finite_number(row["heldout_mse"])]
        recovered = sum(as_bool(row["primary_recovery"]) for row in rows)
        process_cpu = [float(row["process_tree_cpu_seconds"]) for row in rows]
        summary.append({
            "task": task,
            "task_family": rows[0]["task_family"],
            "configuration": configuration,
            "scheduled": len(rows),
            "scored": len(scored),
            "primary_recoveries": recovered,
            "unavailable_or_invalid": len(rows) - len(scored),
            "median_training_mse": median([float(row["training_mse"]) for row in rows if finite_number(row["training_mse"])]),
            "median_heldout_mse": median([float(row["heldout_mse"]) for row in scored]),
            "median_normalized_rmse": median([float(row["normalized_rmse"]) for row in scored if finite_number(row["normalized_rmse"])]),
            "median_nodes": median([float(row["nodes"]) for row in rows if finite_number(row["nodes"])]),
            "median_depth": median([float(row["depth"]) for row in rows if finite_number(row["depth"])]),
            "median_process_tree_cpu_seconds": median(process_cpu),
            "median_process_tree_elapsed_seconds": median([float(row["process_tree_elapsed_seconds"]) for row in rows]),
            "total_process_tree_cpu_seconds": sum(process_cpu),
            "recovery_per_process_tree_cpu_second": recovered / sum(process_cpu) if sum(process_cpu) else None,
            "median_adapter_cpu_seconds": median([float(row["adapter_cpu_seconds"]) for row in rows if finite_number(row["adapter_cpu_seconds"])]),
            "median_adapter_elapsed_seconds": median([float(row["adapter_elapsed_seconds"]) for row in rows if finite_number(row["adapter_elapsed_seconds"])]),
            "startup_timed": sum(finite_number(row["startup_seconds"]) for row in rows),
            "search_fit_timed": sum(finite_number(row["search_and_fit_seconds"]) for row in rows),
            "initializer_success": sum(row["initializer_status"] == "success" for row in rows),
            "initializer_resource_limit": sum(row["initializer_status"] == "resource_limit" for row in rows),
            "constructed_expression_total": sum(int(row["constructed_expressions"] or 0) for row in rows),
            "median_peak_rss_bytes": median([float(row["process_tree_peak_rss_bytes"]) for row in rows if finite_number(row["process_tree_peak_rss_bytes"])]),
        })
    with (output_dir / "workload-summary.json").open("w", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, sort_keys=True)
        stream.write("\n")

    # Recovery and MSE paired summaries. Runs with unavailable exports remain
    # failures for recovery; MSE pairs require both independently scored rows.
    paired = []
    configurations = ("A", "B", "C", "PySR", "PyOperon")
    by_task_seed_config = {(r["task"], r["seed"], r["configuration"]): r for r in run_rows}
    task_names = sorted({row["task"] for row in run_rows})
    comparisons = [("A", "B"), ("B", "C"), ("A", "C"),
                   ("A", "PySR"), ("B", "PySR"), ("C", "PySR"),
                   ("A", "PyOperon"), ("B", "PyOperon"), ("C", "PyOperon")]
    for task in task_names:
        seeds = sorted({row["seed"] for row in run_rows if row["task"] == task})
        for baseline, candidate in comparisons:
            pairs = [(by_task_seed_config[(task, seed, baseline)], by_task_seed_config[(task, seed, candidate)])
                     for seed in seeds
                     if (task, seed, baseline) in by_task_seed_config and (task, seed, candidate) in by_task_seed_config]
            wins = sum(as_bool(right["primary_recovery"]) and not as_bool(left["primary_recovery"]) for left, right in pairs)
            losses = sum(as_bool(left["primary_recovery"]) and not as_bool(right["primary_recovery"]) for left, right in pairs)
            mse_pairs = [(float(left["heldout_mse"]), float(right["heldout_mse"])) for left, right in pairs
                         if finite_number(left["heldout_mse"]) and finite_number(right["heldout_mse"])]
            paired.append({
                "task": task, "baseline": baseline, "candidate": candidate,
                "paired_runs": len(pairs), "recovery_wins": wins, "recovery_losses": losses,
                "recovery_ties": len(pairs) - wins - losses,
                "recovery_exact_two_sided_sign_p": exact_sign_p(wins, losses),
                "mse_pairs_scored": len(mse_pairs),
                "candidate_lower_mse": sum(right < left for left, right in mse_pairs),
                "candidate_higher_mse": sum(right > left for left, right in mse_pairs),
                "candidate_equal_mse": sum(right == left for left, right in mse_pairs),
                "median_mse_delta_candidate_minus_baseline": median([right - left for left, right in mse_pairs]),
            })
    with (output_dir / "paired-comparisons.json").open("w", encoding="utf-8") as stream:
        json.dump(paired, stream, indent=2, sort_keys=True)
        stream.write("\n")

    summary_by_config = {}
    for configuration, rows in sorted(by_config.items()):
        scored = [row for row in rows if row["heldout_status"] == "scored" and finite_number(row["heldout_mse"])]
        cpu = sum(float(row["process_tree_cpu_seconds"]) for row in rows)
        summary_by_config[configuration] = {
            "scheduled": len(rows), "scored": len(scored),
            "primary_recoveries": sum(as_bool(row["primary_recovery"]) for row in rows),
            "unavailable_or_invalid": len(rows) - len(scored),
            "total_process_tree_cpu_seconds": cpu,
            "total_process_tree_elapsed_seconds": sum(float(row["process_tree_elapsed_seconds"]) for row in rows),
            "recovery_per_process_tree_cpu_second": sum(as_bool(row["primary_recovery"]) for row in rows) / cpu if cpu else None,
            "median_test_mse_scored": median([float(row["heldout_mse"]) for row in scored]),
            "median_normalized_rmse_scored": median([float(row["normalized_rmse"]) for row in scored if finite_number(row["normalized_rmse"])]),
            "initializer_success": sum(row["initializer_status"] == "success" for row in rows),
            "initializer_resource_limit": sum(row["initializer_status"] == "resource_limit" for row in rows),
            "constructed_expressions": sum(int(row["constructed_expressions"] or 0) for row in rows),
            "candidate_evaluations_with_native_counter": sum(
                int(row["candidate_evaluations"] or row["native_candidate_evaluations"] or 0) for row in rows
            ),
            "runs_with_candidate_evaluation_counter": sum(
                row["candidate_evaluations"] not in (None, "") or row["native_candidate_evaluations"] not in (None, "")
                for row in rows
            ),
        }

    run_receipt_shas = [completion_by_id[rid]["receipt_sha256"] for rid in search_ids]
    result = {
        "schema": 1,
        "protocol_sha256": protocol_sha,
        "genetik_source_revision": protocol.get("source_commit"),
        "gate_verification_status": gate_verification["status"],
        "scheduled_searches": 255,
        "authenticated_search_receipts": len(run_receipt_shas),
        "process_tree_timing_complete": not timing_missing,
        "process_tree_cpu_seconds_total": sum(float(row["process_tree_cpu_seconds"]) for row in run_rows),
        "process_tree_elapsed_seconds_total": sum(float(row["process_tree_elapsed_seconds"]) for row in run_rows),
        "charged_cpu_seconds_campaign_searches": sum(float(row["charged_cpu_seconds"]) for row in run_rows),
        "per_configuration": summary_by_config,
        "frozen_aggregate_report_sha256": sha256(aggregate_path),
        "score_output_sha256": sha256(scores_path),
        "verified_candidate_output_sha256": sha256(verified_path),
        "search_receipt_sha256_set_sha256": hashlib.sha256("\n".join(run_receipt_shas).encode()).hexdigest(),
        "notes": [
            "The frozen aggregation output remains unchanged; its process CPU fields were null because the pipeline descriptor does not forward execution receipts to aggregation.",
            "Full process-tree CPU and elapsed values in these files are reconstructed from the active ledger's hash-authenticated per-run execution receipts.",
            "Numerical recovery is not symbolic equivalence. No expression is labeled mathematically exact without a separate proof.",
            "Assessment prediction vectors and machine-specific paths are omitted from the sanitized per-run evidence.",
        ],
    }
    with (output_dir / "evidence-audit.json").open("w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")

    # A concise text scorecard for reviewers.
    with (output_dir / "scorecard.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)
    print(json.dumps({
        "status": "verified",
        "protocol_sha256": protocol_sha,
        "searches": len(run_rows),
        "timing_covered": len(run_rows) - len(timing_missing),
        "process_tree_cpu_seconds": result["process_tree_cpu_seconds_total"],
        "process_tree_elapsed_seconds": result["process_tree_elapsed_seconds_total"],
        "output_dir": str(output_dir),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
