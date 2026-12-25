#!/usr/bin/env python3
"""One-shot continuation, scoring and witnesses under a single prospective meter."""
import argparse
import csv
import json
import math
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

import audit
import witness_inputs

HERE = Path(__file__).resolve().parent
PAUSED = audit.PAUSED
FIRST = audit.FIRST
NEW_IDS = range(PAUSED + 1, PAUSED + 14)
STOP_CPU = 150.0
STOP_WALL = 300.0
HARD_CPU = 180.0
HARD_WALL = 360.0
PREMETER_CPU_CHARGE = 4.0
PREMETER_WALL_CHARGE = 4.0


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def launch_plan(seed):
    """Frozen child names only; FIRST is deliberately never relaunched."""
    if seed == FIRST or seed not in (PAUSED, *NEW_IDS):
        return []
    order = (("full", "fixed"), ("full", "cpu-primary"),
             ("top32", "fixed-primary"), ("top32", "cpu-primary")) if seed % 2 else (
             ("top32", "fixed-primary"), ("top32", "cpu-primary"),
             ("full", "fixed"), ("full", "cpu-primary"))
    if seed == PAUSED:
        return [f"refit-{seed}-{p}-{m}" for p, m in order]
    return [f"trace-{seed}", f"pairs-{seed}"] + [f"refit-{seed}-{p}-{m}" for p, m in order]


def arm_allowance(trace_cpu, screen_cpu):
    available = 6.0 - trace_cpu - screen_cpu - .05
    if available <= .15 + 1e-12:
        raise ValueError("insufficient primary refit allowance")
    return available


def validate_slot_rows(ss, seed, label):
    allowed = {"ok", "missing", "qr_invalid", "coefficient_bound", "expression_limit",
               "training_evaluation_invalid", "candidate_invalid"}
    identities = set()
    for r in ss:
        g, rank = int(r["generation"]), int(r["rank"])
        if int(r["seed"]) != seed or not 1 <= g <= 20 or not 1 <= rank <= 8:
            raise ValueError(f"slot identity out of bounds {label}")
        if (g, rank) in identities or r["status"] not in allowed:
            raise ValueError(f"duplicate/unknown slot status {label}")
        identities.add((g, rank))
        score = float(r["training_mse"])
        if math.isnan(score) or score < 0:
            raise ValueError(f"invalid slot score {label}")
        if r["status"] == "ok" and (not math.isfinite(score) or not r["expression"].strip()):
            raise ValueError(f"successful slot has invalid score/expression {label}")
    if identities != {(g, rank) for g in range(1, 21) for rank in range(1, 9)}:
        raise ValueError(f"missing retained slot identity {label}")


def write_rows(path, data, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not data and not fields:
        return
    keys = fields or list(data[0])
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def safe_extract(archive, destination):
    """Extract unique regular relative files; omit every link without following it."""
    import tarfile
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, "r:gz") as tf:
        seen = set()
        members = tf.getmembers()
        omitted_links = 0
        for m in members:
            p = Path(m.name)
            if p.is_absolute() or not p.parts or ".." in p.parts or m.name in seen:
                raise ValueError(f"unsafe/duplicate tar member {m.name!r}")
            seen.add(m.name)
            if m.issym() or m.islnk():
                omitted_links += 1
                continue
            if not (m.isfile() or m.isdir()):
                raise ValueError(f"non-regular tar member {m.name!r}")
        for m in members:
            if m.issym() or m.islnk():
                continue
            target = destination / m.name
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(m)
                if src is None:
                    raise ValueError(f"unreadable tar member {m.name!r}")
                with src, target.open("xb") as out:
                    shutil.copyfileobj(src, out)
    return len(members) - omitted_links, omitted_links


