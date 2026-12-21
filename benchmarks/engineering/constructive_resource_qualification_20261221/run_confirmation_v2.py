#!/usr/bin/env python3
"""Frozen serial paired public-API confirmation; preserves every run record."""
import csv
import pathlib
import resource
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(__import__("os").environ.get("GENETIK_QUAL_OUTPUT", str(ROOT / "results" / "fresh_confirmation_10cpu_v2.tsv")))
OLD = pathlib.Path(__import__("os").environ.get("GENETIK_QUAL_OLD_BINARY", "/tmp/constructive_qual_old_v2"))
NEW = pathlib.Path(__import__("os").environ.get("GENETIK_QUAL_NEW_BINARY", "/tmp/constructive_qual_new_v2"))
COUNTS = {0: 40, 4: 30, 2: 20, 3: 20, 7: 20, 1: 20, 6: 10, 5: 10}
NAMES = {0: "mixed", 1: "nested", 2: "polynomial", 3: "transcendental",
         4: "logradical", 5: "feynman5", 6: "nonlinear_product", 7: "fitted_compound"}
BUDGET = "10.0"
FEATURE_NODES = "6"
CALIBRATION_CPU_PER_12000 = "0.338818"


def run_one(binary, workload, arm, dataset_seed, search_seed, initializer_seed):
    command = [str(binary), "run", str(workload), arm, BUDGET, str(dataset_seed),
               FEATURE_NODES, CALIBRATION_CPU_PER_12000, str(search_seed),
               str(initializer_seed)]
    before_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True)
    sampled_peak = 0
    start = time.monotonic()
    timeout_at = start + 90
    while process.poll() is None:
        try:
            with open(f"/proc/{process.pid}/status", encoding="ascii") as status:
                for line in status:
                    if line.startswith("VmRSS:"):
                        sampled_peak = max(sampled_peak, int(line.split()[1]) * 1024)
                        break
        except FileNotFoundError:
            pass
        if time.monotonic() >= timeout_at:
            process.kill()
            stdout, stderr = process.communicate()
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            return "", sampled_peak, time.monotonic() - start, \
                (after.ru_utime + after.ru_stime) - (before_child.ru_utime + before_child.ru_stime), \
                f"90-second supervisor timeout: {stderr}\n{stdout}"
        time.sleep(0.005)
    stdout, stderr = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = (after.ru_utime + after.ru_stime) - \
                (before_child.ru_utime + before_child.ru_stime)
    elapsed = time.monotonic() - start
    rows = [line for line in stdout.splitlines() if line.strip()]
    if process.returncode != 0:
        return "", sampled_peak, elapsed, child_cpu, f"exit={process.returncode}: {stderr}\n{stdout}"
    if len(rows) != 1:
        return "", sampled_peak, elapsed, child_cpu, f"expected one result row: {stdout}"
    return rows[0], sampled_peak, elapsed, child_cpu, ""


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["workload_index", "workload", "dataset_index", "dataset_seed", "search_seed",
              "initializer_seed", "arm", "sampled_peak_rss_bytes", "outer_elapsed_seconds",
              "child_process_cpu_seconds", "result_row", "error"]
    global_index = 0
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for workload, count in COUNTS.items():
            for dataset_index in range(count):
                dataset_seed = 142_000_001 + workload * 10_000 + dataset_index
                search_seed = 1_720_000_001 + workload * 10_000 + dataset_index * 37
                initializer_seed = 2_920_000_001 + workload * 10_000 + dataset_index * 101
                arms = [("A", NEW), ("B", OLD), ("C", NEW)]
                if global_index % 2:
                    arms.reverse()
                for arm, binary in arms:
                    row, peak, elapsed, cpu, error = run_one(
                        binary, workload, arm, dataset_seed, search_seed, initializer_seed)
                    writer.writerow({"workload_index": workload, "workload": NAMES[workload],
                                     "dataset_index": dataset_index, "dataset_seed": dataset_seed,
                                     "search_seed": search_seed, "initializer_seed": initializer_seed,
                                     "arm": arm, "sampled_peak_rss_bytes": peak,
                                     "outer_elapsed_seconds": f"{elapsed:.9f}",
                                     "child_process_cpu_seconds": f"{cpu:.9f}",
                                     "result_row": row, "error": error or "-"})
                    stream.flush()
                    print(NAMES[workload], dataset_index, arm,
                          "FAIL" if error else row.split("\t")[25:27],
                          "cpu", f"{cpu:.3f}", "rss", peak, error[:100], flush=True)
                global_index += 1


if __name__ == "__main__":
    main()
