#!/usr/bin/env python3
"""Training-only selection, deadline-HOF verification, and held-out assessment."""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys


HERE = Path(__file__).resolve().parents[1]
TASKS = ("feynman_I_13_12", "feynman_I_12_11")
SEEDS = (202612061, 202612062, 202612063)
BOUNDS = {task: ((1.0, 5.0),) * 5 for task in TASKS}
TARGET_TEXT = {
    "feynman_I_13_12": "x4*x0*x1*(1/x3 - 1/x2)",
    "feynman_I_12_11": "x0*(x1 + x2*x3*sin(x4))",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    payload = canonical(value) + b"\n"
    with temp.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    temp.replace(path)
    import os
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    if not records or "y" not in records[0]:
        raise ValueError(f"missing training/evaluation rows: {path}")
    columns = [name for name in records[0] if name != "y"]
    x = [[float(row[name]) for name in columns] for row in records]
    y = [float(row["y"]) for row in records]
    if any(not math.isfinite(value) for row in x for value in row) or any(not math.isfinite(value) for value in y):
        raise ValueError(f"nonfinite input in {path}")
    return x, y


def eval_ast(node, x):
    if isinstance(node, ast.Expression):
        return eval_ast(node.body, x)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        i = int(node.id[1:])
        if i >= len(x):
            raise ValueError("variable outside frozen arity")
        return float(x[i])
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = eval_ast(node.operand, x)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a, b = eval_ast(node.left, x), eval_ast(node.right, x)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
        if isinstance(node.op, ast.Pow): return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return math.sin(eval_ast(node.args[0], x))
    raise ValueError("unsupported equation grammar")


def parse_equation(text: str):
    node = ast.parse(text.replace("^", "**"), mode="eval")
    # Reuse capture grammar constraints by importing the exact validator.
    from capture_support import _validate_expr
    _validate_expr(text)
    return node


def mse(text: str, x, y) -> float:
    node = parse_equation(text)
    predictions = [eval_ast(node, row) for row in x]
    if len(predictions) != len(y) or any(not math.isfinite(p) for p in predictions):
        raise ValueError("candidate has nonfinite training predictions")
    return sum((p - t) ** 2 for p, t in zip(predictions, y)) / len(y)


def interval(node, task: str):
    if isinstance(node, ast.Expression): return interval(node.body, task)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        v = float(node.value); return v, v, False
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        return BOUNDS[task][int(node.id[1])] + (False,)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        lo, hi, bad = interval(node.operand, task)
        return (-hi, -lo, bad) if isinstance(node.op, ast.USub) else (lo, hi, bad)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return -1.0, 1.0, interval(node.args[0], task)[2]
    if isinstance(node, ast.BinOp):
        alo, ahi, ab = interval(node.left, task); blo, bhi, bb = interval(node.right, task)
        bad = ab or bb
        if isinstance(node.op, ast.Add): out = (alo + blo, ahi + bhi)
        elif isinstance(node.op, ast.Sub): out = (alo - bhi, ahi - blo)
        elif isinstance(node.op, ast.Mult):
            vals = (alo * blo, alo * bhi, ahi * blo, ahi * bhi); out = (min(vals), max(vals))
        elif isinstance(node.op, ast.Div):
            if blo <= 0 <= bhi: return -math.inf, math.inf, True
            vals = (alo / blo, alo / bhi, ahi / blo, ahi / bhi); out = (min(vals), max(vals))
        elif isinstance(node.op, ast.Pow):
            # Candidate constants are discrete literals. Keep a conservative interval.
            if blo != bhi or not float(blo).is_integer(): return -math.inf, math.inf, True
            values = [alo ** int(blo), ahi ** int(blo)]
            if int(blo) % 2 == 0 and alo <= 0 <= ahi: values.append(0.0)
            out = min(values), max(values)
        else: raise ValueError("unsupported interval operator")
        return math.nextafter(out[0], -math.inf), math.nextafter(out[1], math.inf), bad
    raise ValueError("unsupported interval expression")


def source_divisor_status(tree, task: str) -> str:
    divisors = [node.right for node in ast.walk(tree) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)]
    for divisor in divisors:
        lo, hi, bad = interval(divisor, task)
        if not (lo <= 0 <= hi) and not bad:
            continue
        # A rational point with an exactly zero divisor proves invalidity.
        for i in range(1, 8):
            point = [1.0 + ((i * 13 + j * 7) % 40) / 10.0 for j in range(5)]
            try:
                value = eval_ast(divisor, point)
                if value == 0.0:
                    return "invalid"
            except (ArithmeticError, ValueError, OverflowError):
                return "invalid"
        return "uncertain"
    return "valid"


