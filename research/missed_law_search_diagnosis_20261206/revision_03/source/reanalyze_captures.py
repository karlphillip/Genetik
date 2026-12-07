#!/usr/bin/env python3
"""Re-score the six immutable #110 captures against the frozen PMLB laws."""
import ast
import csv
import hashlib
import importlib.util
import json
import math
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
STUDY = ROOT / "research/missed_law_search_diagnosis_20261206"
RAW = STUDY / "revision_03/outputs/target-captures"
OUT = STUDY / "revision_03/outputs/corrected-analysis.json"
SCORE = ROOT / "research/pmlb_external_discovery_20261206/source/score_frozen_results.py"
spec = importlib.util.spec_from_file_location("frozen_score", SCORE)
frozen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)

RUNS = [("feynman_I_13_12", s) for s in (202612061, 202612062, 202612063)] + [
    ("feynman_I_12_11", s) for s in (202612061, 202612062, 202612063)]

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_rows(task, split):
    path = STUDY / "inputs" / f"{task}-{split}.csv"
    return frozen.read_csv(path), path

def direct_subtrees(text):
    root = ast.parse(text.replace("^", "**"), mode="eval")
    return [n for n in ast.walk(root) if isinstance(n, (ast.Name, ast.Constant, ast.UnaryOp, ast.BinOp, ast.Call))]

def component_matches(text, task):
    tree = ast.parse(text.replace("^", "**"), mode="eval")
    symbols = frozen.sp.symbols("x0:5")
    if task == "feynman_I_13_12":
        parts = {"x4*x0*x1": symbols[4]*symbols[0]*symbols[1],
                 "1/x3": 1/symbols[3], "1/x2": 1/symbols[2],
                 "inverse_difference_(1/x3-1/x2)": 1/symbols[3]-1/symbols[2]}
    else:
        parts = {"x0":symbols[0], "x1":symbols[1], "sin(x4)":frozen.sp.sin(symbols[4]),
                 "x2*x3*sin(x4)":symbols[2]*symbols[3]*frozen.sp.sin(symbols[4]),
                 "x1+x2*x3*sin(x4)":symbols[1]+symbols[2]*symbols[3]*frozen.sp.sin(symbols[4])}
    seen = []
    for node in direct_subtrees(text):
        try: seen.append(frozen.sym_expr(node, symbols))
        except Exception: pass
    found = {}
    for label, wanted in parts.items():
        found[label] = any(frozen.sp.trigsimp(frozen.sp.cancel(frozen.sp.together(got-wanted))) == 0
                           for got in seen)
    return found

@lru_cache(maxsize=50000)
def shape_parts(text, task):
    root = ast.parse(text.replace("^", "**"), mode="eval")
    nodes = list(ast.walk(root))
    def is_name(node, name): return isinstance(node, ast.Name) and node.id == name
    def is_sin_x4(node):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin"
                and len(node.args)==1 and is_name(node.args[0],"x4"))
    def mul_leaves(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            return mul_leaves(node.left)+mul_leaves(node.right)
        return [node]
    if task == "feynman_I_13_12":
        reciprocal={"1/x2":False,"1/x3":False,"inverse difference":False,"x4*x0*x1":False}
        for n in nodes:
            if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div) and isinstance(n.left,ast.Constant) and float(n.left.value)==1:
                if is_name(n.right,"x2"): reciprocal["1/x2"]=True
                if is_name(n.right,"x3"): reciprocal["1/x3"]=True
            if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Sub):
                def recip(q, den): return (isinstance(q,ast.BinOp) and isinstance(q.op,ast.Div) and
                    isinstance(q.left,ast.Constant) and float(q.left.value)==1 and is_name(q.right,den))
                if (recip(n.left,"x3") and recip(n.right,"x2")) or (recip(n.left,"x2") and recip(n.right,"x3")):
                    reciprocal["inverse difference"]=True
            if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Mult):
                leaves=mul_leaves(n)
                if all(any(is_name(q,v) for q in leaves) for v in ("x4","x0","x1")):
                    reciprocal["x4*x0*x1"]=True
        return reciprocal
    parts={"x0":False,"x1":False,"sin(x4)":False,"x2*x3*sin(x4)":False,
           "x1+x2*x3*sin(x4)":False,"outer x0*(...)":False}
    for n in nodes:
        if is_name(n,"x0"): parts["x0"]=True
        if is_name(n,"x1"): parts["x1"]=True
        if is_sin_x4(n): parts["sin(x4)"]=True
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Mult):
            leaves=mul_leaves(n)
            if (any(is_name(q,"x2") for q in leaves) and any(is_name(q,"x3") for q in leaves)
                    and any(is_sin_x4(q) for q in leaves)):
                parts["x2*x3*sin(x4)"]=True
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Add):
            dumps=[ast.dump(q,include_attributes=False) for q in ast.walk(n)]
            if ("x1" in dumps and any(isinstance(q,ast.BinOp) and isinstance(q.op,ast.Mult)
                    and any(is_name(z,"x2") for z in mul_leaves(q))
                    and any(is_name(z,"x3") for z in mul_leaves(q))
                    and any(is_sin_x4(z) for z in mul_leaves(q)) for q in ast.walk(n))):
                parts["x1+x2*x3*sin(x4)"]=True
    body=root.body
    if isinstance(body,ast.BinOp) and isinstance(body.op,ast.Mult):
        if ((is_name(body.left,"x0") and isinstance(body.right,ast.BinOp) and isinstance(body.right.op,ast.Add)) or
            (is_name(body.right,"x0") and isinstance(body.left,ast.BinOp) and isinstance(body.left.op,ast.Add))):
            parts["outer x0*(...)"]=True
    return parts

