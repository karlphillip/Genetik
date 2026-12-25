#!/usr/bin/env python3
"""Frozen serial runner for the 120-dataset reserved-refit comparison.

Selection reads only the native SdivScale training_mse column. Assessment is
performed by score_reserved.py after selected.tsv has been written.
"""
import argparse
import csv
import itertools
import json
import math
import os
import resource
import signal
import subprocess
import time
from collections import Counter
from pathlib import Path

from decision import reserve_needed, select

CPU_LIMIT = 1080.0
WALL_LIMIT = 1620.0
RESERVE_CPU = 25.0
RESERVE_WALL = 40.0
TRACE_CPU, TRACE_WALL = 12, 45
SCREEN_CPU, SCREEN_WALL = 12, 35
FIT_CPU, FIT_WALL = 8, 24
FIT_ATTEMPTS = 128
MAX_FITS = 2
PRIMARY_THRESHOLD = 1e-24


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_slots(path, seed):
    data = rows(path)
    expected = {(seed, generation, rank) for generation in range(1, 21)
                for rank in range(1, 9)}
    got = [(int(r["seed"]), int(r["generation"]), int(r["rank"])) for r in data]
    require(len(data) == 160 and len(set(got)) == 160 and set(got) == expected,
            f"slot identity/coverage: {path}")
    allowed = {"ok", "missing", "qr_invalid", "coefficient_bound",
               "expression_limit", "training_evaluation_invalid", "candidate_invalid"}
    require(all(r["status"] in allowed for r in data), f"unknown slot status: {path}")
    return data


def validate_trace(path, seed):
    proposal_counts = Counter()
    run_rows = []
    for line in path.read_text().splitlines():
        if line.startswith("PROPOSAL\t"):
            f = line.split("\t")
            require(len(f) >= 3, f"malformed proposal in {path}")
            proposal_counts[int(f[1])] += 1
        elif line.startswith("RUN\t"):
            run_rows.append(line.split("\t"))
    require(proposal_counts == Counter({i: 46 for i in range(1, 21)}),
            f"proposal coverage: {seed}: {proposal_counts}")
    require(len(run_rows) == 1 and len(run_rows[0]) >= 6,
            f"target metadata missing: {seed}")
    run = run_rows[0]
    require(int(run[4]) == seed, f"trace seed mismatch: {seed}")
    return run[5]


def documented_empty(slots_rows, stderr_text):
    valid_slots = sum(r["status"] == "ok" for r in slots_rows)
    invalid_lines = sum(line.startswith("invalid_start ") for line in stderr_text.splitlines())
    return valid_slots == 0 or invalid_lines == valid_slots


