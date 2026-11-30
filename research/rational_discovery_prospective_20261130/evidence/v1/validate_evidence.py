#!/usr/bin/env python3
"""Offline integrity checks for the frozen prospective rational study."""
import base64
import csv
import hashlib
import json
import math
import pathlib
import subprocess
import zlib

ROOT = pathlib.Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


freeze = read(ROOT / "freeze-record.json")
protocol = read(ROOT / "protocol-source.json")
program = read(ROOT / "frozen/program.json")
winners = read(ROOT / "frozen-target-candidates.json")
assessment = read(ROOT / "independent-assessment-retrospective.json")
assert freeze["base_sha"] == "97061db2102617116952852fc2e43953fcb5aee9"
assert sha(ROOT / "frozen/program.json") == freeze["protocol_json_sha256"]
assert sha(ROOT / "protocol-source.json") == freeze["protocol_source_sha256"]
assert sha(ROOT / "frozen-source/assess_targets.py") == freeze["assessor_sha256"]
assert sha(ROOT / "assess_targets.py") == freeze["assessor_sha256"]
assert (ROOT / "frozen-target-candidates.sha256").read_text().split()[0] == sha(ROOT / "frozen-target-candidates.json")
assert len(winners["runs"]) == len(assessment["rows"]) == 10

expected = {r["run_id"]: r for r in protocol["run_matrix"]}
assert len(expected) == 10
for task in ("task_A", "task_B"):
    train_path = ROOT / "inputs" / f"{task}-training.csv"
    assess_path = ROOT / "inputs" / f"{task}-assessment.csv"
    assert sha(train_path) == freeze["input_sha256"][task]["training"]
    assert sha(assess_path) == freeze["input_sha256"][task]["assessment"]
    with train_path.open(newline="") as f:
        training = list(csv.DictReader(f))
    with assess_path.open(newline="") as f:
        heldout = list(csv.DictReader(f))
    assert len(training) == 15 and len(heldout) == 16
    assert {r["x"] for r in training}.isdisjoint({r["x"] for r in heldout})
    for row in protocol["run_matrix"]:
        if row["control_id"] == task:
            manifest = read(ROOT / "manifests" / f'{row["run_id"]}.json')["runs"][0]
            assert manifest["training_sha256"] == sha(train_path)
            assert "assessment" not in json.dumps(manifest).lower()

winner_ids = set()
for row in winners["runs"]:
    run_id = row["run_id"]
    assert run_id in expected and run_id not in winner_ids
    winner_ids.add(run_id)
    frozen_output = read(ROOT / "frozen/runs" / f"campaign-{run_id}" / "outputs/candidate_outputs.json")
    assert len(frozen_output) == 1
    assert frozen_output[0]["equation"] == row["equation"]
    if row["method"] == "ordinary_lm":
        assert row["work"]["candidate_evaluations"] == 48
        trace = zlib.decompress(base64.b64decode(row["trace_compressed_b64"]))
        assert row["trace_complete"] is True
        assert len(trace) == row["trace_bytes_observed"]
assert winner_ids == set(expected)

assessed = {r["run_id"]: r for r in assessment["rows"]}
assert set(assessed) == set(expected)
for run_id, row in assessed.items():
    expected_recovery = (row["heldout_normalized_rmse"] is not None
                         and row["heldout_normalized_rmse"] <= 1e-6)
    assert row["recovered"] == expected_recovery
for task in ("task_A", "task_B"):
    runs = [r for r in assessment["rows"] if r["control_id"] == task and r["method"] == "ordinary_lm"]
    assert len(runs) == 4 and sum(r["recovered"] for r in runs) == 0
    trace_runs = assessment["trace_analysis_by_task"][task]["runs"]
    assert len([r for r in trace_runs if r["fit_record_count"]]) == 4
assert all(r["method"] == "rational_control" for r in assessment["rows"] if r["run_id"].endswith("rational-control"))
witness_check = subprocess.run(
    ["python3", str(ROOT / "verify_retrospective_witness.py")],
    check=True, capture_output=True, text=True)
witness_result = read(ROOT / "retrospective-witness-A-96103.json")
assert witness_result["classification"] == "retrospective real-coefficient witness"
assert witness_result["generation_zero_fit_stop"] == "minimum_step"
assert witness_result["generation_zero_loss_attempts"] == 1
assert witness_result["generation_one_matching_snapshot"] is True
print(json.dumps({"status": "valid", "target_runs": 8, "controls": 2,
                  "all_target_traces_complete": True,
                  "retrospective_witness": "A/96103 generation-zero topology exactly capable within bounds",
                  "winner_freeze_sha256": sha(ROOT / "frozen-target-candidates.json")}))