class Meter:
    def __init__(self, path):
        self.started = time.monotonic() - PREMETER_WALL_CHARGE
        self.cpu0 = self.cpu_now()
        self.cpu_charge = PREMETER_CPU_CHARGE
        self.path = path
        self.records = []

    @staticmethod
    def cpu_now():
        ch = resource.getrusage(resource.RUSAGE_CHILDREN)
        return time.process_time() + ch.ru_utime + ch.ru_stime

    def cpu(self):
        return self.cpu_now() - self.cpu0 + self.cpu_charge

    def wall(self):
        return time.monotonic() - self.started

    def append(self, name, argv, rc, cpu, wall, peak, status):
        self.records.append(dict(name=name, argv=json.dumps([str(x) for x in argv]),
                                 exit=str(rc), cpu_s=f"{cpu:.9f}", wall_s=f"{wall:.9f}",
                                 peak_rss_kb=str(peak), status=status,
                                 meter_cpu_after_s=f"{self.cpu():.9f}",
                                 meter_wall_after_s=f"{self.wall():.9f}"))
        write_rows(self.path, self.records)

    def run(self, argv, name, cpu_limit, wall_limit, cwd, stdout, stderr, stdin=None, allow_reserve=False):
        if (not allow_reserve and (self.cpu() >= STOP_CPU or self.wall() >= STOP_WALL)):
            raise RuntimeError("prospective stop margin reached; no child started")
        stdout.parent.mkdir(parents=True, exist_ok=True)
        stderr.parent.mkdir(parents=True, exist_ok=True)
        before = self.cpu_now()
        t0 = time.monotonic()
        peak = 0
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (max(1, int(math.ceil(cpu_limit))),
                                                    max(1, int(math.ceil(cpu_limit)))))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        inf = stdin.open("rb") if stdin else subprocess.DEVNULL
        with stdout.open("wb") as out, stderr.open("wb") as err:
            proc = subprocess.Popen([str(x) for x in argv], cwd=cwd,
                                    stdin=inf, stdout=out, stderr=err, preexec_fn=limits)
            rc = None
            while rc is None:
                rc = proc.poll()
                if rc is not None:
                    break
                try:
                    status = Path(f"/proc/{proc.pid}/status").read_text()
                    for line in status.splitlines():
                        if line.startswith("VmHWM:") or line.startswith("VmRSS:"):
                            peak = max(peak, int(line.split()[1]))
                except (FileNotFoundError, ProcessLookupError):
                    pass
                if time.monotonic() - t0 >= wall_limit:
                    proc.kill(); rc = proc.wait(); rc = 124; break
                if self.cpu() >= HARD_CPU or self.wall() >= HARD_WALL:
                    proc.kill(); rc = proc.wait(); rc = 125; break
                time.sleep(.01)
        if stdin:
            inf.close()
        child_cpu = self.cpu_now() - before
        elapsed = time.monotonic() - t0
        self.append(name, argv, rc, child_cpu, elapsed, peak,
                    "ok" if rc == 0 else "failed_or_timed_out")
        if self.cpu() > HARD_CPU or self.wall() > HARD_WALL:
            raise RuntimeError("hard prospective ceiling reached after recording child")
        if rc != 0:
            raise RuntimeError(f"{name} exited {rc}; output retained, no retry")
        return child_cpu, elapsed


