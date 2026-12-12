#!/usr/bin/env python3
"""Frozen bounded-program stages for the subtree donor pilot."""
from __future__ import annotations
import ast
import csv
import hashlib
import json
import math
import os
import pathlib
import signal
import sys
import time
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
PYTHON_DEPS = ROOT / "python-deps"
sys.path.insert(0, str(PYTHON_DEPS))
STUDY = json.loads((ROOT / "study.json").read_text())
sys.path.insert(0, str(ROOT / "python-deps"))
ASSESSMENT = json.loads((ROOT / "assessment_plan.json").read_text())
SLOTS = ASSESSMENT["slots"]
CAPTURES = ROOT / "captures"
TASKS = ("feynman_I_13_12", "feynman_I_12_11")
SEEDS = (202612061, 202612062, 202612063)
TARGETS = {
    "feynman_I_13_12": "x4*x0*x1*(1/x3 - 1/x2)",
    "feynman_I_12_11": "x0*(x1 + x2*x3*sin(x4))",
}
DOMAIN_SHA256 = hashlib.sha256(b"cube:[1,5]^5/v1").hexdigest()


def sha(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    payload = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with temp.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_csv(path: pathlib.Path):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or list(rows[0]) != ["x0", "x1", "x2", "x3", "x4", "y"]:
        raise ValueError(f"unexpected frozen CSV schema: {path}")
    xs = [[float(row[f"x{i}"]) for i in range(5)] for row in rows]
    ys = [float(row["y"]) for row in rows]
    if any(not math.isfinite(v) for row in xs for v in row) or any(not math.isfinite(v) for v in ys):
        raise ValueError(f"nonfinite value in {path}")
    return xs, ys


def run_capture(run_id: str) -> None:
    spec = STUDY["runs"].get(run_id)
    if not spec or spec["kind"] not in {"qualification", "search"}:
        raise ValueError(f"not a frozen search run: {run_id}")
    out = CAPTURES / run_id
    out.mkdir(parents=True, exist_ok=False)
    lineage = out / "lineage.jsonl"
    binary = ROOT / "campaign_runner"
    args = [str(binary), spec["training_path"], str(spec["seed"]),
            "1" if spec["arm"] == "subtree-donor" else "0", str(lineage)]
    started = time.monotonic()
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=False)
    (out / "stdout.txt").write_text(result.stdout, encoding="utf-8")
    (out / "stderr.txt").write_text(result.stderr, encoding="utf-8")
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise RuntimeError(f"search child exited {result.returncode}; no retry")
    record = json.loads(result.stdout)
    if record.get("status") != "completed" or record.get("seed") != spec["seed"]:
        raise RuntimeError("runner export does not match frozen invocation")
    record.update({
        "run_id": run_id, "task": spec["task"], "arm": spec["arm"],
        "training_sha256": spec["training_sha256"],
        "lineage_path": str(lineage),
        "lineage_sha256": sha(lineage),
        "child_stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
        "child_wall_seconds": time.monotonic() - started,
    })
    write_json(out / "candidate.json", record)
    print(json.dumps({"status": "exported", "run_id": run_id,
                      "candidate_id": record["candidate_id"],
                      "candidate_sha256": sha(out / "candidate.json"),
                      "lineage_sha256": record["lineage_sha256"]}, sort_keys=True))


def read_lineage(path: pathlib.Path):
    result = []
    bad = 0
    if not path.is_file():
        return result, bad
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                result.append(json.loads(line))
            except json.JSONDecodeError:
                bad += 1
    return result, bad


