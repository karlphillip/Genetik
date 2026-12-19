"""Capture a timeout-qualified PySR CSV row after the bounded process exits."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from independent_eval import evaluate, read_csv


def capture(run_id: str, task: str, seed: int, train_path: Path,
            output_root: Path, receipt_path: Path, launch_path: Path,
            deadline_seconds: float) -> dict:
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("run_id") not in (None, run_id):
        raise ValueError("receipt run identity mismatch")
    status = receipt.get("status")
    if status not in {"completed", "timed_out", "resource_exhausted", "nonzero_exit"}:
        return {"run_id": run_id, "task": task, "seed": seed, "framework": "PySR",
                "status": "unavailable", "process_status": status}
    candidates = [output_root / run_id / "hall_of_fame.csv",
                  output_root / "hall_of_fame.csv"]
    candidates.extend(output_root.glob(f"**/{run_id}/hall_of_fame.csv"))
    hof = next((path for path in candidates if path.is_file() and path.stat().st_size), None)
    if hof is None:
        return {"run_id": run_id, "task": task, "seed": seed, "framework": "PySR",
                "status": "missing_export", "process_status": status}
    raw = hof.read_bytes()
    stat = hof.stat()
    try:
        rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
        rows = [{str(k).strip().lower(): v for k, v in row.items()} for row in rows]
        required = {"complexity", "loss", "equation"}
        if not rows or not required.issubset(rows[0]):
            raise ValueError("unsupported or partial HOF schema")
        eligible = []
        for index, row in enumerate(rows):
            loss, count, expression = float(row["loss"]), int(row["complexity"]), row["equation"]
            if not np.isfinite(loss) or not expression:
                continue
            eligible.append((loss, count, expression, index))
        if not eligible:
            raise ValueError("HOF has no finite equation rows")
        loss, native_complexity, expression, index = min(eligible, key=lambda x: (x[0], x[1], x[2]))
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
        launch_ns = launch.get("launch_epoch_ns")
        if launch.get("run_id") != run_id or type(launch_ns) is not int:
            raise ValueError("missing or mismatched prelaunch clock record")
        if stat.st_mtime_ns < launch_ns or (stat.st_mtime_ns - launch_ns) > deadline_seconds * 1e9:
            raise ValueError("HOF file was not durably saved before the search deadline")
        x, y = read_csv(train_path)
        predictions = evaluate(expression, x)
        mse = float(np.mean((predictions - y) ** 2))
        return {"run_id": run_id, "task": task, "seed": seed, "framework": "PySR",
                "status": "captured", "process_status": status,
                "expression": expression, "selected_expression": expression,
                "selected_hall_of_fame_index": index, "native_loss": loss,
                "training_mse_independent": mse, "native_complexity": native_complexity,
                "native_training_predictions": predictions.tolist(),
                "prediction_source": "independent evaluation of exact selected HOF row",
                "hof_path": str(hof), "hof_sha256": hashlib.sha256(raw).hexdigest(),
                "hof_bytes": len(raw), "hof_mtime_ns": stat.st_mtime_ns,
                "launch_epoch_ns": launch_ns,
                "capture_deadline_seconds": deadline_seconds,
                "selection": "training HOF Loss then Complexity then Equation lexical",
                "failure": None}
    except Exception as error:
        return {"run_id": run_id, "task": task, "seed": seed, "framework": "PySR",
                "status": "invalid_export", "process_status": status,
                "hof_path": str(hof), "hof_sha256": hashlib.sha256(raw).hexdigest(),
                "failure": f"{type(error).__name__}: {error}"}
