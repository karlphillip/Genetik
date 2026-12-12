#!/usr/bin/env python3
"""One frozen target search with deadline-aware durable candidate export."""
from __future__ import annotations
import hashlib
import json
import os
import pathlib
import signal
import subprocess
import sys
import time

from export_handoff import DurableBestExporter, compare_runner_return, sha

ROOT = pathlib.Path(os.environ.get("GENETIK_CAMPAIGN_ROOT", pathlib.Path(__file__).resolve().parents[1]))
STUDY = json.loads((ROOT / "study.json").read_text())
INNER_RUNNER_CPU_SECONDS = 104.0
OUTER_WORKER_CPU_SECONDS = 109.0
OUTER_WORKER_WALL_SECONDS = 117.0
HANDOFF_WALL_RESERVE_SECONDS = 0.6
POLL_SECONDS = 0.01


def atomic_json(path: pathlib.Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    temporary = path.with_name(path.name + f".{os.getpid()}.{time.monotonic_ns()}.tmp")
    with temporary.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def child_cpu_seconds(pid: int) -> float:
    try:
        text = pathlib.Path(f"/proc/{pid}/stat").read_text()
        fields = text[text.rfind(")") + 2:].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return 0.0


def read_return(path: pathlib.Path) -> dict | None:
    lines = [line for line in path.read_text(errors="replace").splitlines() if line.strip()]
    if not lines:
        return None
    try:
        value = json.loads(lines[-1])
    except json.JSONDecodeError:
        return None
    return value if value.get("status") == "completed" else None


def relative(path: pathlib.Path | None) -> str | None:
    return None if path is None else str(path.resolve().relative_to(ROOT.resolve()))


def run_capture(run_id: str) -> dict:
    spec = STUDY["runs"].get(run_id)
    if not spec or spec.get("kind") != "search":
        raise ValueError(f"not an authorized successor search run: {run_id}")
    run_dir = ROOT / "captures" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    observed = run_dir / "observed"
    observed.mkdir()
    trace = run_dir / "lineage.jsonl"
    stdout_path, stderr_path = run_dir / "runner.stdout", run_dir / "runner.stderr"
    cutoff_clock = "CLOCK_MONOTONIC"
    started_ns = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    cutoff_ns = started_ns + int((OUTER_WORKER_WALL_SECONDS - HANDOFF_WALL_RESERVE_SECONDS) * 1e9)
    args = [str(ROOT / "campaign_runner"), spec["training_path"], str(spec["seed"]),
            "1" if spec["arm"] == "subtree-donor" else "0", str(trace)]
    started = time.monotonic()
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        proc = subprocess.Popen(args, cwd=run_dir, stdout=stdout, stderr=stderr)
        tracker = DurableBestExporter(trace, observed, run_id, spec["arm"],
                                      spec["training_sha256"], started_ns, cutoff_ns)
        termination = "running"
        runner_finished_ns = None
        while True:
            tracker.observe()
            code = proc.poll()
            elapsed = time.monotonic() - started
            if code is not None:
                runner_finished_ns = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
                termination = "runner_completed" if code == 0 else f"runner_exit_{code}"
                break
            if child_cpu_seconds(proc.pid) >= INNER_RUNNER_CPU_SECONDS:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                termination = "runner_cpu_handoff"
                break
            if elapsed >= OUTER_WORKER_WALL_SECONDS - HANDOFF_WALL_RESERVE_SECONDS:
                proc.terminate()
                try:
                    proc.wait(timeout=0.4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                termination = "runner_wall_handoff"
                break
            time.sleep(POLL_SECONDS)
        if termination == "runner_completed" and time.clock_gettime_ns(time.CLOCK_MONOTONIC) <= cutoff_ns:
            tracker.observe()
    # A final read is allowed only before the same monotonic cutoff used by the ack records.
    if time.clock_gettime_ns(time.CLOCK_MONOTONIC) <= cutoff_ns:
        tracker.observe()
    returned = read_return(stdout_path) if termination == "runner_completed" else None
    trace_bytes = trace.read_bytes() if trace.exists() else b""
    newline_count = trace_bytes.count(b"\n")
    expected_events = returned.get("lineage_events") if returned else None
    dropped = returned.get("lineage_dropped") if returned else None
    trace_complete = bool(
        returned is not None and runner_finished_ns is not None and runner_finished_ns <= cutoff_ns
        and not tracker.partial and newline_count == tracker.complete_lines
        and expected_events == tracker.complete_lines and dropped == 0
    )
    returned_record = None
    returned_ack = None
    selected = None
    selected_ack = None
    selected_file = None
    export_type = "missing"
    returned_winner_available = False
    if returned is not None and trace_complete:
        compare_runner_return(returned, tracker.rows)
        exported = tracker.export_runner_return(returned)
        if exported["ack"]["eligible_by_cutoff"]:
            returned_record, returned_ack = exported["candidate"], exported["ack"]
            selected, selected_ack = returned_record, returned_ack
            selected_file = observed / exported["candidate_path"]
            export_type = "runner_returned"
            returned_winner_available = True
    if selected is None and tracker.eligible_best is not None:
        prefix = tracker.eligible_best
        selected = json.loads(prefix["path"].read_text())
        selected_ack = prefix["ack"]
        selected_file = prefix["path"]
        export_type = "best_observed_committed_prefix"
    selected_sha256 = sha(selected_file.read_bytes()) if selected_file is not None else None
    result = {
        "schema": "subtree-successor-search-result/1", "run_id": run_id,
        "task": spec["task"], "seed": spec["seed"], "arm": spec["arm"],
        "termination_status": termination, "process_returncode": proc.returncode,
        "runner_finished_monotonic_ns": runner_finished_ns,
        "worker_elapsed_seconds": time.monotonic() - started,
        "runner_cpu_cap_seconds": INNER_RUNNER_CPU_SECONDS,
        "outer_worker_cpu_cap_seconds": OUTER_WORKER_CPU_SECONDS,
        "outer_worker_wall_cap_seconds": OUTER_WORKER_WALL_SECONDS,
        "handoff_wall_reserve_seconds": HANDOFF_WALL_RESERVE_SECONDS,
        "trace_path": relative(trace), "trace_sha256": sha(trace_bytes),
        "trace_bytes": len(trace_bytes), "trace_complete_lines": tracker.complete_lines,
        "trace_partial_bytes": len(tracker.partial), "trace_complete": trace_complete,
        "trace_coverage": "complete" if trace_complete else "captured_committed_prefix_or_incomplete",
        "runner_lineage_events": expected_events, "runner_lineage_dropped": dropped,
        "returned_winner_available": returned_winner_available,
        "runner_return": ({k: returned.get(k) for k in ("candidate_id", "expression", "nodes", "training_mse")}
                          if returned else None),
        "runner_return_ack": returned_ack,
        "export_type": export_type, "candidate_available": selected is not None,
        "candidate_id": selected.get("candidate_id") if selected else None,
        "equation": selected.get("expression") if selected else None,
        "node_count": selected.get("nodes") if selected else None,
        "training_mse": selected.get("training_mse") if selected else None,
        "candidate_path": relative(selected_file), "candidate_sha256": selected_sha256,
        "cutoff_evidence": ({"clock": cutoff_clock,
                              "boot_id": tracker.acknowledgements[0]["clock"]["boot_id"] if tracker.acknowledgements else "unknown",
                              "cutoff_monotonic_ns": cutoff_ns,
                              "candidate_durable_monotonic_ns": selected_ack.get("candidate_durable_monotonic_ns"),
                              "acknowledgement_complete_monotonic_ns": selected_ack.get("acknowledgement_complete_monotonic_ns"),
                              "ack_candidate_sha256": selected_ack.get("candidate_sha256"),
                              "ack_run_id": selected_ack.get("run_id"),
                              "eligible_by_cutoff": selected_ack.get("eligible_by_cutoff")}
                             if selected_ack else None),
        "acknowledgement_count": len(tracker.acknowledgements),
        "acknowledgements": tracker.acknowledgements,
    }
    atomic_json(run_dir / "selection.json", result)
    print(json.dumps({"status": "candidate_selected" if selected else "missing",
                      "run_id": run_id, "export_type": export_type,
                      "candidate_id": result["candidate_id"],
                      "training_mse": result["training_mse"],
                      "trace_complete": trace_complete}, sort_keys=True))
    return result


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: successor_search_stage.py RUN_ID")
    run_capture(sys.argv[1])


if __name__ == "__main__":
    main()