def verify_exports() -> None:
    rows = []
    qualification = CAPTURES / "synthetic-qualification" / "candidate.json"
    if not qualification.is_file():
        raise ValueError("synthetic qualification export is missing; target campaign not qualified")
    qrecord = json.loads(qualification.read_text())
    if qrecord.get("status") != "completed" or not qrecord.get("archive_enabled"):
        raise ValueError("synthetic qualification export failed its frozen completion checks")
    for slot in SLOTS:
        run_id = slot["run_id"]
        base = CAPTURES / run_id
        candidate = base / "candidate.json"
        trace = base / "lineage.jsonl"
        if candidate.is_file():
            record = json.loads(candidate.read_text())
            if record.get("run_id") != run_id or record.get("task") != slot["task"] or record.get("arm") != slot["arm"]:
                raise ValueError(f"candidate binding mismatch for {run_id}")
            if sha(candidate) != record.get("candidate_file_sha256", sha(candidate)):
                raise ValueError(f"candidate digest changed for {run_id}")
            rows.append({"run_id": run_id, "task": slot["task"], "seed": slot["seed"], "arm": slot["arm"],
                         "export_status": "verified", "candidate_path": str(candidate),
                         "candidate_sha256": sha(candidate), "lineage_path": str(trace) if trace.is_file() else None,
                         "lineage_sha256": sha(trace) if trace.is_file() else None})
        else:
            rows.append({"run_id": run_id, "task": slot["task"], "seed": slot["seed"], "arm": slot["arm"],
                         "export_status": "missing", "candidate_path": None, "candidate_sha256": None,
                         "lineage_path": str(trace) if trace.is_file() else None,
                         "lineage_sha256": sha(trace) if trace.is_file() else None})
    inventory = {"schema": "subtree-donor-export-inventory/1", "exports_frozen_before_assessment": True,
                 "qualification_candidate_sha256": sha(qualification), "slots": rows}
    write_json(ROOT / "assessment" / "export-freeze.json", inventory)
    print(json.dumps({"status": "verified", "slots": len(rows),
                      "verified_exports": sum(r["export_status"] == "verified" for r in rows),
                      "missing_exports": sum(r["export_status"] == "missing" for r in rows)}, sort_keys=True))


def evaluate(node, x):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        index = int(node.id[1:])
        if index >= 5:
            raise ValueError("candidate variable outside arity")
        return x[index]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = evaluate(node.operand, x)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a, b = evaluate(node.left, x), evaluate(node.right, x)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin" and len(node.args) == 1:
        return math.sin(evaluate(node.args[0], x))
    raise ValueError(f"unsupported generated equation syntax: {ast.dump(node)}")


def parse_equation(text: str):
    tree = ast.parse(text, mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Constant,
                             ast.Expression, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div,
                             ast.UAdd, ast.USub)):
            continue
        raise ValueError(f"unsupported equation AST node {type(node).__name__}")
    return tree


def score_selected() -> None:
    inventory = json.loads((ROOT / "assessment" / "export-freeze.json").read_text())
    if not inventory["exports_frozen_before_assessment"] or len(inventory["slots"]) != 12:
        raise ValueError("the frozen assessment input must enumerate all 12 slots")
    results = []
    for slot in SLOTS:
        inv = inventory["slots"][[r["run_id"] for r in inventory["slots"]].index(slot["run_id"])]
        if inv["export_status"] != "verified":
            results.append({"run_id": slot["run_id"], "task": slot["task"], "seed": slot["seed"],
                            "arm": slot["arm"], "export_available": False, "score_status": "missing"})
            continue
        candidate_path = pathlib.Path(inv["candidate_path"])
        if sha(candidate_path) != inv["candidate_sha256"]:
            raise ValueError(f"frozen candidate changed before scoring: {slot['run_id']}")
        candidate = json.loads(candidate_path.read_text())
        train_path = pathlib.Path(ASSESSMENT["tasks"][slot["task"]]["training_path"])
        held_path = pathlib.Path(ASSESSMENT["tasks"][slot["task"]]["heldout_path"])
        tx, ty = read_csv(train_path)
        hx, hy = read_csv(held_path)
        tree = parse_equation(candidate["expression"])
        predictions = [evaluate(tree, row) for row in hx]
        if len(predictions) != len(hy) or any(not math.isfinite(v) for v in predictions):
            results.append({"run_id": slot["run_id"], "task": slot["task"], "seed": slot["seed"],
                            "arm": slot["arm"], "export_available": True, "score_status": "nonfinite"})
            continue
        mse = math.fsum((p - y) ** 2 for p, y in zip(predictions, hy)) / len(hy)
        target_rms = math.sqrt(math.fsum(y * y for y in ty) / len(ty))
        nrmse = math.sqrt(mse) / max(1.0, target_rms)
        results.append({"run_id": slot["run_id"], "task": slot["task"], "seed": slot["seed"],
                        "arm": slot["arm"], "export_available": True, "score_status": "finite",
                        "expression": candidate["expression"], "candidate_id": candidate["candidate_id"],
                        "candidate_sha256": inv["candidate_sha256"], "training_mse": candidate["training_mse"],
                        "heldout_mse": mse, "heldout_nrmse": nrmse,
                        "numerical_recovery": nrmse <= 1e-6,
                        "heldout_rows": len(hy), "training_target_rms": target_rms,
                        "heldout_read_only_after_training_selection": True})
    output = {"schema": "subtree-donor-selected-scores/1", "slot_count": 12,
              "selection_rule": "runner best candidate under training MSE only; candidate exports frozen before heldout reads",
              "slots": results}
    write_json(ROOT / "assessment" / "selected-equation-scores.json", output)
    print(json.dumps({"status": "scored", "slots": len(results),
                      "finite": sum(r.get("score_status") == "finite" for r in results)}, sort_keys=True))


