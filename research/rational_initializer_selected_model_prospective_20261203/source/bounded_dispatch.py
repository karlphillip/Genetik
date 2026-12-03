#!/usr/bin/env python3
"""Pinned stages for the initializer benchmark's bounded program."""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path
from assessor import assess


def read_output(package, run_id):
    root = Path(package) / "runs" / run_id
    receipt_path = root / "receipt.json"
    output_path = root / "stdout.bin"
    receipt = json.loads(receipt_path.read_text()) if receipt_path.is_file() else None
    try: output = json.loads(output_path.read_bytes())
    except (OSError, json.JSONDecodeError): output = None
    return output, receipt


def main():
    stage = sys.argv[1]
    if stage == "search":
        cfg = json.load(sys.stdin)
        argv = [cfg["binary"], cfg["arm"], str(cfg["seed"]), cfg["training_csv"],
                str(cfg["initializer_work"]), str(cfg["max_evaluations"]), str(cfg["max_loss_attempts"])]
        child = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, check=False)
        try:
            result = json.loads(child.stdout)
            result["adapter_exit_code"] = child.returncode
        except (json.JSONDecodeError, UnicodeDecodeError):
            result = {"status": "missing_model", "adapter_exit_code": child.returncode,
                      "adapter_stderr": child.stderr.decode("utf-8", "replace")[:4000]}
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return
    if stage == "preflight":
        cfg = json.load(sys.stdin)
        results = {}
        for arm in ("mean", "selected"):
            child = subprocess.run([cfg[arm + "_binary"], arm, str(cfg["seed"]), cfg["training_csv"],
                                    str(cfg["initializer_work"]), str(cfg["max_evaluations"]),
                                    str(cfg["max_loss_attempts"])], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            if child.returncode != 0:
                raise RuntimeError(f"{arm} synthetic search exited {child.returncode}: {child.stderr.decode(errors='replace')}")
            results[arm] = json.loads(child.stdout)
        base, cand = results["mean"], results["selected"]
        import ast
        import sympy as sp
        x = sp.Symbol("x0", real=True)
        tree = ast.parse(cand["fitter_selected_equation"].replace("x0", "x0"), mode="eval")
        def sympy_node(node):
            if isinstance(node, ast.Constant): return sp.Rational(str(node.value))
            if isinstance(node, ast.Name) and node.id == "x0": return x
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -sympy_node(node.operand)
            if isinstance(node, ast.BinOp):
                a, b = sympy_node(node.left), sympy_node(node.right)
                if isinstance(node.op, ast.Add): return a+b
                if isinstance(node.op, ast.Sub): return a-b
                if isinstance(node.op, ast.Mult): return a*b
                if isinstance(node.op, ast.Div): return a/b
            raise ValueError("unsupported fitter expression")
        reduced = sp.cancel(sympy_node(tree.body))
        reduced_denominator = sp.denom(reduced)
        checks = {
            "both_resource_limited": base["initializer_status"] == cand["initializer_status"] == "resource_limit",
            "same_initializer_work": base["initializer_work_units"] == cand["initializer_work_units"],
            "mean_control_offered_and_admitted": base["initializer_offered"] is True and base["admitted"] is True,
            "selected_model_offered_and_admitted": cand["initializer_offered"] is True and cand["admitted"] is True,
            "selected_model_retains_nonconstant_reduced_denominator": reduced_denominator.has(x),
            "both_returned_winner": bool(base.get("equation")) and bool(cand.get("equation")),
        }
        if not all(checks.values()): raise RuntimeError(f"synthetic initializer contrast failed: {checks}")
        print(json.dumps({"status": "passed", "checks": checks, "runs": results},
                         sort_keys=True, separators=(",", ":")))
        return
    if stage == "preflight_score":
        cfg = json.loads(sys.argv[2])
        heldout = Path(cfg["heldout_csv"]).read_bytes()
        preflight, receipt = read_output(cfg["package"], cfg["preflight_run_id"])
        if not preflight or preflight.get("status") != "passed": raise RuntimeError("preflight search outputs unavailable")
        outputs = {}
        for arm in ("mean", "selected"):
            result = preflight["runs"][arm]
            score = assess(result["equation"], cfg["training_csv"], heldout,
                           result.get("public_model_predictions"))
            outputs[arm] = {"equation": result["equation"],
                            "fitter_selected_equation": result.get("fitter_selected_equation"), **score}
            if result.get("fitter_selected_equation"):
                fitted = assess(result["fitter_selected_equation"], cfg["training_csv"], heldout)
                outputs[arm]["fitter_selected_assessment"] = fitted
        if not all(math.isfinite(item["normalized_rmse"]) and
                   item["training_prediction_check"]["status"] == "matched" and
                   item["training_prediction_check"]["maximum_absolute_difference"] <= 1e-12
                   for item in outputs.values()):
            raise RuntimeError("synthetic scorer could not reproduce finite predictions")
        fitted = outputs["selected"].get("fitter_selected_assessment")
        if not fitted or fitted["domain"]["status"] != "valid_proven" or not math.isfinite(fitted["normalized_rmse"]):
            raise RuntimeError("the selected rational fitter model was not independently valid on the qualification fixture")
        print(json.dumps({"status": "passed", "process_status": receipt.get("status") if receipt else "missing",
                          "scores": outputs}, sort_keys=True, separators=(",", ":")))
        return
    if stage == "verify":
        cfg = json.load(sys.stdin)
        observations = []
        for run_id in cfg["run_ids"]:
            output, receipt = read_output(cfg["package"], run_id)
            observations.append({"run_id": run_id,
                                 "process_status": receipt.get("status") if receipt else "missing_receipt",
                                 "output_captured": output is not None,
                                 "equation_captured": bool(output and output.get("equation"))})
        print(json.dumps({"status": "audited", "runs": observations}, sort_keys=True, separators=(",", ":")))
        return
    if stage == "score":
        task = sys.argv[2]
        cfg = json.loads(sys.argv[3])
        heldout_bytes = sys.stdin.buffer.read()
        rows = []
        for run_id in cfg["run_ids"]:
            output, receipt = read_output(cfg["package"], run_id)
            process_status = receipt.get("status") if receipt else "missing_receipt"
            if not output or not output.get("equation"):
                rows.append({"run_id": run_id, "task": task, "process_status": process_status,
                             "equation": None, "normalized_rmse": None, "recovered": False,
                             "domain": {"status": "not_assessed"},
                             "bounded_cpu_seconds": receipt.get("cpu_seconds") if receipt else None,
                             "bounded_wall_seconds": receipt.get("wall_seconds") if receipt else None,
                             "charged_cpu_seconds": receipt.get("charged_cpu_seconds") if receipt else None,
                             "charged_wall_seconds": receipt.get("charged_wall_seconds") if receipt else None})
                continue
            score = assess(output["equation"], cfg["training_csv"], heldout_bytes,
                           output.get("public_model_predictions"))
            initializer_assessment = None
            if output.get("initializer_offered") and output.get("initializer_equation"):
                initializer_assessment = assess(output["initializer_equation"], cfg["training_csv"], heldout_bytes)
            rows.append({"run_id": run_id, "task": task, "process_status": process_status,
                         "adapter_exit_code": output.get("adapter_exit_code"),
                         "arm": output.get("arm"), "seed": output.get("seed"),
                         "equation": output["equation"], **score,
                         "initializer_status": output.get("initializer_status"),
                         "initializer_detail": output.get("initializer_detail"),
                         "initializer_work_units": output.get("initializer_work_units"),
                         "initializer_cpu_seconds": output.get("initializer_cpu_seconds"),
                         "initializer_offered": output.get("initializer_offered"),
                         "initializer_equation": output.get("initializer_equation"),
                         "initializer_heldout_assessment": initializer_assessment,
                         "fitter_selected_equation": output.get("fitter_selected_equation"),
                         "initializer_admitted": output.get("admitted"),
                         "seeded_training_mse": output.get("seeded_training_mse"),
                         "search_improved_initializer": output.get("search_improved_initializer"),
                         "training_mse": output.get("training_mse"),
                         "candidate_evaluations": output.get("candidate_evaluations"),
                         "loss_attempts": output.get("loss_attempts"),
                         "row_attempts": output.get("row_attempts"),
                         "fitting_loss_attempts": output.get("fitting_loss_attempts"),
                         "lm_objective_evaluations": output.get("lm_objective_evaluations"),
                         "lm_jacobian_evaluations": output.get("lm_jacobian_evaluations"),
                         "lm_math_operations": output.get("lm_math_operations"),
                         "search_stop": output.get("stop"),
                         "search_cpu_seconds": output.get("search_cpu_seconds"),
                         "total_cpu_seconds": output.get("total_cpu_seconds"),
                         "bounded_cpu_seconds": receipt.get("cpu_seconds") if receipt else None,
                         "bounded_wall_seconds": receipt.get("wall_seconds") if receipt else None,
                         "charged_cpu_seconds": receipt.get("charged_cpu_seconds") if receipt else None,
                         "charged_wall_seconds": receipt.get("charged_wall_seconds") if receipt else None})
        print(json.dumps({"task": task, "rows": rows}, sort_keys=True, separators=(",", ":")))
        return
    if stage == "aggregate":
        cfg = json.loads(sys.stdin.read())
        score_a, _ = read_output(cfg["package"], cfg["score_a_run_id"])
        score_b, _ = read_output(cfg["package"], cfg["score_b_run_id"])
        rows = (score_a or {}).get("rows", []) + (score_b or {}).get("rows", [])
        pairs = []
        for task in ("A", "B"):
            for seed in cfg["seeds"][task]:
                match = {(r.get("arm"), r.get("seed")): r for r in rows
                         if r.get("task") == task and r.get("seed") == seed}
                base, cand = match.get(("mean", seed)), match.get(("selected", seed))
                if not base or not cand or base.get("normalized_rmse") is None or cand.get("normalized_rmse") is None:
                    outcome = "incomplete"
                else:
                    delta = cand["normalized_rmse"] - base["normalized_rmse"]
                    outcome = "tie" if abs(delta) <= 1e-12 else ("selected_better" if delta < 0 else "selected_worse")
                pairs.append({"task": task, "seed": seed, "outcome": outcome,
                              "mean_nrmse": base.get("normalized_rmse") if base else None,
                              "selected_nrmse": cand.get("normalized_rmse") if cand else None,
                              "mean_recovered": base.get("recovered") if base else None,
                              "selected_recovered": cand.get("recovered") if cand else None})
        print(json.dumps({"status": "aggregated", "pairs": pairs, "rows": rows}, sort_keys=True, separators=(",", ":")))
        return
    if stage == "recovery":
        cfg = json.load(sys.stdin)
        aggregate, receipt = read_output(cfg["package"], cfg["aggregate_run_id"])
        pairs = aggregate.get("pairs", []) if aggregate else []
        print(json.dumps({"status": "complete" if len(pairs) == 8 else "incomplete",
                          "pair_count": len(pairs), "incomplete_pair_count": sum(p["outcome"] == "incomplete" for p in pairs),
                          "aggregate_process_status": receipt.get("status") if receipt else "missing_receipt"},
                         sort_keys=True, separators=(",", ":")))
        return
    raise RuntimeError(f"unknown stage {stage}")


if __name__ == "__main__":
    try: main()
    except Exception as error:
        print(f"bounded_dispatch_error={error}", file=sys.stderr)
        raise
