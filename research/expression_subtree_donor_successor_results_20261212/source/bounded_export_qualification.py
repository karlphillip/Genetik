#!/usr/bin/env python3
"""One bounded synthetic export qualification slot (normal return + budget stop)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import pathlib
import resource
import shutil
import signal
import subprocess
import sys
import tarfile
import time

from export_handoff import DurableBestExporter, atomic_json, compare_runner_return, sha, validate_export_candidate

HERE = pathlib.Path(__file__).resolve().parent
RUNNER_TAR = HERE.parent / "evidence/runtime/campaign_runner.tar"
RUNNER_SHA = "4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03"
INNER_STOP_CPU = 7.35
WORKER_CPU_CAP = 10.0
WORKER_WALL_CAP = 11.0
HANDOFF_RESERVE = 0.4


def write_fixture(path: pathlib.Path, *, hard: bool) -> str:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["x0", "x1", "x2", "x3", "x4", "y"])
        for i in range(512):
            if hard:
                factors, offsets = (1, 73, 137, 211, 313), (0, 29, 71, 113, 197)
                x = [1 + ((i * p + o) % 512) / 128 for p, o in zip(factors, offsets)]
                y = math.sin(x[0]) + x[1] * x[2] - x[3] / (x[4] + 6.0)
            else:
                x, y = [0.0] * 5, 0.0
            writer.writerow([*(format(v, ".17g") for v in x), format(y, ".17g")])
    return sha(path.read_bytes())


def child_cpu(pid: int) -> float:
    try:
        text = pathlib.Path(f"/proc/{pid}/stat").read_text()
        fields = text[text.rfind(")") + 2:].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return 0.0


def child_setup(cpu: int) -> None:
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))


def extract_runner(path: pathlib.Path) -> None:
    with tarfile.open(RUNNER_TAR, "r") as archive:
        member = archive.extractfile("campaign_runner")
        if member is None:
            raise RuntimeError("pinned runner member is missing")
        path.write_bytes(member.read())
    path.chmod(0o755)
    if sha(path.read_bytes()) != RUNNER_SHA:
        raise RuntimeError("pinned runner executable hash mismatch")


def read_return(stdout_path: pathlib.Path) -> dict:
    lines = [line for line in stdout_path.read_text().splitlines() if line.strip()]
    if not lines:
        raise RuntimeError("normally completed runner returned no candidate JSON")
    value = json.loads(lines[-1])
    if value.get("status") != "completed":
        raise RuntimeError(f"runner did not complete normally: {value}")
    return value


def run_case(runner: pathlib.Path, root: pathlib.Path, arm: str, *, hard: bool) -> dict:
    kind = "budget-exhaustion" if hard else "normal-return"
    output = root / kind
    output.mkdir(parents=True, exist_ok=False)
    data = output / "training.csv"
    fixture_sha = write_fixture(data, hard=hard)
    trace, export = output / "lineage.jsonl", output / "runner-selected.json"
    stdout_path, stderr_path = output / "runner.stdout", output / "runner.stderr"
    stdout, stderr = stdout_path.open("wb"), stderr_path.open("wb")
    started_ns = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    started = time.monotonic()
    cutoff_ns = started_ns + int((WORKER_WALL_CAP - HANDOFF_RESERVE) * 1e9)
    supervisor_cpu_start = time.process_time()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = min(os.sched_getaffinity(0))
    proc = subprocess.Popen([str(runner), str(data), "43112026", "1" if arm == "subtree-donor" else "0", str(trace)],
                           cwd=output, stdout=stdout, stderr=stderr,
                           preexec_fn=lambda: child_setup(cpu))
    tracker = DurableBestExporter(trace, output / "observed", f"{arm}-{kind}", arm,
                                  fixture_sha, started_ns, cutoff_ns)
    status = "running"
    while True:
        tracker.observe()
        rc = proc.poll()
        elapsed = time.monotonic() - started
        if rc is not None:
            status = "runner_completed" if rc == 0 else f"runner_exit_{rc}"
            break
        if hard and child_cpu(proc.pid) >= INNER_STOP_CPU:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
            status = "worker_cpu_handoff"
            break
        if not hard and elapsed >= WORKER_WALL_CAP - HANDOFF_RESERVE:
            proc.kill(); proc.wait()
            status = "normal_return_deadline_failure"
            break
        if hard and elapsed >= WORKER_WALL_CAP - HANDOFF_RESERVE:
            proc.terminate()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
            status = "worker_wall_handoff"
            break
        time.sleep(0.01)
    if status == "runner_completed":
        tracker.observe()
    elif time.clock_gettime_ns(time.CLOCK_MONOTONIC) < cutoff_ns:
        tracker.observe()
    stdout.close(); stderr.close()
    children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    runner_cpu = ((children_after.ru_utime + children_after.ru_stime) -
                  (children_before.ru_utime + children_before.ru_stime))
    trace_bytes = trace.read_bytes()
    complete_lines = trace_bytes.count(b"\n")
    trace_complete = (not tracker.partial and complete_lines == tracker.complete_lines
                      and (status != "runner_completed" or complete_lines == read_return(stdout_path).get("lineage_events"))
                      and (status != "runner_completed" or read_return(stdout_path).get("lineage_dropped") == 0))
    returned = None
    selected = None
    if status == "runner_completed":
        returned = read_return(stdout_path)
        traced = tracker.best
        if traced is None:
            raise RuntimeError(f"normal runner returned without any committed trace candidate ({arm})")
        compare_runner_return(returned, tracker.rows)
        exported = tracker.export_runner_return(returned)
        selected = exported["candidate"]
        validate_export_candidate(selected)
        min_score = min(float(row["training_mse"]) for row in tracker.rows.values())
        ties = sum(float(row["training_mse"]) == min_score for row in tracker.rows.values())
    else:
        if tracker.eligible_best is None:
            raise RuntimeError(f"budget stop produced no pre-cutoff durable candidate ({arm})")
        selected = {"schema": "genetik-training-candidate/2", "status": "best_observed_committed_prefix",
                    "run_id": f"{arm}-{kind}", "arm": arm, "training_sha256": fixture_sha,
                    **tracker.eligible_best["candidate"]}
        validate_export_candidate(selected)
        ties = None
    receipt = {"schema": "export-repair-qualification-receipt/1", "arm": arm, "case": kind,
        "status": status, "exit_code": proc.returncode, "fixture_sha256": fixture_sha,
        "fixture_rows": 512, "fixture_target": "sin(x0)+x1*x2-x3/(x4+6)" if hard else "0 on all-zero inputs",
        "hard_fixture_above_early_loss_threshold": (selected["training_mse"] > 1e-24) if hard else None,
        "selected": selected, "runner_return": returned, "tie_count_at_minimum": ties,
        "trace_complete": trace_complete, "trace_partial_bytes": len(tracker.partial),
        "trace_lines": complete_lines, "runner_lineage_events": returned.get("lineage_events") if returned else None,
        "candidate_acknowledgements": tracker.acknowledgements,
        "runner_return_acknowledgement": (exported["ack"] if status == "runner_completed" else None),
        "cutoff_clock": {"clock": "CLOCK_MONOTONIC", "boot_id": tracker.acknowledgements[0]["clock"]["boot_id"] if tracker.acknowledgements else "unknown"},
        "cutoff_monotonic_ns": cutoff_ns, "worker_cpu_seconds": runner_cpu,
        "supervisor_cpu_seconds": time.process_time() - supervisor_cpu_start,
        "elapsed_seconds": time.monotonic() - started, "worker_cpu_cap_seconds": WORKER_CPU_CAP,
        "worker_wall_cap_seconds": WORKER_WALL_CAP, "handoff_reserve_seconds": HANDOFF_RESERVE,
        "trace_sha256": sha(trace_bytes), "trace_bytes": len(trace_bytes),
        "runner_stdout_sha256": sha(stdout_path.read_bytes())}
    receipt_path = output / "qualification.json"
    atomic_json(receipt_path, receipt)
    if hard and (status != "worker_cpu_handoff" or selected["training_mse"] <= 1e-24):
        raise RuntimeError(f"hard budget-exhaustion fixture did not exercise the intended stop: {receipt}")
    if not hard and (status != "runner_completed" or not trace_complete or ties < 2):
        raise RuntimeError(f"normal-return/tie qualification failed: {receipt}")
    return receipt


def main() -> None:
    arm, output_root = sys.argv[1:]
    if arm not in {"baseline", "subtree-donor"}:
        raise SystemExit("arm must be baseline or subtree-donor")
    root = pathlib.Path(output_root)
    root.mkdir(parents=True, exist_ok=False)
    with __import__("tempfile").TemporaryDirectory(prefix="export-repair-runner-") as temp:
        runner = pathlib.Path(temp) / "campaign_runner"
        extract_runner(runner)
        normal = run_case(runner, root, arm, hard=False)
        hard = run_case(runner, root, arm, hard=True)
    summary = {"schema": "export-repair-qualification/1", "arm": arm,
               "normal_return": normal, "budget_exhaustion": hard,
               "reserved_gate_cpu_seconds": 13, "reserved_gate_wall_seconds": 14,
               "worker_handoff_reserve_seconds": HANDOFF_RESERVE,
               "normal_return_matches_runner": normal["selected"] == {
                   "schema": "genetik-training-candidate/2", "status": "runner_returned",
                   "run_id": normal["selected"]["run_id"], "arm": arm,
                   "training_sha256": normal["selected"]["training_sha256"],
                   "candidate_id": normal["runner_return"]["candidate_id"],
                   "generation": None, "expression": normal["runner_return"]["expression"],
                   "nodes": normal["runner_return"]["nodes"],
                   "training_mse": normal["runner_return"]["training_mse"],
                   "selection_rule": "runner's normal training-selected returned candidate"}}
    atomic_json(root / "RESULTS.json", summary)
    print(json.dumps({"arm": arm, "status": "passed", "normal_return": normal["selected"],
                      "normal_ties": normal["tie_count_at_minimum"],
                      "normal_ack": normal["runner_return_acknowledgement"],
                      "budget_stop": hard["status"], "hard_mse": hard["selected"]["training_mse"]}, sort_keys=True))


if __name__ == "__main__":
    main()