class SymbolicDeadline(BaseException):
    pass


def alarm(_sig, _frame):
    raise SymbolicDeadline()


def interval(node):
    if isinstance(node, ast.Expression): return interval(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        value = float(node.value); return value, value, False
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        index = int(node.id[1:])
        if index >= 5: return -math.inf, math.inf, True
        return 1.0, 5.0, False
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        lo, hi, bad = interval(node.operand)
        return ((-hi, -lo, bad) if isinstance(node.op, ast.USub) else (lo, hi, bad))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return -1.0, 1.0, interval(node.args[0])[2]
    if isinstance(node, ast.BinOp):
        alo, ahi, ab = interval(node.left); blo, bhi, bb = interval(node.right); bad = ab or bb
        try:
            if isinstance(node.op, ast.Add): out = (alo + blo, ahi + bhi)
            elif isinstance(node.op, ast.Sub): out = (alo - bhi, ahi - blo)
            elif isinstance(node.op, ast.Mult):
                values = (alo*blo, alo*bhi, ahi*blo, ahi*bhi); out = (min(values), max(values))
            elif isinstance(node.op, ast.Div):
                if blo <= 0 <= bhi: return -math.inf, math.inf, True
                values = (alo/blo, alo/bhi, ahi/blo, ahi/bhi); out = (min(values), max(values))
            else: return -math.inf, math.inf, True
            return math.nextafter(out[0], -math.inf), math.nextafter(out[1], math.inf), bad
        except (ArithmeticError, OverflowError, ValueError):
            return -math.inf, math.inf, True
    return -math.inf, math.inf, True


def source_divisors(tree):
    divisors = [n.right for n in ast.walk(tree) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div)]
    for divisor in divisors:
        lo, hi, uncertain = interval(divisor)
        if not (lo <= 0 <= hi) and not uncertain:
            continue
        return "uncertain"
    return "valid"


def sympy_expression(node, symbols, sp):
    if isinstance(node, ast.Expression): return sympy_expression(node.body, symbols, sp)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float): return sp.Rational(str(node.value))
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit(): return symbols[int(node.id[1:])]
    if isinstance(node, ast.UnaryOp):
        value = sympy_expression(node.operand, symbols, sp)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        a, b = sympy_expression(node.left, symbols, sp), sympy_expression(node.right, symbols, sp)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return sp.sin(sympy_expression(node.args[0], symbols, sp))
    raise ValueError("unsupported symbolic node")


