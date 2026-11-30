#!/usr/bin/env python3
"""Synthetic rehearsal stages for the pinned Genetik rank-fallback runner."""
import ast
import base64
import hashlib
import json
import math
import os
import pathlib
import resource
import selectors
import subprocess
import sys
import tempfile
import time
import zlib

BENCHMARK = pathlib.Path(os.environ.get(
    "GENETIK_RATIONAL_BENCHMARK",
    pathlib.Path(__file__).resolve().parents[2] / "out/rational-discovery-diagnosis-20261130/genetik-rational-search",
))
EVALUATION_INPUTS = {
    "task_A": [-2.0, 0.0, 2.0],
    "task_B": [-3.0, -1.0, 2.0],
    "trig_sine": [-1.5, -0.5, 0.5, 1.5],
    "synthetic_control_b": [-1.5, -0.5, 0.5, 1.5],
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def write(path, value):
    pathlib.Path(path).write_bytes(canonical(value) + b"\n")


def expression_value(text, x):
    root = ast.parse(text, mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name) and node.id == "x0":
            return x
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            return left / right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1:
            value = visit(node.args[0])
            if node.func.id == "sin": return math.sin(value)
            if node.func.id == "exp": return math.exp(value)
            if node.func.id in ("log", "ln"): return math.log(value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "powi" and len(node.args) == 2:
            base, exponent = visit(node.args[0]), visit(node.args[1])
            if int(exponent) != exponent: raise ValueError("powi exponent must be integral")
            return base ** int(exponent)
        raise ValueError("expression is outside the rehearsed Add/Multiply grammar")

    value = visit(root)
    if not math.isfinite(value):
        raise ValueError("nonfinite candidate prediction")
    return value


def execute_search(method, seed, training_csv, wall_seconds=0.4, population=None,
                   external_wall_timeout_seconds=None, max_evaluations=None,
                   capture_limit=None):
    command = [str(BENCHMARK.resolve()), method, str(seed), str(training_csv), str(wall_seconds)]
    if population is not None:
        command.append(str(population))
    if max_evaluations is not None:
        if population is None:
            command.append("128")
        command.append(str(max_evaluations))
    timeout = (wall_seconds + 10.0 if external_wall_timeout_seconds is None
               else external_wall_timeout_seconds)
    env = dict(os.environ)
    if env.get("GENETIK_TRACE_SEARCH"):
        env["GENETIK_TRACE_SEARCH"] = "1"
    cap = capture_limit if capture_limit is not None else int(env.get("GENETIK_TRACE_CAPTURE_LIMIT", 8 * 1024 * 1024))
    if cap < 256:
        raise ValueError("trace capture limit must be at least 256 bytes")
    head_limit = min(7 * 1024 * 1024, max(1, cap * 7 // 8))
    marker = b"\nTRACE_CAPTURE_TRUNCATED\n"
    tail_limit = max(1, cap - head_limit - len(marker))
    if head_limit + tail_limit + len(marker) > cap:
        head_limit = max(1, cap - tail_limit - len(marker))
    head, tail = bytearray(), bytearray()
    observed_count = 0
    stdout = bytearray()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall_before = time.monotonic()
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    selector = selectors.DefaultSelector()
    selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
    selector.register(proc.stderr, selectors.EVENT_READ, "stderr")
    deadline = wall_before + timeout
    timed_out = False
    try:
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                proc.kill()
                deadline = time.monotonic() + 2
            events = selector.select(max(0.01, min(0.1, remaining)))
            if timed_out and not events and proc.poll() is not None:
                break
            for key, _ in events:
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                if key.data == "stdout":
                    if len(stdout) < 1024 * 1024:
                        stdout.extend(chunk[:1024 * 1024 - len(stdout)])
                else:
                    observed_count += len(chunk)
                    if len(head) < head_limit:
                        take = min(len(chunk), head_limit - len(head))
                        head.extend(chunk[:take])
                        chunk = chunk[take:]
                    if chunk:
                        tail.extend(chunk)
                        if len(tail) > tail_limit:
                            del tail[:-tail_limit]
        return_code = proc.wait(timeout=2)
    finally:
        selector.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    wall_elapsed = time.monotonic() - wall_before
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = ((child_after.ru_utime + child_after.ru_stime) -
                 (child_before.ru_utime + child_before.ru_stime))
    try:
        measured = json.loads(stdout.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        measured = {"equation": None, "training_mse": None, "candidate_evaluations": 0,
                    "training_loss_attempts": 0, "fitting_loss_attempts": 0,
                    "lm_objective_evaluations": 0, "lm_jacobian_evaluations": 0,
                    "lm_arithmetic": 0, "selector_evaluations": 0,
                    "ordinary_singular_stops": 0, "fallback_attempts": 0,
                    "fits_improved": 0, "stop": "no_model",
                    "cpu_seconds": None, "wall_seconds": None}
    trace_complete = observed_count <= cap
    captured = bytes(head + (marker + tail if not trace_complete else tail))
    measured["process_status"] = "timeout" if timed_out else "completed" if return_code == 0 else f"exit_{return_code}"
    if measured.get("cpu_seconds") is None: measured["cpu_seconds"] = child_cpu
    if measured.get("wall_seconds") is None: measured["wall_seconds"] = wall_elapsed
    measured["process_error"] = captured[-8192:].decode("utf-8", errors="replace") if return_code else ""
    measured["trace_compressed_b64"] = base64.b64encode(zlib.compress(captured, 9)).decode("ascii")
    measured["trace_bytes_observed"] = observed_count
    measured["trace_bytes_retained"] = len(captured)
    measured["trace_complete"] = trace_complete
    return measured


def train_csv(control, workdir):
    path = pathlib.Path(control["training"]["path"])
    training = read(path)
    csv_path = workdir / (control["id"] + "-training.csv")
    with csv_path.open("w", encoding="utf-8") as stream:
        stream.write("x0,y\n")
        for row in training["rows"]:
            x = row["x"] if "x" in row else row["inputs"][0]
            stream.write(f"{x},{row['expected']}\n")
    return csv_path, training, digest(path.read_bytes())


def run_runner(manifest, workdir):
    controls = {control["id"]: control for control in manifest["controls"]}
    outputs = []
    for run in manifest["runs"]:
        control = controls[run["control_id"]]
        training_csv, training, training_sha = train_csv(control, workdir)
        measured = execute_search(run["method"], run["seed"], training_csv,
                                   wall_seconds=run.get("internal_wall_seconds", 30),
                                   population=run.get("population"),
                                   max_evaluations=run.get("max_evaluations"),
                                   capture_limit=run.get("trace_capture_limit_bytes"))
        if manifest.get("preflight_id"):
            assessment = read(pathlib.Path(controls[run["control_id"]]["assessment"]["path"]))
            points = [row["x"] if "x" in row else row["inputs"][0] for row in assessment["rows"]]
        else:
            points = EVALUATION_INPUTS[run["control_id"]]
        predictions = [expression_value(measured["equation"], x) for x in points]
        outputs.append({
            **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
            "training_artifact": control["training"]["id"],
            "training_sha256": training_sha,
            "equation": measured["equation"],
            "training_mse": measured["training_mse"],
            "predictions": predictions,
            "work": {key: measured[key] for key in (
                "candidate_evaluations", "training_loss_attempts", "lm_objective_evaluations",
                "lm_jacobian_evaluations", "lm_arithmetic", "selector_evaluations",
                "ordinary_singular_stops", "fallback_attempts", "fits_improved")},
        })
    write(workdir / "candidate-outputs.json", outputs)


def run_verifier(manifest, workdir):
    controls = {control["id"]: control for control in manifest["controls"]}
    outputs = read(workdir / "candidate-outputs.json")
    receipts = []
    for output in outputs:
        control = controls[output["control_id"]]
        training_path = pathlib.Path(control["training"]["path"])
        training = read(training_path)
        if output["training_sha256"] != digest(training_path.read_bytes()):
            raise ValueError("runner training hash mismatch")
        errors = [expression_value(output["equation"], row.get("x", row["inputs"][0])) - row["expected"]
                  for row in training["rows"]]
        mse = sum(value * value for value in errors) / len(errors)
        if not math.isclose(mse, output["training_mse"], rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("independent training verification disagrees with executable score")
        receipts.append({
            **{key: output[key] for key in ("run_id", "control_id", "method", "seed")},
            "candidate_sha256": digest(canonical(output)),
            "status": "verified",
        })
    write(workdir / "verified-receipts.json", receipts)


def run_scorer(manifest, workdir):
    controls = {control["id"]: control for control in manifest["controls"]}
    outputs = {row["run_id"]: row for row in read(workdir / "candidate-outputs.json")}
    receipts = {row["run_id"]: row for row in read(workdir / "verified-receipts.json")}
    scores = []
    for run in manifest["runs"]:
        control = controls[run["control_id"]]
        assessment_path = pathlib.Path(control["assessment"]["path"])
        assessment = read(assessment_path)
        output, receipt = outputs[run["run_id"]], receipts[run["run_id"]]
        if receipt["candidate_sha256"] != digest(canonical(output)):
            raise ValueError("candidate receipt mismatch")
        predictions = [expression_value(output["equation"], row.get("x", row["inputs"][0]))
                       for row in assessment["rows"]]
        exact = predictions == [row["expected"] for row in assessment["rows"]]
        if predictions != output["predictions"]:
            raise ValueError("runner predictions differ from independent expression evaluation")
        scores.append({
            **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
            "assessment_artifact": control["assessment"]["id"],
            "assessment_sha256": digest(assessment_path.read_bytes()),
            "checked_observations": len(predictions),
            "predictions": predictions,
            "exact": exact,
        })
    write(workdir / "independent-scores.json", scores)


def run_aggregator(manifest, workdir):
    scores = read(workdir / "independent-scores.json")
    per_control = {}
    for row in scores:
        summary = per_control.setdefault(row["control_id"], {"run_count": 0, "exact_run_count": 0})
        summary["run_count"] += 1
        summary["exact_run_count"] += int(row["exact"])
    write(workdir / "scientific-report.json", {
        "preflight_id": manifest["preflight_id"],
        "assessment_source": "synthetic",
        "run_count": len(manifest["runs"]),
        "scored_run_count": len(scores),
        "exact_run_count": sum(row["exact_run_count"] for row in per_control.values()),
        "per_control": per_control,
        "status": "passed" if len(scores) == len(manifest["runs"]) else "failed",
        "run_ids": [row["run_id"] for row in manifest["runs"]],
        "run_bindings": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                         for row in manifest["runs"]],
    })


def main():
    stage, manifest_path, workdir_path = sys.argv[1:]
    manifest = read(manifest_path)
    workdir = pathlib.Path(workdir_path)
    {"runner": run_runner, "verifier": run_verifier,
     "scorer": run_scorer, "aggregator": run_aggregator}[stage](manifest, workdir)
    write(workdir / f"{stage}.status.json", {
        "status": "passed", "preflight_id": manifest["preflight_id"],
        "run_bindings": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                         for row in manifest["runs"]],
    })


if __name__ == "__main__":
    main()
