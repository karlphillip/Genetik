#!/usr/bin/env python3
"""Frozen PySR adapter with durable, monotonic-deadline Hall-of-Fame capture."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import threading
import time

from capture_support import DurableHofCapture, atomic_bytes, canonical, sha256


def read_training(path: Path):
    import numpy as np
    import pandas as pd
    data = pd.read_csv(path)
    if "y" not in data or data.empty:
        raise ValueError("training CSV must have rows and a y column")
    x = data.drop(columns=["y"]).to_numpy(dtype=np.float64)
    y = data["y"].to_numpy(dtype=np.float64)
    if x.shape[1] != 5 or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("PySR fixture requires five finite input columns")
    return x, y


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--internal-timeout-seconds", type=float, default=110.0)
    parser.add_argument("--qualification", action="store_true")
    args = parser.parse_args(argv)

    start_ns = time.monotonic_ns()
    output = args.output_dir
    capture_dir = output / "capture"
    output.mkdir(parents=True, exist_ok=False)
    capture_dir.mkdir()
    training_sha = sha256(args.training.read_bytes())
    hof = output / "pysr" / f"{args.task}-{args.seed}" / "hall_of_fame.csv"
    capture = DurableHofCapture(hof, capture_dir, args.run_id, start_ns, 120.0)
    atomic_bytes(output / "capture-protocol.json", canonical({
        "run_id": args.run_id,
        "training_sha256": training_sha,
        "supervisor_started_monotonic_ns": start_ns,
        "deadline_monotonic_ns": capture.deadline_ns,
        "deadline_seconds": 120,
        "capture_definition": "complete strict HOF CSV, fully copied and fsynced by the deadline",
    }) + b"\n")

    import numpy as np
    import pandas as pd
    x, y = read_training(args.training)
    from pysr import PySRRegressor

    # Qualification exercises the real adapter and capture mechanism with a
    # deliberately small synthetic search. Target runs always use the full
    # frozen settings below.
    qualification_settings = {
        "populations": 1,
        "population_size": 8 if args.qualification else 64,
        "niterations": 1 if args.qualification else 1000000,
        "maxsize": 8 if args.qualification else 25,
        "maxdepth": 4 if args.qualification else 8,
        "tournament_selection_n": 3 if args.qualification else 15,
        "timeout_in_seconds": 15.0 if args.qualification else args.internal_timeout_seconds,
    }
    model = PySRRegressor(
        binary_operators=["+", "-", "*", "/"],
        unary_operators=["sin"],
        **qualification_settings,
        warmup_maxsize_by=0.0,
        elementwise_loss="L2DistLoss()",
        loss_scale="linear",
        should_optimize_constants=True,
        optimizer_algorithm="BFGS",
        optimizer_nrestarts=2,
        optimizer_f_calls_limit=10000,
        optimize_probability=0.14,
        parsimony=0.0,
        precision=64,
        random_state=args.seed,
        parallelism="serial",
        deterministic=True,
        run_id=f"{args.task}-{args.seed}",
        output_directory=str(output / "pysr"),
        temp_equation_file=False,
        delete_tempfiles=False,
        verbosity=0,
        progress=False,
    )

    stop = threading.Event()
    capture_errors: list[str] = []

    def monitor():
        while not stop.is_set():
            try:
                capture.capture_once(pgrp=os.getpgrp())
            except BaseException as error:  # evidence observer must not hide a fit failure
                capture_errors.append(f"{type(error).__name__}: {error}")
            stop.wait(0.1)

    watcher = threading.Thread(target=monitor, name="pysr-hof-capture", daemon=True)
    watcher.start()
    fit_started_ns = time.monotonic_ns()
    fit_status = "completed"
    fit_error = None
    try:
        model.fit(pd.DataFrame(x, columns=[f"x{i}" for i in range(5)]), y)
    except BaseException as error:
        fit_status = "failed"
        fit_error = f"{type(error).__name__}: {error}"
    finally:
        try:
            capture.capture_once(pgrp=os.getpgrp())
        except BaseException as error:
            capture_errors.append(f"{type(error).__name__}: {error}")
        stop.set()
        watcher.join(timeout=1.0)

    # This record is diagnostic. The assessment uses only the durable HOF
    # snapshots, never a post-fit table that may have appeared after cutoff.
    run_record = {
        "schema": 1,
        "run_id": args.run_id,
        "task": args.task,
        "seed": args.seed,
        "training_sha256": training_sha,
        "status": fit_status,
        "error": fit_error,
        "qualification": args.qualification,
        "supervisor_started_monotonic_ns": start_ns,
        "fit_started_monotonic_ns": fit_started_ns,
        "finished_monotonic_ns": time.monotonic_ns(),
        "internal_timeout_seconds": args.internal_timeout_seconds,
        "capture_errors": capture_errors,
        "capture_count": len(capture.captured_hashes),
        "captured_hashes": sorted(capture.captured_hashes),
        "fit_returned_before_cutoff": time.monotonic_ns() <= capture.deadline_ns,
    }
    qualification_ok = True
    if args.qualification:
        # A qualification run is useful only if this exact invocation durably
        # left at least one complete, content-addressed HOF before its
        # monotonic deadline. Never infer qualification from the mutable
        # post-fit source CSV or from a prior run's output directory.
        index = capture_dir / "captures.jsonl"
        qualified = []
        try:
            from capture_support import parse_complete_hof
            for line in index.read_text().splitlines():
                record = json.loads(line)
                if record.get("run_id") != args.run_id:
                    raise ValueError("capture run identity mismatch")
                if record.get("supervisor_started_monotonic_ns") != start_ns:
                    raise ValueError("capture monotonic clock origin mismatch")
                if record.get("durable_recorded_monotonic_ns", capture.deadline_ns + 1) > capture.deadline_ns:
                    continue
                artifact = capture_dir / record["artifact"]
                payload = artifact.read_bytes()
                if sha256(payload) != record.get("sha256"):
                    raise ValueError("capture content hash mismatch")
                candidates = parse_complete_hof(payload)
                if len(candidates) != record.get("candidate_count"):
                    raise ValueError("capture candidate count mismatch")
                qualified.append({"sha256": record["sha256"], "candidate_count": len(candidates),
                                  "durable_recorded_monotonic_ns": record["durable_recorded_monotonic_ns"]})
            qualification_ok = bool(qualified)
        except Exception as error:
            qualification_ok = False
            run_record["qualification_error"] = f"{type(error).__name__}: {error}"
        run_record["qualification_capture_count"] = len(qualified)
        run_record["qualification_captures"] = qualified
        run_record["qualification_passed"] = qualification_ok
    atomic_bytes(output / "run-record.json", canonical(run_record) + b"\n")
    print(json.dumps({key: value for key, value in run_record.items() if key != "capture_errors"}, sort_keys=True))
    return 0 if fit_status == "completed" and qualification_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
