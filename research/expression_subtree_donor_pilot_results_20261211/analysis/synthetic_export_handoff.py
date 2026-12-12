#!/usr/bin/env python3
"""Exercise durable training-best export during a bounded synthetic run."""
from __future__ import annotations

import argparse
import ast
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
import tarfile
import tempfile
import time

BASE = pathlib.Path(__file__).resolve().parents[1]
RUNNER_TAR = BASE / "evidence/runtime/campaign_runner.tar"
RUNNER_SHA = "4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03"
WORKER_CPU_CAP = 8.0
OUTER_WALL_CAP = 14.0
HANDOFF_RESERVE = 3.0
SUPERVISOR_STOP_CPU = WORKER_CPU_CAP - 0.5


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_atomic(path: pathlib.Path, obj) -> str:
    payload = (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    temp = path.with_name(path.name + ".tmp")
    with temp.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    parent = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    return sha(payload)


def fixture(path: pathlib.Path):
    multipliers = (1, 73, 137, 211, 313)
    offsets = (0, 29, 71, 113, 197)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["x0", "x1", "x2", "x3", "x4", "y"])
        for i in range(512):
            x = [1 + ((i * p + o) % 512) / 128 for p, o in zip(multipliers, offsets)]
            y = math.sin(x[0]) + x[1] * x[2] - x[3] / (x[4] + 6.0)
            w.writerow([*(format(v, ".17g") for v in x), format(y, ".17g")])
    return sha(path.read_bytes())


def node_count(text: str) -> int:
    root = ast.parse(text, mode="eval").body
    def count(n):
        if isinstance(n, (ast.Name, ast.Constant)):
            return 1
        if isinstance(n, ast.UnaryOp):
            return count(n.operand)
        if isinstance(n, ast.BinOp):
            return 1 + count(n.left) + count(n.right)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sin":
            return 1 + sum(count(a) for a in n.args)
        raise ValueError(f"unsupported runner expression AST: {type(n).__name__}")
    return count(root)


class LiveBestExporter:
    def __init__(self, trace: pathlib.Path, output: pathlib.Path, run_id: str, arm: str, input_sha: str):
        self.trace, self.output, self.run_id, self.arm, self.input_sha = trace, output, run_id, arm, input_sha
        self.offset = 0
        self.partial = b""
        self.rows = {}
        self.best_key = None
        self.ack = None
        self.ack_sha = None

    def poll(self, started):
        if not self.trace.exists():
            return
        with self.trace.open("rb") as f:
            f.seek(self.offset)
            new = f.read()
            self.offset += len(new)
        data = self.partial + new
        lines = data.split(b"\n")
        self.partial = lines.pop()
        improved = False
        for line in lines:
            if not line:
                continue
            row = json.loads(line)
            if row.get("stage") != "committed" or row.get("fitness_state") != "valid":
                continue
            score = row.get("training_mse")
            if not isinstance(score, (int, float)) or not math.isfinite(score):
                continue
            row["node_count_for_selection"] = node_count(row["expression"])
            self.rows[str(row["candidate_id"])] = row
            key = (float(score), row["node_count_for_selection"], row["expression"])
            if self.best_key is None or key < self.best_key:
                self.best_key = key
                improved = True
        if improved:
            best = min(self.rows.values(), key=lambda r: (float(r["training_mse"]),
                        r["node_count_for_selection"], r["expression"]))
            payload = {"schema": "genetik-bounded-training-winner/1", "status": "bounded_prefix_selected",
                "run_id": self.run_id, "task": "synthetic-export-handoff", "arm": self.arm,
                "seed": 43112026, "training_sha256": self.input_sha,
                "candidate_id": best["candidate_id"], "generation": best["generation"],
                "expression": best["expression"], "training_mse": best["training_mse"],
                "nodes": best["node_count_for_selection"],
                "normal_selection_rule": "best among committed populations; MSE, then node count, then expression text, matching RegressionOrdering",
                "selected_only_from_committed_scored_candidates": True,
                "trace_prefix_bytes": self.offset - len(self.partial),
                "trace_prefix_sha256": sha(self.trace.read_bytes()[:self.offset-len(self.partial)]),
                "durable_ack_elapsed_seconds": time.monotonic() - started}
            self.ack_sha = write_atomic(self.output, payload)
            self.ack = payload["durable_ack_elapsed_seconds"]


def child_setup(allowed_cpu):
    os.sched_setaffinity(0, {allowed_cpu})
    resource.setrlimit(resource.RLIMIT_CPU, (int(WORKER_CPU_CAP), int(WORKER_CPU_CAP) + 1))


