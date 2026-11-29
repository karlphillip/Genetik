#!/usr/bin/env python3
"""Check preserved identities and zero-target accounting for this failed admission."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    program_path = EVIDENCE / "frozen-program/program.json"
    program = json.loads(program_path.read_bytes())
    expected_program_sha = (EVIDENCE / "frozen-program/PROGRAM.sha256").read_text().split()[0]
    assert sha(program_path) == expected_program_sha

    receipt_path = EVIDENCE / "frozen-program/runs/preflight-runner/receipt.json"
    reservation_path = EVIDENCE / "frozen-program/runs/preflight-runner/reservation.json"
    receipt, reservation = json.loads(receipt_path.read_bytes()), json.loads(reservation_path.read_bytes())
    assert receipt["status"] == "supervisor_cpu_limit"
    assert receipt["run_id"] == reservation["run_id"] == "preflight-runner"
    assert receipt["protocol_sha256"] == reservation["protocol_sha256"] == expected_program_sha
    assert receipt["returncode"] == -24
    assert receipt["stdout_bytes"] == receipt["stderr_bytes"] == 0

    ledger = json.loads((EVIDENCE / "ledger/process-budget.json").read_bytes())
    events = [json.loads(line) for line in (EVIDENCE / "ledger/process-events.jsonl").read_text().splitlines()]
    assert ledger["invocations_reserved"] == 1
    assert ledger["cpu_seconds_charged"] == ledger["wall_seconds_charged"] == 23.0
    assert ledger["qualification_status"] == "preflight_pending"
    assert ledger["pending"] is None
    assert [event["event"] for event in events] == ["created", "reserved", "completed"]
    completed = events[-1]
    assert completed["run_id"] == "preflight-runner"
    assert completed["status"] == "supervisor_cpu_limit"
    assert completed["receipt_sha256"] == sha(receipt_path)

    artifacts = {item["id"]: item for item in program["artifacts"]}
    spec_path = EVIDENCE / "scientific-preflight-spec.json"
    scientific_receipt_path = EVIDENCE / "scientific-preflight-receipt-v7.json"
    assert sha(spec_path) == artifacts["scientific-preflight-spec"]["sha256"]
    assert sha(scientific_receipt_path) == artifacts["scientific-preflight-receipt"]["sha256"]
    spec = json.loads(spec_path.read_bytes())
    scientific_receipt = json.loads(scientific_receipt_path.read_bytes())
    assert sha(spec_path) != scientific_receipt["spec_sha256"]
    package_bindings = program["preflight_qualification"]["expected_score_bindings"]
    scientific_bindings = [
        {key: row[key] for key in ("run_id", "control_id", "method", "seed")}
        for row in spec["runs"]
    ]
    assert package_bindings != scientific_bindings

    training = ROOT / "docs/d7/data/trig_sine-train-clean.csv"
    held_out = ROOT / "docs/d7/data/trig_sine-test.csv"
    d7_manifest = ROOT / "docs/d7/data/manifest.json"
    assert sha(training) == "f1a555b6c5bd32fd872dbcfc1b434359b1633f27cac0572f52432a4b5d67366e"
    assert sha(held_out) == "7c1c2bdd458a45c9109ab2c8fe3b7710b6c2e32adbc0c2f953992440c8a87259"
    assert sha(d7_manifest) == "b0770197be2162108720b45d43eaa1ace727d48879e601cca779e71be2822790"

    campaign_ids = {run["run_id"] for run in program["runs"] if run["phase_id"] == "campaign"}
    reserved_ids = {event.get("run_id") for event in events if event["event"] == "reserved"}
    assert len(campaign_ids) == 12
    assert not campaign_ids.intersection(reserved_ids)
    print(json.dumps({
        "status": "passed",
        "program_sha256": expected_program_sha,
        "failed_synthetic_invocation": "preflight-runner",
        "ledger_invocations": ledger["invocations_reserved"],
        "charged_cpu_seconds": ledger["cpu_seconds_charged"],
        "charged_wall_seconds": ledger["wall_seconds_charged"],
        "target_searches_reserved": 0,
        "target_slots_unstarted": len(campaign_ids),
        "preflight_spec_receipt_match": False,
        "qualification_binding_match": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
