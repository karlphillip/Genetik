#!/usr/bin/env python3
"""Pinned stages for synthetic capture qualification and held-out assessment."""
import argparse
import ast
import csv
import hashlib
import json
import math
import os
import pathlib
import signal
import subprocess
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
STUDY = HERE.parent
ADAPTER = pathlib.Path(os.environ["GENETIK_SEARCH_ADAPTER"])
BINDING = ("run_id", "control_id", "method", "seed")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
def sha_bytes(data): return hashlib.sha256(data).hexdigest()
def sha(path): return sha_bytes(pathlib.Path(path).read_bytes())
def read(path): return json.loads(pathlib.Path(path).read_text())
def write(path, value):
    p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(canonical(value) + b"\n")
def status(path, manifest, stage):
    write(path, {"status":"passed", "preflight_id":manifest["preflight_id"],
                 "run_bindings":[{k:r[k] for k in BINDING} for r in manifest["runs"]], "stage":stage})
def rows(path):
    p=pathlib.Path(path)
    if p.suffix==".json":
        data=read(p)
        return [{"inputs":r.get("inputs", [r[k] for k in sorted(r) if k.startswith("x")]),
                 "y":r.get("expected",r.get("y"))} for r in data["rows"]]
    with p.open(newline="") as f:
        return [{"inputs":[float(r[k]) for k in r if k.startswith("x")],"y":float(r["y"])}
                for r in csv.DictReader(f)]
def write_csv(path, data):
    rows0=rows(pathlib.Path(path)) if isinstance(path,(str,pathlib.Path)) else path
    width=len(rows0[0]["inputs"])
    p=pathlib.Path(data); p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("w",newline="") as f:
        w=csv.writer(f);w.writerow([*(f"x{i}" for i in range(width)),"y"])
        for r in rows0:w.writerow([*r["inputs"],r["y"]])
    return p

