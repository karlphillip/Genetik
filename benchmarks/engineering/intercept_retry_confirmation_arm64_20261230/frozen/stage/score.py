#!/usr/bin/env python3
"""Independent, post-freeze assessment and identity scoring for N/S/U."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import resource
import subprocess
import time
from pathlib import Path
from contracts import validate_run_bindings, validate_score_bindings, validate_split_hashes

HERE = Path(__file__).resolve().parent
SCHEDULE_SHA = "e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62"
SPLITS = ("train", "interpolation", "outside", "boundary")
POST_CPU_LIMIT = 360.0
POST_ELAPSED_LIMIT = 540.0
ANALYSIS_CPU_RESERVE = 150.0
ANALYSIS_ELAPSED_RESERVE = 210.0
SCORE_CHILD_CPU_LIMIT = 3.0
SCORE_CHILD_ELAPSED_LIMIT = 10.0
COUNTS = {"train": 128, "interpolation": 256, "outside": 256, "boundary": 27}


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))


def invoke(binary: Path, target: str, candidate: str, rows: bytes):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    try:
        proc = subprocess.run([str(binary), "binary64"], input=target.encode() + b"\n" + candidate.encode() + b"\n" + rows,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False,
                              preexec_fn=score_limits)
        code, stdout, stderr = proc.returncode, proc.stdout.decode(), proc.stderr.decode()
    except subprocess.TimeoutExpired as exc:
        code = None
        stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = ((exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")) + "\nscoring elapsed timeout"
    elapsed = time.monotonic() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    return code, stdout, stderr, cpu, elapsed


def process_tree_cpu():
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime + own.ru_stime + child.ru_utime + child.ru_stime


def main():
    if not __debug__:
        raise SystemExit("required assertions disabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("worker", type=Path)
    ap.add_argument("fixture_module", type=Path)
    ap.add_argument("schedule", type=Path)
    ap.add_argument("training", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--disposable", action="store_true", help="score explicitly marked engineering fixtures only")
    args = ap.parse_args()
    worker = args.worker.resolve()
    started_cpu = time.process_time()
    started = time.monotonic()
    started_tree_cpu = process_tree_cpu()
    fixtures = load_module(args.fixture_module.resolve(), "fixture_score")
    algebra = load_module(HERE / "algebra.py", "restricted_algebra")
    witness = load_module(HERE / "witness.py", "interval_witness")
    schedule_bytes = args.schedule.read_bytes()
    schedule_digest = hashlib.sha256(schedule_bytes).hexdigest()
    if not args.disposable and schedule_digest != SCHEDULE_SHA:
        raise SystemExit("schedule digest mismatch")
    schedule = json.loads(schedule_bytes)
    records = [json.loads(line) for line in args.training.read_text().splitlines()]
    metadata = [r for r in records if r.get("type") == "metadata"]
    if len(metadata) == 1 and bool(metadata[0].get("disposable")) != args.disposable:
        raise SystemExit("training mode/scoring mode mismatch")
    if len(metadata) != 1 or metadata[0]["incomplete"]:
        raise SystemExit("refusing to score incomplete training panel")
    try:
        runs = validate_run_bindings(schedule, [r for r in records if r.get("type") == "run"])
    except Exception as exc:
        raise SystemExit("training binding failure: " + str(exc)) from exc
    if args.output.exists():
        raise SystemExit("refusing to overwrite score file")
    output = []
    incomplete = False
    seen_training_hashes = set()
    seen_assessment_hashes = set()
    for plan in schedule:
        case = int(plan["case"])
        target = fixtures.law(case, plan["family"], bool(plan["grid"]))
        root_offset = bool(dict(algebra.canonical(target)).get((), 0))
        split_rows = {split: fixtures.rows(case, target, split) for split in SPLITS}
        hashes = {split: hashlib.sha256(split_rows[split]).hexdigest() for split in SPLITS}
        if hashes["train"] != runs[(case, "N")]["train_sha256"]:
            raise SystemExit(f"training identity changed for {case}")
        try:
            validate_split_hashes(hashes, seen_training_hashes, seen_assessment_hashes)
        except ValueError as exc:
            raise SystemExit(f"dataset split binding failure for {case}: {exc}") from exc
        candidates = {policy: runs[(case, policy)]["expression"] for policy in "NSU"}
        candidates["N_prefix8"] = runs[(case, "N")]["prefix_expression"]
        for policy, expression in candidates.items():
            run = runs[(case, "N")] if policy == "N_prefix8" else runs[(case, policy)]
            if run["returncode"] != 0 or run.get("failure"):
                output.append({"case": case, "policy": policy, "status": "worker_failure",
                               "failure": run.get("failure"), "train_sha256": hashes["train"],
                               "split_sha256": hashes, "target": target,
                               "nonzero_root_offset": root_offset})
                continue
            if expression == ".":
                output.append({"case": case, "policy": policy, "status": "refused",
                               "expression": ".", "train_sha256": hashes["train"],
                               "split_sha256": hashes, "target": target,
                               "nonzero_root_offset": root_offset})
                continue
            payload = b"".join(split_rows[s] for s in SPLITS)
            if process_tree_cpu() - started_tree_cpu >= POST_CPU_LIMIT - ANALYSIS_CPU_RESERVE - SCORE_CHILD_CPU_LIMIT or time.monotonic() - started >= POST_ELAPSED_LIMIT - ANALYSIS_ELAPSED_RESERVE - SCORE_CHILD_ELAPSED_LIMIT:
                incomplete = True
                output.append({"case": case, "policy": policy, "status": "scoring_budget_exhausted",
                               "expression": expression, "target": target,
                               "train_sha256": hashes["train"], "split_sha256": hashes,
                               "nonzero_root_offset": root_offset})
                continue
            code, raw, stderr, cpu, elapsed = invoke(worker, target, expression, payload)
            if code != 0:
                incomplete = True
                output.append({"case": case, "policy": policy, "status": "scorer_failure",
                               "returncode": code, "stderr": stderr,
                               "target": target, "expression": expression,
                               "train_sha256": hashes["train"], "split_sha256": hashes,
                               "nonzero_root_offset": root_offset,
                               "scorer_cpu_seconds": cpu, "scorer_elapsed_seconds": elapsed})
                continue
            fields = raw.strip().split("\t")
            if len(fields) != 14:
                raise ValueError(f"malformed independent score output for {case}/{policy}: {raw!r}")
            nodes, depth = int(fields[0]), int(fields[1])
            mse, bit_equal, invalid, unequal_valid = [], [], [], []
            for i, split in enumerate(SPLITS):
                mse.append(float(fields[2 + 3*i]))
                bit_equal.append(int(fields[3 + 3*i]))
                invalid.append(int(fields[4 + 3*i]))
                if bit_equal[-1] + invalid[-1] > COUNTS[split]:
                    raise ValueError(f"binary64 count overflow {case}/{policy}/{split}")
                unequal_valid.append(COUNTS[split] - bit_equal[-1] - invalid[-1])
            if any(math.isnan(x) or x < 0 for x in mse):
                raise ValueError("invalid MSE")
            proof = bool(algebra.identity(expression, target))
            if proof:
                disposition = "proved"
                witness_record = None
            else:
                witness_record = witness.check({"id": f"{case}_{policy}", "target": target,
                                                "expression": expression,
                                                "box": [[-1.4, 1.4]] * 3})
                disposition = witness_record["status"]
            strict = all(math.isfinite(x) for x in mse[:3]) and all(x <= 1e-24 for x in mse[:3])
            output.append({"case": case, "family": plan["family"], "grid": bool(plan["grid"]),
                           "policy": policy, "status": "scored", "selected_by": "first_eight_training_winner" if policy == "N_prefix8" else "full_training_policy",
                           "target": target,
                           "expression": expression, "train_sha256": hashes["train"],
                           "split_sha256": hashes, "mse": dict(zip(SPLITS, [v if math.isfinite(v) else None for v in mse], strict=True)),
                           "binary64_equal_rows": dict(zip(SPLITS, bit_equal, strict=True)),
                           "binary64_unequal_valid_rows": dict(zip(SPLITS, unequal_valid, strict=True)),
                           "invalid_rows": dict(zip(SPLITS, invalid, strict=True)),
                           "nodes": nodes, "depth": depth, "strict_numerical_recovery": strict,
                           "restricted_identity": proof, "mathematical_disposition": disposition,
                           "nonzero_root_offset": root_offset,
                           "interval_witness": witness_record,
                           "scorer_cpu_seconds": cpu, "scorer_elapsed_seconds": elapsed})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in output))
    meta = {"type": "metadata", "cases": len(schedule), "policy_rows": len(output),
            "disposable": args.disposable,
            "process_cpu_seconds": time.process_time() - started_cpu,
            "process_tree_cpu_seconds": process_tree_cpu() - started_tree_cpu,
            "elapsed_seconds": time.monotonic() - started,
            "incomplete": incomplete,
            "postprocess_cpu_allowance_seconds": POST_CPU_LIMIT,
            "postprocess_elapsed_allowance_seconds": POST_ELAPSED_LIMIT,
            "analysis_cpu_reserve_seconds": ANALYSIS_CPU_RESERVE,
            "analysis_elapsed_reserve_seconds": ANALYSIS_ELAPSED_RESERVE,
            "scorer_worker_cpu_seconds": sum(float(r.get("scorer_cpu_seconds", 0)) for r in output),
            "scorer_worker_elapsed_seconds": sum(float(r.get("scorer_elapsed_seconds", 0)) for r in output),
            "split_observations": 667, "threshold": 1e-24,
            "interval_box": [[-1.4, 1.4]] * 3}
    try:
        validate_score_bindings(schedule, records, output)
    except Exception as exc:
        raise SystemExit("score binding failure: " + str(exc)) from exc
    with args.output.open("a") as f:
        f.write(json.dumps(meta, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