def validate_paused(old_root):
    p = old_root / str(PAUSED)
    acct = rows(old_root.parent / "process-accounting.tsv")
    selected = [r for r in acct if r["name"] in (f"trace-{PAUSED}", f"pairs-{PAUSED}")]
    if any(r["name"].startswith(f"refit-{PAUSED}-") for r in acct):
        raise ValueError("paused ID has a prior refit attempt")
    if [r["name"] for r in selected] != [f"trace-{PAUSED}", f"pairs-{PAUSED}"]:
        raise ValueError("paused ID does not have exactly two original process records")
    if any(int(r["exit"]) != 0 for r in selected):
        raise ValueError("paused trace or pair screen did not succeed")
    trace = p / "trace.txt"
    lines = trace.read_text().splitlines()
    runs = [x for x in lines if x.startswith("RUN\t")]
    proposals = [x for x in lines if x.startswith("PROPOSAL\t")]
    if len(runs) != 1 or len(proposals) != 920:
        raise ValueError("paused trace is incomplete")
    gens = {int(x.split("\t")[1]) for x in proposals}
    if gens != set(range(1, 21)) or int(runs[0].split("\t")[4]) != PAUSED:
        raise ValueError("paused trace identity/generation mismatch")
    pair_rows = {}
    for pool in ("full", "top32"):
        slot = p / "pairs" / pool / f"pair-slots-{PAUSED}.tsv"
        work = p / "pairs" / pool / f"pair-work-{PAUSED}.tsv"
        ss = rows(slot); ww = rows(work)
        if len(ss) != 160 or {int(x["generation"]) for x in ss} != set(range(1, 21)):
            raise ValueError(f"paused slot file incomplete: {pool}")
        if any(sum(int(x["generation"]) == g for x in ss) != 8 for g in range(1, 21)):
            raise ValueError(f"paused slot multiplicity mismatch: {pool}")
        validate_slot_rows(ss, PAUSED, f"paused/{pool}")
        if len(ww) != 20 or {int(x["generation"]) for x in ww} != set(range(1, 21)):
            raise ValueError(f"paused work file incomplete: {pool}")
        if any(int(x["seed"]) != PAUSED or not math.isfinite(float(x["cpu_seconds"]))
               or float(x["cpu_seconds"]) < 0 for x in ww):
            raise ValueError(f"paused work identity/cost invalid: {pool}")
        pair_rows[pool] = sum(float(x["cpu_seconds"]) for x in ww)
    if abs(float(selected[0]["cpu_s"]) - .424812) > 5e-7:
        raise ValueError("paused trace CPU differs from retained audit")
    if abs(float(selected[1]["cpu_s"]) - 1.193985) > 5e-7:
        raise ValueError("paused pair CPU differs from retained audit")
    return (float(selected[0]["cpu_s"]), pair_rows,
            float(selected[0]["wall_s"]), float(selected[1]["wall_s"]),
            float(selected[1]["cpu_s"]))


def validate_archived_raw(fresh_dir, old_root):
    """Bind retained process output files, pair slots and compact scores."""
    proc = rows(fresh_dir / "process-accounting.tsv")
    for r in proc:
        outpath = old_root.parent / Path(r["stdout"]).name
        errpath = old_root.parent / Path(r["stderr"]).name
        if not outpath.is_file() or not errpath.is_file():
            raise ValueError(f"missing retained child output {r['name']}")
        name = r["name"]
        if name.startswith("trace-") and int(r["exit"]) == 0:
            seed = int(name.split("-")[1])
            stored = old_root / str(seed) / "trace.txt"
            if not stored.is_file() or outpath.read_bytes() != stored.read_bytes():
                raise ValueError(f"trace process output differs from saved trace {seed}")
        if name.startswith("refit-") and int(r["exit"]) == 0:
            _, seed, pool, mode = name.split("-", 3)
            saved = old_root / seed / f"refit-{pool}" / mode / "stdout.tsv"
            if not saved.is_file() or outpath.read_bytes() != saved.read_bytes():
                raise ValueError(f"refit process output differs from saved winner rows {name}")
    for seed in audit.DONE:
        for pool in ("full", "top32"):
            slot = old_root / str(seed) / "pairs" / pool / f"pair-slots-{seed}.tsv"
            work = old_root / str(seed) / "pairs" / pool / f"pair-work-{seed}.tsv"
            if len(rows(slot)) != 160 or len(rows(work)) != 20:
                raise ValueError(f"archived pair slot/work count mismatch {seed}/{pool}")
    compact = rows(fresh_dir / "completed-primary.tsv")
    by_seed = {int(r["seed"]): r for r in compact}
    if set(by_seed) != audit.DONE:
        raise ValueError("compact primary seed set differs from frozen completed set")
    for seed, record in by_seed.items():
        for pool in ("full", "top32"):
            saved = old_root / str(seed) / f"refit-{pool}" / "cpu-primary" / "stdout.tsv"
            winners = [r for r in rows(saved) if r["arm"] == "SdivScale"]
            if len(winners) != 1:
                raise ValueError(f"missing unique raw primary winner {seed}/{pool}")
            winner = winners[0]
            for dest, key in ((f"{pool}_training_mse", "training_mse"),
                              (f"{pool}_interpolation_mse", "interpolation_mse"),
                              (f"{pool}_wider_mse", "extrapolation_mse"),
                              (f"{pool}_nodes", "nodes")):
                if record[dest] != winner[key]:
                    raise ValueError(f"raw/compact score mismatch {seed}/{pool}/{dest}")
    return len(proc), len(compact)