def child_cpu_now(pid):
    stat = pathlib.Path(f"/proc/{pid}/stat").read_text()
    fields = stat[stat.rfind(")") + 2:].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def run_one(runner: pathlib.Path, data: pathlib.Path, input_sha: str, root: pathlib.Path, arm: str):
    run_id = f"synthetic-{arm}"
    out = root / run_id
    out.mkdir()
    trace = out / "lineage.jsonl"
    exported = out / "candidate.json"
    stdout = (out / "stdout.bin").open("wb")
    stderr = (out / "stderr.bin").open("wb")
    cpus = sorted(os.sched_getaffinity(0))
    start, cpu_start = time.monotonic(), time.process_time()
    child_cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    proc = subprocess.Popen([str(runner), str(data), "43112026", "1" if arm == "subtree-donor" else "0", str(trace)],
        cwd=root, stdout=stdout, stderr=stderr, preexec_fn=lambda: child_setup(cpus[0]))
    exporter = LiveBestExporter(trace, exported, run_id, arm, input_sha)
    status = "outer_timeout"
    while True:
        exporter.poll(start)
        rc = proc.poll()
        elapsed = time.monotonic() - start
        if rc is not None:
            status = "worker_cpu_limit" if rc == -signal.SIGXCPU else ("completed" if rc == 0 else f"worker_exit_{rc}")
            break
        if child_cpu_now(proc.pid) >= SUPERVISOR_STOP_CPU:
            # Stop the worker just inside its CPU ceiling to leave a controlled
            # interval for the final fsync and receipt under the outer deadline.
            proc.send_signal(signal.SIGTERM)
            status = "worker_cpu_limit"
            try: proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
            break
        if elapsed >= OUTER_WALL_CAP - HANDOFF_RESERVE:
            # End search at the reserved handoff boundary; preserve current best.
            proc.send_signal(signal.SIGTERM)
            status = "bounded_worker_stop"
            try: proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
            break
        time.sleep(0.01)
    # The final reservation is for draining the last complete trace record and
    # syncing its candidate export, not for additional search work.
    exporter.poll(start)
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=1)
    stdout.close(); stderr.close()
    child_cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    worker_cpu = ((child_cpu_after.ru_utime + child_cpu_after.ru_stime) -
                  (child_cpu_before.ru_utime + child_cpu_before.ru_stime))
    receipt = {"schema": "synthetic-export-handoff-receipt/1", "run_id": run_id, "arm": arm,
        "status": status, "exit_code": proc.returncode, "worker_cpu_seconds": worker_cpu,
        "supervisor_cpu_seconds": time.process_time() - cpu_start,
        "elapsed_seconds": time.monotonic() - start, "outer_wall_cap_seconds": OUTER_WALL_CAP,
        "worker_cpu_cap_seconds": WORKER_CPU_CAP, "handoff_reserve_seconds": HANDOFF_RESERVE,
        "supervisor_stop_at_worker_cpu_seconds": SUPERVISOR_STOP_CPU,
        "candidate_available": exported.is_file(), "candidate_sha256": sha(exported.read_bytes()) if exported.is_file() else None,
        "durable_ack_elapsed_seconds": exporter.ack, "durable_ack_before_outer_cutoff": bool(exporter.ack is not None and exporter.ack < OUTER_WALL_CAP),
        "selected_training_mse": json.loads(exported.read_text())["training_mse"] if exported.is_file() else None,
        "scored_committed_candidate_count": len(exporter.rows), "trace_bytes": trace.stat().st_size if trace.exists() else 0,
        "trace_sha256": sha(trace.read_bytes()) if trace.exists() else None}
    write_atomic(out / "receipt.json", receipt)
    if status != "worker_cpu_limit" or not receipt["candidate_available"] or not receipt["durable_ack_before_outer_cutoff"]:
        raise RuntimeError(f"winner handoff failed for {run_id}: {receipt}")
    if receipt["selected_training_mse"] <= 1e-24:
        raise RuntimeError(f"synthetic target reached the early-loss threshold before budget exhaustion: {receipt}")
    candidate = json.loads(exported.read_text())
    assert str(candidate["candidate_id"]) in exporter.rows
    assert candidate["selected_only_from_committed_scored_candidates"]
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=pathlib.Path,
        default=BASE / "evidence/qualification/export-handoff-r02")
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    csv_path = args.output_dir / "synthetic-training.csv"
    input_sha = fixture(csv_path)
    with tempfile.TemporaryDirectory(prefix="subtree-pilot-runner-") as temp:
        runner = pathlib.Path(temp) / "campaign_runner"
        with tarfile.open(RUNNER_TAR, "r") as archive:
            member = archive.extractfile("campaign_runner")
            assert member
            runner.write_bytes(member.read())
        runner.chmod(0o755)
        if sha(runner.read_bytes()) != RUNNER_SHA:
            raise RuntimeError("archived runner hash mismatch")
        receipts = [run_one(runner, csv_path, input_sha, args.output_dir, arm) for arm in ("baseline", "subtree-donor")]
    summary = {"schema": "synthetic-export-handoff-qualification/1",
        "purpose": "synthetic-only qualification; no target data or live ledger writes",
        "runner_sha256": RUNNER_SHA, "training_fixture_sha256": input_sha,
        "fixture_rows": 512, "target": "sin(x0)+x1*x2-x3/(x4+6)",
        "target_rows_are_above_early_loss_threshold": True,
        "early_loss_threshold": 1e-24,
        "selection_rule": "best among committed populations; MSE, then node count, then expression text",
        "worker_cpu_cap_seconds_each": WORKER_CPU_CAP,
        "supervisor_stops_worker_at_cpu_seconds_each": SUPERVISOR_STOP_CPU,
        "outer_startup_inclusive_wall_cap_seconds_each": OUTER_WALL_CAP,
        "handoff_and_cleanup_reservation_seconds_each": HANDOFF_RESERVE,
        "worker_termination_reservation_seconds_each": 1.0,
        "search_handoff_reserved_work_seconds_each": 2.0,
        "supervisor_cpu_reservation_seconds_each": 8.0,
        "receipts": receipts, "both_arms_exported_before_outer_cutoff": all(r["candidate_available"] and r["durable_ack_before_outer_cutoff"] for r in receipts)}
    write_atomic(args.output_dir / "RESULTS.json", summary)
    print(json.dumps({"qualification": "passed", "arms": 2, "input_sha256": input_sha,
                      "worker_cpu_seconds": [r["worker_cpu_seconds"] for r in receipts],
                      "elapsed_seconds": [r["elapsed_seconds"] for r in receipts],
                      "candidate_sha256": [r["candidate_sha256"] for r in receipts]}, sort_keys=True))


if __name__ == "__main__":
    main()
