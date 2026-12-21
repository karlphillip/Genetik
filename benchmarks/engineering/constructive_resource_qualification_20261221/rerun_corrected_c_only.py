#!/usr/bin/env python3
"""Replays only constructive arm C after PR #140's resource-bound correction.

The original confirmation archive is read-only and remains untouched. This
uses the frozen V2 datasets, seeds, compiler-built driver, and CPU target.
"""
import csv
import os
import pathlib
import resource
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(os.environ.get(
    "GENETIK_QUAL_OUTPUT", str(ROOT / "results" / "corrected_c_public_replay.tsv")))
BIN = pathlib.Path(os.environ.get("GENETIK_CORRECTED_BINARY", "/tmp/pr140_candidate_final"))
COUNTS = {0: 40, 4: 30, 2: 20, 3: 20, 7: 20, 1: 20, 6: 10, 5: 10}
NAMES = {0: "mixed", 1: "nested", 2: "polynomial", 3: "transcendental",
         4: "logradical", 5: "feynman5", 6: "nonlinear_product", 7: "fitted_compound"}


def run_one(workload, dataset_seed, search_seed, initializer_seed):
    command = [str(BIN), "run", str(workload), "C", "10.0", str(dataset_seed), "6",
               "0.338818", str(search_seed), str(initializer_seed)]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    peak = 0
    while process.poll() is None:
        try:
            with open(f"/proc/{process.pid}/status", encoding="ascii") as status:
                for line in status:
                    if line.startswith("VmRSS:"):
                        peak = max(peak, int(line.split()[1]) * 1024)
                        break
        except FileNotFoundError:
            pass
        if time.monotonic() - start > 90:
            process.kill()
            stdout, stderr = process.communicate()
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            return "", peak, time.monotonic() - start, \
                (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime), \
                f"90-second supervisor timeout: {stderr}\n{stdout}"
        time.sleep(0.005)
    stdout, stderr = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    elapsed = time.monotonic() - start
    cpu = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)
    rows = [line for line in stdout.splitlines() if line.strip()]
    if process.returncode or len(rows) != 1:
        return "", peak, elapsed, cpu, f"exit={process.returncode}: {stderr}\n{stdout}"
    return rows[0], peak, elapsed, cpu, "-"


def main():
    if not BIN.is_file():
        raise SystemExit(f"candidate driver not found: {BIN}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["workload_index", "workload", "dataset_index", "dataset_seed", "search_seed",
              "initializer_seed", "arm", "sampled_peak_rss_bytes", "outer_elapsed_seconds",
              "child_process_cpu_seconds", "result_row", "error"]
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for workload, count in COUNTS.items():
            for dataset_index in range(count):
                dataset_seed = 142_000_001 + workload * 10_000 + dataset_index
                search_seed = 1_720_000_001 + workload * 10_000 + dataset_index * 37
                initializer_seed = 2_920_000_001 + workload * 10_000 + dataset_index * 101
                row, peak, elapsed, cpu, error = run_one(
                    workload, dataset_seed, search_seed, initializer_seed)
                writer.writerow({"workload_index": workload, "workload": NAMES[workload],
                                 "dataset_index": dataset_index, "dataset_seed": dataset_seed,
                                 "search_seed": search_seed, "initializer_seed": initializer_seed,
                                 "arm": "C", "sampled_peak_rss_bytes": peak,
                                 "outer_elapsed_seconds": f"{elapsed:.9f}",
                                 "child_process_cpu_seconds": f"{cpu:.9f}",
                                 "result_row": row, "error": error})
                stream.flush()
                print(NAMES[workload], dataset_index, "FAIL" if error != "-" else "ok",
                      f"cpu={cpu:.3f}s rss={peak}", error[:120], flush=True)


if __name__ == "__main__":
    main()