def eval_ast(text, inputs):
    root=ast.parse(text,mode="eval")
    def go(n):
        if isinstance(n,ast.Expression):return go(n.body)
        if isinstance(n,ast.Name) and n.id.startswith("x") and n.id[1:].isdigit():return inputs[int(n.id[1:])]
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            v=go(n.operand);return v if isinstance(n.op,ast.UAdd) else -v
        if isinstance(n,ast.BinOp):
            a,b=go(n.left),go(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="sin" and len(n.args)==1:return math.sin(go(n.args[0]))
        raise ValueError("equation contains an unsupported expression")
    v=go(root)
    if not math.isfinite(v):raise ValueError("nonfinite equation result")
    return v

def config_file(path, run, trace, snapshot, fixed=0, inner=110.0):
    p=pathlib.Path(path)
    p.write_text("\n".join([str(run["seed"]),str(pathlib.Path(run["training_path"]).resolve()),
        str(inner),str(trace),str(snapshot),str(run["run_id"]),str(fixed)])+"\n")
    return p

def call_adapter(run, training, trace, snapshot, workdir, fixed=0, inner=110.0, timeout=None):
    workdir=pathlib.Path(workdir);workdir.mkdir(parents=True,exist_ok=True)
    local=dict(run);local["training_path"]=str(training)
    cfg=config_file(workdir/(run["run_id"]+".tsv"),local,trace,snapshot,fixed,inner)
    output=workdir/(run["run_id"]+".result.json")
    start=time.monotonic()
    p=subprocess.Popen([str(ADAPTER),"--config",str(cfg),"--candidate-output",str(output)],
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        stdout,stderr=p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill();stdout,stderr=p.communicate()
        return {"timed_out":True,"wall_seconds":time.monotonic()-start,"stdout":stdout.decode(errors="replace"),
                "stderr":stderr.decode(errors="replace"),"output":output}
    if p.returncode!=0:raise RuntimeError(f"adapter failed rc={p.returncode}: {stderr.decode(errors='replace')[-1000:]}")
    return {"timed_out":False,"wall_seconds":time.monotonic()-start,
            "stdout":stdout.decode(errors="replace"),"stderr":stderr.decode(errors="replace"),
            "output":output,"result":read(output)}

def qualify_capture(manifest, workdir):
    workdir=pathlib.Path(workdir)/"capture-qualification";workdir.mkdir(parents=True,exist_ok=True)
    synthetic=[]
    for i in range(24):
        xs=[((i*(j+3)+j*7)%29-14)/7.0 for j in range(5)]
        y=0.37*xs[0]-0.23*xs[1]*xs[2]+math.sin(xs[3])+0.11*xs[4]
        synthetic.append({"inputs":xs,"y":y})
    training=write_csv(synthetic,workdir/"five-input-training.csv")
    common={"seed":730001,"training_path":str(training),"method":"ordinary_lm","control_id":"synthetic-five-input"}
    on=dict(common,run_id="fixed-trace-on");off=dict(common,run_id="fixed-trace-off")
    on_dir=workdir/"fixed-trace-on";off_dir=workdir/"fixed-trace-off";timeout_dir=workdir/"forced-timeout"
    on_trace=on_dir/"trace.jsonl";off_trace=off_dir/"trace.jsonl"
    on_snap=on_dir/"snapshots.jsonl";off_snap=off_dir/"snapshots.jsonl"
    before=time.monotonic()
    r_on=call_adapter(on,training,on_trace,on_snap,workdir/"on",fixed=128,inner=30)
    r_off=call_adapter(off,training,"-",off_snap,workdir/"off",fixed=128,inner=30)
    parity_fields=("equation","training_mse","candidate_evaluations","training_loss_attempts",
                   "fitting_loss_attempts","lm_objective_evaluations","lm_jacobian_evaluations",
                   "lm_arithmetic","attempted_generations","published_generations","best_generation","stop")
    parity={k:r_on["result"].get(k)==r_off["result"].get(k) for k in parity_fields}
    if not all(parity.values()):raise RuntimeError(f"fixed-work trace parity failed: {parity}")
    trace_rows=[json.loads(line) for line in on_trace.read_text().splitlines()]
    if r_on["result"]["candidate_evaluations"]!=128 or len(trace_rows)!=128:
        raise RuntimeError("fixed-work qualification did not trace every candidate evaluation")
    if r_on["result"]["trace_records"]!=len(trace_rows) or r_on["result"]["trace_dropped"]!=0:
        raise RuntimeError("trace counters disagree with the actual lossless trace file")
    if r_off["result"]["trace_records"]!=0 or r_off["result"]["trace_dropped"]!=0 or off_trace.exists():
        raise RuntimeError("tracing-off arm unexpectedly wrote trace records")
    if any(row.get("sequence")!=i or not all(k in row for k in (
            "before_equation","before_status","before_training_mse","after_equation",
            "after_status","after_training_mse","fit_completed")) for i,row in enumerate(trace_rows)):
        raise RuntimeError("trace file has missing, reordered, or incomplete fit records")
    run=dict(common,run_id="forced-timeout",seed=730002)
    timeout_trace=timeout_dir/"trace.jsonl";timeout_snap=timeout_dir/"snapshots.jsonl"
    parent_start=time.monotonic()
    timed=call_adapter(run,training,timeout_trace,timeout_snap,timeout_dir/f"attempt-{int(parent_start*1e6)}",
                       fixed=0,inner=60,timeout=20.0)
    parent_elapsed=timed["wall_seconds"]
    if not timed["timed_out"]:raise RuntimeError("forced timeout qualification completed unexpectedly")
    latest=read(timeout_snap.parent/"latest.json")
    snap_records=[json.loads(line) for line in timeout_snap.read_text().splitlines()]
    if not snap_records or latest!=snap_records[-1] or latest["type"]!="generation":
        raise RuntimeError("forced timeout did not preserve the latest committed on-time snapshot")
    commits=[json.loads(line) for line in (timeout_snap.parent/"snapshot-commits.jsonl").read_text().splitlines()]
    matching=[row for row in commits if row.get("run_id")==run["run_id"] and row.get("generation")==latest["generation"]]
    if (latest.get("run_id")!=run["run_id"] or not matching
            or matching[-1]["snapshot_durable_by_elapsed_seconds"]>parent_elapsed):
        raise RuntimeError("timeout recovery was not durably written by the cutoff for this run")
    return {"five_input_dimension":5,"synthetic_training_rows":24,"fixed_work_candidate_evaluations":128,
            "trace_on_records":len(trace_rows),"trace_off_records":0,"trace_on_file_sha256":sha(on_trace),
            "trace_off_file_absent":not off_trace.exists(),
            "trace_on_work":{k:r_on["result"][k] for k in parity_fields},
            "trace_off_work":{k:r_off["result"][k] for k in parity_fields},
            "trace_records_read":len(trace_rows),"trace_dropped":r_on["result"]["trace_dropped"],
            "fixed_work_parity":parity,"trace_on_wall_seconds":r_on["wall_seconds"],
            "trace_off_wall_seconds":r_off["wall_seconds"],"forced_timeout_seconds":timed["wall_seconds"],
            "forced_timeout_snapshot_source":str(timeout_snap.resolve()),
            "forced_timeout_last_snapshot_generation":latest["generation"],
            "forced_timeout_snapshot_elapsed_seconds":matching[-1]["snapshot_durable_by_elapsed_seconds"],
            "forced_timeout_snapshot_run_id":latest["run_id"],
            "forced_timeout_snapshot_sha256":sha_bytes(canonical(latest)),
            "qualification_wall_seconds":time.monotonic()-before}

def candidate_rows(paths):
    result=[]
    for path in paths:
        value=read(path);result.extend(value if isinstance(value,list) else [value])
    return result

def runner(args):
    manifest=read(args.manifest)
    if manifest.get("preflight_id"):
        qual=qualify_capture(manifest,args.workdir)
        controls={c["id"]:c for c in manifest["controls"]};out=[]
        write(pathlib.Path(args.workdir)/"capture-qualification.json",qual)
        for run in manifest["runs"]:
            c=controls[run["control_id"]];train=c["training"]
            run_dir=pathlib.Path(args.workdir)/"synthetic-adapter-runs"/run["run_id"]
            training=write_csv(train["path"],run_dir/"training.csv")
            local={**run,"training_path":str(training.resolve())}
            trace=run_dir/"trace.jsonl";snapshot=run_dir/"snapshots"/"snapshots.jsonl"
            executed=call_adapter(local,training,trace,snapshot,run_dir/"adapter-child",
                                  fixed=128,inner=30,timeout=60)
            if executed["timed_out"]:raise RuntimeError("actual adapter timed out on synthetic preflight row")
            model=executed["result"]
            out.append({**{k:run[k] for k in BINDING},"training_artifact":train["id"],
                "training_sha256":train["sha256"],"equation":model["equation"],
                "training_mse":model["training_mse"],"nodes":model["nodes"],
                "candidate_evaluations":model["candidate_evaluations"],
                "training_loss_attempts":model["training_loss_attempts"],
                "fitting_loss_attempts":model["fitting_loss_attempts"],
                "best_generation":model["best_generation"],"adapter_status":model["status"]})
        write(args.output,out);status(pathlib.Path(args.workdir)/"runner.status.json",manifest,"runner")
        return
    if len(manifest["runs"])!=1:raise ValueError("campaign runner must bind exactly one target run")
    run=manifest["runs"][0]
    training=pathlib.Path(run["training_path"])
    if sha(training)!=run["training_sha256"]:raise ValueError("target training split hash mismatch")
    capture=run["capture"]
    executed=call_adapter(run,training,capture["trace_path"],capture["snapshot_path"],
                          pathlib.Path(args.workdir)/"adapter-child",fixed=0,inner=110,timeout=None)
    model=executed["result"]
    output={**{k:run[k] for k in BINDING},"training_artifact":run["training_artifact"],
        "training_sha256":run["training_sha256"],"equation":model["equation"],
        "training_mse":model["training_mse"],"nodes":model["nodes"],
        "work":{k:model[k] for k in ("candidate_evaluations","training_loss_attempts","fitting_loss_attempts",
            "lm_objective_evaluations","lm_jacobian_evaluations","lm_arithmetic","attempted_generations","published_generations")},
        "search_stop":model["stop"],"trace_records":model["trace_records"],"trace_dropped":model["trace_dropped"],
        "cpu_seconds":model["cpu_seconds"],"adapter_wall_seconds":model["invocation_wall_seconds"],
        "runner_child_wall_seconds":executed["wall_seconds"]}
    write(args.output,[output])

def verifier(args):
    manifest=read(args.manifest);runs={r["run_id"]:r for r in manifest["runs"]}
    candidates={r["run_id"]:r for r in candidate_rows(args.candidate_output)}
    if set(candidates)!=set(runs):raise ValueError("candidate IDs do not match frozen runs")
    controls={c["id"]:c for c in manifest.get("controls",[])}
    receipts=[]
    for rid,run in runs.items():
        c=candidates[rid]
        if any(c.get(k)!=run[k] for k in BINDING):raise ValueError("candidate run binding mismatch")
        train=run.get("training_path") or controls[run["control_id"]]["training"]["path"]
        t=rows(train);errs=[eval_ast(c["equation"],r["inputs"])-r["y"] for r in t]
        mse=sum(x*x for x in errs)/len(errs)
        if not math.isclose(mse,c["training_mse"],rel_tol=1e-10,abs_tol=1e-12):raise ValueError("independent training score mismatch")
        receipts.append({**{k:run[k] for k in BINDING},"candidate_sha256":sha_bytes(canonical(c)),"status":"verified"})
    write(args.output,receipts)
    if manifest.get("preflight_id"):status(pathlib.Path(args.workdir)/"verifier.status.json",manifest,"verifier")

def scorer(args):
    manifest=read(args.manifest);runs={r["run_id"]:r for r in manifest["runs"]}
    candidates={r["run_id"]:r for r in candidate_rows(args.candidate_output)}
    receipts={r["run_id"]:r for r in candidate_rows(args.verified_receipts)}
    controls={c["id"]:c for c in manifest.get("controls",[])}
    assessment_path=pathlib.Path(args.assessment_bundle)
    if assessment_path.suffix==".json":
        bundle=read(assessment_path)
        if "datasets" in bundle:
            assessments=bundle["datasets"]
        else:
            assessments={c["id"]:c["assessment"] for c in manifest["controls"]}
    else: assessments={r["control_id"]:{"path":str(assessment_path),"id":r["assessment_artifact"],"sha256":r["assessment_sha256"]} for r in manifest["runs"]}
    output=[]
    for rid,run in runs.items():
        c=candidates[rid];receipt=receipts[rid]
        if receipt.get("status")!="verified" or receipt.get("candidate_sha256")!=sha_bytes(canonical(c)):
            raise ValueError("scorer received unverified candidate")
        a=assessments[run["control_id"]];ap=pathlib.Path(a["path"])
        if sha(ap)!=a["sha256"]:raise ValueError("assessment input checksum mismatch")
        assessment=rows(ap);pred=[eval_ast(c["equation"],r["inputs"]) for r in assessment]
        train_path=run.get("training_path") or controls[run["control_id"]]["training"]["path"]
        train=rows(train_path);scale=max(1.0,math.sqrt(sum(r["y"]**2 for r in train)/len(train)))
        rmse=math.sqrt(sum((p-r["y"])**2 for p,r in zip(pred,assessment))/len(assessment))
        output.append({**{k:run[k] for k in BINDING},"assessment_artifact":a["id"],
            "assessment_sha256":a["sha256"],"heldout_rows":len(assessment),"checked_observations":len(assessment),"predictions":pred,
            "heldout_mse":rmse*rmse,"heldout_rmse":rmse,"heldout_normalized_rmse":rmse/scale,"recovered_1e-6":rmse/scale<=1e-6,
            "exact":rmse==0.0,"equation":c["equation"],"training_mse":c["training_mse"]})
    write(args.output,output)
    if manifest.get("preflight_id"):status(pathlib.Path(args.workdir)/"scorer.status.json",manifest,"scorer")

def aggregator(args):
    manifest=read(args.manifest);scores=candidate_rows(args.scores_input)
    bindings=[{k:r[k] for k in BINDING} for r in manifest["runs"]]
    if manifest.get("preflight_id"):
        per={}
        for s in scores:
            p=per.setdefault(s["control_id"],{"run_count":0,"exact_run_count":0})
            p["run_count"]+=1;p["exact_run_count"]+=int(s.get("exact") is True)
        report={"preflight_id":manifest["preflight_id"],"assessment_source":"synthetic",
            "run_count":len(manifest["runs"]),"scored_run_count":len(scores),
            "exact_run_count":sum(x["exact_run_count"] for x in per.values()),"per_control":per,
            "status":"passed" if len(scores)==len(manifest["runs"]) and all(math.isfinite(s["heldout_mse"]) for s in scores) else "incomplete",
            "run_ids":[r["run_id"] for r in manifest["runs"]],"run_bindings":bindings}
        write(args.output,report);status(pathlib.Path(args.workdir)/"aggregator.status.json",manifest,"aggregator")
    else:
        write(args.output,{"run_count":len(manifest["runs"]),"scored_run_count":len(scores),
            "recovered_count":sum(s["recovered_1e-6"] for s in scores),"scores":scores})

def main():
    p=argparse.ArgumentParser();p.add_argument("stage",choices=("runner","verifier","scorer","aggregator"))
    p.add_argument("--manifest",required=True);p.add_argument("--workdir",default=".")
    p.add_argument("--candidate-output",nargs="*");p.add_argument("--verified-receipts",nargs="*")
    p.add_argument("--assessment-bundle");p.add_argument("--scores-input",nargs="*");p.add_argument("--output",required=True)
    a=p.parse_args()
    if a.stage=="runner":runner(a)
    elif a.stage=="verifier":verifier(a)
    elif a.stage=="scorer":scorer(a)
    else:aggregator(a)
if __name__=="__main__":main()
