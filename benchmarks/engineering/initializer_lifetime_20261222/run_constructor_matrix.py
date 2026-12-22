#!/usr/bin/env python3
"""Measure the provider's feature/workspace path using the same fixed datasets."""
import argparse
import csv
import os
import time
from pathlib import Path

WORKLOADS = ["linear", "polynomial3", "rational", "trig_interaction",
             "nested3", "log_radical", "exp_product3", "feynman5"]
SEEDS = [2026127101, 2026127102, 2026127201, 2026127202, 2026127203]


def run(binary, args, output):
    start = time.monotonic()
    pid = os.fork()
    if pid == 0:
        fd = os.open(output, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o644)
        os.dup2(fd, 1)
        os.dup2(fd, 2)
        os.close(fd)
        os.execv(binary, [binary, *args])
    waited, status, usage = os.wait4(pid, 0)
    if waited != pid:
        raise RuntimeError("wait4 returned an unexpected child")
    return os.waitstatus_to_exitcode(status), usage.ru_utime + usage.ru_stime, time.monotonic() - start, usage.ru_maxrss


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline_binary")
    parser.add_argument("candidate_binary")
    parser.add_argument("--output", type=Path, required=True)
    ns = parser.parse_args()
    ns.output.mkdir(parents=True, exist_ok=True)
    raw_dir = ns.output / "constructor-raw"
    raw_dir.mkdir(exist_ok=True)
    variants = [("released", ns.baseline_binary), ("lifetime", ns.candidate_binary)]
    rows = len(WORKLOADS) * len(SEEDS) * len(variants)
    with (ns.output / "constructor-runs.tsv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["variant", "workload", "dataset_seed", "exit_code", "process_cpu_s",
                         "elapsed_s", "peak_rss_kib", "raw_output"])
        index = 0
        for wi, workload in enumerate(WORKLOADS):
            for seed in SEEDS:
                order = variants if (wi + seed) % 2 == 0 else list(reversed(variants))
                for variant, binary in order:
                    name = f"{variant}-{workload}-{seed}.txt"
                    path = raw_dir / name
                    code, cpu, elapsed, rss = run(binary, [str(wi), str(seed)], str(path))
                    writer.writerow([variant, workload, seed, code, f"{cpu:.9f}",
                                     f"{elapsed:.9f}", rss, name])
                    f.flush()
                    index += 1
                    print(f"{index}/{rows} {variant} {workload} {seed}: exit={code}, "
                          f"cpu={cpu:.3f}s, rss={rss} KiB", flush=True)
                    if code != 0:
                        raise RuntimeError(f"constructor diagnostic failed: {path}")


if __name__ == "__main__":
    main()
