#!/usr/bin/env python3
"""Frozen serial orchestration for the five-arm archived nonlinear replay."""
import argparse
import csv
import itertools
import json
import os
import resource
import subprocess
import time
from pathlib import Path

SCREEN_ORDER = tuple(itertools.permutations(("A", "P", "R")))
FIT_ORDER = tuple(itertools.permutations(("A", "D", "T")))
SCREEN_BIN = {"A": "fresh_pair_screen", "P": "product", "R": "random"}
FIT_BIN = {"A": "gradient", "D": "guard", "T": "tree", "P": "guard", "R": "guard"}


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def require_archived_a_screen(path, archived):
    expected = archived / "pairs" / "full" / path.name
    if path.read_bytes() != expected.read_bytes():
        raise ValueError(f"A full-pool slots differ from pinned archive: {path.name}")


def require_archived_a_fit(stdout, history, archived, seed):
    old_stdout, old_hist = archived / "gradient" / "stdout.tsv", archived / "gradient" / "fit-history.tsv"
    new, old = rows(stdout), rows(old_stdout)
    get = lambda rr: [r for r in rr if r.get("arm") == "SdivScale" and r.get("mode") == "fixed"]
    a, b = get(new), get(old)
    if len(a) != 1 or len(b) != 1:
        raise ValueError(f"A SdivScale row missing or duplicated: {seed}")
    cols = ("seed", "generation", "rank", "fits", "scales", "skipped", "loss_attempts",
            "jacobians", "linear_solves", "training_mse", "interpolation_mse",
            "extrapolation_mse", "nodes", "depth", "expression", "stops")
    if any(a[0][k] != b[0][k] for k in cols):
        raise ValueError(f"A non-timing public result differs from archive: {seed}")
    new_h, old_h = rows(history), rows(old_hist)
    hcols = ("generation", "rank", "start_mse", "finish_mse", "loss_attempts", "jacobians",
             "linear_solves", "stop", "expression")
    select = lambda rr: [{k: r[k] for k in hcols} for r in rr if r.get("arm") == "SdivScale"]
    if select(new_h) != select(old_h):
        raise ValueError(f"A fit starts/history differ from archive: {seed}")


class Meter:
    def __init__(self, out, cpu_limit, wall_limit):
        self.out, self.cpu_limit, self.wall_limit = out, cpu_limit, wall_limit
        self.t0 = time.monotonic()
        self.c0 = self.child_cpu()
        self.ledger = out / "process-accounting.jsonl"

    @staticmethod
    def child_cpu():
        r = resource.getrusage(resource.RUSAGE_CHILDREN)
        return r.ru_utime + r.ru_stime

    def totals(self):
        return {"cpu_s": self.child_cpu() - self.c0,
                "elapsed_s": time.monotonic() - self.t0}

    def run(self, argv, cwd, stdout, stderr, cpu_cap, wall_cap, label):
        used = self.totals()
        if used["cpu_s"] + cpu_cap + 20 > self.cpu_limit or used["elapsed_s"] + wall_cap + 20 > self.wall_limit:
            raise RuntimeError(f"authorized reserve reached before {label}: {used}")
        cwd.mkdir(parents=True, exist_ok=True)

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_cap, cpu_cap))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        before, start = self.child_cpu(), time.monotonic()
        rc = 124
        with stdout.open("xb") as o, stderr.open("xb") as e:
            try:
                p = subprocess.Popen([str(x) for x in argv], cwd=cwd,
                                     stdout=o, stderr=e, preexec_fn=limits)
                try:
                    _, status, usage = os.wait4(p.pid, 0)
                    rc = os.waitstatus_to_exitcode(status)
                    p.returncode = rc
                except ChildProcessError:
                    rc = p.wait()
            except OSError as exc:
                e.write((repr(exc) + "\n").encode())
                rc = 127
        elapsed = time.monotonic() - start
        cpu = self.child_cpu() - before
        rec = {"label": label, "argv": [str(x) for x in argv], "returncode": rc,
               "process_tree_cpu_s": cpu, "elapsed_s": elapsed}
        with self.ledger.open("a") as f:
            f.write(json.dumps(rec, allow_nan=False, sort_keys=True) + "\n")
        if rc != 0:
            raise RuntimeError(f"child failed {label}: {rec}")
        return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--binaries", type=Path, required=True)
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--schedule", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cpu-limit", type=float, default=690.0)
    ap.add_argument("--wall-limit", type=float, default=1170.0)
    args = ap.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bins, archive = args.binaries.resolve(), args.archive.resolve()
    schedule = rows(args.schedule.resolve())
    if len(schedule) != 72 or len({r["seed"] for r in schedule}) != 72:
        raise ValueError("expected 72 unique scheduled seeds")
    meter = Meter(out, args.cpu_limit, args.wall_limit)
    (out / "schedule.tsv").write_bytes(args.schedule.read_bytes())
    arms = ("A", "D", "T", "P", "R")
    try:
        for ix, item in enumerate(schedule):
            seed, family = int(item["seed"]), int(item["pair_family"])
            sd = archive / str(seed)
            trace = sd / "trace.tsv"
            if not trace.is_file():
                raise ValueError(f"missing archived trace for {seed}")
            seed_file, caps = out / f"{seed}.seed.tsv", out / f"{seed}.caps.tsv"
            seed_file.write_text(f"{seed}\n")
            caps.write_text(f"{seed}\t6\n")
            roots = {arm: out / arm / str(seed) for arm in ("A", "P", "R")}
            for arm in SCREEN_ORDER[ix % 6]:
                root = roots[arm]
                root.mkdir(parents=True, exist_ok=False)
                meter.run([bins / SCREEN_BIN[arm], str(family), str(seed), trace, root],
                          out, root / "stdout.capture", root / "stderr.capture",
                          12, 35, f"screen-{arm}-{seed}")
                if arm == "A":
                    require_archived_a_screen(root / "full" / f"pair-slots-{seed}.tsv", sd)
            pair_files = {
                "A": roots["A"] / "full" / f"pair-slots-{seed}.tsv",
                "D": roots["A"] / "full" / f"pair-slots-{seed}.tsv",
                "T": roots["A"] / "full" / f"pair-slots-{seed}.tsv",
                "P": roots["P"] / "full" / f"pair-slots-{seed}.tsv",
                "R": roots["R"] / "full" / f"pair-slots-{seed}.tsv",
            }
            for arm in FIT_ORDER[(ix // 6) % 6] + ("P", "R"):
                job = out / "fits" / arm / str(seed)
                job.mkdir(parents=True, exist_ok=False)
                meter.run([bins / FIT_BIN[arm], pair_files[arm], seed_file, caps,
                           "fixed-primary"], job, job / "stdout.tsv", job / "stderr.txt",
                          8, 24, f"fit-{arm}-{seed}")
                if arm == "A":
                    require_archived_a_fit(job / "stdout.tsv", job / "fit-history.tsv", sd, seed)
                hist = rows(job / "fit-history.tsv")
                if len(hist) > 2 or any(
                        r["arm"] != "SdivScale" or int(r["seed"]) != seed or
                        not 0 < int(r["loss_attempts"]) <= 128 for r in hist):
                    raise ValueError(f"invalid actual fit histories: {arm}/{seed}")
            for arm, path in pair_files.items():
                if len(rows(path)) != 160:
                    raise ValueError(f"incomplete pair-slot grid {arm}/{seed}")
        (out / "final-process-totals.json").write_text(
            json.dumps(meter.totals(), allow_nan=False, indent=2) + "\n")
    finally:
        (out / "process-totals.json").write_text(
            json.dumps(meter.totals(), allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
