#!/usr/bin/env python3
"""Bounded, safe four-arm frozen replay for the pinned LM probe."""
import argparse
import csv
import hashlib
import io
import json
import resource
import subprocess
import time
import tarfile
from pathlib import Path

FRESH_SHA = "4832471acb3ca66f155b90ec1ad765a4126b12244635bcd1640fc7de464d9cfb"
CONT_SHA = "ecf4e3491de540712295c951fac9df4ea9cf5c636f7352baeaa3ea82fae50355"
FRESH_IDS = list(range(2026129402, 2026129441)) + list(range(2026129501, 2026129528))
CONT_IDS = list(range(2026129528, 2026129541))
ARMS = ("base", "gradient", "step", "both")


def fail(message):
    raise ValueError(message)


def archive_members(path, expected_sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        fail(f"archive digest mismatch: {path}")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        for member in tf.getmembers():
            name = member.name
            parts = name.split("/")
            if name.startswith("/") or any(p in ("", ".", "..") for p in parts):
                # Leading ./ is an expected archive spelling, normalize it safely.
                while parts and parts[0] == ".":
                    parts.pop(0)
                if name.startswith("/") or any(p in ("", "..") for p in parts):
                    fail(f"unsafe archive member: {name}")
            normalized = "/".join(parts)
            if member.isdir():
                continue
            if not member.isfile():
                # The prior raw bundle contains obsolete symlink entries. They are
                # never extracted or followed; required evidence must be regular.
                continue
            if normalized in result:
                fail(f"duplicate normalized archive member: {normalized}")
            stream = tf.extractfile(member)
            if stream is None:
                fail(f"unreadable regular archive member: {normalized}")
            result[normalized] = stream.read()
    return result


def tsv(data, label):
    text = data.decode("utf-8")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def get_case(fresh, cont, seed):
    sid = str(seed)
    if seed in FRESH_IDS:
        root = f"fresh-confirmation/work/{sid}/"
        slots_path = root + f"pairs/full/pair-slots-{sid}.tsv"
        slots_files = fresh
        if seed == 2026129527:
            cap_path = f"work/{sid}/refit-full/fixed/caps.tsv"
            fit_path = f"work/{sid}/refit-full/fixed/fit-history.tsv"
            aux_files = cont
        else:
            cap_path = root + "full.caps.tsv"
            fit_path = root + "refit-full/fixed/fit-history.tsv"
            aux_files = fresh
    else:
        root = f"work/{sid}/"
        slots_path = root + f"pairs/full/pair-slots-{sid}.tsv"
        cap_path = root + "refit-full/fixed/caps.tsv"
        fit_path = root + "refit-full/fixed/fit-history.tsv"
        slots_files = aux_files = cont
    slots_bytes = slots_files.get(slots_path)
    cap_bytes = aux_files.get(cap_path)
    fit_bytes = aux_files.get(fit_path)
    if slots_bytes is None or cap_bytes is None or fit_bytes is None:
        fail(f"missing retained case evidence for {seed}")
    slots = tsv(slots_bytes, slots_path)
    expected = {(str(g), str(r)) for g in range(1, 21) for r in range(1, 9)}
    got = {(r["generation"], r["rank"]) for r in slots}
    if len(slots) != 160 or got != expected or any(r["seed"] != sid for r in slots):
        fail(f"incomplete or misbound 20x8 full-pool slots for {seed}")
    caprows = [x for x in tsv(cap_bytes, cap_path) if x.get("0", "") == sid]
    if not caprows:
        rawrows = [x for x in csv.reader(io.StringIO(cap_bytes.decode()), delimiter="\t") if x]
        caprows = [x for x in rawrows if x[0] == sid]
    if len(caprows) != 1:
        fail(f"cap identity not unique for {seed}")
    cap = caprows[0][-1]
    if not float(cap) > 0:
        fail(f"nonpositive cap for {seed}")

    # Bind every prior fit start to the exact archived generation/rank and score.
    fitrows = tsv(fit_bytes, fit_path)
    by_slot = {(r["generation"], r["rank"]): r for r in slots}
    for row in fitrows:
        if row.get("seed") != sid or row.get("mode") != "fixed":
            fail(f"archived fit history identity mismatch for {seed}")
        key = (row["generation"], row["rank"])
        if key not in by_slot or float(row["start_mse"]) != float(by_slot[key]["training_mse"]):
            fail(f"archived fit-start binding mismatch for {seed} {key}")
    return slots_bytes, cap, slots, fitrows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fresh", type=Path, required=True)
    ap.add_argument("--continuation", type=Path, required=True)
    ap.add_argument("--probe-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--resume", action="store_true", help="reuse completed arm files in an interrupted output")
    ap.add_argument("--prior-cpu-upper-bound", type=float, default=0.0,
                    help="conservative charge for a prior interrupted wrapper segment")
    ap.add_argument("--prior-elapsed-upper-bound", type=float, default=0.0)
    args = ap.parse_args()
    if args.prior_cpu_upper_bound < 0 or args.prior_elapsed_upper_bound < 0:
        fail("negative prior accounting")
    if args.output.exists() and not args.resume:
        fail("output exists; use a fresh path or explicitly pass --resume")
    args.output.mkdir(parents=True, exist_ok=True)
    cpu_start = time.process_time()
    child_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall_start = time.monotonic()
    fresh = archive_members(args.fresh, FRESH_SHA)
    cont = archive_members(args.continuation, CONT_SHA)
    ids = FRESH_IDS + CONT_IDS
    if len(ids) != 79 or len(set(ids)) != 79 or 2026129401 in ids:
        fail("frozen ID set invalid")
    exe = {name: args.probe_dir / name for name in ARMS}
    for name, path in exe.items():
        if not path.is_file() or not path.stat().st_mode & 0o111:
            fail(f"missing executable {path}")

    plan = {"ids": ids, "arms": ARMS, "max_cpu_seconds": 180,
            "max_elapsed_seconds": 360, "stop_cpu_seconds": 162,
            "stop_elapsed_seconds": 324, "invocations": 0}
    (args.output / "preflight.json").write_text(json.dumps({
        "fresh_sha256": FRESH_SHA, "continuation_sha256": CONT_SHA,
        "cases": len(ids), "slots_per_case": 160,
        "never_run": [2026129401], "archived_fit_start_bindings": "validated"
    }, indent=2) + "\n")
    meta = []
    invocations_path = args.output / "invocations.jsonl"
    invocations_path.write_text("")
    completed = 0
    for index, seed in enumerate(ids):
        slots_bytes, cap, slots, fitrows = get_case(fresh, cont, seed)
        case_dir = args.output / str(seed)
        case_dir.mkdir(exist_ok=True)
        (case_dir / "pair-slots.tsv").write_bytes(slots_bytes)
        (case_dir / "seed.tsv").write_text(f"{seed}\n")
        (case_dir / "caps.tsv").write_text(f"{seed}\t{cap}\n")
        order = ARMS[index % 4:] + ARMS[:index % 4]
        for arm in order:
            used_cpu = (time.process_time() - cpu_start)
            child_now = resource.getrusage(resource.RUSAGE_CHILDREN)
            used_cpu += (child_now.ru_utime + child_now.ru_stime - child_start.ru_utime - child_start.ru_stime)
            used_wall = time.monotonic() - wall_start
            if used_cpu >= 162 or used_wall >= 324:
                (args.output / "partial.json").write_text(json.dumps({"completed_calls": completed,
                    "cpu_seconds_before_stop": used_cpu, "elapsed_seconds_before_stop": used_wall,
                    "reason": "stop margin reached"}, indent=2) + "\n")
                fail("conservative stop margin reached; partial output retained")
            run_dir = case_dir / arm
            run_dir.mkdir(exist_ok=True)
            stdout_path = run_dir / "stdout.tsv"
            stderr_path = run_dir / "stderr.txt"
            history = run_dir / "fit-history.tsv"
            # A complete arm is retained on restart and never repeated.
            if stdout_path.exists() and stderr_path.exists() and history.is_file():
                proc_rc = 0
                elapsed = None
                child_cpu = None
                stdout_text = stdout_path.read_text()
                stderr_text = stderr_path.read_text()
            else:
                started = time.monotonic()
                before = resource.getrusage(resource.RUSAGE_CHILDREN)
                proc = subprocess.run([str(exe[arm]), str(case_dir / "pair-slots.tsv"),
                    str(case_dir / "seed.tsv"), str(case_dir / "caps.tsv"), "fixed-primary"],
                    cwd=run_dir, text=True, capture_output=True, check=False)
                elapsed = time.monotonic() - started
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                child_cpu = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)
                stdout_path.write_text(proc.stdout)
                stderr_path.write_text(proc.stderr)
                proc_rc = proc.returncode
                stdout_text = proc.stdout
                stderr_text = proc.stderr
            if proc_rc != 0 or not history.is_file():
                fail(f"replay failed for {seed}/{arm} exit={proc_rc}")
            rows = list(csv.DictReader(io.StringIO(stdout_text), delimiter="\t"))
            chosen = [r for r in rows if r.get("arm") == "SdivScale" and r.get("mode") == "fixed"]
            if len(chosen) != 1 or int(chosen[0]["seed"]) != seed:
                fail(f"selected row identity invalid: {seed}/{arm}")
            process_cpu = None
            m = __import__("re").search(r"refit_cpu_s=([0-9.eE+-]+)", stderr_text)
            if m:
                process_cpu = float(m.group(1))
            else:
                fail(f"missing driver process CPU binding: {seed}/{arm}")
            rec = {"seed": seed, "arm": arm, "order_index": index,
                "return_code": proc_rc, "wrapper_child_cpu_s": child_cpu,
                "wrapper_elapsed_s": elapsed, "driver_process_cpu_s": process_cpu,
                "driver_cpu_s": float(chosen[0]["cpu_s"]),
                "driver_wall_s": float(chosen[0]["wall_s"]), "fits": int(chosen[0]["fits"]),
                "loss_attempts": int(chosen[0]["loss_attempts"]),
                "jacobians": int(chosen[0]["jacobians"]),
                "linear_solves": int(chosen[0]["linear_solves"]),
                "expression": chosen[0]["expression"], "training_mse": float(chosen[0]["training_mse"]),
                "interpolation_mse": float(chosen[0]["interpolation_mse"]),
                "wider_mse": float(chosen[0]["extrapolation_mse"]),
                "stops": chosen[0]["stops"]}
            meta.append(rec)
            with invocations_path.open("a") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")
            completed += 1
        if index % 8 == 7:
            print(f"completed case {index+1}/79", flush=True)
    total_cpu = args.prior_cpu_upper_bound + time.process_time() - cpu_start
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    total_cpu += child.ru_utime + child.ru_stime - child_start.ru_utime - child_start.ru_stime
    total_wall = args.prior_elapsed_upper_bound + time.monotonic() - wall_start
    if total_cpu > 180 or total_wall > 360:
        fail("authorized allowance exceeded after final call")
    (args.output / "accounting.json").write_text(json.dumps({
        "completed_calls": completed, "expected_calls": 316,
        "calls_executed_during_final_reconciliation": sum(1 for x in meta if x["wrapper_child_cpu_s"] is not None),
        "process_cpu_seconds_parent_plus_children": total_cpu,
        "elapsed_seconds": total_wall,
        "prior_interrupted_segment_cpu_upper_bound_seconds": args.prior_cpu_upper_bound,
        "prior_interrupted_segment_elapsed_upper_bound_seconds": args.prior_elapsed_upper_bound,
        "within_cpu_allowance": total_cpu <= 180,
        "within_elapsed_allowance": total_wall <= 360,
        "note": "fixed-primary replay; allowance covers all child numerical calls and runner work"
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