def sym_expr(node, symbols):
    import sympy as sp
    if isinstance(node, ast.Expression): return sym_expr(node.body, symbols)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return sp.Rational(str(node.value))
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit(): return symbols[int(node.id[1])]
    if isinstance(node, ast.UnaryOp):
        v = sym_expr(node.operand, symbols)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a, b = sym_expr(node.left, symbols), sym_expr(node.right, symbols)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
        if isinstance(node.op, ast.Pow): return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return sp.sin(sym_expr(node.args[0], symbols))
    raise ValueError("unsupported symbolic form")


def target_expr(task: str, symbols):
    import sympy as sp
    x0, x1, x2, x3, x4 = symbols
    if task == "feynman_I_13_12": return x4 * x0 * x1 * (1 / x3 - 1 / x2)
    return x0 * (x1 + x2 * x3 * sp.sin(x4))


def symbolic_status(task: str, tree):
    import sympy as sp
    symbols = sp.symbols("x0:5")
    candidate = sym_expr(tree, symbols)
    target = target_expr(task, symbols)
    try:
        difference = sp.trigsimp(sp.cancel(sp.together(candidate - target)))
        if difference == 0 or difference.equals(0) is True:
            return "proved"
    except Exception:
        pass
    for k in range(1, 24):
        point = [sp.Rational(10 + ((k * 17 + j * 11) % 40), 10) for j in range(5)]
        if any(not (1 <= item <= 5) for item in point):
            continue
        try:
            residual = sp.N((candidate - target).subs(dict(zip(symbols, point))), 80)
            if residual.is_finite and abs(residual) > sp.Float("1e-50"):
                return "disproved"
        except Exception:
            continue
    return "unresolved"


def expected_slots(protocol):
    expected = [(task, seed) for task in TASKS for seed in SEEDS]
    rows = protocol["run_matrix"]
    observed = [(row["control_id"], row["seed"]) for row in rows]
    if observed != expected or len(rows) != 6 or len({row["run_id"] for row in rows}) != 6:
        raise ValueError("the frozen PySR target input must be exactly six ordered slots")
    if any(row["method"] != "PySR" for row in rows):
        raise ValueError("the target matrix contains a non-PySR run")
    return rows


def preflight(args):
    protocol = json.loads(args.protocol.read_text())
    rows = expected_slots(protocol)
    for task in TASKS:
        train = HERE / "inputs/training" / f"{task}-training.csv"
        held = HERE / "inputs/heldout" / f"{task}-heldout.csv"
        # Hash held-out bytes without parsing labels; this binds inputs without
        # using them for selection or exposing values to the search adapter.
        actual_train_sha, actual_held_sha = sha(train), sha(held)
        control = next(item for item in protocol["controls"] if item["id"] == task)
        if actual_train_sha != control["training_sha256"] or actual_held_sha != control["assessment_sha256"]:
            raise ValueError(f"frozen CSV hash mismatch for {task}")
    results = json.loads((HERE / "inputs/genetik-results.json").read_text())
    genetik_rows = [row for row in results["runs"] if row["task"] in TASKS]
    if len(genetik_rows) != 6 or any(not row["export_available"] for row in genetik_rows):
        raise ValueError("archived #114 comparator does not cover all six task/seed pairs")
    for row in genetik_rows:
        export = HERE / "inputs/genetik_exports" / f"{row['run_id']}.json"
        if not export.is_file() or sha(export) != row["export_sha256"]:
            raise ValueError(f"archived Genetik export hash mismatch for {row['run_id']}")
    output = {
        "status": "passed", "slot_count": len(rows),
        "slot_order": [row["run_id"] for row in rows],
        "selection_rule": "native Loss ascending, then Complexity, then Equation lexical; latest complete deadline HOF only",
        "heldout_values_read": False,
        "training_hashes": {task: sha(HERE / "inputs/training" / f"{task}-training.csv") for task in TASKS},
        "heldout_hashes_only": {task: sha(HERE / "inputs/heldout" / f"{task}-heldout.csv") for task in TASKS},
        "genetik_export_hashes_verified": 6,
    }
    write(args.output, output)
    print(json.dumps(output, sort_keys=True))


