#!/usr/bin/env python3
"""Run paired strict-FP public symbolicRegression() checks serially."""
import argparse
import csv
import os
import time
from pathlib import Path

WORKLOADS = ["linear", "polynomial3", "rational", "trig_interaction",
             "nested3", "log_radical", "exp_product3", "feynman5"]
SEEDS = [2026127201, 2026127202, 2026127203]
BUDGETS = [3, 10]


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
    elapsed = time.monotonic() - start
    exit_code = os.waitstatus_to_exitcode(status)
    return exit_code, usage.ru_utime + usage.ru_stime, elapsed, usage.ru_maxrss


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline_driver")
    parser.add_argument("candidate_driver")
    parser.add_argument("--output", type=Path, required=True)
    ns = parser.parse_args()
    ns.output.mkdir(parents=True, exist_ok=True)
    raw_dir = ns.output / "raw"
    raw_dir.mkdir(exist_ok=True)
    variants = [
        ("ordinary_refinement", ns.baseline_driver, "B"),
        ("released_constructor", ns.baseline_driver, "C"),
        ("lifetime_candidate", ns.candidate_driver, "C"),
    ]
    total = len(WORKLOADS) * len(SEEDS) * len(BUDGETS) * len(variants)
    with (ns.output / "executions.tsv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["variant", "workload", "budget_cpu_s", "dataset_seed", "exit_code",
                         "process_cpu_s", "elapsed_s", "peak_rss_kib", "raw_output"])
        index = 0
        for wi, workload in enumerate(WORKLOADS):
            for seed in SEEDS:
                for budget in BUDGETS:
                    order = variants if (wi + seed + budget) % 2 == 0 else list(reversed(variants))
                    for variant, binary, arm in order:
                        identity = f"{variant}-{workload}-{budget}-{seed}"
                        raw = raw_dir / f"{identity}.tsv"
                        code, cpu, elapsed, peak_rss = run(
                            binary, [str(wi), arm, str(budget), str(seed)], str(raw))
                        writer.writerow([variant, workload, budget, seed, code,
                                         f"{cpu:.9f}", f"{elapsed:.9f}", peak_rss, raw.name])
                        f.flush()
                        index += 1
                        print(f"{index}/{total} {identity} exit={code} cpu={cpu:.3f}s ",
                              f"rss={peak_rss} KiB", flush=True)
                        if code != 0:
                            raise RuntimeError(f"driver failed for {identity} (exit {code})")
    print(f"completed {total} public API runs", flush=True)


if __name__ == "__main__":
    main()
