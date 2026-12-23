#!/usr/bin/env python3
"""Run the frozen 210 searches with a hard per-child process CPU limit."""
import csv
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

if len(sys.argv) not in (3, 4):
    raise SystemExit("usage: run_screen.py PUBLIC_COMPARE OUTPUT_PREFIX [RUN_LIMIT]")
binary = str(Path(sys.argv[1]).resolve())
prefix = Path(sys.argv[2])
prefix.parent.mkdir(parents=True, exist_ok=True)
raw_path = prefix.with_suffix(".raw.tsv")
meta_path = prefix.with_suffix(".supervisor.tsv")
names = ["poly2", "lograd2", "poly3_sparse", "poly3_correlated", "nested3",
         "exp_product3", "rational3", "trig3", "feynman5", "sparsepoly8",
         "outclass3", "poly5_sparse", "poly3_cubic", "poly5_interactions"]
orders = (("B", "Q", "F"), ("Q", "F", "B"), ("F", "B", "Q"))
run_limit = int(sys.argv[3]) if len(sys.argv) == 4 else 210

def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))

seen = set()
if raw_path.exists():
    with raw_path.open(newline="", encoding="utf-8") as prior:
        for row in csv.DictReader(prior, delimiter="\t"):
            if row.get("workload_index"):
                seen.add((int(row["workload_index"]), int(row["replicate"]), row["arm"]))
with raw_path.open("a" if raw_path.exists() else "w", newline="", encoding="utf-8") as raw, \
     meta_path.open("a" if meta_path.exists() else "w", newline="", encoding="utf-8") as meta:
    out = csv.writer(raw, delimiter="\t", lineterminator="\n")
    info = csv.writer(meta, delimiter="\t", lineterminator="\n")
    if not seen:
        out.writerow(["workload_index", "replicate", "arm", "dataset_seed", "search_seed", "run_output"])
        info.writerow(["workload_index", "workload", "replicate", "arm", "dataset_seed", "search_seed",
                       "return_code", "signal", "child_process_cpu_seconds", "parent_elapsed_seconds",
                       "wall_timeout", "stderr"])
    completed = len(seen)
    for wi, name in enumerate(names):
        for replicate in range(5):
            dataset = 30300001 + 100 * wi + replicate
            search = 40400001 + 100 * wi + replicate
            for arm in orders[(wi + replicate) % 3]:
                if (wi, replicate, arm) in seen:
                    continue
                before = resource.getrusage(resource.RUSAGE_CHILDREN)
                started = time.monotonic()
                try:
                    child = subprocess.run([binary, str(wi), arm, "10", str(dataset), str(search)],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60,
                        preexec_fn=limits)
                    rc, stdout, stderr, wall_timeout = child.returncode, child.stdout, child.stderr, 0
                except subprocess.TimeoutExpired as exc:
                    rc = 124
                    stdout = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                    stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                    wall_timeout = 1
                elapsed = time.monotonic() - started
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                child_cpu = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)
                signal_no = -rc if rc < 0 else (signal.SIGXCPU if rc == 152 else 0)
                line = next((x for x in stdout.splitlines() if x.startswith("RUN\t")), "")
                out.writerow([wi, replicate, arm, dataset, search, line])
                info.writerow([wi, name, replicate, arm, dataset, search, rc, signal_no,
                               f"{child_cpu:.9f}", f"{elapsed:.9f}", wall_timeout, stderr.strip()])
                raw.flush(); meta.flush()
                seen.add((wi, replicate, arm))
                completed += 1
                print(f"{completed}/210 {name} r{replicate} {arm} rc={rc} cpu={child_cpu:.3f}s wall={elapsed:.3f}s", flush=True)
                if completed >= run_limit:
                    break
            if completed >= run_limit:
                break
        if completed >= run_limit:
            break
print(f"raw={raw_path} supervisor={meta_path}")
