#!/usr/bin/env python3
"""Metered, read-only reanalysis of archived subtree-donor lineage traces.

Pinned symbolic dependencies are initialized before any per-expression timer is
armed. Results and a durable checkpoint are written to a new output directory;
the historical checkpoint and result file are never modified.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import signal
import tarfile
import tempfile
import time

BASE = pathlib.Path(__file__).resolve().parents[1]
TASKS = ("feynman_I_13_12", "feynman_I_12_11")
ARMS = ("baseline", "subtree-donor")
SEEDS = (202612061, 202612062, 202612063)
TARGETS = {
    "feynman_I_13_12": "x4*x0*x1*(1/x3 - 1/x2)",
    "feynman_I_12_11": "x0*(x1 + x2*x3*sin(x4))",
}
POINTS = (
    ("11/10", "23/10", "37/10", "41/10", "17/10"),
    ("19/10", "31/10", "13/10", "47/10", "29/10"),
    ("43/10", "17/10", "29/10", "11/10", "39/10"),
    ("27/10", "49/10", "21/10", "33/10", "15/10"),
)


class CheckTimeout(BaseException):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def alarm(_sig, _frame):
    raise CheckTimeout()


def load_assessor(deps_archive: pathlib.Path, temporary: pathlib.Path):
    package = temporary / "package"
    (package / "source").mkdir(parents=True)
    (package / "assessment").mkdir()
    shutil.copy2(BASE / "evidence/runtime/assessment_stage.py", package / "source/assessment_stage.py")
    shutil.copy2(BASE / "evidence/runtime/study.json", package / "study.json")
    shutil.copy2(BASE / "evidence/runtime/assessment_plan.json", package / "assessment_plan.json")
    with tarfile.open(deps_archive, "r:gz") as archive:
        archive.extractall(package, filter="data")
    # The archive has a python-deps/ root; the frozen source expects that path.
    sys_path = str(package / "python-deps")
    import sys
    sys.path.insert(0, sys_path)
    sys.path.insert(0, str(package / "source"))
    spec = importlib.util.spec_from_file_location("assessment_stage", package / "source/assessment_stage.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    # Both imports and the pin/version check finish before expression alarms.
    module.verify_symbolic_dependencies()
    return module


def interval_eval(node, x, iv, expression: str):
    if isinstance(node, ast.Expression):
        return interval_eval(node.body, x, iv, expression)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        literal = ast.get_source_segment(expression, node) or repr(node.value)
        return iv.mpf(literal)
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        return x[int(node.id[1:])]
    if isinstance(node, ast.UnaryOp):
        v = interval_eval(node.operand, x, iv, expression)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a = interval_eval(node.left, x, iv, expression)
        b = interval_eval(node.right, x, iv, expression)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div):
            if b.a <= 0 <= b.b:
                raise ZeroDivisionError("sample interval intersects a source divisor zero")
            return a / b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return iv.sin(interval_eval(node.args[0], x, iv, expression))
    raise ValueError(f"unsupported symbolic node: {type(node).__name__}")


def counterexample(task, tree, expression, iv):
    target_tree = ast.parse(TARGETS[task], mode="eval")
    for point in POINTS:
        x = tuple(iv.mpf([p, p]) for p in point)
        try:
            candidate_value = interval_eval(tree, x, iv, expression)
            target_value = interval_eval(target_tree, x, iv, TARGETS[task])
            difference = candidate_value - target_value
        except (ArithmeticError, ValueError, IndexError):
            continue
        if difference.a > 0 or difference.b < 0:
            return {"inputs": list(point), "candidate_interval": str(candidate_value),
                    "target_interval": str(target_value), "difference_interval": str(difference),
                    "proof_kind": "outward-rounded interval excludes zero at exact rational input"}
    return None


def check_one(task, expression, assessor, iv):
    tree = assessor.parse_equation(expression)
    # A point counterexample is enough to disprove equality, even if a different
    # source divisor crosses zero elsewhere in the declared domain.
    witness = counterexample(task, tree, expression, iv)
    if witness:
        return {"classification": "disproved", "counterexample": witness,
                "source_divisor_status": assessor.source_divisors(tree)}
    divisor_status = assessor.source_divisors(tree)
    if divisor_status != "valid":
        return {"classification": "unresolved", "reason": "source divisor not proved nonzero on [1,5]^5",
                "source_divisor_status": divisor_status}
    import sympy as sp
    symbols = sp.symbols("x0:5")
    candidate = assessor.sympy_expression(tree, symbols, sp)
    x0, x1, x2, x3, x4 = symbols
    target = (x4*x0*x1*(1/x3-1/x2) if task == "feynman_I_13_12"
              else x0*(x1+x2*x3*sp.sin(x4)))
    difference = sp.trigsimp(sp.cancel(sp.together(candidate - target)))
    if difference == 0 or difference.equals(0) is True:
        return {"classification": "proved", "source_divisor_status": "valid",
                "proof_kind": "pinned SymPy exact cancellation"}
    witness = counterexample(task, tree, expression, iv)
    if witness:
        return {"classification": "disproved", "source_divisor_status": "valid",
                "counterexample": witness}
    return {"classification": "unresolved", "reason": "no exact witness or counterexample found",
            "source_divisor_status": "valid"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--captures", type=pathlib.Path, default=BASE / "evidence/captures")
    parser.add_argument("--deps-archive", type=pathlib.Path,
                        default=BASE / "evidence/runtime/pinned-python-deps.tar.gz")
    parser.add_argument("--output-dir", type=pathlib.Path,
                        default=BASE / "evidence/assessment/supplemental-reanalysis-r01")
    parser.add_argument("--cpu-cap", type=float, default=90.0)
    parser.add_argument("--wall-cap", type=float, default=180.0)
    parser.add_argument("--per-symbolic-check-cpu", type=float, default=0.5)
    args = parser.parse_args()
    if args.cpu_cap > 90.0 or args.wall_cap > 180.0:
        raise SystemExit("caps exceed this supplemental assessment's frozen reservation")
    start_wall, start_cpu = time.monotonic(), time.process_time()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    checkpoint = args.output_dir / "checkpoint.jsonl"
    with tempfile.TemporaryDirectory(prefix="subtree-pilot-assessor-") as temp_name:
        assessor = load_assessor(args.deps_archive, pathlib.Path(temp_name))
        import mpmath
        iv = mpmath.iv
        iv.dps = 60
        pools = []
        for task in TASKS:
            for arm in ARMS:
                for seed in SEEDS:
                    run_id = f"{task}-{seed}-{arm}"
                    path = args.captures / run_id / "lineage.jsonl"
                    ordered = {}
                    malformed = 0
                    observations = 0
                    if path.is_file():
                        with path.open(encoding="utf-8") as stream:
                            for line in stream:
                                try:
                                    record = json.loads(line)
                                except json.JSONDecodeError:
                                    malformed += 1
                                    continue
                                if record.get("stage") in {"before_fit", "scored", "final_selected"} and isinstance(record.get("expression"), str):
                                    observations += 1
                                    text = record["expression"]
                                    ordered.setdefault(sha(text.encode()), {"expression": text,
                                        "first_sequence": record.get("sequence"), "first_stage": record.get("stage"),
                                        "candidate_id": record.get("candidate_id")})
                    pools.append({"task": task, "arm": arm, "seed": seed, "run_id": run_id,
                                  "trace": path, "observations": observations, "malformed": malformed,
                                  "equations": list(ordered.items()), "results": {}})
        cache = {}
        signal.signal(signal.SIGPROF, alarm)
        stopped = False
        rounds = max((len(p["equations"]) for p in pools), default=0)
        for index in range(rounds):
            for pool in pools:
                if index >= len(pool["equations"]):
                    continue
                if time.process_time() - start_cpu >= args.cpu_cap or time.monotonic() - start_wall >= args.wall_cap:
                    stopped = True
                    break
                digest, first = pool["equations"][index]
                key = (pool["task"], digest)
                if key in cache:
                    pool["results"][digest] = cache[key]
                    continue
                remaining = min(args.per_symbolic_check_cpu,
                                args.cpu_cap - (time.process_time() - start_cpu))
                if remaining <= 0:
                    stopped = True
                    break
                signal.setitimer(signal.ITIMER_PROF, remaining)
                try:
                    result = check_one(pool["task"], first["expression"], assessor, iv)
                except CheckTimeout:
                    result = {"classification": "timeout", "source_divisor_status": "unknown"}
                except Exception as error:
                    result = {"classification": "checker_error", "source_divisor_status": "unknown",
                              "detail": f"{type(error).__name__}: {error}"}
                finally:
                    signal.setitimer(signal.ITIMER_PROF, 0)
                row = {"task": pool["task"], "expression_sha256": digest,
                       "expression": first["expression"], **result}
                with checkpoint.open("ab") as output:
                    output.write((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
                    output.flush()
                    os.fsync(output.fileno())
                cache[key] = row
                pool["results"][digest] = row
            if stopped:
                break
        summaries = []
        for pool in pools:
            counts = {name: 0 for name in ("proved", "disproved", "checker_error", "timeout", "unresolved")}
            for result in pool["results"].values():
                counts[result["classification"]] = counts.get(result["classification"], 0) + 1
            uninspected = len(pool["equations"]) - len(pool["results"])
            witness = next((r for r in pool["results"].values() if r["classification"] == "proved"), None)
            summaries.append({"task": pool["task"], "arm": pool["arm"], "seed": pool["seed"],
                "run_id": pool["run_id"], "trace_present": pool["trace"].is_file(),
                "trace_sha256": sha(pool["trace"].read_bytes()) if pool["trace"].is_file() else None,
                "observations": pool["observations"], "unique_equations": len(pool["equations"]),
                "inspected": len(pool["results"]), "uninspected": uninspected,
                "malformed_lines": pool["malformed"], **counts,
                "exact_discovery_from_captured_prefix": "proved" if witness else
                    ("unresolved" if uninspected or counts["unresolved"] or counts["timeout"] or counts["checker_error"] else "no_witness_in_captured_prefix"),
                "earliest_witness": witness,
                "status": "partial_trace_only" if uninspected or pool["malformed"] else "captured_trace_fully_inspected"})
        elapsed, cpu = time.monotonic() - start_wall, time.process_time() - start_cpu
        report = {"schema": "subtree-donor-trace-assessment-r02/1",
            "classification": "separately metered read-only assessment of saved pilot traces; no targets, fits, or ledger writes",
            "source_divisor_positive_rule": "original source divisors must be interval-proved nonzero on [1,5]^5",
            "counterexample_rule": "outward-rounded mpmath interval at exact rational inputs; candidate and target intervals disjoint",
            "sympy_import_completed_before_expression_timers": True,
            "cpu_seconds": cpu, "elapsed_seconds": elapsed,
            "cpu_cap_seconds": args.cpu_cap, "wall_cap_seconds": args.wall_cap,
            "per_symbolic_check_cpu_cap_seconds": args.per_symbolic_check_cpu,
            "dependency_archive_sha256": sha(args.deps_archive.read_bytes()),
            "checkpoint_sha256": sha(checkpoint.read_bytes()),
            "budget_exhausted": stopped, "pools": summaries}
        result_path = args.output_dir / "RESULTS.json"
        tmp = result_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, result_path)
        print(json.dumps({k: report[k] for k in ("cpu_seconds", "elapsed_seconds", "budget_exhausted", "checkpoint_sha256")}))


if __name__ == "__main__":
    main()