class Meter:
    def __init__(self, out, cpu_limit, wall_limit):
        self.out = out
        self.cpu_limit = cpu_limit
        self.wall_limit = wall_limit
        self.started = time.monotonic()
        self.proc_cpu0 = time.process_time()
        self.child_cpu0 = self.child_cpu()
        self.ledger = out / "process-accounting.jsonl"

    @staticmethod
    def child_cpu():
        u = resource.getrusage(resource.RUSAGE_CHILDREN)
        return u.ru_utime + u.ru_stime

    def totals(self):
        child = self.child_cpu() - self.child_cpu0
        supervisor = time.process_time() - self.proc_cpu0
        return {"child_cpu_s": child, "supervisor_cpu_s": supervisor,
                "total_cpu_s": child + supervisor,
                "elapsed_s": time.monotonic() - self.started}

    def run(self, argv, cwd, stdout, stderr, cpu_cap, wall_cap, label, stdin=None):
        before = self.totals()
        if (before["total_cpu_s"] + cpu_cap + RESERVE_CPU > self.cpu_limit or
                before["elapsed_s"] + wall_cap + RESERVE_WALL > self.wall_limit):
            raise RuntimeError(f"reserve reached before {label}: {before}")
        cwd.mkdir(parents=True, exist_ok=True)

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_cap, cpu_cap))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        inf = stdin.open("rb") if stdin else subprocess.DEVNULL
        start = time.monotonic()
        rc = 127
        peak_kib = 0
        with stdout.open("xb") as out, stderr.open("xb") as err:
            try:
                p = subprocess.Popen([str(x) for x in argv], cwd=cwd, stdin=inf,
                                     stdout=out, stderr=err, preexec_fn=limits,
                                     start_new_session=True)
                deadline = start + wall_cap
                while True:
                    pid, status, usage = os.wait4(p.pid, os.WNOHANG)
                    if pid:
                        rc = os.waitstatus_to_exitcode(status)
                        p.returncode = rc
                        peak_kib = int(usage.ru_maxrss)
                        break
                    if time.monotonic() >= deadline:
                        try:
                            os.killpg(p.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        _, status, usage = os.wait4(p.pid, 0)
                        rc = 124
                        p.returncode = rc
                        peak_kib = int(usage.ru_maxrss)
                        break
                    time.sleep(0.01)
            except OSError as exc:
                err.write((repr(exc) + "\n").encode())
                rc = 127
            finally:
                if inf not in (None, subprocess.DEVNULL):
                    inf.close()
        after = self.totals()
        record = {"label": label, "argv": [Path(str(x)).name for x in argv],
                  "returncode": rc, "process_tree_cpu_s": after["child_cpu_s"] - before["child_cpu_s"],
                  "supervisor_cpu_s": after["supervisor_cpu_s"] - before["supervisor_cpu_s"],
                  "elapsed_s": time.monotonic() - start, "peak_rss_kib": peak_kib}
        with self.ledger.open("a") as f:
            f.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
        if rc != 0:
            raise RuntimeError(f"child failed {label}: {record}")
        return record


def shared_work(path, seed):
    data = rows(path)
    require(len(data) == 20, f"shared generation count {seed}")
    for generation, row in enumerate(data, 1):
        n = int(row["terms"])
        require(int(row["generation"]) == generation, f"shared generation key {seed}")
        require(int(row["projections"]) == n * (n - 1) // 2,
                f"projection count {seed}/{generation}")
        require(int(row["unique_trials"]) <= 16, f"pair limit {seed}/{generation}")


def one_fit(meter, binary, slots, seed, root, label):
    root.mkdir(parents=True, exist_ok=False)
    seed_path = root / "seed.tsv"
    cap_path = root / "caps.tsv"
    seed_path.write_text(f"{seed}\n")
    cap_path.write_text(f"{seed}\t6\n")
    meter.run([binary, slots, seed_path, cap_path, "fixed-primary"], root,
              root / "stdout.tsv", root / "stderr.txt", FIT_CPU, FIT_WALL, label)
    fit_hist = root / "fit-history.tsv"
    require(fit_hist.is_file(), f"missing fit history {label}")
    hist = rows(fit_hist)
    require(len(hist) <= MAX_FITS and all(r["arm"] == "SdivScale" and
            int(r["seed"]) == seed and 0 < int(r["loss_attempts"]) <= FIT_ATTEMPTS
            for r in hist), f"fit allowance/history {label}")
    output = rows(root / "stdout.tsv")
    winners = [r for r in output if r.get("arm") == "SdivScale" and r.get("mode") == "fixed"]
    require(len(winners) <= 1, f"duplicate winner {label}")
    if winners:
        row = winners[0]
        require(int(row["seed"]) == seed and 1 <= int(row["fits"]) <= MAX_FITS,
                f"wrong fit identity {label}")
        require(math.isfinite(float(row["training_mse"])) and float(row["training_mse"]) >= 0,
                f"bad training objective {label}")
    else:
        # An empty output is admissible only when every status-ok slot was
        # explicitly filtered as invalid by the pinned training-coordinate guard.
        slots_rows = validate_slots(slots, seed)
        require(documented_empty(slots_rows, (root / "stderr.txt").read_text()),
                f"missing fit output with valid starts: {label}")
        row = None
    return row, hist


def run(binaries, schedule_path, out, cpu_limit=CPU_LIMIT, wall_limit=WALL_LIMIT):
    out.mkdir(parents=True, exist_ok=False)
    schedule = rows(schedule_path)
    require(len(schedule) == 120 and len({int(r["seed"]) for r in schedule}) == 120,
            "schedule must contain 120 unique seeds")
    (out / "schedule.tsv").write_bytes(schedule_path.read_bytes())
    bins = {k: (binaries / v).resolve() for k, v in {
        "trace": "trace_driver", "D": "original", "P": "product",
        "R": "random", "fit": "guard"}.items()}
    require(all(p.is_file() and os.access(p, os.X_OK) for p in bins.values()), "missing executable")
    meter = Meter(out, cpu_limit, wall_limit)
    target_by_seed = {}
    base_fits = {}
    reserve_fits = {}
    screen_records = {}
    selection = []
    try:
        for index, item in enumerate(schedule):
            seed, family, workload = int(item["seed"]), int(item["family"]), int(item["workload"])
            run_dir = out / "runs" / str(seed)
            run_dir.mkdir(parents=True, exist_ok=False)
            trace = run_dir / "trace.tsv"
            meter.run([bins["trace"], workload, "A", "6", seed, "trace"],
                      run_dir, trace, run_dir / "trace.stderr", TRACE_CPU, TRACE_WALL,
                      f"trace-{seed}")
            target_by_seed[seed] = validate_trace(trace, seed)

            screens = {}
            order = (item["first"], item["second"], item["third"])
            require(sorted(order) == ["D", "P", "R"], f"screen order {seed}")
            for arm in order:
                screen_dir = out / "screens" / arm / str(seed)
                screen_dir.mkdir(parents=True, exist_ok=False)
                executable = bins[arm]
                meter.run([executable, family, seed, trace, screen_dir], out,
                          screen_dir / "stdout.capture", screen_dir / "stderr.capture",
                          SCREEN_CPU, SCREEN_WALL, f"screen-{arm}-{seed}")
                screens[arm] = screen_dir
                if arm in "PR":
                    shared_work(screen_dir / "shared-work.tsv", seed)
                    original = screen_dir / "original" / f"pair-slots-{seed}.tsv"
                    full = screen_dir / "full" / f"pair-slots-{seed}.tsv"
                    validate_slots(original, seed)
                    validate_slots(full, seed)
                else:
                    full = screen_dir / "full" / f"pair-slots-{seed}.tsv"
                    validate_slots(full, seed)

            d_slots = screens["D"] / "full" / f"pair-slots-{seed}.tsv"
            for arm in "PR":
                original = screens[arm] / "original" / f"pair-slots-{seed}.tsv"
                require(original.read_bytes() == d_slots.read_bytes(),
                        f"shared original-view differs from D: {arm}/{seed}")

            drow, dhist = one_fit(meter, bins["fit"], d_slots, seed,
                                  out / "fits" / "D" / str(seed), f"fit-D-{seed}")
            base_fits[seed] = (drow, dhist)
            dtrain = float(drow["training_mse"]) if drow else None
            trigger = reserve_needed(dtrain)
            selection_row = {"seed": seed, "family": "log_radical" if family == "0" else "exp_product3",
                             "d_training_mse": dtrain, "reserve_triggered": int(trigger)}
            for arm in "PR":
                reserve = None
                hist = []
                if trigger:
                    slots = screens[arm] / "full" / f"pair-slots-{seed}.tsv"
                    reserve, hist = one_fit(meter, bins["fit"], slots, seed,
                                            out / "fits" / arm / str(seed), f"fit-{arm}-{seed}")
                    reserve_fits[arm, seed] = (reserve, hist)
                rtrain = float(reserve["training_mse"]) if reserve else None
                chosen = select(dtrain, rtrain)
                selected = reserve if chosen == "reserve" else drow
                selection_row[f"{arm.lower()}_training_mse"] = rtrain
                selection_row[f"{arm.lower()}_decision"] = chosen
                selection_row[f"{arm.lower()}_fit_count"] = len(hist)
                selection_row[f"{arm.lower()}_fit_winner_generation"] = (
                    int(reserve["generation"]) if reserve else None)
                selection_row[f"{arm.lower()}_fit_winner_rank"] = int(reserve["rank"]) if reserve else None
                selection_row[f"{arm.lower()}_expression"] = selected["expression"] if selected else ""
                selection_row[f"{arm.lower()}_selected_training_mse"] = (
                    float(selected["training_mse"]) if selected else None)
            selection_row["d_expression"] = drow["expression"] if drow else ""
            selection_row["d_generation"] = int(drow["generation"]) if drow else None
            selection_row["d_rank"] = int(drow["rank"]) if drow else None
            # Captures only metadata from the trace RUN row, not its assessment fields.
            selection_row["target"] = target_by_seed[seed]
            selection.append(selection_row)
            with (out / "selection-progress.jsonl").open("a") as f:
                f.write(json.dumps({k: v for k, v in selection_row.items() if k != "target"},
                                   sort_keys=True, allow_nan=False) + "\n")
        fields = list(dict.fromkeys(k for r in selection for k in r))
        with (out / "selected.tsv").open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(selection)
    finally:
        (out / "runner-totals.json").write_text(json.dumps(meter.totals(), indent=2,
                                                            sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--binaries", type=Path, required=True)
    cli.add_argument("--schedule", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--cpu-limit", type=float, default=CPU_LIMIT)
    cli.add_argument("--wall-limit", type=float, default=WALL_LIMIT)
    args = cli.parse_args()
    run(args.binaries.resolve(), args.schedule.resolve(), args.out.resolve(),
        args.cpu_limit, args.wall_limit)
