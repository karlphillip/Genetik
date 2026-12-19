"""Training-only candidate verification, held-out scoring and aggregation."""
from __future__ import annotations

import json
import math
import statistics
import math
from pathlib import Path

import numpy as np

from independent_eval import complexity, evaluate, read_csv, validate_expression

PARITY_ATOL = 2e-7
PARITY_RTOL = 2e-7
HISTORICAL_NRMSE_THRESHOLD = 1e-6
RECENT_MSE_THRESHOLD = 1e-4


def verify(c: dict) -> int:
    matrix = json.loads(Path(c["matrix_path"]).read_text(encoding="utf-8"))
    expected = {r["run_id"]: r for r in matrix["runs"]}
    rows = []
    for run in matrix["runs"]:
        candidate_path = Path(c["candidate_root"]) / run["run_id"] / "candidate.json"
        rec = json.loads(candidate_path.read_text(encoding="utf-8")) if candidate_path.is_file() else {}
        row = {**{k: run[k] for k in ("run_id", "task", "task_family", "configuration", "seed",
                                       "training_artifact", "training_sha256", "assessment_artifact",
                                       "assessment_sha256", "dimensions", "training_rows", "grammar_family")},
               "candidate_status": rec.get("candidate_status", "missing_export"),
               "dispatch_status": rec.get("dispatch_status", "missing_process_record"),
               "expression": rec.get("expression"), "adapter_record": rec}
        # Bind execution receipt data where available, including true process
        # tree CPU/RSS and the distinction between adapter timeout and worker timeout.
        receipt_path = Path(c["protocol_root"]) / "runs" / run["run_id"] / "receipt.json"
        reservation_path = Path(c["protocol_root"]) / "runs" / run["run_id"] / "reservation.json"
        if receipt_path.is_file():
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            row["outer_execution_receipt"] = receipt
            row["process_status"] = receipt.get("status")
            row["process_tree_cpu_seconds"] = receipt.get("worker_process_tree_cpu_seconds")
            row["charged_cpu_seconds"] = receipt.get("charged_cpu_seconds")
            row["elapsed_seconds"] = receipt.get("target_wall_seconds", receipt.get("wall_seconds"))
            row["charged_elapsed_seconds"] = receipt.get("charged_wall_seconds")
            row["peak_rss_bytes_lower_bound"] = receipt.get("peak_process_group_rss_bytes")
        else:
            row["process_status"] = "no_receipt"
        if reservation_path.is_file():
            row["reserved_limits"] = json.loads(reservation_path.read_text(encoding="utf-8"))
        expression = row["expression"]
        if expression:
            try:
                train_x, train_y = read_csv(run["training_path"])
                validate_expression(expression, run["task_family"])
                independent = evaluate(expression, train_x)
                node_count, depth, ops = complexity(expression)
                native = rec.get("native_training_predictions")
                if native is None:
                    native = rec.get("public_training_predictions")
                parity = {"status": "unavailable", "rows": 0, "mismatches": None}
                if native is not None:
                    native = np.asarray(native, dtype=np.float64)
                    if native.shape == independent.shape:
                        diff = np.abs(native - independent)
                        mismatch = diff > PARITY_ATOL + PARITY_RTOL * np.abs(native)
                        parity = {"status": "match" if not np.any(mismatch) else "mismatch",
                                  "rows": int(len(diff)), "mismatches": int(np.count_nonzero(mismatch)),
                                  "maximum_absolute_difference": float(np.max(diff)) if len(diff) else 0.0,
                                  "absolute_tolerance": PARITY_ATOL, "relative_tolerance": PARITY_RTOL}
                    else:
                        parity = {"status": "mismatch", "rows": int(len(native)),
                                  "mismatches": None, "failure": "native vector shape mismatch"}
                grammar = set(("add", "sub", "mult", "div", "sin") if run["grammar_family"] in ("historical", "feynman")
                              else ("add", "sub", "mult", "div", "sin", "cos", "exp", "log", "sqrt"))
                normalized_ops = {"add" if o == "add" else "sub" if o == "sub" else
                                  "mult" if o == "mult" else "div" if o == "div" else o for o in ops}
                unsupported = sorted(set(normalized_ops) - grammar)
                mse = float(np.mean(np.square(independent - train_y)))
                if not math.isfinite(mse):
                    raise ValueError("nonfinite training MSE")
                row.update({"independent_training_mse": mse,
                            "training_target_rms": float(np.sqrt(np.mean(np.square(train_y)))),
                            "expression_nodes": node_count, "expression_depth": depth,
                            "operator_counts": ops, "grammar_unsupported_operators": unsupported,
                            "training_prediction_parity": parity,
                            "verification_status": ("verified" if not unsupported and node_count <= 25 and depth <= 8
                                                    and parity["status"] in ("match", "unavailable") else "inconsistent_export")})
            except Exception as error:
                row.update({"verification_status": "invalid_export",
                            "verification_error": f"{type(error).__name__}: {error}"})
        else:
            row["verification_status"] = "missing_export"
        rows.append(row)
    out = Path(c["output_path"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in rows), encoding="utf-8")
    return len(rows)


