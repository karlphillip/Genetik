#!/usr/bin/env python3
"""Freeze r11 with all prior r07-r10 prospective charges bound."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
STUDY = ROOT / "research/pysr_deadline_screen_20261210"
R07 = STUDY / "revision_07"
R08 = STUDY / "revision_08"
R09 = STUDY / "revision_09"
R10 = STUDY / "revision_10"
R11 = STUDY / "revision_11"
CAPTURE_ROOT = R07 / "outputs/raw"
R07_PROGRAM = R07 / "outputs/package-r07"
R08_PROGRAM = R08 / "outputs/package-assessment-r08"
R07_LEDGER = Path.home() / ".local/state/genetik/research-process-ledgers/pysr-deadline-screen-20261210-r07"
R08_LEDGER = Path.home() / ".local/state/genetik/research-process-ledgers/pysr-deadline-assessment-20261211-r08"
R09_PROGRAM = R09 / "outputs/package-assessment-r09"
R09_LEDGER = Path.home() / ".local/state/genetik/research-process-ledgers/pysr-deadline-assessment-20261211-r09"
R10_PROGRAM = R10 / "outputs/package-assessment-r10"
R10_LEDGER = Path.home() / ".local/state/genetik/research-process-ledgers/pysr-deadline-assessment-20261211-r10"
R11_ID = "pysr-deadline-assessment-20261211-r11"
CAP_CPU, CAP_WALL = 927.0, 918.0
ORCHESTRATION_RESERVE = {"cpu_seconds": 8.0, "elapsed_seconds": 8.0}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def artifact(artifact_id: str, path: Path, role: str) -> dict:
    return {"id": artifact_id, "path": str(path.resolve()), "sha256": sha(path), "role": role}


def verify_live(ledger: Path, program: Path) -> tuple[dict, list[dict]]:
    state = json.loads((ledger / "process-budget.json").read_text())
    events = [json.loads(line) for line in (ledger / "process-events.jsonl").read_text().splitlines()]
    digest = (program / "PROGRAM.sha256").read_text().split()[0]
    if (state.get("pending") is not None or not events
            or state.get("event_count") != len(events)
            or state.get("ledger_head") != events[-1].get("event_sha256")
            or state.get("frozen_protocol_sha256") != digest):
        raise SystemExit(f"ledger is not complete and reconciled: {ledger}")
    return state, events


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args(argv)
    r07_state, r07_events = verify_live(R07_LEDGER, R07_PROGRAM)
    r08_state, r08_events = verify_live(R08_LEDGER, R08_PROGRAM)
    r09_state, r09_events = verify_live(R09_LEDGER, R09_PROGRAM)
    r10_state, r10_events = verify_live(R10_LEDGER, R10_PROGRAM)
    r07_results = json.loads((R07 / "RESULTS.json").read_text())
    r08_receipt_path = R08_PROGRAM / "runs/assessment-numeric-r08/receipt.json"
    r08_receipt = json.loads(r08_receipt_path.read_text())
    r09_receipt_path = R09_PROGRAM / "runs/assessment-combined-r09/receipt.json"
    r09_receipt = json.loads(r09_receipt_path.read_text())
    r10_receipt_path = R10_PROGRAM / "runs/assessment-combined-r10/receipt.json"
    r10_receipt = json.loads(r10_receipt_path.read_text())
    if (r07_state["invocations_reserved"] != 9 or r08_state["invocations_reserved"] != 1
            or r09_state["invocations_reserved"] != 1
            or r10_state["invocations_reserved"] != 1
            or r08_receipt.get("status") != "nonzero_exit"
            or r08_receipt.get("run_id") != "assessment-numeric-r08"
            or r09_receipt.get("status") != "nonzero_exit"
            or r09_receipt.get("run_id") != "assessment-combined-r09"
            or r10_receipt.get("status") != "nonzero_exit"
            or r10_receipt.get("run_id") != "assessment-combined-r10"):
        raise SystemExit("saved r07-r10 stage state differs from the authorized supplemental premise")
    if (r08_receipt.get("harness_diagnostic") is not None or r09_receipt.get("harness_diagnostic") is not None
            or r10_receipt.get("harness_diagnostic") is not None):
        raise SystemExit("saved supplemental receipt has a harness error; refusing new package")

    prior_cpu = (r07_results["budget_reconciliation"]["prospective_metered_cpu_seconds"]
                 + r08_state["cpu_seconds_charged"] + r09_state["cpu_seconds_charged"]
                 + r10_state["cpu_seconds_charged"])
    prior_wall = (r07_results["budget_reconciliation"]["prospective_metered_elapsed_seconds"]
                  + r08_state["wall_seconds_charged"] + r09_state["wall_seconds_charged"]
                  + r10_state["wall_seconds_charged"])
    available_cpu = CAP_CPU - prior_cpu - ORCHESTRATION_RESERVE["cpu_seconds"]
    available_wall = CAP_WALL - prior_wall - ORCHESTRATION_RESERVE["elapsed_seconds"]
    # One combined assessment invocation writes all six numeric scores first,
    # then performs bounded exact checks. Aggregation is the second invocation.
    planned_cpu = 64 + 4 + 2 * 3
    planned_wall = 39 + 2.4 + 2 * 3
    if planned_cpu > available_cpu or planned_wall > available_wall:
        raise SystemExit("r11 stage reservations exceed remaining prospective caps")

    input_dir = R11 / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    for source, target in (
        (R07 / "outputs/assessment/selection-freeze.json", input_dir / "selection-freeze.json"),
        (R07 / "outputs/assessment/verified-captures.json", input_dir / "verified-captures.json"),
    ):
        target.write_bytes(source.read_bytes())
    old_receipts = []
    for row in r07_results["receipts"]:
        receipt_path = R07_PROGRAM / "runs" / row["run_id"] / "receipt.json"
        if not receipt_path.is_file() or sha(receipt_path) != row["receipt_sha256"]:
            raise SystemExit(f"r07 receipt changed: {row['run_id']}")
        old_receipts.append({"run_id": row["run_id"], "status": row["status"],
                             "receipt_sha256": row["receipt_sha256"],
                             "charged_cpu_seconds": row["charged_cpu_seconds"],
                             "charged_wall_seconds": row["charged_wall_seconds"],
                             "receipt_path": str(receipt_path.resolve())})
    write(input_dir / "runner-receipts.json", {"schema": 1, "slots": old_receipts})
    write(input_dir / "verified-captures.binding.json", {
        "verified_captures_sha256": sha(input_dir / "verified-captures.json"),
        "selection_freeze_sha256": sha(input_dir / "selection-freeze.json"),
        "runner_receipts_sha256": sha(input_dir / "runner-receipts.json"),
    })

    r07_status = R07 / "outputs/execution/CAMPAIGN_STATUS.json"
    r08_protocol_sha = (R08_PROGRAM / "PROGRAM.sha256").read_text().split()[0]
    r09_protocol_sha = (R09_PROGRAM / "PROGRAM.sha256").read_text().split()[0]
    r10_protocol_sha = (R10_PROGRAM / "PROGRAM.sha256").read_text().split()[0]
    baseline = {
        "schema": 1,
        "kind": "assessment_only_supplemental_package_accounting_baseline",
        "as_of": "before r11 package freeze",
        "approved_prospective_caps_cpu_seconds": CAP_CPU,
        "approved_prospective_caps_elapsed_seconds": CAP_WALL,
        "r07_protocol_sha256": r07_state["frozen_protocol_sha256"],
        "r07_ledger_head": r07_state["ledger_head"],
        "r07_ledger_state_sha256": sha(R07_LEDGER / "process-budget.json"),
        "r07_event_chain_sha256": sha(R07_LEDGER / "process-events.jsonl"),
        "r07_invocations_reserved": r07_state["invocations_reserved"],
        "r07_cpu_seconds_charged": r07_state["cpu_seconds_charged"],
        "r07_elapsed_seconds_charged": r07_state["wall_seconds_charged"],
        "r07_status_sha256": sha(r07_status),
        "r07_prospective_metered_cpu_seconds_including_refused_r06_and_preflights": r07_results["budget_reconciliation"]["prospective_metered_cpu_seconds"],
        "r07_prospective_metered_elapsed_seconds_including_refused_r06_and_preflights": r07_results["budget_reconciliation"]["prospective_metered_elapsed_seconds"],
        "r08_protocol_sha256": r08_protocol_sha,
        "r08_ledger_head": r08_state["ledger_head"],
        "r08_ledger_state_sha256": sha(R08_LEDGER / "process-budget.json"),
        "r08_event_chain_sha256": sha(R08_LEDGER / "process-events.jsonl"),
        "r08_invocations_reserved": r08_state["invocations_reserved"],
        "r08_cpu_seconds_charged": r08_state["cpu_seconds_charged"],
        "r08_elapsed_seconds_charged": r08_state["wall_seconds_charged"],
        "r08_failed_receipt_sha256": sha(r08_receipt_path),
        "r08_failed_receipt_status": r08_receipt["status"],
        "r09_protocol_sha256": r09_protocol_sha,
        "r09_ledger_head": r09_state["ledger_head"],
        "r09_ledger_state_sha256": sha(R09_LEDGER / "process-budget.json"),
        "r09_event_chain_sha256": sha(R09_LEDGER / "process-events.jsonl"),
        "r09_invocations_reserved": r09_state["invocations_reserved"],
        "r09_cpu_seconds_charged": r09_state["cpu_seconds_charged"],
        "r09_elapsed_seconds_charged": r09_state["wall_seconds_charged"],
        "r09_failed_receipt_sha256": sha(r09_receipt_path),
        "r09_failed_receipt_status": r09_receipt["status"],
        "r10_protocol_sha256": r10_protocol_sha,
        "r10_ledger_head": r10_state["ledger_head"],
        "r10_ledger_state_sha256": sha(R10_LEDGER / "process-budget.json"),
        "r10_event_chain_sha256": sha(R10_LEDGER / "process-events.jsonl"),
        "r10_invocations_reserved": r10_state["invocations_reserved"],
        "r10_cpu_seconds_charged": r10_state["cpu_seconds_charged"],
        "r10_elapsed_seconds_charged": r10_state["wall_seconds_charged"],
        "r10_failed_receipt_sha256": sha(r10_receipt_path),
        "r10_failed_receipt_status": r10_receipt["status"],
        "prior_prospective_metered_cpu_seconds": prior_cpu,
        "prior_prospective_metered_elapsed_seconds": prior_wall,
        "orchestration_reserve_cpu_seconds": ORCHESTRATION_RESERVE["cpu_seconds"],
        "orchestration_reserve_elapsed_seconds": ORCHESTRATION_RESERVE["elapsed_seconds"],
        "remaining_before_r11_cpu_seconds": available_cpu,
        "remaining_before_r11_elapsed_seconds": available_wall,
        "r11_run_order": ["assessment-combined-r11", "assessment-aggregate-r11"],
        "r11_planned_charged_cpu_seconds_including_supervisor": planned_cpu,
        "r11_planned_charged_elapsed_seconds_including_gate_reservations": planned_wall,
        "r11_remaining_headroom_cpu_seconds": available_cpu - planned_cpu,
        "r11_remaining_headroom_elapsed_seconds": available_wall - planned_wall,
        "historical_lifetime_total_certified": False,
        "standalone_probe_cpu_seconds": None,
        "standalone_probe_elapsed_lower_bound_seconds": 31.2,
        "r07_original_receipts": old_receipts,
    }
    write(R11 / "ACCOUNTING_BASELINE.json", baseline)

    r10_template = json.loads((R10 / "plan/supplemental-program.json").read_text())
    artifacts = r10_template["artifacts"]
    paths = {
        "accounting-baseline": (R11 / "ACCOUNTING_BASELINE.json", "historical-evidence"),
        "selection-freeze": (input_dir / "selection-freeze.json", "assessment"),
        "verified-capture-inventory": (input_dir / "verified-captures.json", "assessment"),
        "verified-capture-binding": (input_dir / "verified-captures.binding.json", "historical-evidence"),
        "r07-runner-receipts": (input_dir / "runner-receipts.json", "historical-evidence"),
        "assessment-executable": (R11 / "source/supplemental_assessment.py", "pipeline-dependency"),
    }
    for item in artifacts:
        if item["id"] in paths:
            path, role = paths[item["id"]]
            item.update(path=str(path.resolve()), sha256=sha(path), role=role)
    artifacts.extend([
        artifact("r09-assessment-program", R09_PROGRAM / "program.json", "historical-evidence"),
        artifact("r09-assessment-marker", R09_PROGRAM / "PROGRAM.sha256", "historical-evidence"),
        artifact("r09-assessment-accounting-baseline", R09 / "ACCOUNTING_BASELINE.json", "historical-evidence"),
        artifact("r09-assessment-ledger-state", R09_LEDGER / "process-budget.json", "historical-evidence"),
        artifact("r09-assessment-event-chain", R09_LEDGER / "process-events.jsonl", "historical-evidence"),
        artifact("r09-failed-combined-receipt", r09_receipt_path, "historical-evidence"),
        artifact("r10-assessment-program", R10_PROGRAM / "program.json", "historical-evidence"),
        artifact("r10-assessment-marker", R10_PROGRAM / "PROGRAM.sha256", "historical-evidence"),
        artifact("r10-assessment-accounting-baseline", R10 / "ACCOUNTING_BASELINE.json", "historical-evidence"),
        artifact("r10-assessment-ledger-state", R10_LEDGER / "process-budget.json", "historical-evidence"),
        artifact("r10-assessment-event-chain", R10_LEDGER / "process-events.jsonl", "historical-evidence"),
        artifact("r10-failed-combined-receipt", r10_receipt_path, "historical-evidence"),
    ])
    protocol = r10_template
    protocol["protocol_id"] = "pysr-deadline-assessment-r11"
    protocol["source_commit"] = args.source_commit
    protocol["program_budget"] = {
        "program_id": R11_ID,
        "ledger_dir": str((Path.home() / ".local/state/genetik/research-process-ledgers" / R11_ID).resolve()),
        "max_lifetime_invocations": 2,
        "max_lifetime_cpu_seconds": planned_cpu,
        "max_lifetime_wall_seconds": planned_wall,
    }
    protocol["limits"].update({"max_invocations": 2, "max_total_cpu_seconds": planned_cpu,
                              "max_total_wall_seconds": planned_wall, "max_cpu_seconds": 64,
                              "max_wall_seconds": 39})
    protocol["command"]["args"] = [str((R11 / "source/supplemental_assessment.py").resolve())]
    protocol["command"]["runtime_files"] = [
        {"path": str(path.resolve()), "sha256": sha(path)}
        for path in (R11 / "source/supplemental_assessment.py",
                     R07 / "source/assessment.py", R07 / "source/capture_support.py")
    ]
    protocol["runs"] = [
        {"run_id": "assessment-combined-r11", "stdin_artifact": None, "phase_id": "scoring",
         "args": ["assessment", "--stage-seconds", "28", "--check-seconds", "0.25"],
         "max_cpu_seconds": 64, "max_wall_seconds": 39, "max_supervisor_cpu_seconds": 3},
        {"run_id": "assessment-aggregate-r11", "stdin_artifact": None, "phase_id": "aggregation",
         "args": ["aggregate"], "max_cpu_seconds": 4, "max_wall_seconds": 2.4,
         "max_supervisor_cpu_seconds": 3},
    ]
    protocol["phase_plan"] = [
        {"phase_id": "preflight", "run_ids": []},
        {"phase_id": "campaign", "run_ids": []},
        {"phase_id": "verification", "run_ids": []},
        {"phase_id": "scoring", "run_ids": ["assessment-combined-r11"]},
        {"phase_id": "aggregation", "run_ids": ["assessment-aggregate-r11"]},
        {"phase_id": "recovery", "run_ids": []},
    ]
    protocol["accounting"] = {
        "package_kind": "explicit_supplemental_assessment_only",
        "baseline_artifact_id": "accounting-baseline",
        "preserve_r07_r08_r09_r10_ledgers": True,
        "available_cpu_seconds": available_cpu,
        "available_elapsed_seconds": available_wall,
        "planned_charged_cpu_seconds_including_supervisors": planned_cpu,
        "planned_charged_elapsed_seconds_including_gate_reservations": planned_wall,
    }
    write(R11 / "plan/supplemental-program.json", protocol)
    print(json.dumps({"status": "prepared", "protocol_sha256": sha(R11 / "plan/supplemental-program.json"),
                      "available_cpu_seconds": available_cpu, "available_elapsed_seconds": available_wall,
                      "planned_cpu_seconds": planned_cpu, "planned_elapsed_seconds": planned_wall,
                      "artifact_count": len(artifacts)}, sort_keys=True))


if __name__ == "__main__":
    main()
