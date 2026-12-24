#!/usr/bin/env python3
"""Bounded one-pass fresh confirmation runner; no outcome-dependent retries."""
import csv
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BIN = ROOT / "build/nonlinear-full-pool"
OUT = HERE / "fresh-confirmation"
GLOBAL_LIMIT = 1200.0
# The archived replay's complete measured work is 983.40 s (pair screens) +
# 16.06 s (refits). Reserve 40 s for the failed 25 s child, probes, scoring,
# and orchestration whose child-level timing was not retained.
ARCHIVE_DEBIT = 1040.0
ARCHIVE_WALL_DEBIT = 1200.0
GLOBAL_WALL_LIMIT = 2400.0


def children_cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def execute(argv, name, limit_cpu, limit_wall=30):
    OUT.mkdir(exist_ok=True)
    remaining = GLOBAL_LIMIT - ARCHIVE_DEBIT - sum(float(r["cpu_s"]) for r in ledger)
    if remaining < 1.0:
        raise RuntimeError("less than one second remains; no child launched")
    child_cpu_limit = max(1, int(min(limit_cpu, remaining)))
    logfile = OUT / (name + ".stdout")
    errfile = OUT / (name + ".stderr")
    before = children_cpu()
    t0 = time.monotonic()
    peak_rss_kb = 0
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (child_cpu_limit, child_cpu_limit))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with logfile.open("wb") as out, errfile.open("wb") as err:
        p = subprocess.Popen([str(x) for x in argv], cwd=OUT, stdout=out, stderr=err, preexec_fn=limits)
        try:
            while p.poll() is None:
                try:
                    status = Path(f"/proc/{p.pid}/status").read_text()
                    for line in status.splitlines():
                        if line.startswith("VmHWM:") or line.startswith("VmRSS:"):
                            peak_rss_kb = max(peak_rss_kb, int(line.split()[1]))
                except (FileNotFoundError, ProcessLookupError):
                    pass
                if time.monotonic() - t0 > limit_wall:
                    p.kill(); p.wait(); rc = 124; break
                time.sleep(.01)
            else:
                rc = p.returncode
        except subprocess.TimeoutExpired:
            p.kill(); rc = p.wait()
            rc = 124
    wall = time.monotonic() - t0
    cpu = children_cpu() - before
    row = {"name": name, "cpu_s": f"{cpu:.9f}", "wall_s": f"{wall:.9f}",
           "peak_rss_kb": str(peak_rss_kb), "exit": str(rc),
           "stdout": str(logfile.relative_to(HERE)), "stderr": str(errfile.relative_to(HERE))}
    ledger.append(row)
    append_tsv(OUT / "process-accounting.tsv", row)
    prior_wall = sum(float(r["wall_s"]) for r in ledger) - wall
    if ARCHIVE_WALL_DEBIT + prior_wall + (time.monotonic() - global_start) > GLOBAL_WALL_LIMIT:
        raise RuntimeError("global elapsed allowance reached; stage result accounted")
    if ARCHIVE_DEBIT + sum(float(r["cpu_s"]) for r in ledger) > GLOBAL_LIMIT:
        raise RuntimeError("global numerical CPU allowance reached; stage result accounted")
    if rc != 0:
        raise RuntimeError(f"{name} exited {rc}; output retained, no retry")
    return logfile, cpu, wall


def append_tsv(path, row):
    fresh = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row), delimiter="\t", lineterminator="\n")
        if fresh: w.writeheader()
        w.writerow(row)