def score(c: dict) -> int:
    verified = [json.loads(line) for line in Path(c["verified_path"]).read_text(encoding="utf-8").splitlines() if line]
    assessment = {item["task"]: item["assessment_path"] for item in c["tasks"]}
    trainpath = {item["task"]: item["training_path"] for item in c["tasks"]}
    out = []
    heldout_cache = {}
    train_scale = {}
    for row in verified:
        task = row["task"]
        if task not in heldout_cache:
            heldout_cache[task] = read_csv(assessment[task])
            _, yy = read_csv(trainpath[task])
            train_scale[task] = max(1.0, float(np.sqrt(np.mean(np.square(yy)))))
        x, y = heldout_cache[task]
        metric = {"training_mse": row.get("independent_training_mse"),
                  "heldout_mse": None, "heldout_rmse": None, "normalized_rmse": None,
                  "recovered_historical_nrmse": False, "recovered_recent_mse": False,
                  "heldout_status": "unavailable"}
        if row.get("verification_status") == "verified":
            try:
                prediction = evaluate(row["expression"], x)
                mse = float(np.mean(np.square(prediction - y)))
                rmse = math.sqrt(mse)
                nrmse = rmse / train_scale[task]
                metric.update({"heldout_mse": mse, "heldout_rmse": rmse, "normalized_rmse": nrmse,
                               "recovered_historical_nrmse": nrmse <= HISTORICAL_NRMSE_THRESHOLD,
                               "recovered_recent_mse": mse <= RECENT_MSE_THRESHOLD,
                               "heldout_status": "scored"})
            except Exception as error:
                metric.update({"heldout_status": "invalid_on_assessment",
                               "assessment_error": f"{type(error).__name__}: {error}"})
        out.append({**row, **metric})
    p = Path(c["output_path"]); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in out), encoding="utf-8")
    return len(out)


def aggregate(c: dict) -> dict:
    rows = [json.loads(line) for line in Path(c["scores_path"]).read_text(encoding="utf-8").splitlines() if line]
    by_id = {(row["task"], row["seed"], row["configuration"]): row for row in rows}
    tasks = sorted({row["task"] for row in rows})
    summary = []
    for task in tasks:
        for config in ("A", "B", "C", "PySR", "PyOperon"):
            data = [row for row in rows if row["task"] == task and row["configuration"] == config]
            summary.append({"task": task, "configuration": config, "n": len(data),
                            "historical_recoveries": sum(bool(r["recovered_historical_nrmse"]) for r in data),
                            "recent_mse_recoveries": sum(bool(r["recovered_recent_mse"]) for r in data),
                            "median_test_mse": statistics.median([r["heldout_mse"] for r in data if r.get("heldout_mse") is not None]) if any(r.get("heldout_mse") is not None for r in data) else None,
                            "median_normalized_rmse": statistics.median([r["normalized_rmse"] for r in data if r.get("normalized_rmse") is not None]) if any(r.get("normalized_rmse") is not None for r in data) else None,
                            "median_cpu_seconds": statistics.median([r["process_tree_cpu_seconds"] for r in data if isinstance(r.get("process_tree_cpu_seconds"), (int, float))]) if any(isinstance(r.get("process_tree_cpu_seconds"), (int, float)) for r in data) else None,
                            "missing_or_inconsistent": sum(r.get("verification_status") != "verified" for r in data)})
    paired = []
    for task in tasks:
        for base, cand in (("A", "B"), ("B", "C"), ("A", "PySR"), ("A", "PyOperon")):
            w = l = t = 0
            pairs = []
            for seed in sorted({r["seed"] for r in rows if r["task"] == task}):
                x, y = by_id.get((task, seed, base)), by_id.get((task, seed, cand))
                if not x or not y or x.get("heldout_mse") is None or y.get("heldout_mse") is None:
                    continue
                delta = y["heldout_mse"] - x["heldout_mse"]
                if abs(delta) <= 1e-12: t += 1
                elif delta < 0: w += 1
                else: l += 1
                pairs.append({"seed": seed, "baseline_mse": x["heldout_mse"], "candidate_mse": y["heldout_mse"], "candidate_minus_baseline": delta})
            paired.append({"task": task, "baseline": base, "candidate": cand,
                           "wins": w, "losses": l, "ties": t, "pairs": pairs})
    report = {"schema": 1, "status": "completed", "rows": len(rows),
              "workload_summary": summary, "paired_error_comparisons": paired,
              "interpretation": "numerical agreement within thresholds is not proof of symbolic equivalence; unavailable, invalid, timed-out, and inconsistent exports remain separately classified"}
    Path(c["output_path"]).write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


