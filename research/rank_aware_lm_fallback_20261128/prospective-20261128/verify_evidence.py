#!/usr/bin/env python3
"""Verify the committed admission-failure snapshot without producer-local paths."""
import hashlib
import json
from pathlib import Path

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parents[2]
PACKAGE = STUDY / "admission-failure"
LEDGER = PACKAGE / "lifetime-ledger"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text())

def check_artifact(artifact, path):
    assert path.is_file(), f"missing committed artifact {path} ({artifact['id']})"
    assert sha(path) == artifact["sha256"], f"artifact hash mismatch: {artifact['id']}"

def main():
    program_path = PACKAGE / "program.json"
    program = read(program_path)
    frozen_sha = (PACKAGE / "PROGRAM.sha256").read_text().split()[0]
    assert sha(program_path) == frozen_sha == "aadd21e843d6a9c5364c4fa41a9c9e1d9653257502a9dfaa374ddff102de1d97"
    program_id = program["program_budget"]["program_id"]
    assert program_id == "rank-aware-lm-fallback-prospective-20261128"
    assert len(program["runs"]) == 35
    assert len(next(p for p in program["phase_plan"] if p["phase_id"] == "campaign")["run_ids"]) == 28

    # Verify every locally preserved input/manifest/stage/spec from its committed copy.
    for artifact in program["artifacts"]:
        role, name = artifact["role"], Path(artifact["path"]).name
        if role in {"training", "assessment"}:
            check_artifact(artifact, STUDY / "inputs" / name)
        elif role == "run-manifest":
            check_artifact(artifact, STUDY / "manifests" / name)
        elif role == "preflight-spec":
            check_artifact(artifact, STUDY / "preflight" / name)
        elif role == "pipeline-dependency" and name in {"bounded_stage.py", "pipeline_stage.py"}:
            check_artifact(artifact, STUDY / "adapter" / name)

    receipt_path = PACKAGE / "runs/preflight-runner/receipt.json"
    receipt = read(receipt_path)
    assert receipt["phase_id"] == "preflight" and receipt["status"] == "launch_error"
    assert receipt["run_id"] == "preflight-runner" and receipt["returncode"] is None
    assert receipt["target_cpu_seconds"] == 0.0
    assert receipt["target_wall_seconds"] == 0.01276405603857711
    assert receipt["supervisor_cpu_seconds"] == 0.10926699999999999
    assert receipt["wall_seconds"] == 0.14936699502868578
    assert "FileNotFoundError" in receipt["harness_diagnostic"]
    assert "runs/preflight-runner" in receipt["harness_diagnostic"]
    reservation = read(PACKAGE / "runs/preflight-runner/reservation.json")
    assert reservation["run_id"] == receipt["run_id"]
    assert reservation["invocation_id"] == receipt["invocation_id"]

    state = read(LEDGER / "process-budget.json")
    assert state["program_id"] == program_id
    assert state["frozen_protocol_sha256"] == frozen_sha
    assert state["invocations_reserved"] == 1 and state["qualification_status"] == "preflight_pending"
    assert state["cpu_seconds_charged"] == 123.0 and state["wall_seconds_charged"] == 123.0
    events = [json.loads(line) for line in (LEDGER / "process-events.jsonl").read_text().splitlines()]
    assert [e["run_id"] for e in events if e.get("event") == "reserved"] == ["preflight-runner"]
    assert not any(e.get("run_id", "").startswith("campaign-") for e in events)

    old = read(ROOT / "research/rank_aware_lm_fallback_20261128/admission-v3/target-run-status.json")
    assert old["ad_hoc_target_run_count"] == 1 and old["official_target_run_count"] == 0
    synthetic = read(STUDY / "synthetic-rehearsal-final/paired-report.json")
    paired = synthetic["paired_recovery"]["affine"]
    assert (paired["gains"], paired["ties"], paired["losses"]) == (0, 1, 0)
    commands = read(STUDY / "synthetic-rehearsal-final/pipeline-commands.json")
    assert any("verifier" in " ".join(c["argv"]) and c["exit_code"] == 1 for c in commands)
    assert any("aggregator" in " ".join(c["argv"]) and c["exit_code"] == 0 for c in commands)
    print("evidence consistency passed: frozen package, receipts and ledger verified from committed files; 0 target searches; 1 failed synthetic preflight reservation; 1 prior seed-91001 study search preserved")

if __name__ == "__main__":
    main()
