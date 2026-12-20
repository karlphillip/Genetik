#!/usr/bin/env python3
"""One allowlisted, bounded single-run dispatcher for the competitive study."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import resource
from pathlib import Path
from runtime_contract import configured_path
from runtime_contract import framework_seed

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/competitive_benchmark_post_pr133_20261219"


def _runtime(c: dict, key: str) -> Path:
    runtime = c.get("runtime")
    if not isinstance(runtime, dict) or not isinstance(runtime.get(key), str):
        raise ValueError(f"run manifest must explicitly bind runtime.{key}")
    # Keep executable symlinks intact: they can encode a venv's prefix.
    return configured_path(runtime[key], f"runtime.{key}")


def _last_json(raw: bytes):
    for line in reversed(raw.decode("utf-8", errors="replace").splitlines()):
        try:
            value = json.loads(line)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    return None


def _validate_initializer_preflight(row: dict) -> str:
    """Accept only a real construction or its documented bounded fallback."""
    from pipeline_stage import _validate_constructive_initializer_record
    return _validate_constructive_initializer_record(row)


def search(c: dict) -> int:
    framework, run_id = c["framework"], c["run_id"]
    runtime = c.get("runtime")
    output = Path(c["output_directory"])
    output.mkdir(parents=True, exist_ok=True)
    launch_epoch_ns = time.time_ns()
    launch = {"run_id": run_id, "launch_epoch_ns": launch_epoch_ns,
              "launch_monotonic_ns": time.monotonic_ns(), "deadline_seconds": c["process_seconds"]}
    (output / "launch.json").write_text(json.dumps(launch, sort_keys=True) + "\n", encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "NUMEXPR_NUM_THREADS": "1", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "HOME": str((STUDY / "runtime-home").resolve()), "PYTHONPATH": str(STUDY / "source")}
    if framework == "Genetik":
        executable = _runtime(c, "genetik_executable")
        argv = [str(executable), c["config"], str(c["seed"]), c["training_path"], c["grammar_family"]]
    elif framework == "PySR":
        python = _runtime(c, "pysr_python")
        julia = _runtime(c, "julia_executable")
        julia_project = _runtime(c, "julia_project")
        julia_depot = _runtime(c, "julia_depot")
        env.update({"PYTHON_JULIAPKG_EXE": str(julia), "PYTHON_JULIAPKG_PROJECT": str(julia_project),
                    "PYTHON_JULIACALL_THREADS": "1", "JULIA_NUM_THREADS": "1",
                    "JULIA_CPU_THREADS": "1", "JULIA_DEPOT_PATH": f"{STUDY}/julia-depot:{julia_depot}"})
        argv = [str(python), str(STUDY / "source/run_pysr.py"), "--run-id", run_id,
                "--task", c["task"], "--seed", str(c["seed"]), "--train", c["training_path"],
                "--output", str(output), "--seconds", str(c["search_seconds"]),
                "--grammar-family", c["grammar_family"]]
    elif framework == "PyOperon":
        python = _runtime(c, "operon_python")
        argv = [str(python), str(STUDY / "source/run_operon.py"), "--run-id", run_id,
                "--task", c["task"], "--seed", str(c["seed"]), "--train", c["training_path"],
                "--output", str(output), "--seconds", str(c["search_seconds"]),
                "--grammar", c["operon_symbols"], "--grammar-family", c["grammar_family"]]
    else:
        raise ValueError(f"unsupported framework {framework}")

    start = time.monotonic()
    child_cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    # Pin every descendant to one CPU where available; the outer bounded
    # supervisor independently enforces the process-tree limits.
    allowed = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    affinity = set(allowed[:1]) if allowed else None
    def set_affinity():
        if affinity and hasattr(os, "sched_setaffinity"):
            os.sched_setaffinity(0, affinity)
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=env, start_new_session=True,
                            preexec_fn=set_affinity)
    status, returncode = "completed", None
    try:
        stdout, stderr = proc.communicate(timeout=float(c["process_seconds"]))
        returncode = proc.returncode
        if returncode:
            status = "nonzero_exit"
    except subprocess.TimeoutExpired:
        status = "timed_out"
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            stdout, stderr = proc.communicate(timeout=2.0)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
        returncode = proc.returncode
    elapsed = time.monotonic() - start
    child_cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = ((child_cpu_after.ru_utime + child_cpu_after.ru_stime) -
           (child_cpu_before.ru_utime + child_cpu_before.ru_stime))
    row = _last_json(stdout) or {}
    # Keep adapter claims intact so verification can detect a wrong seed,
    # task, framework, or configuration. The separate binding describes the
    # immutable invocation selected by the protocol and is receipt-bound.
    configuration = c.get("configuration", c.get("config", "native"))
    bound_seed = framework_seed(int(c["seed"])) if framework in {"PySR", "PyOperon"} else int(c["seed"])
    binding = {"run_id": run_id, "task": c["task"], "framework": framework,
               "configuration": configuration, "protocol_seed": int(c["seed"]),
               "framework_seed": bound_seed,
               "framework_seed_mapping": "protocol_seed modulo 2**32" if framework in {"PySR", "PyOperon"}
                                         else "protocol_seed unchanged",
               "training_artifact": c.get("training_artifact"),
               "training_sha256": c.get("training_sha256")}
    for key, value in (("run_id", run_id), ("task", c["task"]),
                       ("framework", framework), ("seed", int(c["seed"]))):
        row.setdefault(key, value)
    row.setdefault("configuration", configuration)
    row.setdefault("framework_seed", bound_seed)
    row.setdefault("framework_seed_mapping", binding["framework_seed_mapping"])
    row["protocol_binding"] = binding
    row["training_artifact"] = c.get("training_artifact")
    row["training_sha256"] = c.get("training_sha256")
    row.update({"adapter_executable": argv[0],
                "adapter_pythonpath": env.get("PYTHONPATH"),
                "dispatch_status": status, "adapter_exit_code": returncode,
                "adapter_cpu_seconds": cpu, "adapter_elapsed_seconds": elapsed,
                "adapter_stdout_bytes": len(stdout), "adapter_stderr_bytes": len(stderr),
                "adapter_stdout_tail": stdout[-4096:].decode("utf-8", errors="replace"),
                "adapter_stderr_tail": stderr[-4096:].decode("utf-8", errors="replace"),
                "one_cpu_affinity": sorted(affinity) if affinity else None,
                "outer_search_deadline_seconds": c["process_seconds"]})
    if framework == "PySR" and not row.get("expression"):
        from capture_pysr_hof import capture
        capture_row = capture(run_id, c["task"], c["seed"], Path(c["training_path"]),
                              output, _write_inner_receipt(output, run_id, status, returncode,
                                                           start, elapsed, cpu),
                              output / "launch.json", float(c["process_seconds"]))
        row.update(capture_row)
        row["dispatch_status"] = status
    if not row.get("expression"):
        row.setdefault("candidate_status", "missing_export")
    else:
        row.setdefault("candidate_status", "available")
    record_path = output / "candidate.json"
    record_path.write_text(json.dumps(row, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(row, sort_keys=True, allow_nan=False), flush=True)
    # A missing model is a scored outcome, not a harness failure. Preserve
    # candidate and process status separately.
    return 0


def _write_inner_receipt(output: Path, run_id: str, status: str, code: int | None,
                         start: float, elapsed: float, cpu: float) -> Path:
    path = output / "inner-process-receipt.json"
    path.write_text(json.dumps({"run_id": run_id,
                                "status": "timed_out" if status == "timed_out" else status,
                                "returncode": code, "reserved_at_unix_ns": time.time_ns() - int(elapsed * 1e9),
                                "target_wall_seconds": elapsed, "worker_process_tree_cpu_seconds": cpu},
                               sort_keys=True) + "\n", encoding="utf-8")
    return path


def main() -> int:
    c = json.load(sys.stdin)
    kind = c.get("kind")
    if kind == "search":
        return search(c)
    import assess
    if kind == "preflight_verify":
        failures = []
        from independent_eval import evaluate, read_csv
        for run_id in c["run_ids"]:
            path = Path(c["candidate_root"]) / run_id / "candidate.json"
            if not path.is_file():
                failures.append({"run_id": run_id, "reason": "missing_candidate"})
                continue
            row = json.loads(path.read_text(encoding="utf-8"))
            if not row.get("expression"):
                failures.append({"run_id": run_id, "reason": "missing_expression",
                                 "dispatch_status": row.get("dispatch_status")})
                continue
            training = Path(c["qualification_root"]) / ("recent-training.csv" if "recent" in run_id else "historical-training.csv")
            x, y = read_csv(training)
            predictions = evaluate(row["expression"], x)
            native = row.get("native_training_predictions")
            if native is None:
                native = row.get("public_training_predictions")
            if native is not None:
                import numpy as np
                native = np.asarray(native, dtype=float)
                if native.shape != predictions.shape or not np.all(np.abs(native-predictions) <= 2e-7 + 2e-7*np.abs(native)):
                    failures.append({"run_id": run_id, "reason": "training_export_mismatch"})
            if row.get("configuration") == "C":
                try:
                    _validate_initializer_preflight(row)
                except (TypeError, ValueError) as error:
                    failures.append({"run_id": run_id, "reason": "production_initializer_not_operational",
                                     "status": row.get("initializer_status"),
                                     "constructed_expressions": row.get("constructed_expressions"),
                                     "detail": str(error)})
            row["synthetic_training_mse_independent"] = float(((predictions-y)**2).mean())
        result = {"status": "passed" if not failures else "failed", "runs": len(c["run_ids"]),
                  "failures": failures, "assessment_rows_used": False}
        Path(c["output_path"]).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, sort_keys=True), flush=True)
        return 0 if not failures else 4
    if kind == "verify":
        print(json.dumps({"kind": kind, "rows": assess.verify(c)}, sort_keys=True), flush=True)
        return 0
    if kind == "score":
        print(json.dumps({"kind": kind, "rows": assess.score(c)}, sort_keys=True), flush=True)
        return 0
    if kind == "aggregate":
        report = assess.aggregate(c)
        print(json.dumps({"kind": kind, "status": report["status"], "rows": report["rows"]}, sort_keys=True), flush=True)
        return 0
    if kind == "recovery":
        payload = json.loads(Path(c["aggregate_path"]).read_text(encoding="utf-8"))
        if payload.get("schema") != 1 or payload.get("status") != "completed":
            raise ValueError("final aggregate artifact is absent or invalid")
        print(json.dumps({"kind": kind, "status": "verified", "aggregate_sha256": __import__("hashlib").sha256(Path(c["aggregate_path"]).read_bytes()).hexdigest()}, sort_keys=True), flush=True)
        return 0
    raise ValueError(f"unknown bounded operation {kind}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(json.dumps({"status": "adapter_error", "error": f"{type(error).__name__}: {error}"}), flush=True)
        raise
