#!/usr/bin/env python3
"""Freeze provenance and build an isolated, bounded r08 assessment package."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
STUDY = ROOT / "research/pysr_deadline_screen_20261210"
R07 = STUDY / "revision_07"
R08 = STUDY / "revision_08"
CAPTURE_ROOT = R07 / "outputs/raw"
GATE = ROOT / "scripts/research_execution.py"
PROGRAM = R07 / "outputs/package-r07"
LIVE_LEDGER = Path.home() / ".local/state/genetik/research-process-ledgers/pysr-deadline-screen-20261210-r07"
SUPP_ID = "pysr-deadline-assessment-20261211-r08"
CPU_CAP = 927.0
WALL_CAP = 918.0
ORCHESTRATION_RESERVE = {"cpu_seconds": 8.0, "elapsed_seconds": 8.0}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def artifact(artifact_id: str, path: Path, role: str) -> dict:
    return {"id": artifact_id, "path": str(path.resolve()), "sha256": sha(path), "role": role}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args(argv)
    state_path = LIVE_LEDGER / "process-budget.json"
    events_path = LIVE_LEDGER / "process-events.jsonl"
    state = json.loads(state_path.read_text())
    events = [json.loads(line) for line in events_path.read_text().splitlines()]
    if (state.get("pending") is not None or not events
            or state.get("ledger_head") != events[-1].get("event_sha256")
            or state.get("event_count") != len(events)):
        raise SystemExit("live r07 ledger is not complete and reconciled; refusing supplemental package")
    protocol_sha = (PROGRAM / "PROGRAM.sha256").read_text().split()[0]
    if state.get("frozen_protocol_sha256") != protocol_sha:
        raise SystemExit("live ledger no longer identifies the frozen r07 program")
    old_results = json.loads((R07 / "RESULTS.json").read_text())
    prior_cpu = old_results["budget_reconciliation"]["prospective_metered_cpu_seconds"]
    prior_wall = old_results["budget_reconciliation"]["prospective_metered_elapsed_seconds"]
    reserve_cpu = ORCHESTRATION_RESERVE["cpu_seconds"]
    reserve_wall = ORCHESTRATION_RESERVE["elapsed_seconds"]
    available_cpu = CPU_CAP - prior_cpu - reserve_cpu
    available_wall = WALL_CAP - prior_wall - reserve_wall
    planned_cpu = 8 + 64 + 4 + 3 * 3
    # The supported gate reserves three wall seconds per invocation.
    planned_wall = 6 + 42 + 2.4 + 3 * 3
    if planned_cpu > available_cpu or planned_wall > available_wall:
        raise SystemExit("supplemental stages exceed the remaining prospective CPU/elapsed caps")
    if (state.get("invocations_reserved") != 9 or old_results.get("campaign_scorer") != "timed_out_before_scores_output"
            or old_results.get("campaign_aggregator") != "not_run_required_scores_missing"):
        raise SystemExit("r07 charged scorer/aggregator state differs from the frozen assessment premise")

    # Copy the frozen selection and verifier-produced inventory to keep the
    # supplemental package self-describing while leaving r07 files untouched.
    input_dir = R08 / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    for source, target in (
        (R07 / "outputs/assessment/selection-freeze.json", input_dir / "selection-freeze.json"),
        (R07 / "outputs/assessment/verified-captures.json", input_dir / "verified-captures.json"),
    ):
        target.write_bytes(source.read_bytes())
    runner_rows = []
    for phase in old_results["receipts"]:
        receipt_path = PROGRAM / "runs" / phase["run_id"] / "receipt.json"
        if not receipt_path.is_file() or sha(receipt_path) != phase["receipt_sha256"]:
            raise SystemExit(f"archived receipt mismatch: {phase['run_id']}")
        runner_rows.append({"run_id": phase["run_id"], "status": phase["status"],
                            "receipt_sha256": phase["receipt_sha256"],
                            "charged_cpu_seconds": phase["charged_cpu_seconds"],
                            "charged_wall_seconds": phase["charged_wall_seconds"],
                            "receipt_path": str(receipt_path.resolve())})
    write(input_dir / "runner-receipts.json", {"schema": 1, "slots": runner_rows})
    prior_status_path = R07 / "outputs/execution/CAMPAIGN_STATUS.json"
    baseline = {
        "schema": 1,
        "kind": "assessment_only_supplemental_package_accounting_baseline",
        "as_of": "before r08 freeze and admission",
        "original_r07_protocol_sha256": protocol_sha,
        "original_r07_ledger_head": state["ledger_head"],
        "original_r07_ledger_state_sha256": sha(state_path),
        "original_r07_event_chain_sha256": sha(events_path),
        "original_r07_status_sha256": sha(prior_status_path),
        "original_r07_invocations_reserved": state["invocations_reserved"],
        "original_r07_cpu_seconds_charged": state["cpu_seconds_charged"],
        "original_r07_elapsed_seconds_charged": state["wall_seconds_charged"],
        "prior_prospective_metered_cpu_seconds_including_refused_r06_and_r07_preflights": prior_cpu,
        "prior_prospective_metered_elapsed_seconds_including_refused_r06_and_r07_preflights": prior_wall,
        "prior_orchestration_reserve_cpu_seconds": reserve_cpu,
        "prior_orchestration_reserve_elapsed_seconds": reserve_wall,
        "approved_prospective_caps_cpu_seconds": CPU_CAP,
        "approved_prospective_caps_elapsed_seconds": WALL_CAP,
        "remaining_before_r08_cpu_seconds": available_cpu,
        "remaining_before_r08_elapsed_seconds": available_wall,
        "r08_invocation_allocation": ["assessment-numeric-r08", "assessment-exact-r08", "assessment-aggregate-r08"],
        "r08_planned_max_charged_cpu_seconds_including_supervisor": planned_cpu,
        "r08_planned_max_charged_elapsed_seconds_including_gate_allowances": planned_wall,
        "r08_remaining_headroom_cpu_seconds": available_cpu - planned_cpu,
        "r08_remaining_headroom_elapsed_seconds": available_wall - planned_wall,
        "original_failed_scorer_receipt": runner_rows[-1],
        "original_receipts": runner_rows,
        "historical_lifetime_total_certified": False,
        "standalone_probe_cpu_seconds": None,
        "standalone_probe_elapsed_lower_bound_seconds": 31.2,
    }
    write(R08 / "ACCOUNTING_BASELINE.json", baseline)
    write(input_dir / "verified-captures.binding.json", {
        "verified_captures_sha256": sha(input_dir / "verified-captures.json"),
        "selection_freeze_sha256": sha(input_dir / "selection-freeze.json"),
        "runner_receipts_sha256": sha(input_dir / "runner-receipts.json"),
    })

    artifacts = [
        artifact("accounting-baseline", R08 / "ACCOUNTING_BASELINE.json", "historical-evidence"),
        artifact("r07-protocol", R07 / "protocol.json", "study-protocol"),
        artifact("r07-program", PROGRAM / "program.json", "historical-evidence"),
        artifact("r07-program-marker", PROGRAM / "PROGRAM.sha256", "historical-evidence"),
        artifact("selection-freeze", input_dir / "selection-freeze.json", "assessment"),
        artifact("verified-capture-inventory", input_dir / "verified-captures.json", "assessment"),
        artifact("verified-capture-binding", input_dir / "verified-captures.binding.json", "historical-evidence"),
        artifact("r07-runner-receipts", input_dir / "runner-receipts.json", "historical-evidence"),
        artifact("r07-runner-ledger-state", state_path, "historical-evidence"),
        artifact("r07-runner-event-chain", events_path, "historical-evidence"),
        artifact("assessment-executable", R08 / "source/supplemental_assessment.py", "pipeline-dependency"),
        artifact("assessment-implementation", R07 / "source/assessment.py", "pipeline-dependency"),
        artifact("capture-parser", R07 / "source/capture_support.py", "pipeline-dependency"),
    ]
    for task in ("feynman_I_13_12", "feynman_I_12_11"):
        artifacts.append(artifact(f"{task}-training", R07 / "inputs/training" / f"{task}-training.csv", "training"))
        artifacts.append(artifact(f"{task}-heldout", R07 / "inputs/heldout" / f"{task}-heldout.csv", "assessment"))
    for row in runner_rows:
        artifacts.append(artifact(f"receipt-{row['run_id']}", Path(row["receipt_path"]), "historical-evidence"))
    for run_id in (f"{task}-{seed}" for task in ("feynman_I_13_12", "feynman_I_12_11")
                   for seed in (202612061, 202612062, 202612063)):
        run_root = CAPTURE_ROOT / run_id
        artifacts.append(artifact(f"capture-protocol-{run_id}", run_root / "capture-protocol.json", "historical-evidence"))
        capture_dir = run_root / "capture"
        artifacts.append(artifact(f"capture-records-{run_id}", capture_dir / "captures.jsonl", "historical-evidence"))
        for line in (capture_dir / "captures.jsonl").read_text().splitlines():
            record = json.loads(line)
            if record.get("durable_recorded_monotonic_ns", 2**63) <= record.get("supervisor_deadline_monotonic_ns", -1):
                capture_path = capture_dir / record["artifact"]
                artifacts.append(artifact(f"hof-{run_id}-{record['sha256'][:16]}", capture_path, "historical-evidence"))

    python = Path("/usr/bin/python3.12")
    stages = [
        {"run_id": "assessment-numeric-r08", "phase_id": "scoring", "args": ["score"],
         "max_cpu_seconds": 8, "max_wall_seconds": 6, "max_supervisor_cpu_seconds": 3},
        {"run_id": "assessment-exact-r08", "phase_id": "scoring",
         "args": ["exact", "--stage-seconds", "30", "--check-seconds", "0.25"],
         "max_cpu_seconds": 64, "max_wall_seconds": 42, "max_supervisor_cpu_seconds": 3},
        {"run_id": "assessment-aggregate-r08", "phase_id": "aggregation", "args": ["aggregate"],
         "max_cpu_seconds": 4, "max_wall_seconds": 2.4, "max_supervisor_cpu_seconds": 3},
    ]
    protocol = {
        "schema": 1, "kind": "bounded_program",
        "protocol_id": "pysr-deadline-assessment-r08",
        "source_commit": args.source_commit,
        "program_budget": {
            "program_id": SUPP_ID,
            "ledger_dir": str((Path.home() / ".local/state/genetik/research-process-ledgers" / SUPP_ID).resolve()),
            "max_lifetime_invocations": 3,
            "max_lifetime_cpu_seconds": planned_cpu,
            "max_lifetime_wall_seconds": planned_wall,
        },
        "limits": {
            "max_invocations": 3,
            "max_total_cpu_seconds": planned_cpu,
            "max_total_wall_seconds": planned_wall,
            "max_cpu_seconds": 64,
            "max_wall_seconds": 42,
            "max_address_space_bytes": 6442450944,
            "max_stdin_bytes": 1048576,
            "max_output_bytes": 2097152,
            "max_file_bytes": 134217728,
        },
        "command": {
            "executable": str(python.resolve()), "sha256": sha(python),
            "version": "CPython 3.12.3",
            "args": [str((R08 / "source/supplemental_assessment.py").resolve())],
            "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                            "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "TZ": "UTC"},
            "runtime_files": [
                {"path": str(path.resolve()), "sha256": sha(path)}
                for path in (R08 / "source/supplemental_assessment.py",
                             R07 / "source/assessment.py", R07 / "source/capture_support.py")
            ],
        },
        "artifacts": artifacts,
        "runs": [{"run_id": row["run_id"], "stdin_artifact": None,
                  "phase_id": row["phase_id"], "args": row["args"],
                  "max_cpu_seconds": row["max_cpu_seconds"],
                  "max_wall_seconds": row["max_wall_seconds"],
                  "max_supervisor_cpu_seconds": row["max_supervisor_cpu_seconds"]}
                 for row in stages],
        "phase_plan": [
            {"phase_id": "preflight", "run_ids": []},
            {"phase_id": "campaign", "run_ids": []},
            {"phase_id": "verification", "run_ids": []},
            {"phase_id": "scoring", "run_ids": ["assessment-numeric-r08", "assessment-exact-r08"]},
            {"phase_id": "aggregation", "run_ids": ["assessment-aggregate-r08"]},
            {"phase_id": "recovery", "run_ids": []},
        ],
        "accounting": {
            "package_kind": "explicit_supplemental_assessment_only",
            "baseline_artifact_id": "accounting-baseline",
            "preserve_original_r07_ledger": True,
            "available_cpu_seconds": available_cpu,
            "available_elapsed_seconds": available_wall,
            "planned_charged_cpu_seconds_including_supervisors": planned_cpu,
            "planned_charged_elapsed_seconds_including_gate_allowances": planned_wall,
        },
    }
    write(R08 / "plan/supplemental-program.json", protocol)
    print(json.dumps({"status": "prepared", "protocol_sha256": sha(R08 / "plan/supplemental-program.json"),
                      "available_cpu_seconds": available_cpu, "available_elapsed_seconds": available_wall,
                      "planned_cpu_seconds": planned_cpu, "planned_elapsed_seconds": planned_wall,
                      "artifact_count": len(artifacts)}, sort_keys=True))


if __name__ == "__main__":
    main()
