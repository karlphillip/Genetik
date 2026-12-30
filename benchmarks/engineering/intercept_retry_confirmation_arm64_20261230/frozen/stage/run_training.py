#!/usr/bin/env python3
"""One-pass scheduled N/S/U training runner; never receives assessment rows."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

from contracts import parse_output, validate_hybrid, validate_winner, validate_run_bindings

HERE = Path(__file__).resolve().parent
SCHEDULE_SHA = "e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62"
TRAIN_CPU_LIMIT = 900.0
TRAIN_ELAPSED_LIMIT = 1350.0
CHILD_CPU_LIMIT = 3
CHILD_ELAPSED_LIMIT = 10.0
ADDRESS_LIMIT = 512 * 1024 * 1024


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("pinned_fixture_generator", path)
    if not spec or not spec.loader:
        raise RuntimeError("could not load fixture module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (CHILD_CPU_LIMIT, CHILD_CPU_LIMIT))
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))


def child_usage_delta(before):
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"user_cpu_seconds": after.ru_utime - before.ru_utime,
            "system_cpu_seconds": after.ru_stime - before.ru_stime}


def invoke(binary: Path, args: list[str], payload: bytes, timeout: float):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    try:
        proc = subprocess.Popen([str(binary), *args], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                preexec_fn=limits)
        stdout, stderr = proc.communicate(payload, timeout=timeout)
        code = proc.returncode
        failure = None if code == 0 else f"exit_{code}"
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        stdout, stderr = proc.communicate()
        code = proc.returncode
        failure = "elapsed_timeout"
    except Exception as exc:
        stdout, stderr, code, failure = b"", str(exc).encode(), None, "runner_exception"
    elapsed = time.monotonic() - start
    usage = child_usage_delta(before)
    return {"returncode": code, "failure": failure,
            "elapsed_seconds": elapsed, **usage,
            "process_cpu_seconds": usage["user_cpu_seconds"] + usage["system_cpu_seconds"],
            "stdout": stdout.decode("utf-8", "replace"),
            "stderr": stderr.decode("utf-8", "replace")}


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
    ap.add_argument("output", type=Path)
    ap.add_argument("--disposable", action="store_true", help="allow only an explicitly supplied engineering schedule")
    args = ap.parse_args()
    worker = args.worker.resolve()
    start_wall = time.monotonic()
    start_cpu = process_tree_cpu()
    fixtures = load_module(args.fixture_module.resolve())
    schedule_bytes = args.schedule.read_bytes()
    schedule_digest = hashlib.sha256(schedule_bytes).hexdigest()
    if not args.disposable and schedule_digest != SCHEDULE_SHA:
        raise SystemExit("prospective schedule digest mismatch")
    schedule = json.loads(schedule_bytes)
    expected_cases = 18 if args.disposable else 768
    if len(schedule) != expected_cases or len({r["case"] for r in schedule}) != expected_cases:
        raise SystemExit("schedule cardinality/identity mismatch")
    if any(len(r.get("order", "")) != 3 or set(r["order"]) != set("NSU") or not 0 <= int(r.get("draw", -1)) < 840 for r in schedule):
        raise SystemExit("invalid schedule order/draw")
    prior = set((HERE / "prior_training_hashes.txt").read_text().splitlines())
    if len(prior) != 1025:
        raise SystemExit("expected 1025 prior training hashes")
    control_ids = set(fixtures.CONTROL)
    if any(str(r["case"]) in control_ids for r in schedule):
        raise SystemExit("prospective ID overlaps a control")
    if args.output.exists():
        raise SystemExit("refusing to overwrite training output")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    case_inputs = {}
    training_hashes = set()
    for r in schedule:
        case = int(r["case"])
        target = fixtures.law(case, r["family"], bool(r["grid"]))
        train = fixtures.rows(case, target, "train")
        digest = hashlib.sha256(train).hexdigest()
        if digest in prior or digest in training_hashes:
            raise SystemExit(f"training data reused: case {case}")
        training_hashes.add(digest)
        if len(train.splitlines()) != 128:
            raise SystemExit("wrong training row count")
        case_inputs[case] = (target, train, digest)
    records = []
    by_case = {}
    failed = False
    for order_index, plan in enumerate(schedule):
        case = int(plan["case"])
        target, train, train_sha = case_inputs[case]
        results = {}
        for policy in plan["order"]:
            if process_tree_cpu() - start_cpu >= TRAIN_CPU_LIMIT - CHILD_CPU_LIMIT or time.monotonic() - start_wall >= TRAIN_ELAPSED_LIMIT - CHILD_ELAPSED_LIMIT:
                failed = True
                results[policy] = {"returncode": None, "failure": "outer_budget_before_start",
                                   "elapsed_seconds": 0.0, "user_cpu_seconds": 0.0,
                                   "system_cpu_seconds": 0.0, "process_cpu_seconds": 0.0,
                                   "stdout": "", "stderr": ""}
                rec = {"type": "run", "case": case, "family": plan["family"],
                       "grid": plan["grid"], "draw": plan["draw"], "arm_order": plan["order"],
                       "policy": policy, "order_index": order_index, "train_sha256": train_sha,
                       **results[policy]}
                records.append(rec)
                continue
            seed = int(plan["draw"]) % 60 if policy == "N" else int(plan["draw"])
            result = invoke(worker, [policy, str(seed)], train, CHILD_ELAPSED_LIMIT)
            rec = {"type": "run", "case": case, "family": plan["family"],
                   "grid": plan["grid"], "draw": plan["draw"], "arm_order": plan["order"],
                   "policy": policy, "order_index": order_index,
                   "train_sha256": train_sha, **result}
            if result["returncode"] == 0:
                try:
                    parsed = parse_output(result["stdout"], policy)
                    validate_winner(parsed)
                    rec["attempts"] = int(parsed.final[3])
                    rec["starts"] = len(parsed.trials)
                    rec["expression"] = parsed.final[5]
                    rec["winner_index"] = int(parsed.final[4])
                    rec["prefix_expression"] = parsed.final[10]
                    rec["peakrss_kib"] = parsed.peakrss_kib
                except Exception as exc:
                    rec["failure"] = "output_validation: " + str(exc)
                    failed = True
            else:
                failed = True
            records.append(rec)
            results[policy] = rec
        by_case[case] = results
        if len(results) == 3 and all(results.get(p, {}).get("returncode") == 0 and not results[p].get("failure") for p in "NSU"):
            try:
                parsed = {p: parse_output(results[p]["stdout"], p) for p in "NSU"}
                ncheck = validate_hybrid(parsed["N"], parsed["S"], int(plan["draw"]))
                ucheck = validate_hybrid(parsed["N"], parsed["U"], int(plan["draw"]))
                records.append({"type": "case_validation", "case": case,
                                "train_sha256": case_inputs[case][2],
                                "N": ncheck, "S": ncheck | {"selected_slot_zero_based": ncheck["selected_slot_zero_based"]},
                                "U": ucheck, "prefix_preserved": True,
                                "valid": True})
            except Exception as exc:
                failed = True
                records.append({"type": "case_validation", "case": case,
                                "train_sha256": case_inputs[case][2], "valid": False,
                                "error": str(exc)})
    end_cpu = process_tree_cpu() - start_cpu
    end_wall = time.monotonic() - start_wall
    meta = {"type": "metadata", "schema": 1, "schedule_sha256": hashlib.sha256(schedule_bytes).hexdigest(),
            "worker_sha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            "fixture_sha256": hashlib.sha256(args.fixture_module.read_bytes()).hexdigest(),
            "training_cases": len(schedule), "scheduled_calls": 3 * len(schedule),
            "disposable": args.disposable,
            "actual_calls": sum(r.get("type") == "run" for r in records),
            "process_tree_cpu_seconds": end_cpu, "elapsed_seconds": end_wall,
            "outer_cpu_limit_seconds": TRAIN_CPU_LIMIT,
            "outer_elapsed_limit_seconds": TRAIN_ELAPSED_LIMIT,
            "child_cpu_limit_seconds": CHILD_CPU_LIMIT,
            "child_elapsed_limit_seconds": CHILD_ELAPSED_LIMIT,
            "address_space_limit_bytes": ADDRESS_LIMIT,
            "incomplete": failed or sum(r.get("type") == "run" for r in records) != 3 * len(schedule)}
    records.append(meta)
    try:
        validate_run_bindings(schedule, [r for r in records if r.get("type") == "run"])
    except Exception:
        meta["incomplete"] = True
        failed = True
    args.output.write_text("".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in records))
    # Include generation, validation and the first evidence write in outer accounting.
    meta["process_tree_cpu_seconds"] = process_tree_cpu() - start_cpu
    meta["elapsed_seconds"] = time.monotonic() - start_wall
    args.output.write_text("".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in records))
    print(json.dumps(meta, sort_keys=True))
    if meta["incomplete"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
