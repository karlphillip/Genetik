#!/usr/bin/env python3
"""Offline held-out assessor. Run only after all winner JSON files are frozen."""
import ast
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINNERS = ROOT / "outputs" / "frozen-winners"
OUT = ROOT / "results" / "assessment-retrospective.json"
THRESHOLD = 1e-6
SEEDS = (77101, 77102, 77103, 77104)
TASKS = ("task_A", "task_B")
ARMS = ("ordinary_lm", "proposal_lm")

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return [{"x": float(r["x0"]), "y": float(r["y"])} for r in csv.DictReader(f)]
def eval_expr(expr, x):
    root = ast.parse(expr, mode="eval")
    def go(n):
        if isinstance(n, ast.Expression): return go(n.body)
        if isinstance(n, ast.Name) and n.id == "x0": return x
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return float(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -go(n.operand)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.UAdd): return go(n.operand)
        if isinstance(n, ast.BinOp):
            a,b=go(n.left),go(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="powi" and len(n.args)==2:
            a,b=go(n.args[0]),go(n.args[1])
            if int(b)!=b:raise ValueError("powi exponent is not integral")
            return a**int(b)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and len(n.args)==1:
            a=go(n.args[0])
            if n.func.id=="sin":return math.sin(a)
            if n.func.id=="exp":return math.exp(a)
        raise ValueError(f"unsupported expression node {ast.dump(n)}")
    value=go(root)
    if not math.isfinite(value):raise ValueError("nonfinite prediction")
    return value

def interval(expression):
    """Conservative interval proof; 'not_certified' does not claim a pole exists."""
    root=ast.parse(expression,mode="eval")
    divisors=[]
    def down(x):return math.nextafter(x,-math.inf)
    def up(x):return math.nextafter(x,math.inf)
    def mul(a,b):
        z=(a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]);return down(min(z)),up(max(z))
    def go(n):
        if isinstance(n,ast.Expression):return go(n.body)
        if isinstance(n,ast.Name) and n.id=="x0":return (-1.0,1.0)
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return (float(n.value),float(n.value))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):
            a=go(n.operand);return (-a[1],-a[0])
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.UAdd):return go(n.operand)
        if isinstance(n,ast.BinOp):
            a,b=go(n.left),go(n.right)
            if isinstance(n.op,ast.Add):return (down(a[0]+b[0]),up(a[1]+b[1]))
            if isinstance(n.op,ast.Sub):return (down(a[0]-b[1]),up(a[1]-b[0]))
            if isinstance(n.op,ast.Mult):return mul(a,b)
            if isinstance(n.op,ast.Div):
                safe=b[1]<0 or b[0]>0
                divisors.append({"expression":ast.unparse(n.right),"interval":[b[0],b[1]],"excludes_zero":safe})
                if not safe:raise ArithmeticError("divisor interval includes zero")
                return mul(a,(down(1.0/b[1]),up(1.0/b[0])))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="powi" and len(n.args)==2:
            a=go(n.args[0]);exponent=go(n.args[1])
            if int(exponent)!=exponent:raise ValueError("powi exponent is not integral")
            power=int(exponent)
            if power<0:raise ValueError("negative integer power is outside interval assessor")
            if power==0:return (1.0,1.0)
            lo,hi=a
            if power%2:return (down(lo**power),up(hi**power))
            top=max(abs(lo),abs(hi))**power
            bottom=0.0 if lo<=0<=hi else min(abs(lo),abs(hi))**power
            return (down(bottom),up(top))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and len(n.args)==1:
            a=go(n.args[0])
            if n.func.id=="sin":return (-1.0,1.0)
            if n.func.id=="exp":return (down(math.exp(a[0])),up(math.exp(a[1])))
        raise ValueError(f"unsupported interval node {ast.dump(n)}")
    try:
        go(root)
        return {"status":"certified_no_zero_divisors","divisors":divisors}
    except ArithmeticError:
        return {"status":"not_certified_divisor_may_vanish","divisors":divisors}
    except (ValueError,OverflowError):
        return {"status":"not_certified_interval_limit","divisors":divisors}

def winner(task, seed, arm):
    path=WINNERS/f"{task}-{seed}-{arm}.json"
    return path,json.loads(path.read_text(encoding="utf-8"))

