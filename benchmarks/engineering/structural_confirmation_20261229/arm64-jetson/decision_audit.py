#!/usr/bin/env python3
"""Compare a portable ARM64 replay with the frozen x86 records; no fitting."""

import csv
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import compare  # noqa: E402
from run import final, result  # noqa: E402


def read_jsonl(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]


def csv_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main(reference, replay):
    reference, replay = Path(reference), Path(replay)
    old_runs = read_jsonl(reference / "runs.jsonl.gz")
    new_runs = read_jsonl(replay / "runs.jsonl.gz")
    old_scores = read_jsonl(reference / "scores.jsonl.gz")
    new_scores = read_jsonl(replay / "scores.jsonl.gz")
    assert len(old_runs) == len(new_runs) == 272
    assert len(old_scores) == len(new_scores) == 272
    assert [r["case"] for r in old_runs] == [r["case"] for r in new_runs]
    assert [r["case"] for r in new_runs] == [r["case"] for r in new_scores]

    signatures = {a: 0 for a in "ATRZH"}
    training_hash_diffs = assessment_hash_diffs = route_diffs = 0
    score_diffs = 0
    b_work = []
    trial_delta = {k: 0.0 for k in ("affine", "tangent", "relative1", "relative2", "final_l2")}
    trials = 0
    h_mappings = 0
    calls = trial_starts = 0
    max_cpu = max_elapsed = max_pair_cpu = 0.0
    max_pair = None

    for old, new, oscore, nscore in zip(old_runs, new_runs, old_scores, new_scores, strict=True):
        training_hash_diffs += old["sha"] != new["sha"]
        assessment_hash_diffs += oscore["sha"][1:] != nscore["sha"][1:]
        route_diffs += old["order"] != new["order"] or old["runs"].keys() != new["runs"].keys()
        score_diffs += oscore != nscore
        for arm in old["runs"].keys() & new["runs"].keys():
            if arm == "B":
                x, y = result(old["runs"][arm]), result(new["runs"][arm])
                if x[2:5] != y[2:5]:
                    b_work.append({"case": old["case"], "x86": x[2:5], "arm64": y[2:5]})
                assert final(old["runs"][arm]) == final(new["runs"][arm])
                continue
            x = compare.signatures(old["runs"][arm])
            y = compare.signatures(new["runs"][arm])
            assert x == y, (old["case"], arm, x, y)
            signatures[arm] += 1
            for a, b in zip(old["runs"][arm]["raw"].splitlines(), new["runs"][arm]["raw"].splitlines(), strict=True):
                if not a.startswith("trial\t"):
                    continue
                left, right = a.split("\t"), b.split("\t")
                for name, idx in (("affine", 3), ("tangent", 4), ("relative1", 6), ("relative2", 7), ("final_l2", 8)):
                    trial_delta[name] = max(trial_delta[name], abs(float(left[idx]) - float(right[idx])))
                trials += 1
            for run in (new["runs"][arm],):
                calls += 1
                max_cpu = max(max_cpu, run["cpu"])
                max_elapsed = max(max_elapsed, run["elapsed"])
                trial_starts += sum(line.startswith("trial\t") for line in run["raw"].splitlines())
        b = new["runs"]["B"]
        max_cpu = max(max_cpu, b["cpu"])
        max_elapsed = max(max_elapsed, b["elapsed"])
        calls += 1
        for arm in new["runs"].keys() - {"B"}:
            total = b["cpu"] + new["runs"][arm]["cpu"]
            if total > max_pair_cpu:
                max_pair_cpu, max_pair = total, (new["case"], arm)
        if all(a in new["runs"] for a in "TZH"):
            t = [line.split("\t") for line in new["runs"]["T"]["raw"].splitlines()[2:-1]]
            z = [line.split("\t") for line in new["runs"]["Z"]["raw"].splitlines()[2:-1]]
            h = [line.split("\t") for line in new["runs"]["H"]["raw"].splitlines()[2:-1]]
            assert h == t[:5] + z[2:5]
            h_mappings += 1

    old_cases, new_cases = csv_rows(reference / "per_case.csv"), csv_rows(replay / "audit" / "per_case.csv")
    decision_columns = ("case", "family", "arm", "proof", "strict", "invalid", "classification", "shape", "returned", "nodes", "outside")
    assert len(old_cases) == len(new_cases) == 1632
    assert all(tuple(x[k] for k in decision_columns) == tuple(y[k] for k in decision_columns) for x, y in zip(old_cases, new_cases, strict=True))
    witness_equal = (reference / "witnesses.json").read_bytes() == (replay / "audit" / "witnesses.json").read_bytes()
    assert witness_equal

    output = {
        "panel_cases": 272,
        "training_hash_differences": training_hash_diffs,
        "assessment_hash_differences": assessment_hash_diffs,
        "route_differences": route_diffs,
        "score_record_differences": score_diffs,
        "policy_signature_matches": signatures,
        "per_case_decision_rows_equal": len(new_cases),
        "witness_file_byte_equal": witness_equal,
        "h_exact_t_z_mappings": h_mappings,
        "alternative_trial_starts_bound": trial_starts,
        "trial_diagnostic_float_max_abs_deltas": trial_delta,
        "baseline_work_differences": b_work,
        "max_child_cpu_seconds": max_cpu,
        "max_child_elapsed_seconds": max_elapsed,
        "max_b_plus_alternative_cpu_seconds": max_pair_cpu,
        "max_b_plus_alternative_case_arm": max_pair,
        "recorded_alternative_calls": calls - 272,
    }
    print(json.dumps(output, sort_keys=True, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: decision_audit.py X86_EVIDENCE ARM64_EVIDENCE")
    main(sys.argv[1], sys.argv[2])