def exact_one(task, text):
    tree = parse_equation(text)
    domain = source_divisors(tree)
    if domain != "valid":
        return {"source_divisor_status": domain, "symbolic_status": "not_proved", "exact_status": "unresolved"}
    import sympy as sp
    symbols = sp.symbols("x0:5")
    candidate = sympy_expression(tree, symbols, sp)
    x0, x1, x2, x3, x4 = symbols
    target = (x4*x0*x1*(1/x3-1/x2) if task == "feynman_I_13_12"
              else x0*(x1+x2*x3*sp.sin(x4)))
    difference = sp.trigsimp(sp.cancel(sp.together(candidate-target)))
    if difference == 0 or difference.equals(0) is True:
        return {"source_divisor_status": "valid", "symbolic_status": "proved", "exact_status": "proved"}
    for k in range(1, 8):
        point = [sp.Rational(10 + ((k*17+j*11) % 40), 10) for j in range(5)]
        try:
            residual = sp.N(difference.subs(dict(zip(symbols, point))), 70)
            if residual.is_finite and abs(residual) > sp.Float("1e-45"):
                return {"source_divisor_status": "valid", "symbolic_status": "disproved", "exact_status": "disproved"}
        except Exception:
            continue
    return {"source_divisor_status": "valid", "symbolic_status": "unresolved", "exact_status": "unresolved"}


def verify_symbolic_dependencies() -> None:
    manifest = ROOT / "python-deps" / "DEPENDENCIES.SHA256"
    for line in manifest.read_text(encoding="utf-8").splitlines():
        expected, rel = line.split("  ", 1)
        path = ROOT / "python-deps" / rel
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"pinned symbolic dependency mismatch: {rel}")
    import sympy, mpmath
    if sympy.__version__ != "1.12" or mpmath.__version__ != "1.2.1":
        raise ValueError("pinned SymPy/mpmath versions unavailable")
    if pathlib.Path(sympy.__file__).resolve().is_relative_to(pathlib.Path("/usr/lib/python3/dist-packages")):
        raise ValueError("symbolic assessor imported a system SymPy instead of the packaged copy")


