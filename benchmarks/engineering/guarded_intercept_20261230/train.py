"""Run the frozen alternating N/P training cohort; never receives targets or assessment rows."""

import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode() + b"\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def child_limit():
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def run(binary, arm, seed, training):
    before_cpu, before_wall = child_cpu(), time.monotonic()
    process = subprocess.run(
        [str(binary), arm, str(seed)], input=training, capture_output=True,
        timeout=10, preexec_fn=child_limit, check=False
    )
    after_cpu = child_cpu()
    after_rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    native_peak_rss = None
    for line in process.stdout.decode("ascii", errors="strict").splitlines():
        fields = line.split("\t")
        if fields[0] == "peakrss_kib" and len(fields) == 2:
            native_peak_rss = int(fields[1])
    return {
        "returncode": process.returncode,
        "cpu_seconds": after_cpu - before_cpu,
        "elapsed_seconds": time.monotonic() - before_wall,
        "parent_children_ru_maxrss_kib_so_far": after_rss,
        "native_peak_rss_kib": native_peak_rss,
        "raw": process.stdout.decode("ascii", errors="strict"),
        "stderr": process.stderr.decode("utf-8", errors="replace"),
    }


def main():
    if len(sys.argv) != 5:
        raise SystemExit("screen_n screen_p training_dir output.jsonl required")
    binary_n, binary_p, training_dir, output_path = map(Path, sys.argv[1:])
    schedule = json.loads((HERE / "schedule.json").read_text())
    training_dir.mkdir(exist_ok=True)
    rows = json.loads((training_dir / "manifest.json").read_text())
    row_by_case = {int(item["case"]): item for item in rows}
    expected_cases = [item["case"] for item in schedule["training_only_schedule"]]
    if [int(item["case"]) for item in rows] != expected_cases:
        raise SystemExit("training manifest does not equal the frozen schedule")
    for binary in (binary_n, binary_p):
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise SystemExit(f"missing executable {binary}")
    if output_path.exists():
        raise SystemExit("refusing to overwrite training result")
    start_wall, start_cpu = time.monotonic(), time.process_time() + child_cpu()
    with output_path.open("xb") as output:
        for index, item in enumerate(schedule["training_only_schedule"]):
            if time.monotonic() - start_wall >= 880 or time.process_time() + child_cpu() - start_cpu >= 580:
                raise SystemExit("prospective worker reserve reached; partial output preserved")
            row = row_by_case[item["case"]]
            input_bytes = (training_dir / row["path"]).read_bytes()
            if digest(input_bytes) != item["train_sha256"]:
                raise SystemExit(f"training artifact changed at {item['case']}")
            arms = ["N", "P"] if index % 2 == 0 else ["P", "N"]
            record = {
                "case": item["case"],
                "group": item["group"],
                "name": item["name"],
                "grid": item["grid"],
                "train_sha256": item["train_sha256"],
                "order": arms,
                "runs": {},
            }
            for arm in arms:
                try:
                    result = run(binary_n if arm == "N" else binary_p,
                                 arm, schedule["training_only_schedule"][index]["seed"], input_bytes)
                    result["binary_sha256"] = digest((binary_n if arm == "N" else binary_p).read_bytes())
                    if result["returncode"] != 0:
                        result["failure"] = "nonzero_exit"
                    if result["cpu_seconds"] <= 0 or result["cpu_seconds"] > 3 or result["elapsed_seconds"] > 10:
                        result["failure"] = "child_resource_bound"
                    record["runs"][arm] = result
                except subprocess.TimeoutExpired as error:
                    record["runs"][arm] = {
                        "failure": "timeout", "cpu_seconds": None,
                        "elapsed_seconds": time.monotonic() - start_wall,
                        "stderr": str(error), "raw": "",
                    }
            output.write(encoded(record))
            output.flush()
            if (index + 1) % 16 == 0:
                print(f"completed {index + 1}/241 paired datasets", flush=True)
    elapsed = time.monotonic() - start_wall
    cpu = time.process_time() + child_cpu() - start_cpu
    meta = {
        "complete": True,
        "cases": len(expected_cases),
        "cpu_seconds": cpu,
        "elapsed_seconds": elapsed,
        "parent_children_ru_maxrss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "output_sha256": digest(output_path.read_bytes()),
        "arm64": platform.machine(),
        "python": platform.python_version(),
        "binaries": {"N": digest(binary_n.read_bytes()), "P": digest(binary_p.read_bytes())},
        "schedule_sha256": digest((HERE / "schedule.json").read_bytes()),
        "limits": {"per_child_cpu_seconds": 3, "per_child_elapsed_seconds": 10,
                   "per_child_address_space_bytes": 512 * 1024**2,
                   "whole_worker_cpu_seconds": 600, "whole_worker_elapsed_seconds": 900},
    }
    Path(str(output_path) + ".meta.json").write_bytes(encoded(meta))
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