def verify(args):
    protocol = json.loads(args.protocol.read_text())
    rows = expected_slots(protocol)
    output = []
    selection_rows = []
    for run in rows:
        run_id, task, seed = run["run_id"], run["control_id"], run["seed"]
        raw_dir = HERE / "outputs/raw" / run_id
        captures = raw_dir / "capture"
        cap_protocol_path = raw_dir / "capture-protocol.json"
        capture_records = []
        capture_path = captures / "captures.jsonl"
        if cap_protocol_path.is_file() and capture_path.is_file():
            cap_protocol = json.loads(cap_protocol_path.read_text())
            if cap_protocol.get("run_id") != run_id or cap_protocol.get("training_sha256") != sha(HERE / "inputs/training" / f"{task}-training.csv"):
                raise ValueError(f"capture protocol is misbound: {run_id}")
            for line in capture_path.read_text().splitlines():
                record = json.loads(line)
                if record.get("run_id") != run_id:
                    raise ValueError(f"capture run ID mismatch: {run_id}")
                artifact = captures / record["artifact"]
                if sha(artifact) != record["sha256"]:
                    raise ValueError(f"capture content hash mismatch: {run_id}")
                if record["durable_recorded_monotonic_ns"] > record["supervisor_deadline_monotonic_ns"]:
                    continue
                if record["supervisor_started_monotonic_ns"] != cap_protocol["supervisor_started_monotonic_ns"]:
                    raise ValueError(f"capture monotonic clock origin mismatch: {run_id}")
                from capture_support import parse_complete_hof
                candidates = parse_complete_hof(artifact.read_bytes())
                if len(candidates) != record["candidate_count"]:
                    raise ValueError(f"capture candidate count mismatch: {run_id}")
                record["path"] = str(artifact.relative_to(HERE))
                record["candidates"] = candidates
                capture_records.append(record)
        # Deduplicate repeat HOF snapshots by literal equation while retaining
        # the earliest complete supporting artifact for each candidate.
        candidate_by_text = {}
        for capture_record in sorted(capture_records, key=lambda x: x["durable_recorded_monotonic_ns"]):
            for candidate in capture_record["candidates"]:
                candidate_by_text.setdefault(candidate["equation"], {
                    **candidate, "capture_sha256": capture_record["sha256"],
                    "capture_monotonic_ns": capture_record["durable_recorded_monotonic_ns"],
                    "capture_path": capture_record["path"],
                })
        latest = max(capture_records, key=lambda x: x["durable_recorded_monotonic_ns"]) if capture_records else None
        selected = None
        train_mse = None
        train_file = HERE / "inputs/training" / f"{task}-training.csv"
        if latest:
            # This is exactly the frozen PySR rule applied only to the latest
            # complete Hall of Fame durable by cutoff.
            row = min(latest["candidates"], key=lambda c: (c["loss"], c["complexity"], c["equation"]))
            xtrain, ytrain = read_csv(train_file)
            selected = dict(row)
            train_mse = mse(row["equation"], xtrain, ytrain)
            selection_rows.append({
                "run_id": run_id, "task": task, "seed": seed,
                "capture_sha256": latest["sha256"],
                "capture_path": latest["path"],
                "capture_monotonic_ns": latest["durable_recorded_monotonic_ns"],
                "native_training_loss": row["loss"], "native_complexity": row["complexity"],
                "equation": row["equation"], "independent_training_mse": train_mse,
                "training_csv_sha256": sha(train_file),
            })
        output.append({
            "run_id": run_id, "task": task, "seed": seed,
            "deadline_qualified_capture_count": len(capture_records),
            "deadline_qualified_candidate_observations": sum(r["candidate_count"] for r in capture_records),
            "deadline_qualified_unique_equations": len(candidate_by_text),
            "capture_hashes": [r["sha256"] for r in capture_records],
            "selected": selected,
            "independent_training_mse": train_mse,
            "status": "selected" if selected else "missing_evidence",
        })
    freeze = {
        "schema": 1,
        "status": "frozen_before_heldout_scoring",
        "selection_rule": "within latest complete deadline-qualified Hall of Fame: native Loss ascending, then Complexity, then Equation lexical; no fallback if selected row fails independent training validation",
        "heldout_values_read": False,
        "slots": selection_rows,
        "slot_status": output,
    }
    write(HERE / "outputs/assessment/selection-freeze.json", freeze)
    write(args.output, {"schema": 1, "slots": output, "selection_freeze_sha256": sha(HERE / "outputs/assessment/selection-freeze.json")})
    print(json.dumps({"status": "verified", "slots": len(output), "selected": len(selection_rows)}, sort_keys=True))