def symbolic_assess() -> None:
    verify_symbolic_dependencies()
    if not (ROOT / "assessment" / "selected-equation-scores.json").is_file():
        raise ValueError("durable numerical scores must precede symbolic checks")
    inventory = json.loads((ROOT / "assessment" / "export-freeze.json").read_text())
    end = time.monotonic() + 185.0
    checkpoint = ROOT / "assessment" / "exact-checkpoint.jsonl"
    cache = {}
    if checkpoint.is_file():
        for line in checkpoint.read_text().splitlines():
            try:
                row = json.loads(line); cache[(row["task"], row["expression_sha256"])] = row
            except (json.JSONDecodeError, KeyError):
                pass
    slots = []
    for slot in SLOTS:
        inv = next(r for r in inventory["slots"] if r["run_id"] == slot["run_id"])
        if inv["export_status"] != "verified" or not inv["lineage_path"]:
            slots.append({"run_id": slot["run_id"], "task": slot["task"], "seed": slot["seed"],
                          "pool_status": "missing", "observations": 0, "unique_equations": 0,
                          "inspected": 0, "proved": 0, "disproved": 0, "unresolved": 0})
            continue
        records, malformed = read_lineage(pathlib.Path(inv["lineage_path"]))
        equations = []
        for record in records:
            if record.get("stage") in {"before_fit", "scored", "final_selected"} and isinstance(record.get("expression"), str):
                equations.append({"equation": record["expression"], "candidate_id": record.get("candidate_id"),
                                 "sequence": record.get("sequence"), "stage": record.get("stage"),
                                 "training_mse": record.get("training_mse"), "fitness_state": record.get("fitness_state")})
        candidate = json.loads(pathlib.Path(inv["candidate_path"]).read_text())
        equations.append({"equation": candidate["expression"], "candidate_id": candidate["candidate_id"],
                          "sequence": None, "stage": "candidate_export", "training_mse": candidate["training_mse"],
                          "fitness_state": "valid"})
        unique = {}
        for row in equations:
            digest = hashlib.sha256(row["equation"].encode()).hexdigest()
            unique.setdefault(digest, row)
        results = []
        for digest, row in unique.items():
            key = (slot["task"], digest)
            if key in cache:
                checked = cache[key]
            elif time.monotonic() >= end:
                continue
            else:
                old = signal.signal(signal.SIGPROF, alarm)
                signal.setitimer(signal.ITIMER_PROF, 0.2)
                try:
                    checked = exact_one(slot["task"], row["equation"])
                except SymbolicDeadline:
                    checked = {"source_divisor_status": "unresolved", "symbolic_status": "deadline", "exact_status": "unresolved"}
                except Exception as error:
                    checked = {"source_divisor_status": "unresolved", "symbolic_status": "error", "exact_status": "unresolved",
                               "detail": f"{type(error).__name__}: {error}"}
                finally:
                    signal.setitimer(signal.ITIMER_PROF, 0)
                    signal.signal(signal.SIGPROF, old)
                checked = {"task": slot["task"], "domain_sha256": DOMAIN_SHA256,
                           "expression_sha256": digest, "equation": row["equation"], **checked}
                with checkpoint.open("ab") as stream:
                    stream.write((json.dumps(checked, sort_keys=True, separators=(",", ":")) + "\n").encode())
                    stream.flush(); os.fsync(stream.fileno())
                cache[key] = checked
            results.append({**row, "expression_sha256": digest,
                            "source_divisor_status": checked["source_divisor_status"],
                            "symbolic_status": checked["symbolic_status"], "exact_status": checked["exact_status"]})
        proof = any(r["exact_status"] == "proved" for r in results)
        pool_complete = len(results) == len(unique) and malformed == 0
        slots.append({"run_id": slot["run_id"], "task": slot["task"], "seed": slot["seed"],
                      "pool_status": "complete" if pool_complete else "partial_or_malformed",
                      "observations": len(equations), "unique_equations": len(unique), "inspected": len(results),
                      "proved": sum(r["exact_status"] == "proved" for r in results),
                      "disproved": sum(r["exact_status"] == "disproved" for r in results),
                      "unresolved": sum(r["exact_status"] == "unresolved" for r in results),
                      "malformed_trace_lines": malformed, "exact_discovery": "proved" if proof else
                      ("disproved" if pool_complete and all(r["exact_status"] == "disproved" for r in results) else "unresolved"),
                      "witnesses": [r for r in results if r["exact_status"] == "proved"],
                      "first_observations": results})
    write_json(ROOT / "assessment" / "exact-law-results.json",
               {"schema": "subtree-donor-exact-results/1", "per_expression_cpu_limit_seconds": 0.2,
                "pool_results": slots, "checkpoint_sha256": sha(checkpoint) if checkpoint.is_file() else None})
    print(json.dumps({"status": "symbolic-checked", "slots": len(slots),
                      "proved_slots": sum(s.get("exact_discovery") == "proved" for s in slots)}, sort_keys=True))


def ancestry(run_id, candidate_id):
    path = CAPTURES / run_id / "lineage.jsonl"
    records, malformed = read_lineage(path)
    by_id = {}
    donor_sources = {}
    for row in records:
        if row.get("stage") == "donor_archived":
            donor_sources[str(row.get("donor_id"))] = {"source_parent_id": row.get("parent_id"),
                "source_parent_equation": row.get("source_parent_expression"), "source_parent_training_mse": row.get("training_mse"),
                "donor_equation": row.get("expression"), "generation": row.get("generation")}
        if row.get("candidate_id"):
            by_id.setdefault(str(row["candidate_id"]), []).append(row)
    chain, seen, current = [], set(), str(candidate_id)
    while current not in {"0", "None"} and current not in seen and current in by_id and len(chain)<100:
        seen.add(current)
        row = next((r for r in reversed(by_id[current]) if r.get("stage") in {"final_selected", "committed", "scored", "before_fit", "donor_child_proposed"}), by_id[current][-1])
        chain.append({"candidate_id": current, "stage": row.get("stage"), "sequence": row.get("sequence"),
                      "parent_id": row.get("parent_id"), "donor_id": row.get("donor_id"), "expression": row.get("expression"),
                      "training_mse": row.get("training_mse")})
        donor_id = str(row.get("donor_id", 0))
        if donor_id != "0": chain[-1]["donor_source"] = donor_sources.get(donor_id, "missing_donor_archive_record")
        current = str(row.get("parent_id", 0))
    return {"candidate_id": str(candidate_id), "chain": chain,
            "unresolved_parent_links": sum(str(r.get("parent_id", 0)) not in {"0", "None"} and str(r.get("parent_id")) not in by_id for r in chain),
            "malformed_trace_lines": malformed}