def aggregate_rows(rows: list[dict], output_path: str | Path) -> dict:
    """Produce training-independent summaries and paired recovery accounting."""
    from math import comb

    def binom_two_sided(k: int, n: int) -> float:
        if n == 0:
            return 1.0
        tail = min(k, n-k)
        p = sum(comb(n, i) for i in range(tail + 1)) / (2 ** n)
        return min(1.0, 2.0 * p)

    by_id = {(r["task"], r["seed"], r["configuration"]): r for r in rows}
    tasks = sorted({r["task"] for r in rows})
    configs = ("A", "B", "C", "PySR", "PyOperon")
    summary = []
    for task in tasks:
        for config in configs:
            data = [r for r in rows if r["task"] == task and r["configuration"] == config]
            vals = [r["heldout_mse"] for r in data if isinstance(r.get("heldout_mse"), (int, float))]
            cpus = [r.get("charged_cpu_seconds", r.get("process_tree_cpu_seconds")) for r in data]
            cpus = [x for x in cpus if isinstance(x, (int, float)) and x > 0]
            summary.append({"task": task, "configuration": config, "scheduled": len(data),
                "scored": len(vals), "historical_recoveries": sum(bool(r.get("recovered_historical_nrmse")) for r in data),
                "recent_mse_recoveries": sum(bool(r.get("recovered_recent_mse")) for r in data),
                "median_test_mse": statistics.median(vals) if vals else None,
                "median_normalized_rmse": statistics.median([r["normalized_rmse"] for r in data if r.get("normalized_rmse") is not None]) if any(r.get("normalized_rmse") is not None for r in data) else None,
                "median_process_cpu_seconds": statistics.median(cpus) if cpus else None,
                "missing_invalid_or_inconsistent": sum(r.get("verification_status") != "verified" for r in data)})
    paired = []
    for task in tasks:
        for baseline, candidate in (("A", "B"), ("B", "C"), ("A", "PySR"), ("A", "PyOperon")):
            rw = rl = rt = ew = el = et = 0
            gain_pairs = []
            for seed in sorted({r["seed"] for r in rows if r["task"] == task}):
                a = by_id.get((task, seed, baseline)); b = by_id.get((task, seed, candidate))
                if not a or not b:
                    continue
                ar = bool(a.get("primary_recovery"))
                br = bool(b.get("primary_recovery"))
                if br and not ar: rw += 1
                elif ar and not br: rl += 1
                else: rt += 1
                if a.get("heldout_mse") is not None and b.get("heldout_mse") is not None:
                    d = b["heldout_mse"] - a["heldout_mse"]
                    if d < -1e-12: ew += 1
                    elif d > 1e-12: el += 1
                    else: et += 1
                    gain_pairs.append({"seed": seed, "baseline_mse": a["heldout_mse"],
                                       "candidate_mse": b["heldout_mse"], "delta": d})
            paired.append({"task": task, "baseline": baseline, "candidate": candidate,
                "recovery_wins": rw, "recovery_losses": rl, "recovery_ties": rt,
                "discordant_pairs": rw + rl, "recovery_exact_two_sided_p": binom_two_sided(rw, rw+rl),
                "error_wins": ew, "error_losses": el, "error_ties": et, "error_pairs": gain_pairs})
    report = {"schema": 2, "status": "completed", "rows": len(rows),
              "workload_summary": summary, "paired_comparisons": paired,
              "interpretation": "Numerical threshold recovery is not proof of symbolic equivalence. Timed out, unavailable, invalid, and inconsistent exports remain in scheduled denominators."}
    Path(output_path).write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report