def validate_trace(trace, seed, family):
    lines = trace.read_text().splitlines()
    run = [x.split("\t") for x in lines if x.startswith("RUN\t")]
    prop = [x.split("\t") for x in lines if x.startswith("PROPOSAL\t")]
    if len(run) != 1 or len(prop) != 920 or run[0][1] != family or int(run[0][4]) != seed:
        raise ValueError(f"trace schema/identity failure {seed}")
    if {int(x[1]) for x in prop} != set(range(1, 21)) or any(sum(int(x[1]) == g for x in prop) != 46 for g in range(1, 21)):
        raise ValueError(f"trace proposal count failure {seed}")


def validate_pairs(pair_root, seed):
    result = {}
    for pool in ("full", "top32"):
        slot = pair_root / pool / f"pair-slots-{seed}.tsv"
        work = pair_root / pool / f"pair-work-{seed}.tsv"
        ss = rows(slot); ww = rows(work)
        if len(ss) != 160 or {int(x["generation"]) for x in ss} != set(range(1, 21)):
            raise ValueError(f"slot file incomplete {seed}/{pool}")
        if any(sum(int(x["generation"]) == g for x in ss) != 8 for g in range(1, 21)):
            raise ValueError(f"slot count mismatch {seed}/{pool}")
        validate_slot_rows(ss, seed, f"{seed}/{pool}")
        if len(ww) != 20 or {int(x["generation"]) for x in ww} != set(range(1, 21)):
            raise ValueError(f"work file incomplete {seed}/{pool}")
        if any(int(x["seed"]) != seed or not math.isfinite(float(x["cpu_seconds"]))
               or float(x["cpu_seconds"]) < 0 for x in ww):
            raise ValueError(f"work identity/cost invalid {seed}/{pool}")
        result[pool] = sum(float(x["cpu_seconds"]) for x in ww)
    return result


