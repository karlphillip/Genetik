#!/usr/bin/env python3
"""Independent, no-refit scorer for frozen public-search results."""
import ast, csv, json, math, sys
from pathlib import Path

def rows(path):
    with open(path, newline="", encoding="ascii") as f:
        return [(float(r["x0"]), float(r["y"])) for r in csv.DictReader(f)]
def ev(node, x):
    if isinstance(node, ast.Expression): return ev(node.body, x)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int,float)): return float(node.value)
    if isinstance(node, ast.Name) and node.id == "x0": return x
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -ev(node.operand,x)
    if isinstance(node, ast.BinOp):
        a,b=ev(node.left,x),ev(node.right,x)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div): return a/b
        if isinstance(node.op,ast.Pow): return a**b
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        args=[ev(a,x) for a in node.args]
        if node.func.id == "sin" and len(args)==1: return math.sin(args[0])
        if node.func.id == "powi" and len(args)==2 and args[1].is_integer(): return args[0]**int(args[1])
    raise ValueError(f"unsupported model syntax: {ast.dump(node)}")
def score(expr, data):
    if expr is None: return None
    tree=ast.parse(expr,mode="eval")
    es=[]
    for x,y in data:
        try: d=ev(tree,x)-y
        except (ArithmeticError,ValueError,OverflowError): return {"mse":None,"rmse":None,"normalized_rmse":None}
        if not math.isfinite(d): return {"mse":None,"rmse":None,"normalized_rmse":None}
        es.append(d*d)
    mse=math.fsum(es)/len(es)
    return {"mse":mse,"rmse":math.sqrt(mse)}
def main():
    root=Path(__file__).resolve().parents[1]
    records=[json.loads(line) for line in (root/"results/raw.jsonl").read_text().splitlines() if line.strip()]
    assert len(records)==4, f"expected exactly four search outputs, got {len(records)}"
    expected={(task,mode) for task in ("A","B") for mode in ("refine_off","refine_on")}
    assert {(r["task"],r["mode"]) for r in records}==expected
    scored=[]
    for r in records:
        task=r["task"]
        train=rows(root/f"inputs/task-{task}-training.csv")
        test=rows(root/f"inputs/task-{task}-heldout.csv")
        train_rms=math.sqrt(math.fsum(y*y for _,y in train)/len(train))
        denom=max(1.0,train_rms)
        out={**r,"training_target_rms":train_rms,"normalizer":denom}
        for name,field in (("offered","offered_equation"),("winner","winner_equation")):
            vals=score(r[field],test)
            if vals is not None:
                vals["normalized_rmse"]=vals["rmse"]/denom if vals["rmse"] is not None else None
                vals["recovered"]=vals["normalized_rmse"] is not None and vals["normalized_rmse"]<=1e-6
            out[name+"_heldout"]=vals
        if r["admitted"]:
            out["search_improved_initializer_training"]=r["winner_training_mse"] < r["initializer_training_mse"]
            a=out["offered_heldout"]["normalized_rmse"]
            b=out["winner_heldout"]["normalized_rmse"]
            out["search_improved_initializer_heldout"]=None if a is None or b is None else b<a
        else:
            out["search_improved_initializer_training"]=None
            out["search_improved_initializer_heldout"]=None
        scored.append(out)
    (root/"results/assessment.json").write_text(json.dumps({"metric":"held-out RMSE / max(1, training-target RMS)","recovery_threshold":1e-6,"rows":scored},indent=2,sort_keys=True)+"\n")
    lines=["# Scorecard", "", "All errors are independently recomputed from frozen equations. The metric is held-out RMSE / max(1, training-target RMS); recovery is ≤ 1e-6.", "", "| Task | refineWithLM | Initializer status / detail | Work | Offered equation | Offered NRMSE | Winner equation | Winner NRMSE | Search improved on initializer (train / held-out) | Recovery | Candidate evals | Fitting loss attempts | CPU s |", "|---|---|---|---:|---|---:|---|---:|---|---|---:|---:|---:|"]
    for r in scored:
        offered=r["offered_heldout"]; winner=r["winner_heldout"]
        lines.append(f'| {r["task"]} | {r["mode"]} | {r["initializer_status"]} / {r["initializer_detail"]} | {r["initializer_work_units"]} | `{r["offered_equation"]}` | {offered["normalized_rmse"]:.8g} | `{r["winner_equation"]}` | {winner["normalized_rmse"]:.8g} | {r["search_improved_initializer_training"]} / {r["search_improved_initializer_heldout"]} | {winner["recovered"]} | {r["candidate_evaluations"]} | {r["fitting_loss_attempts"]} | {r["total_cpu_seconds"]:.6f} |')
    (root/"results/SCORECARD.md").write_text("\n".join(lines)+"\n")
    print(json.dumps({"status":"assessed","rows":len(scored)},sort_keys=True))
if __name__=="__main__": main()