def run():
    global ledger, global_start
    OUT.mkdir(exist_ok=True)
    accounting = OUT / "process-accounting.tsv"
    if accounting.exists():
        if sys.argv[1:] != ["--continue-unstarted"]:
            raise RuntimeError("existing ledger; pass --continue-unstarted to skip every attempted seed")
        with accounting.open(newline="") as f:
            ledger = list(csv.DictReader(f, delimiter="\t"))
    else:
        ledger = []
    global_start = time.monotonic()
    work = OUT / "work"
    work.mkdir(exist_ok=True)
    seeds = [(0, 2026129400 + i) for i in range(1, 41)] + [(1, 2026129500 + i) for i in range(1, 41)]
    attempted = set()
    for row in ledger:
        try: attempted.add(int(row["name"].split("-")[1]))
        except (ValueError, KeyError, IndexError): pass
    completed = set()
    dsfile = OUT / "datasets.tsv"
    if dsfile.exists():
        with dsfile.open(newline="") as f:
            completed = {int(r["seed"]) for r in csv.DictReader(f, delimiter="\t")}
    # Each child has strict independent CPU and wall limits. Each trajectory is
    # generated once, then both pair arms use the same trace and term universe.
    for family, seed in seeds:
        if seed in attempted:
            if seed not in completed:
                append_tsv(OUT / "failures.tsv", {"seed": str(seed), "family": "log_radical" if family == 0 else "exp_product3",
                    "reason": "prior child attempt failed or was interrupted; all remaining arms retained as missing; no retry"})
            continue
        if ARCHIVE_WALL_DEBIT + sum(float(r["wall_s"]) for r in ledger) + (time.monotonic() - global_start) > GLOBAL_WALL_LIMIT:
            raise RuntimeError("elapsed allowance reserve reached")
        fam = "log_radical" if family == 0 else "exp_product3"
        sd = work / str(seed); sd.mkdir(exist_ok=True)
        trace = sd / "trace.txt"
        trace_log, trace_cpu, trace_wall = execute(
            [BIN / "trace_driver", str(5 if family == 0 else 6), "A", "6", str(seed), "trace"],
            f"trace-{seed}", 12, 45)
        trace.write_bytes(trace_log.read_bytes())
        runs = [line for line in trace.read_text().splitlines() if line.startswith("RUN\t")]
        if len(runs) != 1:
            raise RuntimeError(f"trace {seed}: expected exactly one run record")
        proposals = [line for line in trace.read_text().splitlines() if line.startswith("PROPOSAL\t")]
        gens = {line.split("\t")[1] for line in proposals}
        if len(proposals) != 920 or gens != {str(x) for x in range(1, 21)}:
            raise RuntimeError(f"trace {seed}: incomplete 20x46 trace")
        pairroot = sd / "pairs"
        pair_log, pair_cpu, pair_wall = execute(
            [BIN / "pair_screen", str(family), str(seed), trace, pairroot], f"pairs-{seed}", 12, 45)
        pair_rows = {}
        for pool in ("full", "top32"):
            rows = list(csv.DictReader((pairroot / pool / f"pair-work-{seed}.tsv").open(), delimiter="\t"))
            if len(rows) != 20 or {int(x["generation"]) for x in rows} != set(range(1, 21)):
                raise RuntimeError(f"pair screen {seed}/{pool}: incomplete generation records")
            pair_rows[pool] = sum(float(x["cpu_seconds"]) for x in rows)
        # Two complete arms get the same 6-second total ceiling, including the
        # shared trace and shared feature work. Charge that shared work in both
        # arm totals but only once in the actual global ledger.
        available = {pool: 6.0 - trace_cpu - pair_rows[pool] - 0.05 for pool in pair_rows}
        if min(available.values()) <= 0.15:
            raise RuntimeError(f"{seed}: no safe final-fit allowance: {available}")
        order = ("full", "top32") if seed % 2 else ("top32", "full")
        arm_process = {}
        for pool in order:
            sdlist = sd / f"{pool}.seed-list.tsv"; sdlist.write_text(f"{seed}\n")
            capfile = sd / f"{pool}.caps.tsv"; capfile.write_text(f"{seed}\t{available[pool]:.9f}\n")
            slotfile = pairroot / pool / f"pair-slots-{seed}.tsv"
            od = sd / f"refit-{pool}"; od.mkdir(exist_ok=True)
            # probe writes local files in cwd, so invoke through a small wrapper
            # directory by symlinking only the read-only input artifacts.
            for src in (slotfile, sdlist, capfile):
                dst = od / src.name
                if not dst.exists(): dst.symlink_to(src.resolve())
            for mode in (("fixed", "cpu-primary") if pool == "full" else ("fixed-primary", "cpu-primary")):
                log, cpu, wall = execute(
                    [BIN / "probe_fresh", od / slotfile.name, od / sdlist.name,
                     od / capfile.name, mode],
                    f"refit-{seed}-{pool}-{mode}",
                    max(available[pool] if mode == "cpu-primary" else 24.0, .2), 60)
                arm_process[pool, mode] = (cpu, wall)
                mode_dir = od / mode; mode_dir.mkdir(exist_ok=True)
                (mode_dir / "stdout.tsv").write_bytes(log.read_bytes())
                for f in (OUT / "fit-history.tsv", OUT / "frozen-pairs.tsv"):
                    if f.exists(): f.replace(mode_dir / f.name)
            if ARCHIVE_DEBIT + sum(float(r["cpu_s"]) for r in ledger) > GLOBAL_LIMIT:
                raise RuntimeError("global CPU ceiling reached")
        for pool in ("full", "top32"):
            cpu, wall = arm_process[pool, "cpu-primary"]
            total = trace_cpu + pair_rows[pool] + cpu
            append_tsv(OUT / "arms.tsv", {"family": fam, "seed": str(seed), "pool": pool,
                "trace_cpu_s": f"{trace_cpu:.9f}", "screen_and_shared_cpu_s": f"{pair_rows[pool]:.9f}",
                "refit_process_cpu_s": f"{cpu:.9f}", "total_cpu_s": f"{total:.9f}",
                "ceiling_s": "6.000000000", "within_ceiling": str(int(total <= 6.0)),
                "refit_wall_s": f"{wall:.9f}", "available_refit_s": f"{available[pool]:.9f}"})
        append_tsv(OUT / "datasets.tsv", {"family": fam, "seed": str(seed), "trace_cpu_s": f"{trace_cpu:.9f}",
            "trace_wall_s": f"{trace_wall:.9f}", "pair_process_cpu_s": f"{pair_cpu:.9f}", "pair_wall_s": f"{pair_wall:.9f}",
            "full_screen_cpu_s": f"{pair_rows['full']:.9f}", "top32_screen_cpu_s": f"{pair_rows['top32']:.9f}",
            "full_fit_allowance_s": f"{available['full']:.9f}", "top32_fit_allowance_s": f"{available['top32']:.9f}"})
        print(f"completed {fam} {seed}; charged CPU {sum(float(r['cpu_s']) for r in ledger):.2f}s", flush=True)


if __name__ == "__main__":
    run()