def refit(meter, binary, out, seed, pool, mode, slot, available, ordinal):
    directory = out / str(seed) / f"refit-{pool}" / mode
    directory.mkdir(parents=True, exist_ok=False)
    seedfile = directory / "seed.tsv"; seedfile.write_text(f"{seed}\n")
    capfile = directory / "caps.tsv"; capfile.write_text(f"{seed}\t{available:.9f}\n")
    local_slot = directory / "pair-slots.tsv"
    local_slot.symlink_to(slot.resolve())
    log = directory / "stdout.tsv"; err = directory / "stderr.txt"
    child_limit = available if mode.endswith("cpu-primary") else 24.0
    meter.run([binary, local_slot, seedfile, capfile, mode],
              f"refit-{seed}-{pool}-{mode}", child_limit, 60,
              directory, log, err)
    history = directory / "fit-history.tsv"
    frozen = directory / "frozen-pairs.tsv"
    return log, history, frozen


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="new, empty output root")
    ap.add_argument("--bin", type=Path, required=True, help="pinned build/nonlinear-full-pool")
    ap.add_argument("--archive", type=Path, required=True, help="immutable previous raw archive")
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    meter = Meter(out / "process-accounting.tsv")
    pinned_dir = HERE.parents[0] / "nonlinear_full_pool_replay_20261224"
    meter.run([sys.executable, "-B", str(HERE / "test_audit.py"), str(pinned_dir)],
              "validate-archived-audit", 10, 30, out,
              out / "audit-test.stdout", out / "audit-test.stderr")
    meter.run([sys.executable, "-B", str(HERE / "test_continuation.py")],
              "validate-continuation-wrapper", 10, 30, out,
              out / "wrapper-test.stdout", out / "wrapper-test.stderr")
    meter.run([args.bin / "refit_contract_tests"], "validate-pinned-refit-contracts", 20, 45,
              out, out / "refit-contracts.stdout", out / "refit-contracts.stderr")
    # Archive members are validated before extraction. No links or path traversal.
    extracted_count, omitted_links = safe_extract(args.archive, out / "previous-raw")
    old_root = out / "previous-raw" / "fresh-confirmation" / "work"
    # Read-only compact ledger is next to the retained old work root.
    old_account = args.archive.parent / "fresh-confirmation" / "process-accounting.tsv"
    if not old_account.is_file():
        raise ValueError("previous process accounting is unavailable")
    extracted_account = old_root.parent / "process-accounting.tsv"
    if extracted_account.read_bytes() != old_account.read_bytes():
        raise ValueError("raw archive process accounting differs from compact retained ledger")
    validate_archived_raw(args.archive.parent / "fresh-confirmation", old_root)
    trace_cpu_9527, screen_cpu_9527, trace_wall_9527, pair_wall_9527, pair_cpu_9527 = validate_paused(old_root)
    # The previously failed wrapper ID is an explicit no-retry failure.
    failures = [dict(seed=str(FIRST), family="log_radical", reason="original wrapper failure; no retry")]
    dataset_rows, arm_rows = [], []
    newroot = out / "work"
    newroot.mkdir()
    paused_dir = newroot / str(PAUSED)
    paused_dir.mkdir()
    shutil.copyfile(old_root / str(PAUSED) / "trace.txt", paused_dir / "trace.txt")
    shutil.copytree(old_root / str(PAUSED) / "pairs", paused_dir / "pairs")
    meter.append("validate-retained-9527", ["read-only retained trace/slots/work"], 0, 0, 0, 0, "verified")
    # Resume only the four missing refits for 9527.
    try:
        avail = {p: arm_allowance(trace_cpu_9527, screen_cpu_9527[p]) for p in ("full", "top32")}
    except ValueError:
        avail = {p: 0. for p in ("full", "top32")}
    if min(avail.values()) <= .15:
        failures.append(dict(seed=str(PAUSED), family="exp_product3", reason=f"insufficient cap {avail}"))
    elif meter.cpu() >= 110 or meter.wall() >= 300:
        failures.append(dict(seed=str(PAUSED), family="exp_product3", reason="prospective stop reserve reached"))
    else:
        order = [(x.split("-", 3)[2], x.split("-", 3)[3]) for x in launch_plan(PAUSED)]
        completed = {}
        for pool, mode in order:
            completed[pool, mode] = refit(
                meter, args.bin / "probe_fresh", newroot, PAUSED, pool, mode,
                paused_dir / "pairs" / pool / f"pair-slots-{PAUSED}.tsv", avail[pool], len(meter.records))[0]
        for pool in ("full", "top32"):
            primary = next(r for r in rows(completed[pool, "cpu-primary"]) if r["arm"] == "SdivScale")
            proc = next(r for r in meter.records if r["name"] == f"refit-{PAUSED}-{pool}-cpu-primary")
            total = trace_cpu_9527 + screen_cpu_9527[pool] + float(proc["cpu_s"])
            arm_rows.append(dict(family="exp_product3", seed=str(PAUSED), pool=pool,
                                 trace_cpu_s=f"{trace_cpu_9527:.9f}",
                                 screen_and_shared_cpu_s=f"{screen_cpu_9527[pool]:.9f}",
                                 refit_process_cpu_s=proc["cpu_s"], total_cpu_s=f"{total:.9f}",
                                 ceiling_s="6.000000000", within_ceiling=str(int(total <= 6.0)),
                                 training_mse=primary["training_mse"], interpolation_mse=primary["interpolation_mse"],
                                 wider_mse=primary["extrapolation_mse"], nodes=primary["nodes"], expression=primary["expression"]))
        dataset_rows.append(dict(family="exp_product3", seed=str(PAUSED),
                                 trace_cpu_s=f"{trace_cpu_9527:.9f}", trace_wall_s=f"{trace_wall_9527:.9f}",
                                 pair_process_cpu_s=f"{pair_cpu_9527:.9f}", pair_wall_s=f"{pair_wall_9527:.9f}",
                                 full_screen_cpu_s=f"{screen_cpu_9527['full']:.9f}",
                                 top32_screen_cpu_s=f"{screen_cpu_9527['top32']:.9f}"))
    # New IDs only. Each trace, paired screen and refit is one-shot.
    for seed in NEW_IDS:
        if meter.cpu() >= 110 or meter.wall() >= 300:
            for pending in range(seed, PAUSED + 14):
                failures.append(dict(seed=str(pending), family="exp_product3",
                                     reason="not launched: prospective scoring/witness reserve"))
            break
        expected = launch_plan(seed)
        if expected[:2] != [f"trace-{seed}", f"pairs-{seed}"]:
            raise RuntimeError(f"frozen launch plan mismatch {seed}")
        family_index = 1
        family = "exp_product3"
        sd = newroot / str(seed); sd.mkdir(exist_ok=True)
        trace = sd / "trace.txt"
        tcpu, twall = meter.run([args.bin / "trace_driver", "6", "A", "6", str(seed), "trace"],
                                f"trace-{seed}", 12, 45, out,
                                out / f"trace-{seed}.stdout", out / f"trace-{seed}.stderr")
        shutil.copyfile(out / f"trace-{seed}.stdout", trace)
        validate_trace(trace, seed, family)
        pairroot = sd / "pairs"
        pcpu, pwall = meter.run([args.bin / "pair_screen", str(family_index), str(seed), trace, pairroot],
                                f"pairs-{seed}", 12, 45, out,
                                out / f"pairs-{seed}.stdout", out / f"pairs-{seed}.stderr")
        screens = validate_pairs(pairroot, seed)
        try:
            avail = {p: arm_allowance(tcpu, screens[p]) for p in ("full", "top32")}
        except ValueError:
            avail = {p: 0. for p in ("full", "top32")}
        if min(avail.values()) <= .15:
            failures.append(dict(seed=str(seed), family=family, reason=f"insufficient cap {avail}"))
            continue
        order = [(x.split("-", 3)[2], x.split("-", 3)[3]) for x in launch_plan(seed)[2:]]
        completed = {}
        for pool, mode in order:
            log, _, _ = refit(meter, args.bin / "probe_fresh", newroot, seed, pool, mode,
                              pairroot / pool / f"pair-slots-{seed}.tsv", avail[pool], len(meter.records))
            completed[pool, mode] = log
        for pool in ("full", "top32"):
            log = completed[pool, "cpu-primary"]
            rr = rows(log)
            primary = next(r for r in rr if r["arm"] == "SdivScale")
            refit_cpu = float(meter.records[-1]["cpu_s"]) if meter.records[-1]["name"] == f"refit-{seed}-{pool}-cpu-primary" else None
            # Use process-accounting lookup rather than an order-sensitive last row.
            proc = next(r for r in meter.records if r["name"] == f"refit-{seed}-{pool}-cpu-primary")
            total = tcpu + screens[pool] + float(proc["cpu_s"])
            arm_rows.append(dict(family=family, seed=str(seed), pool=pool,
                                 trace_cpu_s=f"{tcpu:.9f}", screen_and_shared_cpu_s=f"{screens[pool]:.9f}",
                                 refit_process_cpu_s=proc["cpu_s"], total_cpu_s=f"{total:.9f}",
                                 ceiling_s="6.000000000", within_ceiling=str(int(total <= 6.0)),
                                 training_mse=primary["training_mse"], interpolation_mse=primary["interpolation_mse"],
                                 wider_mse=primary["extrapolation_mse"], nodes=primary["nodes"], expression=primary["expression"]))
        dataset_rows.append(dict(family=family, seed=str(seed), trace_cpu_s=f"{tcpu:.9f}", trace_wall_s=f"{twall:.9f}",
                                 pair_process_cpu_s=f"{pcpu:.9f}", pair_wall_s=f"{pwall:.9f}",
                                 full_screen_cpu_s=f"{screens['full']:.9f}", top32_screen_cpu_s=f"{screens['top32']:.9f}"))
        print(f"resumed {seed}; global CPU {meter.cpu():.3f}s", flush=True)
    write_rows(out / "resumed-datasets.tsv", dataset_rows)
    write_rows(out / "resumed-arms.tsv", arm_rows)
    write_rows(out / "failures.tsv", failures, ["seed", "family", "reason"])
    # Only now are winners frozen. Construct a one-to-one scoring input list.
    inputs = list(witness_inputs.records(old_root, newroot))
    # Extract the ordinary evolutionary incumbent from every retained/generated trajectory separately.
    ordinary = []
    for seed in sorted(audit.SCHEDULE):
        src = old_root / str(seed) if seed <= PAUSED else newroot / str(seed)
        trace = src / "trace.txt"
        if not trace.exists():
            continue
        run = [x.split("\t") for x in trace.read_text().splitlines() if x.startswith("RUN\t")]
        if len(run) != 1 or len(run[0]) < 28 or int(run[0][4]) != seed:
            raise ValueError(f"ordinary winner binding failure {seed}")
        ordinary.append(dict(id=f"{seed}/ordinary/evolution", target=run[0][5],
                             expression=run[0][-1], box=([[.02, 2.5]]*2 if audit.SCHEDULE[seed] == "log_radical" else [[-1.44, 1.44]]*3)))
    inputs.extend(ordinary)
    if len({r["id"] for r in inputs}) != len(inputs):
        raise ValueError("duplicate scoring/witness IDs")
    analysis = out / "analysis"; analysis.mkdir()
    with (analysis / "inputs.jsonl").open("x") as f, (analysis / "score-input.tsv").open("x") as s:
        for item in inputs:
            f.write(json.dumps(item, allow_nan=False, separators=(",", ":")) + "\n")
            s.write(f"{item['id'].split('/')[0]}\t{item['expression']}\n")
    # Complete independent score pass; stdout is bound positionally and by seed/ID.
    scorelog = analysis / "scored-raw.tsv"; scoreerr = analysis / "scored.stderr"
    meter.run([args.bin / "probe_fresh", "--score"], "independent-score", 50, 90, out,
              scorelog, scoreerr, stdin=analysis / "score-input.tsv", allow_reserve=True)
    with scorelog.open(newline="") as f:
        score_rows = list(csv.reader(f, delimiter="\t"))
    scored = []
    for r in score_rows:
        if len(r) != 6:
            raise ValueError("malformed independent score row")
        scored.append(dict(seed=r[0], training_mse=r[1], interpolation_mse=r[2],
                           wider_mse=r[3], outside_mse=r[4], outside_rows=r[5]))
    if len(scored) != len(inputs):
        raise ValueError("score row count mismatch")
    bound = []
    for item, row in zip(inputs, scored):
        if int(row["seed"]) != int(item["id"].split("/")[0]):
            raise ValueError(f"score seed binding mismatch {item['id']}")
        bound.append(dict(id=item["id"], seed=row["seed"], training_mse=row["training_mse"],
                          interpolation_mse=row["interpolation_mse"], wider_mse=row["wider_mse"],
                          outside_mse=row["outside_mse"], outside_rows=row["outside_rows"],
                          target=item["target"], expression=item["expression"]))
    write_rows(analysis / "scored.tsv", bound)
    wit = analysis / "witnesses.jsonl"; witerr = analysis / "witnesses.stderr"
    meter.run([sys.executable, "-B", str(HERE.parents[0] / "nonlinear_full_pool_replay_20261224" / "witness.py"), str(analysis / "inputs.jsonl")],
              "interval-witnesses", 120, 180, out, wit, witerr, allow_reserve=True)
    witness_rows = [json.loads(x) for x in wit.read_text().splitlines() if x]
    if len(witness_rows) != len(inputs) or [x["id"] for x in witness_rows] != [x["id"] for x in inputs]:
        raise ValueError("witness identity/coverage mismatch")
    write_rows(analysis / "witness-status.tsv", [dict(id=x["id"], status=x["status"],
               reason=x.get("reason", ""), points_evaluated=str(x.get("points_evaluated", ""))) for x in witness_rows])
    summary = dict(pre_meter_cpu_charge_s=PREMETER_CPU_CHARGE,
                   pre_meter_wall_charge_s=PREMETER_WALL_CHARGE,
                   archive_regular_members=extracted_count, archive_omitted_links=omitted_links,
                   launched_children=len(meter.records),
                   meter_cpu_s=meter.cpu(), meter_wall_s=meter.wall(),
                   score_records=len(inputs), witness_records=len(witness_rows),
                   witness_status={k: sum(x["status"] == k for x in witness_rows)
                                   for k in sorted({x["status"] for x in witness_rows})},
                   no_retry=[FIRST], resumed_paused=PAUSED, new_ids=list(NEW_IDS), failures=failures)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
