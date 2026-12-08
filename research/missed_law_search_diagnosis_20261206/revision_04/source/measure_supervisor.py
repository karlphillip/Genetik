#!/usr/bin/env python3
"""Corrected disposable reproduction; each invocation owns a fresh external directory."""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
STUDY = ROOT / "research/missed_law_search_diagnosis_20261206"
ADAPTER = Path("/home/karlphillip/workspaces/Genetik-missed-law-search-diagnosis-20261206/out/missed-law-search-diagnosis-20261206/search_adapter-qualified-r02")
sys.path.insert(0, str(ROOT))
from scripts.bounded_process import run_bounded_process


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2,
                               default=lambda x: x.decode("utf-8", "replace") if isinstance(x, bytes) else str(x)) + "\n")


def require_external_output_root(path):
    path = Path(path).resolve()
    try:
        path.relative_to(STUDY.resolve())
    except ValueError:
        return path
    raise ValueError(f"measurement output must be outside archived evidence: {path}")


def new_invocation_dir(output_root, tag):
    """Never reuse a run directory; prior outputs remain available for inspection."""
    base = require_external_output_root(output_root)
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f"{tag}-", dir=base))


def invocation_outputs(run_root):
    """Count only outputs whose paths are inside this invocation's fresh directory."""
    root = Path(run_root).resolve()
    capture = root / "capture"
    output = root / "candidate-output.json"

    def rows(path):
        path = path.resolve()
        if not path.is_relative_to(root):
            raise ValueError("capture output escaped invocation directory")
        return len(path.read_text().splitlines()) if path.is_file() else 0

    if not output.resolve().is_relative_to(root):
        raise ValueError("candidate output escaped invocation directory")
    result = {"candidate_output_exists": output.is_file(),
              "trace_rows": rows(capture / "trace.jsonl"),
              "snapshot_rows": rows(capture / "snapshots.jsonl")}
    if output.is_file():
        result["candidate_output_sha256"] = sha(output)
    return result


def make_fixture(output_root):
    root = new_invocation_dir(output_root, "fixture")
    training = root / "synthetic-five-input-512.csv"
    with training.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([*(f"x{i}" for i in range(5)), "y"])
        for i in range(512):
            x = [1.0 + ((i * (j + 5) + 17 * j) % 512) / 128.0 for j in range(5)]
            y = x[4] * x[0] * x[1] * (1 / x[3] - 1 / x[2]) + x[0] * (x[1] + x[2] * x[3] * math.sin(x[4]))
            w.writerow([*x, y])
    return root, training


def bounded_target(output_root, tag, supervisor_cpu, training):
    root = new_invocation_dir(output_root, tag)
    capture = root / "capture"
    capture.mkdir()
    run_id = "synthetic-supervisor-identical-fixture"
    manifest = root / "runner-manifest.json"
    config = {"mode": "campaign", "runs": [{"run_id": run_id, "control_id": "synthetic",
        "method": "ordinary_lm_trace", "seed": 202612061, "training_artifact": "synthetic-training",
        "training_path": str(training.resolve()), "training_sha256": sha(training),
        "capture": {"trace_path": str((capture / "trace.jsonl").resolve()),
                    "snapshot_path": str((capture / "snapshots.jsonl").resolve())}}]}
    write_json(manifest, config)
    output = root / "candidate-output.json"
    work = root / "bounded-stage-work"
    env = os.environ.copy()
    env["GENETIK_SEARCH_ADAPTER"] = str(ADAPTER)
    command = [sys.executable, "-B", str(STUDY / "revision_02/source/bounded_stage.py"),
               "runner", "--manifest", str(manifest), "--output", str(output), "--workdir", str(work)]
    limits = {"max_cpu_seconds": 117, "max_wall_seconds": 117, "supervisor_cpu_seconds": supervisor_cpu,
              "max_address_space_bytes": 536870912, "max_stdin_bytes": 65536,
              "max_output_bytes": 16777216, "max_file_bytes": 1073741824}
    start = time.monotonic()
    result = run_bounded_process(command, b"", env, ROOT, limits)
    result["outer_wall_seconds"] = time.monotonic() - start
    result["supervisor_cpu_limit_seconds"] = supervisor_cpu
    result.update(invocation_outputs(root))
    write_json(root / "bounded-result.json", result)
    result["invocation_directory"] = str(root)
    return result


def limit_control(output_root, tag, cpu_limit, wall_limit):
    root = new_invocation_dir(output_root, tag)
    busy = root / "busy.py"
    busy.write_text("import time\nend=time.monotonic()+15\nx=1\nwhile time.monotonic()<end: x=(x*1664525+1013904223)&0xffffffff\n")
    env = os.environ.copy()
    limits = {"max_cpu_seconds": cpu_limit, "max_wall_seconds": wall_limit, "supervisor_cpu_seconds": 8,
              "max_address_space_bytes": 536870912, "max_stdin_bytes": 65536,
              "max_output_bytes": 1048576, "max_file_bytes": 1048576}
    start = time.monotonic()
    result = run_bounded_process([sys.executable, "-B", str(busy)], b"", env, root, limits)
    result["outer_wall_seconds"] = time.monotonic() - start
    result["limits_under_test"] = {"target_cpu_seconds": cpu_limit, "target_wall_seconds": wall_limit}
    write_json(root / "bounded-result.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=Path(tempfile.gettempdir()) / "genetik-supervisor-reproduction")
    args = parser.parse_args(argv)
    output_root = require_external_output_root(args.output_root)
    if not ADAPTER.is_file():
        raise SystemExit(f"qualified adapter missing: {ADAPTER}")
    _, training = make_fixture(output_root)
    report = {"fixture": {"training_rows": 512, "five_inputs": True, "sha256": sha(training),
              "adapter_sha256": sha(ADAPTER), "identical_seed": 202612061,
              "process_layout": "bounded_process isolated worker -> bounded_stage runner -> qualified adapter; adapter writes trace and fsynced generation snapshots",
              "affinity": "CPU 0, inherited from the live continuation environment",
              "adapter_graceful_stop_seconds": 110}}
    report["before_supervisor_cpu_3s"] = bounded_target(output_root, "before-supervisor-3s", 3, training)
    report["after_supervisor_cpu_8s"] = bounded_target(output_root, "after-supervisor-8s", 8, training)
    report["target_cpu_limit_control"] = limit_control(output_root, "target-cpu-limit", 1, 10)
    report["target_wall_limit_control"] = limit_control(output_root, "target-wall-limit", 10, 1)
    report_path = new_invocation_dir(output_root, "report") / "measurements.json"
    write_json(report_path, report)
    print(json.dumps({"report": str(report_path), **{k: v.get("status") for k, v in report.items() if isinstance(v, dict)}}, sort_keys=True))


if __name__ == "__main__":
    main()