def score(args):
    freeze_path = HERE / "outputs/assessment/selection-freeze.json"
    if not freeze_path.is_file():
        raise ValueError("training-only selection freeze is missing")
    freeze = json.loads(freeze_path.read_text())
    if freeze.get("status") != "frozen_before_heldout_scoring" or freeze.get("heldout_values_read") is not False:
        raise ValueError("invalid selection freeze")
    frozen = {row["run_id"]: row for row in freeze["slots"]}
    slots, exact_candidates = [], {}
    for task in TASKS:
        held_x, held_y = read_csv(HERE / "inputs/heldout" / f"{task}-heldout.csv")
        train_x, train_y = read_csv(HERE / "inputs/training" / f"{task}-training.csv")
        parse_equation(TARGET_TEXT[task])
        for seed in SEEDS:
            run_id = f"{task}-{seed}"
            row = frozen.get(run_id)
            raw_status = "missing"
            try:
                program_dir = args.program_dir
                receipt_path = program_dir / "runs" / run_id / "receipt.json"
                if receipt_path.is_file():
                    receipt = json.loads(receipt_path.read_text())
                    raw_status = receipt.get("status", "unknown")
            except Exception:
                pass
            expression = row.get("equation") if row else None
            if expression is None:
                score_row = {"run_id": run_id, "task": task, "seed": seed,
                             "termination_status": raw_status, "export_available": False,
                             "selected_equation": None, "heldout_nrmse": None,
                             "numerical_recovery_1e_6": False, "score_status": "missing_evidence"}
            else:
                tree = parse_equation(expression)
                predictions = [eval_ast(tree, x) for x in held_x]
                if len(predictions) != len(held_y) or any(not math.isfinite(p) for p in predictions):
                    nrmse = None
                    score_status = "nonfinite_or_wrong_shape"
                else:
                    rmse = math.sqrt(sum((p-y)**2 for p, y in zip(predictions, held_y)) / len(held_y))
                    denom = max(1.0, math.sqrt(sum(y*y for y in train_y) / len(train_y)))
                    nrmse = rmse / denom
                    score_status = "scored"
                score_row = {"run_id": run_id, "task": task, "seed": seed,
                             "termination_status": raw_status, "export_available": True,
                             "selected_equation": expression,
                             "native_training_loss": row["native_training_loss"],
                             "independent_training_mse": row["independent_training_mse"],
                             "heldout_nrmse": nrmse,
                             "numerical_recovery_1e_6": nrmse is not None and nrmse <= 1e-6,
                             "score_status": score_status,
                             "selection_capture_sha256": row["capture_sha256"],
                             "selection_capture_monotonic_ns": row["capture_monotonic_ns"]}
            slots.append(score_row)

            # Search every unique equation observed in the complete HOF captures.
            verified_path = HERE / "outputs/assessment/verified-captures.json"
            verified = json.loads(verified_path.read_text())
            verified_slot = next(item for item in verified["slots"] if item["run_id"] == run_id)
            eq_observations = {}
            for cap_hash in verified_slot["capture_hashes"]:
                cap_file = next((HERE / "outputs/raw" / run_id / "capture").glob(f"hall-of-fame-{cap_hash}.csv"), None)
                if cap_file is None:
                    continue
                from capture_support import parse_complete_hof
                for candidate in parse_complete_hof(cap_file.read_bytes()):
                    eq_observations.setdefault(candidate["equation"], candidate)
            candidate_results = []
            for candidate_text, candidate in eq_observations.items():
                candidate_tree = parse_equation(candidate_text)
                domain = source_divisor_status(candidate_tree, task)
                equivalent = symbolic_status(task, candidate_tree)
                status = ("proved" if equivalent == "proved" and domain == "valid"
                          else "unresolved" if equivalent == "proved" and domain == "uncertain"
                          else "disproved" if equivalent == "disproved" and domain != "invalid"
                          else "invalid_source_divisor" if domain == "invalid"
                          else "unresolved")
                candidate_results.append({**candidate, "source_divisor_validity": domain,
                                          "symbolic_equivalence": equivalent,
                                          "exact_discovery_status": status})
            exact_candidates[run_id] = candidate_results
    write(args.output, {
        "schema": 1,
        "selection_freeze_sha256": sha(freeze_path),
        "heldout_hashes": {task: sha(HERE / "inputs/heldout" / f"{task}-heldout.csv") for task in TASKS},
        "selected_slot_scores": slots,
        "hall_of_fame_symbolic_assessment": exact_candidates,
    })
    print(json.dumps({"status": "scored", "slots": len(slots)}, sort_keys=True))


