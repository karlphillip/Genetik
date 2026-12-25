#!/usr/bin/env python3
"""Deterministic regression checks for the frozen tolerance report."""
import json
import sys
import io
import tarfile
from pathlib import Path

data=json.loads(Path(sys.argv[1]).read_text())
assert data["n_observed"]==79
assert data["score_contract"]=={"selected_expressions":316,"train_rows_per_score":128,
    "interpolation_rows_per_score":256,"wider_rows_per_score":256,
    "wider_score_recomputed_by_unchanged_probe":True}
assert data["baseline_archive_check"]["exact_start_fit_rows"]==79
assert len(data["baseline_archive_check"]["rows"])==79
for arm in ("base","gradient","step","both"):
    assert data["witness"][arm]=={"disproved":79}
    assert data["arms"][arm]["winner_generation_rank_changed_from_base"]==0
    assert data["arms"][arm]["same_operator_structure_as_base"]==79
assert data["families"]["log_radical"]["both"]["hits"]["1e-24"]==38
assert data["families"]["exp_product3"]["both"]["hits"]["1e-24"]==21
assert data["pooled"]["pooled"]["both"]["hits"]["1e-24"]==59
primary=data["families"]["log_radical"]["paired_vs_base"]["both"]["1e-24"]
assert (primary["wins"],primary["losses"],primary["ties"])==(34,0,5)
primary=data["families"]["exp_product3"]["paired_vs_base"]["both"]["1e-24"]
assert (primary["wins"],primary["losses"],primary["ties"])==(21,0,19)
assert all(not x for x in data["domain"]["new_invalid_ids_vs_base"].values())
assert all(not x for x in data["domain"]["sampled_nonfinite_ids_by_arm"].values())
assert data["paired"]["both_vs_base_refit_process_cpu_ratio"]<=1.5
assert data["negative_controls"]["exp_product3"]["hits_1e-4_train_and_interpolation"]==27
print("tolerance report checks passed")
if len(sys.argv)>2:
    raw=Path(sys.argv[2])
    if raw.is_dir():
        inv=[json.loads(line) for line in (raw/"invocations.jsonl").read_text().splitlines()]
        accounting=json.loads((raw/"accounting.json").read_text())
    else:
        with tarfile.open(raw,"r:gz") as tf:
            members=tf.getmembers()
            assert all(m.isfile() for m in members)
            assert len({m.name for m in members})==len(members)
            by_name={m.name:m for m in members}
            inv=[json.loads(line) for line in tf.extractfile(by_name["invocations.jsonl"]).read().decode().splitlines()]
            accounting=json.loads(tf.extractfile(by_name["accounting.json"]).read())
        assert len(inv)==316 and len({(x["seed"],x["arm"]) for x in inv})==316
        assert not any(x["seed"]==2026129401 for x in inv)
        assert all(x["return_code"]==0 and x["driver_process_cpu_s"]>0 for x in inv)
        assert accounting["completed_calls"]==accounting["expected_calls"]==316
        assert accounting["within_cpu_allowance"] and accounting["within_elapsed_allowance"]
    print("raw invocation checks passed")
