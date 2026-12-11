#!/usr/bin/env python3
"""Summarize only the archived synthetic export-repair bounded runs."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
OUT = E / "qualification/export-repair-r05/RESULTS.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected_ack(case_dir, result):
    selected = result["selected"]
    candidates = []
    for ack in result.get("candidate_acknowledgements", []):
        # candidate_path already names a file in case_dir/observed.
        path = case_dir / "observed" / ack["candidate_path"]
        if digest(path) != ack["candidate_sha256"]:
            raise ValueError(f"candidate hash mismatch: {path}")
        sidecar = case_dir / "observed" / (ack["candidate_path"][:-5] + ".ack.json")
        if digest(sidecar) != ack["ack_record_sha256"]:
            raise ValueError(f"ack hash mismatch: {sidecar}")
        candidate = load(path)
        if (candidate.get("candidate_id") == selected["candidate_id"]
                and candidate.get("expression") == selected["expression"]
                and candidate.get("training_mse") == selected["training_mse"]
                and candidate.get("nodes") == selected["nodes"]):
            candidates.append((path, candidate, ack, sidecar))
    if not candidates:
        raise ValueError(f"selected prefix candidate has no matching durable ack: {selected}")
    path, candidate, ack, sidecar = candidates[-1]
    return {"candidate_path": str(path.relative_to(ROOT)), "candidate_sha256": digest(path),
            "ack_path": str(sidecar.relative_to(ROOT)), "ack_sha256": digest(sidecar),
            "run_id": ack["run_id"], "clock": ack["clock"],
            "candidate_durable_monotonic_ns": ack["candidate_durable_monotonic_ns"],
            "acknowledgement_complete_monotonic_ns": ack["acknowledgement_complete_monotonic_ns"],
            "cutoff_monotonic_ns": ack["cutoff_monotonic_ns"],
            "eligible_by_cutoff": ack["eligible_by_cutoff"],
            "candidate_id": candidate["candidate_id"], "expression": candidate["expression"],
            "nodes": candidate["nodes"], "training_mse": candidate["training_mse"]}


def main():
    folder = E / "qualification/export-handoff-r05/package"
    package = load(folder / "program.json")
    if digest(folder / "program.json") != (folder / "PROGRAM.sha256").read_text().split()[0]:
        raise ValueError("r05 package PROGRAM.sha256 mismatch")
    receipt_list = []
    arms = []
    for run_id, arm in (("synthetic-baseline", "baseline"), ("synthetic-donor", "subtree-donor")):
        run_dir = folder / "runs" / run_id
        gate = load(run_dir / "receipt.json")
        root = run_dir / "qualification"
        run_summary = load(root / "RESULTS.json")
        normal = load(root / "normal-return/qualification.json")
        hard = load(root / "budget-exhaustion/qualification.json")
        normal_dir = root / "normal-return"
        normal_file = normal_dir / "observed" / normal["runner_return_acknowledgement"]["candidate_path"]
        normal_ack = normal["runner_return_acknowledgement"]
        if digest(normal_file) != normal_ack["candidate_sha256"]:
            raise ValueError(f"{arm} normal returned candidate hash mismatch")
        returned = normal["runner_return"]
        candidate = load(normal_file)
        exact_fields = {"candidate_id": returned["candidate_id"], "expression": returned["expression"],
                        "nodes": returned["nodes"], "training_mse": returned["training_mse"]}
        if any(candidate.get(key) != value for key, value in exact_fields.items()):
            raise ValueError(f"{arm} wrapper export differs from runner returned candidate")
        if not run_summary["normal_return_matches_runner"] or not normal["trace_complete"]:
            raise ValueError(f"{arm} normal runner/trace cross-check failed")
        normal_ack_row = {**exact_fields, "candidate_path": str(normal_file.relative_to(ROOT)),
                          "candidate_sha256": digest(normal_file),
                          "ack_path": str((normal_dir / "observed" / (normal_ack["candidate_path"][:-5] + ".ack.json")).relative_to(ROOT)),
                          "ack_sha256": digest(normal_dir / "observed" / (normal_ack["candidate_path"][:-5] + ".ack.json")),
                          "run_id": normal_ack["run_id"], "clock": normal_ack["clock"],
                          "candidate_durable_monotonic_ns": normal_ack["candidate_durable_monotonic_ns"],
                          "acknowledgement_complete_monotonic_ns": normal_ack["acknowledgement_complete_monotonic_ns"],
                          "cutoff_monotonic_ns": normal_ack["cutoff_monotonic_ns"],
                          "eligible_by_cutoff": normal_ack["eligible_by_cutoff"]}
        if not normal_ack_row["eligible_by_cutoff"]:
            raise ValueError(f"{arm} completed runner export missed cutoff")
        hard_ack = selected_ack(root / "budget-exhaustion", hard)
        if hard["status"] != "worker_cpu_handoff" or not hard_ack["eligible_by_cutoff"]:
            raise ValueError(f"{arm} hard-fixture prefix export missed the cutoff")
        if float(hard["selected"]["training_mse"]) <= 1e-24:
            raise ValueError(f"{arm} budget-exhaustion fixture did not stay above early-loss threshold")
        arms.append({"arm": arm,
                     "normal_completion": {"runner_status": normal["status"], "stop_reason": returned["stop_reason"],
                         "trace_complete": normal["trace_complete"], "minimum_score_tie_count": normal["tie_count_at_minimum"],
                         "runner_return": exact_fields, "wrapper_export": normal_ack_row,
                         "wrapper_matches_return_exactly": True},
                     "budget_exhaustion": {"status": hard["status"],
                         "trace_coverage": "captured committed prefix; all saved records parse, but runner did not return",
                         "selected_status": hard["selected"]["status"], "selected_training_mse": hard["selected"]["training_mse"],
                         "fixture_above_early_loss_threshold": hard["hard_fixture_above_early_loss_threshold"],
                         "durable_prefix_export": hard_ack},
                     "gate_receipt": {"run_id": gate["run_id"], "status": gate["status"],
                         "charged_cpu_seconds": gate["charged_cpu_seconds"],
                         "charged_elapsed_seconds": gate["charged_wall_seconds"],
                         "worker_cpu_seconds": gate["target_cpu_seconds"],
                         "worker_elapsed_seconds": gate["target_wall_seconds"],
                         "supervisor_cpu_seconds_lower_bound": gate["supervisor_cpu_seconds"],
                         "gate_receipt_sha256": digest(run_dir / "receipt.json")}})
        receipt_list.append(gate)
    test = load(E / "qualification/export-repair-r05/TEST-RESULT.json")
    time_text = (E / "qualification/export-repair-r05/TEST-TIME.txt").read_text()
    test_time = {}
    for line in time_text.splitlines():
        parts = line.strip().split()
        if len(parts) != 2 or parts[0] not in {"real", "user", "sys"}: continue
        seconds = float(parts[1].removeprefix("0m").removesuffix("s"))
        key = {"real":"elapsed_seconds", "user":"user_cpu_seconds", "sys":"system_cpu_seconds"}[parts[0]]
        test_time[key] = seconds
    gate_state = load(E / "qualification/export-repair-r05/ledger-snapshot/process-budget.json")
    r04 = load(E / "qualification/export-handoff-r04/package/runs/synthetic-baseline/receipt.json")
    r04_stderr = (E / "qualification/export-handoff-r04/package/runs/synthetic-baseline/stderr.bin").read_bytes()
    r04_state = load(E / "qualification/export-repair-r04-failed/ledger-snapshot/process-budget.json")
    preservation = load(E / "qualification/export-repair-r05/PRESERVATION.json")
    if digest(E/"qualification/export-handoff-r04/RESULTS.json") != preservation["historical_r04_results_sha256"]:
        raise ValueError("historical r04 qualification results changed")
    if digest(E/"qualification/export-handoff-r04/synthetic-training.csv") != preservation["historical_r04_training_csv_sha256"]:
        raise ValueError("historical r04 qualification CSV changed")
    if digest(E/"assessment/supplemental-trace-exact-checkpoint.jsonl") != preservation["original_symbolic_checkpoint_sha256"]:
        raise ValueError("original symbolic checkpoint changed")
    verify_result = load(E/"qualification/export-repair-r05/VERIFY.json")
    if verify_result.get("status") != "valid" or verify_result.get("invocations_reserved") != 2:
        raise ValueError("r05 bounded package verification result is invalid")
    r04_refusal = (E/"qualification/export-repair-r04-failed/VERIFY-REFUSED.txt").read_text().strip()
    summary = {"schema": "export-repair-synthetic-qualification/1",
        "target_runs": 0, "target_outcomes_changed": False,
        "normal_winner_definition": "On normal return, export the runner-returned training winner; verify its ID, equation, node count and training MSE against the complete committed trace and minimum (MSE, node count, expression text) key. Exact duplicate ties retain the runner's returned identity.",
        "incomplete_trace_definition": "If the runner does not return, export only the minimum-key candidate from complete newline-terminated committed events whose immutable candidate and acknowledgement completed by the monotonic cutoff; label it best_observed_committed_prefix, never final winner.",
        "acknowledgement_definition": "Candidate bytes are written, file-fsynced, renamed, and parent-directory-fsynced before candidate_durable_monotonic_ns is sampled. A separate bound acknowledgement record is then fsynced; acknowledgement_complete_monotonic_ns is sampled after its directory fsync. Both timestamps use CLOCK_MONOTONIC and the recorded boot ID, and bind run ID and candidate SHA256.",
        "r04_failed_attempt": {"program_id": r04_state["program_id"], "protocol_sha256": r04_state["frozen_protocol_sha256"],
            "run_id": r04["run_id"], "status": r04["status"], "charged_cpu_seconds": r04["charged_cpu_seconds"],
            "charged_elapsed_seconds": r04["charged_wall_seconds"], "worker_stderr_sha256": hashlib.sha256(r04_stderr).hexdigest(),
            "verify_refusal": r04_refusal,
            "cause": "the preflight comparison rejected a later candidate ID tied on MSE, node count, and expression text; its gate verifier subsequently refused because the pinned source bytes had changed after freeze; receipt and outputs are preserved and not counted as successful qualification"},
        "successful_r05": {"program_id": gate_state["program_id"], "protocol_sha256": gate_state["frozen_protocol_sha256"],
            "status": "valid", "invocations_reserved": gate_state["invocations_reserved"],
            "cpu_seconds_charged": gate_state["cpu_seconds_charged"], "elapsed_seconds_charged": gate_state["wall_seconds_charged"],
            "ledger_head": gate_state["ledger_head"], "pending": gate_state["pending"], "verify_program": verify_result, "arms": arms,
            "invocation_receipts_sha256": [digest(E/"qualification/export-handoff-r05/package/runs"/r["run_id"]/"receipt.json") for r in receipt_list]},
        "qualification_regressions": {"status": test["status"], "checks": test["checks"],
            "late_write_started_monotonic_ns": test["late_write_started_monotonic_ns"],
            "cutoff_monotonic_ns": test["cutoff_monotonic_ns"],
            "late_ack_monotonic_ns": test["late_candidate_acknowledgement_monotonic_ns"],
            "late_candidate_sha256": test["late_candidate_sha256"],
            "preserved_eligible_candidate_sha256": test["preserved_eligible_candidate_sha256"],
            "preserved_candidate_id": test["preserved_candidate_id"],
            "measured_process_time": test_time},
        "preservation": preservation,
        "reservation": {"per_arm_worker_cpu_seconds": 9, "per_arm_supervisor_cpu_seconds": 3,
            "per_arm_charged_cpu_reservation_seconds": 12, "per_arm_worker_wall_seconds": 11,
            "per_arm_fixed_supervisor_wall_allowance_seconds": 3, "per_arm_startup_inclusive_elapsed_reservation_seconds": 14,
            "r04_failed_invocation_reservation_cpu_seconds": 13, "r04_failed_invocation_reservation_elapsed_seconds": 14,
            "r05_two_invocation_reservation_cpu_seconds": 24, "r05_two_invocation_reservation_elapsed_seconds": 28,
            "combined_reserved_cpu_seconds": 37, "combined_reserved_elapsed_seconds": 42,
            "previous_remaining_cpu_seconds": 38.567194064, "previous_remaining_elapsed_seconds": 100.939593554,
            "remaining_after_reservations_cpu_seconds": 1.567194064, "remaining_after_reservations_elapsed_seconds": 58.939593554},
        "source_files": {"worker_sha256": digest(ROOT/"analysis/bounded_export_qualification.py"),
            "helper_sha256": digest(ROOT/"analysis/export_handoff.py"),
            "runner_archive_sha256": digest(E/"runtime/campaign_runner.tar")}}
    OUT.write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "built", "path": str(OUT), "r05_protocol_sha256": gate_state["frozen_protocol_sha256"],
                      "r05_cpu_charged": gate_state["cpu_seconds_charged"], "r05_elapsed_charged": gate_state["wall_seconds_charged"]}, sort_keys=True))


if __name__ == "__main__":
    main()