def best_partial(candidates, task):
    ranked=[]
    for c in candidates:
        if not c.get("equation"): continue
        parts=shape_parts(c["equation"],task)
        ranked.append((sum(parts.values()),c,parts))
    if not ranked: return None
    _, row, parts=max(ranked,key=lambda x:(x[0],-(x[1].get("sequence") or 0)))
    return {"source":row["source"],"sequence":row.get("sequence"),"generation":row.get("generation"),
            "equation":row["equation"],"training_mse":row.get("training_mse"),"matched_parts":parts}

def symbolic(text, task):
    tree = ast.parse(text.replace("^", "**"), mode="eval")
    return frozen.symbolic_status(task, tree)

def inspect_expr(text, task):
    tree = ast.parse(text.replace("^", "**"), mode="eval")
    lo, hi, uncertain = frozen.interval(tree, task)
    variables = sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id.startswith("x")})
    structural = component_matches(text, task)
    return {"divisor_validity": "uncertain" if uncertain else "valid",
            "structural_parts_present": structural, "variables": variables}

def main():
    result = {"source_score_script_sha256": sha(SCORE), "reference_validation": {}, "runs": []}
    data = {}
    for task in ("feynman_I_13_12", "feynman_I_12_11"):
        data[task] = {}
        for split in ("training", "heldout"):
            (x,y), path = load_rows(task, split)
            xx = x.T
            pred = (xx[4]*xx[0]*xx[1]*(1/xx[3]-1/xx[2]) if task == "feynman_I_13_12"
                    else xx[0]*(xx[1]+xx[2]*xx[3]*__import__("numpy").sin(xx[4])))
            rmse = float(((float(((pred-y)**2).mean())) ** 0.5))
            data[task][split] = (x,y)
            result["reference_validation"][f"{task}/{split}"] = {
                "sha256": sha(path), "rows": len(y), "rmse": rmse,
                "max_abs_error": float(abs(pred-y).max())}
    for task, seed in RUNS:
        rid = f"{task}-{seed}"
        folder = RAW / rid
        (train_x,train_y) = data[task]["training"]
        (hold_x,hold_y) = data[task]["heldout"]
        scale = max(1.0, float(math.sqrt(float((train_y**2).mean()))))
        accuracy_cutoff_mse = (1e-3*scale)**2
        traces = [json.loads(s) for s in (folder/"trace.jsonl").read_text().splitlines()]
        snaps = [json.loads(s) for s in (folder/"snapshots.jsonl").read_text().splitlines()]
        candidates = []
        for row in traces:
            for phase in ("before", "after"):
                candidates.append({"source":"trace_"+phase, "sequence":row["sequence"],
                    "generation":row["generation"], "equation":row[phase+"_equation"],
                    "training_mse":row[phase+"_training_mse"], "fitness_status":row[phase+"_status"]})
        for row in snaps:
            for cand in row.get("candidates", []):
                candidates.append({"source":"snapshot", "sequence":None, "generation":row["generation"],
                    "equation":cand.get("equation"), "training_mse":cand.get("training_mse"),
                    "fitness_status":cand.get("fitness_status")})
        valid = [c for c in candidates if c["equation"] and c["fitness_status"] == "valid"
                 and isinstance(c["training_mse"], (int,float)) and math.isfinite(c["training_mse"])]
        best = min(valid, key=lambda c:c["training_mse"])
        # Exact whole-law search can be ruled out under the frozen accuracy
        # and source-divisor criteria: the reference has near-zero loss, while
        # the best observed valid score is orders of magnitude above cutoff.
        close = [c for c in valid if c["training_mse"] <= accuracy_cutoff_mse]
        symbolic_checks = []
        checked = {}
        for c in close:
            text = c["equation"]
            if text not in checked: checked[text] = symbolic(text, task)
            info = inspect_expr(text, task)
            symbolic_checks.append({**c, "symbolic":checked[text], **info})
        best_text = best["equation"]
        best_tree = ast.parse(best_text.replace("^", "**"), mode="eval")
        with __import__("numpy").errstate(all="ignore"):
            best_train_pred = frozen.evaluate(best_tree, train_x)
            best_hold_pred = frozen.evaluate(best_tree, hold_x)
        train_rmse = float(__import__("numpy").sqrt(__import__("numpy").mean((best_train_pred-train_y)**2)))
        hold_rmse = float(__import__("numpy").sqrt(__import__("numpy").mean((best_hold_pred-hold_y)**2)))
        leader_text = snaps[-1].get("best_equation")
        leader_tree = ast.parse(leader_text.replace("^", "**"), mode="eval")
        with __import__("numpy").errstate(all="ignore"):
            leader_train_pred = frozen.evaluate(leader_tree, train_x)
            leader_hold_pred = frozen.evaluate(leader_tree, hold_x)
        leader_train_mse = float(__import__("numpy").mean((leader_train_pred-train_y)**2))
        leader_hold_rmse = float(__import__("numpy").sqrt(__import__("numpy").mean((leader_hold_pred-hold_y)**2)))
        leader_scale = scale
        result["runs"].append({"task":task,"seed":seed,"run_id":rid,
            "trace_rows":len(traces),"trace_first_sequence":traces[0]["sequence"],
            "trace_last_sequence":traces[-1]["sequence"],
            "trace_sequence_contiguous":all(r["sequence"]==i for i,r in enumerate(traces)),
            "snapshot_generations":[r["generation"] for r in snaps],
            "trace_dropped":"unknown (failed runner emitted no terminal counter)",
            "candidate_observations":len(candidates),"valid_scored_observations":len(valid),
            "accurate_candidate_mse_cutoff":accuracy_cutoff_mse,
            "accurate_candidate_count":len(close),"whole_law_verified_candidates":sum(
                c.get("symbolic")=="proved" and c.get("divisor_validity")=="valid" for c in symbolic_checks),
            "best_observed":{**best, **inspect_expr(best_text,task),
                "training_rmse_diagnostic":train_rmse,"training_normalized_rmse_diagnostic":train_rmse/scale,
                "heldout_rmse_diagnostic":hold_rmse,"heldout_normalized_rmse_diagnostic":hold_rmse/scale,
                "symbolic_comparison_to_correct_reference":symbolic(best_text,task)},
            "accurate_candidate_symbolic_checks":symbolic_checks,
            "snapshot_latest_generation":snaps[-1]["generation"],
            "snapshot_leader_equation":snaps[-1].get("best_equation"),
            "snapshot_leader_training_mse_recorded":snaps[-1].get("best_training_mse"),
            "snapshot_leader_training_mse_recomputed":leader_train_mse,
            "snapshot_leader_training_rmse_diagnostic":math.sqrt(leader_train_mse),
            "snapshot_leader_training_normalized_rmse_diagnostic":math.sqrt(leader_train_mse)/leader_scale,
            "snapshot_leader_heldout_rmse_diagnostic":leader_hold_rmse,
            "snapshot_leader_heldout_normalized_rmse_diagnostic":leader_hold_rmse/leader_scale,
            "snapshot_leader_nodes":frozen.count_nodes(leader_tree),
            "snapshot_leader_divisor_validity":inspect_expr(leader_text,task)["divisor_validity"],
            "snapshot_leader_structural_parts":inspect_expr(leader_text,task)["structural_parts_present"],
            "snapshot_leader_symbolic_comparison":symbolic(leader_text,task)})
        result["runs"][-1]["strongest_partial_in_all_saved_observations"] = best_partial(candidates,task)
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(OUT)

if __name__ == "__main__": main()