def aggregate(args):
    scores = json.loads(args.scores.read_text())
    genetik_json_path = HERE / "inputs/genetik-results.json"
    genetik = json.loads(genetik_json_path.read_text())
    genetik_rows = {row["run_id"]: row for row in genetik["runs"] if row["task"] in TASKS}
    genetik_exports = {}
    for task in TASKS:
        for seed in SEEDS:
            run_id = f"{task}-{seed}"
            path = HERE / "inputs/genetik_exports" / f"{run_id}.json"
            data = json.loads(path.read_text())
            row = genetik_rows[run_id]
            if sha(path) != row["export_sha256"] or data.get("run_id") != run_id or data.get("equation") != row["equation"]:
                raise ValueError(f"Genetik #114 comparator binding failed for {run_id}")
            genetik_exports[run_id] = {"equation": row["equation"], "heldout_nrmse": row["heldout_nrmse"],
                                       "export_sha256": sha(path), "numerical_recovery_1e_6": row["numerical_recovery_1e_6"]}
    comparisons = []
    for task in TASKS:
        pysr_rows = [row for row in scores["selected_slot_scores"] if row["task"] == task]
        g_rows = [genetik_rows[f"{task}-{seed}"] for seed in SEEDS]
        available = (len(pysr_rows) == 3 and all(isinstance(row.get("heldout_nrmse"), (int, float)) and math.isfinite(row["heldout_nrmse"]) for row in pysr_rows)
                     and all(isinstance(row.get("heldout_nrmse"), (int, float)) and math.isfinite(row["heldout_nrmse"]) for row in g_rows))
        ps_mean = statistics.mean(row["heldout_nrmse"] for row in pysr_rows) if len(pysr_rows) == 3 and all(row.get("heldout_nrmse") is not None for row in pysr_rows) else None
        g_mean = statistics.mean(row["heldout_nrmse"] for row in g_rows) if all(row.get("heldout_nrmse") is not None for row in g_rows) else None
        exact_statuses = []
        for seed in SEEDS:
            candidates = scores["hall_of_fame_symbolic_assessment"].get(f"{task}-{seed}", [])
            statuses = [candidate["exact_discovery_status"] for candidate in candidates]
            slot_status = "proved" if "proved" in statuses else "unresolved" if "unresolved" in statuses else "disproved" if candidates else "missing_evidence"
            exact_statuses.append(slot_status)
        comparisons.append({
            "task": task,
            "pysr_mean_nrmse": ps_mean,
            "genetik_mean_nrmse": g_mean,
            "paired_mean_available": bool(available),
            "mean_difference_pysr_minus_genetik": ps_mean - g_mean if available else None,
            "pysr_lower_mean": bool(available and ps_mean < g_mean),
            "exact_discovery_status_by_seed": dict(zip(SEEDS, exact_statuses)),
            "exact_proved_count": exact_statuses.count("proved"),
            "exact_requirement_passed": exact_statuses.count("proved") >= 2,
        })
    exact_both = all(row["exact_requirement_passed"] for row in comparisons)
    lower_both = all(row["paired_mean_available"] and row["pysr_lower_mean"] for row in comparisons)
    result = {
        "schema": 1,
        "decision_rule": "investigate PySR search strategy iff at least 2/3 deadline-exact successes on each law and lower task mean selected-equation NRMSE than #114 Genetik on each law",
        "decision": "prioritize_investigating_pysr_search_strategy" if exact_both and lower_both else "do_not_prioritize_pysr_search_strategy_under_frozen_rule",
        "criterion_exact_discovery_passed": exact_both,
        "criterion_lower_selected_nrmse_each_task_passed": lower_both,
        "task_comparisons": comparisons,
        "pysr_slots": scores["selected_slot_scores"],
        "genetik_comparator": genetik_exports,
    }
    write(args.output, result)
    print(json.dumps({"status": "aggregated", "decision": result["decision"]}, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("preflight"); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("verify"); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("score"); p.add_argument("--program-dir", type=Path, required=True); p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("aggregate"); p.add_argument("--scores", type=Path, required=True); p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "preflight": preflight(args)
    elif args.command == "verify": verify(args)
    elif args.command == "score": score(args)
    else: aggregate(args)


if __name__ == "__main__":
    main()