scores=[]
for task in TASKS:
    train_path=ROOT/"inputs"/f"{task}-training.csv"
    held_path=ROOT/"inputs"/f"{task}-assessment.csv"
    train=read_rows(train_path);held=read_rows(held_path)
    rms=math.sqrt(sum(r["y"]**2 for r in train)/len(train))
    denom=max(1.0,rms)
    for seed in SEEDS:
        for arm in ARMS:
            path,model=winner(task,seed,arm)
            eq=model.get("equation")
            if not isinstance(eq,str):
                rmse=math.inf;predictions=[];status="missing_candidate"
            else:
                try:
                    predictions=[eval_expr(eq,r["x"]) for r in held]
                    rmse=math.sqrt(sum((p-r["y"])**2 for p,r in zip(predictions,held))/len(held))
                    status="completed"
                except Exception:
                    rmse=math.inf;predictions=[];status="invalid_heldout_prediction"
            normalized=rmse/denom
            scores.append({"task":task,"seed":seed,"arm":arm,"equation":eq,
                "normalized_heldout_rmse":normalized,"recovered":normalized<=THRESHOLD,
                "threshold":THRESHOLD,"training_target_rms":rms,"normalizer":denom,
                "process_status":model.get("process_status","completed"),"assessment_status":status,
                "cpu_seconds":model.get("cpu_seconds"),"bounded_charged_cpu_seconds":model.get("bounded_charged_cpu_seconds"),
                "bounded_charged_wall_seconds":model.get("bounded_charged_wall_seconds"),"work":model.get("work",{}),
                "proposal_generated":model.get("proposal_generated",0),
                "proposal_passed_validation":model.get("proposal_passed_validation",0),
                "proposal_validation_rejected":model.get("proposal_validation_rejected",0),
                "selected_winner_lineage":"unavailable",
                "whole_domain_divisor_validity":interval(eq) if isinstance(eq,str) else {"status":"unavailable","divisors":[]},
                "winner_sha256":sha(path)})

paired={}
for task in TASKS:
    rows=[r for r in scores if r["task"]==task]
    gains=[];wins=ties=losses=incomplete=0
    for seed in SEEDS:
        a=next((r for r in rows if r["seed"]==seed and r["arm"]=="ordinary_lm"),None)
        b=next((r for r in rows if r["seed"]==seed and r["arm"]=="proposal_lm"),None)
        if not a or not b or a["assessment_status"]!="completed" or b["assessment_status"]!="completed":incomplete+=1;continue
        delta=a["normalized_heldout_rmse"]-b["normalized_heldout_rmse"]
        gains.append(delta)
        if abs(delta)<=1e-12:ties+=1
        elif delta>0:wins+=1
        else:losses+=1
    paired[task]={"proposal_better":wins,"ties_within_1e-12":ties,"proposal_worse":losses,"incomplete_pairs":incomplete,"ordinary_recoveries":sum(r["recovered"] for r in rows if r["arm"]=="ordinary_lm"),"proposal_recoveries":sum(r["recovered"] for r in rows if r["arm"]=="proposal_lm"),"normalized_rmse_gains_ordinary_minus_proposal":gains,
      "ordinary_search_cpu_seconds":sum((r.get("bounded_charged_cpu_seconds") or r.get("cpu_seconds") or 0) for r in rows if r["arm"]=="ordinary_lm"),
      "proposal_search_cpu_seconds":sum((r.get("bounded_charged_cpu_seconds") or r.get("cpu_seconds") or 0) for r in rows if r["arm"]=="proposal_lm"),
      "ordinary_fitting_loss_attempts":sum(r["work"].get("fitting_loss_attempts",0) for r in rows if r["arm"]=="ordinary_lm"),
      "proposal_fitting_loss_attempts":sum(r["work"].get("fitting_loss_attempts",0) for r in rows if r["arm"]=="proposal_lm")}

controls=[]
for task in TASKS:
    path=WINNERS/f"{task}-rational_control.json"
    if not path.exists():continue
    model=json.loads(path.read_text(encoding="utf-8"));eq=model.get("equation")
    train=read_rows(ROOT/"inputs"/f"{task}-training.csv");held=read_rows(ROOT/"inputs"/f"{task}-assessment.csv")
    independent=[eval_expr(eq,r["x"]) for r in train] if eq else []
    public=model.get("public_model_predictions",[])
    pred=[eval_expr(eq,r["x"]) for r in held] if eq else []
    rms=math.sqrt(sum(r["y"]**2 for r in train)/len(train));norm=max(1.,rms)
    rmse=math.sqrt(sum((p-r["y"])**2 for p,r in zip(pred,held))/len(held)) if pred else math.inf
    controls.append({"task":task,"equation":eq,"heldout_normalized_rmse":rmse/norm,"recovered":rmse/norm<=THRESHOLD,
      "domain_status":model.get("domain_status"),"process_status":model.get("process_status","completed"),"cpu_seconds":model.get("cpu_seconds"),
      "fitting_work":model.get("training_loss_attempts"),"public_prediction_count":len(public),
      "public_model_predictions_match_exported_equation":len(public)==len(independent) and all(math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) for a,b in zip(public,independent)),
      "public_predictions_sha256":hashlib.sha256(json.dumps(public,separators=(",",":")).encode()).hexdigest()})

result={"study":"rational-denominator-mutation-20261201","target_outputs_frozen_before_assessment":True,
 "target_data_hashes":{p.name:sha(p) for p in (ROOT/"inputs").glob("task_*-*.csv")},"threshold":THRESHOLD,
 "normalization":"held-out RMSE / max(1, training-target RMS)","scores":scores,"paired":paired,"rational_control":controls,
 "winner_lineage_note":"The current scalar candidate API does not expose proposal ancestry through selection; proposal counts are measured, selected-winner lineage is reported unavailable."}
OUT.parent.mkdir(parents=True,exist_ok=True);OUT.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(OUT)