def aggregate() -> None:
    inventory = json.loads((ROOT / "assessment" / "export-freeze.json").read_text())
    scores = json.loads((ROOT / "assessment" / "selected-equation-scores.json").read_text())
    score_by = {r["run_id"]: r for r in scores["slots"]}
    exact_path = ROOT / "assessment" / "exact-law-results.json"
    exact_slots = {}
    if exact_path.is_file():
        exact = json.loads(exact_path.read_text())
        exact_slots = {r["run_id"]: r for r in exact["pool_results"]}
    outcome_rows, paired = [], []
    for slot in SLOTS:
        score = score_by[slot["run_id"]]
        exact = exact_slots.get(slot["run_id"], {"exact_discovery": "unresolved", "pool_status": "not_completed", "observations": 0,
                                               "unique_equations": 0, "inspected": 0, "proved": 0, "disproved": 0, "unresolved": 0})
        candidate = None
        if score.get("export_available"):
            candidate = json.loads(pathlib.Path(next(r for r in inventory["slots"] if r["run_id"]==slot["run_id"])["candidate_path"]).read_text())
        lineage_records, malformed = read_lineage(CAPTURES/slot["run_id"]/"lineage.jsonl")
        trace_export = None if candidate is None else candidate.get("lineage_events")
        trace_complete = trace_export is not None and trace_export == len(lineage_records) and not malformed and (candidate.get("lineage_dropped",0)==0)
        proposed_ids = {str(r.get("candidate_id")) for r in lineage_records if r.get("stage")=="donor_child_proposed"}
        scored_ids = {str(r.get("candidate_id")) for r in lineage_records if r.get("stage")=="scored" and r.get("fitness_state")=="valid"}
        committed_ids = {str(r.get("candidate_id")) for r in lineage_records if r.get("stage")=="committed"}
        donor_archives = [r for r in lineage_records if r.get("stage")=="donor_archived"]
        ancestry_record = ancestry(slot["run_id"], candidate["candidate_id"]) if candidate is not None and score.get("numerical_recovery") else None
        outcome_rows.append({**slot, "termination_status": "completed_export" if candidate else "missing_export",
            "export_available": candidate is not None, "candidate_id": None if candidate is None else candidate["candidate_id"],
            "equation": score.get("expression"), "expression_nodes": None if candidate is None else candidate.get("nodes"),
            "training_mse": score.get("training_mse"), "heldout_nrmse": score.get("heldout_nrmse"),
            "numerical_recovery": score.get("numerical_recovery"), "whole_law_exact_discovery": exact.get("exact_discovery"),
            "symbolic_pool": {k:exact.get(k) for k in ("pool_status","observations","unique_equations","inspected","proved","disproved","unresolved")},
            "lineage_records": len(lineage_records), "lineage_expected_records": trace_export,
            "lineage_malformed_lines": malformed, "lineage_dropped": None if candidate is None else candidate.get("lineage_dropped"),
            "lineage_complete": trace_complete,
            "archive": None if candidate is None else {k:candidate[k] for k in ("archive_insertions","archive_duplicates","archive_evictions","archive_node_visits")},
            "donor_proposals": len(proposed_ids), "donor_proposal_events": sum(r.get("stage")=="donor_child_proposed" for r in lineage_records),
            "donor_scored_valid_ids": len(proposed_ids & scored_ids), "donor_committed_ids": len(proposed_ids & committed_ids),
            "donor_archived_records": len(donor_archives), "recovery_candidate_ancestry": ancestry_record})
    for task in TASKS:
        for seed in SEEDS:
            base_id=f"{task}-{seed}-baseline"; donor_id=f"{task}-{seed}-subtree-donor"
            base=score_by[base_id]; donor=score_by[donor_id]
            delta=(donor["heldout_nrmse"]-base["heldout_nrmse"] if base.get("score_status")=="finite" and donor.get("score_status")=="finite" else None)
            base_rec=bool(base.get("numerical_recovery")); donor_rec=bool(donor.get("numerical_recovery"))
            paired.append({"task":task,"seed":seed,"baseline_run_id":base_id,"opt_in_run_id":donor_id,
                "baseline_nrmse":base.get("heldout_nrmse"),"opt_in_nrmse":donor.get("heldout_nrmse"),
                "delta_opt_in_minus_baseline":delta,
                "outcome":"gain" if donor_rec and not base_rec else "loss" if base_rec and not donor_rec else "tie" if delta is not None else "unavailable",
                "baseline_recovery":base_rec,"opt_in_recovery":donor_rec})
    criteria=[]
    for task in TASKS:
        task_rows=[r for r in outcome_rows if r["task"]==task]
        exact_n=sum(r["whole_law_exact_discovery"]=="proved" for r in task_rows)
        recovery_n=sum(r["numerical_recovery"] is True for r in task_rows if r["arm"]=="subtree-donor")
        criteria.append({"task":task,"opt_in_exact_discoveries":exact_n,"exact_required":2,"exact_pass":exact_n>=2,
                         "opt_in_numerical_recoveries":recovery_n,"numerical_required":2,"numerical_pass":recovery_n>=2})
    gains=sum(r["outcome"]=="gain" for r in paired); losses=sum(r["outcome"]=="loss" for r in paired)
    paired_req={"gains":gains,"losses":losses,"net_recovery_gains":gains-losses,
        "net_required":2,"no_task_recovery_decrease":all(sum(r["opt_in_recovery"] for r in paired if r["task"]==t)>=sum(r["baseline_recovery"] for r in paired if r["task"]==t) for t in TASKS),
        "pass":gains-losses>=2 and all(sum(r["opt_in_recovery"] for r in paired if r["task"]==t)>=sum(r["baseline_recovery"] for r in paired if r["task"]==t) for t in TASKS)}
    report={"schema":"subtree-donor-pilot-results/1","label":"development pilot on previously inspected tasks",
        "implementation_source_revision":STUDY["source_revision"],"settings_frozen":True,"slots":outcome_rows,
        "paired_outcomes":paired,"absolute_criteria":criteria,"paired_benefit_criterion":paired_req,
        "recommendation":"pilot supports further development only if every absolute and paired criterion passes; production default remains all-or-nothing",
        "assessment_inputs":{"exports_frozen":True,"numerical_scores_sha256":sha(ROOT/"assessment"/"selected-equation-scores.json"),
                             "exact_results_sha256":sha(exact_path) if exact_path.is_file() else None}}
    write_json(ROOT/"assessment"/"RESULTS.json",report)
    print(json.dumps({"status":"aggregated","slots":len(outcome_rows),"pairs":len(paired),"gains":gains,"losses":losses},sort_keys=True))


def main():
    if len(sys.argv)!=2:
        raise SystemExit("usage: stage.py FROZEN_RUN_ID")
    run_id=sys.argv[1]
    if run_id in {"synthetic-qualification", *[s["run_id"] for s in SLOTS]}:
        run_capture(run_id)
    elif run_id=="campaign-verifier":
        verify_exports()
    elif run_id=="campaign-numeric-scorer":
        score_selected()
    elif run_id=="campaign-symbolic-assessor":
        symbolic_assess()
    elif run_id=="campaign-aggregator":
        aggregate()
    else:
        raise SystemExit(f"run is not allowlisted by frozen study: {run_id}")

if __name__=="__main__":
    main()
