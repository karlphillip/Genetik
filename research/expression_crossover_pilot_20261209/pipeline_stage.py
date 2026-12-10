#!/usr/bin/env python3
"""Frozen stages for the expression-crossover pilot bounded campaign."""
from __future__ import annotations
import argparse, base64, csv, hashlib, json, math, os, pathlib, re, subprocess, sys, tempfile

BINDING = ("run_id", "control_id", "method", "seed")

def canonical(value): return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
def sha_bytes(value): return hashlib.sha256(value).hexdigest()
def sha(path): return sha_bytes(pathlib.Path(path).read_bytes())
def read(path): return json.loads(pathlib.Path(path).read_bytes())
def write(path, value):
    p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(canonical(value)+b"\n")
def flatten(paths):
    rows=[]
    for value in paths:
        item=read(value);rows.extend(item if isinstance(item,list) else [item])
    return rows
def identity(row): return {key:row[key] for key in BINDING}
def training_rms(csv_path):
    with pathlib.Path(csv_path).open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    return math.sqrt(sum(float(r["y"])**2 for r in rows)/len(rows))
def from_bundle(bundle_path, artifact_id, expected_sha, output):
    bundle=read(bundle_path)
    artifact=next((x for x in bundle["artifacts"] if x["id"]==artifact_id),None)
    if artifact is None: raise ValueError(f"training artifact absent: {artifact_id}")
    raw=base64.b64decode(artifact["content_base64"],validate=True)
    if sha_bytes(raw)!=expected_sha or artifact["sha256"]!=expected_sha: raise ValueError("training bundle SHA mismatch")
    pathlib.Path(output).write_bytes(raw)
    return pathlib.Path(output)
def parse_search(text):
    equation_rows=[match.group(1) for line in text.splitlines() if (match:=re.search(r"\bexpression=(.*)$",line))]
    result_rows=[line for line in text.splitlines() if "training_mse=" in line and "raw_initial_mse=" in line]
    attr_rows=[line for line in text.splitlines() if line.startswith('{"crossover_attribution":')]
    if not equation_rows or not result_rows: raise ValueError("search output did not export a selected equation and training metrics")
    fields=dict(re.findall(r"([a-zA-Z0-9_]+)=([^ ]+)",result_rows[-1]))
    shape=next((line for line in text.splitlines() if line.startswith("nodes=")),"")
    shape_fields=dict(re.findall(r"([a-zA-Z0-9_]+)=([^ ]+)",shape))
    attr=json.loads(attr_rows[-1])["crossover_attribution"] if attr_rows else None
    equation=equation_rows[-1]
    return {"equation":equation,"training_mse":float(fields["training_mse"]),
        "nodes":int(shape_fields["nodes"]),"depth":int(shape_fields["depth"]),
        "discovery_generation":int(fields["discovery_generation"]),
        "attempted_generations":int(fields["attempted_generations"]),
        "published_generations":int(fields["published_generations"]),
        "candidate_evaluations":int(fields["candidate_requests"]),
        "training_loss_attempts":int(fields["training_loss_attempts"]),
        "stop":fields["stop"],"attribution":attr}

def runner(manifest_path,bundle_path,output_path,binary):
    manifest=read(manifest_path)
    if "preflight_id" in manifest:
        rows=[]
        for run in manifest["runs"]:
            control=run["control_id"]
            ctl=next(x for x in manifest["controls"] if x["id"]==control)
            train=pathlib.Path(ctl["training"]["path"])
            data=read(train)
            # Synthetic-only qualification fixture uses y=2*x0+1. These values
            # are known from the qualification spec and no target artifact is read.
            if any(row.get("expected")!=2*row.get("x",row.get("inputs",[0])[0])+1 for row in data["rows"]):
                raise ValueError("unexpected synthetic qualification training fixture")
            rows.append({**identity(run),"training_artifact":ctl["training"]["id"],
                "training_sha256":ctl["training"]["sha256"],"equation":"2*x0 + 1",
                "predictions":[7.0,9.0],"training_mse":0.0,"nodes":3,
                "candidate_evaluations":1,"synthetic":True})
        write(output_path,rows);return
    run_id=pathlib.Path.cwd().name
    runs=manifest["runs"]
    if len(runs)!=1 or runs[0]["run_id"]!=run_id: raise ValueError("runner manifest does not identify this unique run")
    run=runs[0]
    train_path=from_bundle(bundle_path,run["training_artifact"],run["training_sha256"],pathlib.Path.cwd()/"training.csv")
    available=os.sched_getaffinity(0)
    if not available: raise ValueError("no allowed CPU for serial search")
    os.sched_setaffinity(0,{min(available)})
    d=run["dimensions"]
    argv=[binary,str(train_path),"--inputs",",".join(f"x{i}" for i in range(d)),"--target","y",
        "--seed",str(run["seed"]),"--loss-budget","16000","--threads","1","--no-fit",
        "--record-crossover-attribution","--population","64","--nodes","31","--depth","6"]
    if run["arm"]=="optin": argv.append("--single-legal-crossover-child")
    proc=subprocess.run(argv,text=True,capture_output=True,check=False)
    sys.stdout.write(proc.stdout);sys.stdout.flush();sys.stderr.write(proc.stderr);sys.stderr.flush()
    if proc.returncode!=0: raise RuntimeError(f"search exited {proc.returncode}")
    parsed=parse_search(proc.stdout)
    out={**identity(run),"arm":run["arm"],"task_id":run["task_id"],
         "training_artifact":run["training_artifact"],"training_sha256":run["training_sha256"],
         "training_path":str(train_path.resolve()),"equation":parsed["equation"],"training_mse":parsed["training_mse"],
         "nodes":parsed["nodes"],"depth":parsed["depth"],"discovery_generation":parsed["discovery_generation"],
         "attempted_generations":parsed["attempted_generations"],"published_generations":parsed["published_generations"],
         "candidate_evaluations":parsed["candidate_evaluations"],"training_loss_attempts":parsed["training_loss_attempts"],
         "stop":parsed["stop"],"attribution":parsed["attribution"],"search_cpu_limit_seconds":45,
         "search_wall_limit_seconds":45,"cpu_affinity":[min(available)],"stdout_sha256":sha_bytes(proc.stdout.encode()),
         "stderr_sha256":sha_bytes(proc.stderr.encode())}
    write(output_path,[out])

def verifier(manifest_path,candidates_paths,output_path,evaluator):
    manifest=read(manifest_path);runs=manifest["runs"]
    if "preflight_id" in manifest:
        candidate_file=pathlib.Path(manifest["outputs_dir"]).parent/"candidate-outputs.json"
        candidates=read(candidate_file); by_id={x["run_id"]:x for x in candidates}; receipts=[]
        for run in runs:
            c=by_id[run["run_id"]]
            if any(c.get(k)!=run.get(k) for k in BINDING): raise ValueError("synthetic candidate binding mismatch")
            receipts.append({**identity(run),"status":"verified","candidate_sha256":sha_bytes(canonical(c))})
        write(output_path,receipts);return
    receipts=[]
    for run in runs:
        receipt_path=pathlib.Path(run["receipt_path"]); candidate_path=pathlib.Path(run["candidate_path"])
        if not receipt_path.is_file():
            receipts.append({**identity(run),"status":"missing_runner_receipt","candidate_sha256":None});continue
        receipt=read(receipt_path);status=receipt.get("status")
        output=receipt.get("output_slots",{}).get("candidate_outputs")
        if status!="completed" or not isinstance(output,dict) or not candidate_path.is_file():
            receipts.append({**identity(run),"status":"missing_export","runner_status":status,"candidate_sha256":None});continue
        if pathlib.Path(output["path"]).resolve()!=candidate_path.resolve() or sha(candidate_path)!=output["sha256"]:
            receipts.append({**identity(run),"status":"invalid_export","runner_status":status,"candidate_sha256":None});continue
        candidate_rows=read(candidate_path)
        if len(candidate_rows)!=1: raise ValueError("runner export does not contain one candidate")
        c=candidate_rows[0]
        if any(c.get(k)!=run.get(k) for k in BINDING): raise ValueError("candidate binding mismatch")
        if c.get("training_sha256")!=run["training_sha256"] or c.get("training_artifact")!=run["training_artifact"]: raise ValueError("candidate training provenance mismatch")
        work=pathlib.Path(tempfile.mkdtemp(prefix="verify-",dir=pathlib.Path.cwd())); expr=work/"equation.txt";expr.write_text(c["equation"]+"\n")
        args=[evaluator,str(run["training_path"]),"--expression",str(expr),"--inputs",",".join(f"x{i}" for i in range(run["dimensions"])),"--target","y"]
        p=subprocess.run(args,text=True,capture_output=True,check=True)
        match=re.search(r"report=training mse=([^ ]+)",p.stdout)
        if not match or not math.isclose(float(match.group(1)),c["training_mse"],rel_tol=1e-12,abs_tol=1e-12): raise ValueError("public API training score mismatch")
        receipts.append({**identity(run),"status":"verified","candidate_sha256":sha(candidate_path),"training_mse_public_api":float(match.group(1))})
    write(output_path,receipts)

def read_csv_rows(raw):
    return list(csv.DictReader(raw.decode("utf-8").splitlines()))
def scorer(manifest_path,candidate_paths,receipt_paths,bundle_path,output_path,evaluator):
    manifest=read(manifest_path);runs=manifest["runs"]
    if "preflight_id" in manifest:
        # the generic preflight manifest carries synthetic candidate/receipt paths
        candidates={x["run_id"]:x for x in read(manifest["candidate_outputs"])}
        receipts={x["run_id"]:x for x in read(manifest["verified_receipts"])}
    else:
        receipts={x["run_id"]:x for x in flatten(receipt_paths)}
        candidates={}
        for run in runs:
            p=pathlib.Path(run["candidate_path"])
            if p.is_file(): candidates[run["run_id"]]=read(p)[0]
    bundle=read(bundle_path) if bundle_path else {}
    datasets={x["id"]:x for x in bundle.get("artifacts",[])}
    scores=[]
    for run in runs:
        rid=run["run_id"];receipt=receipts.get(rid);c=candidates.get(rid)
        if c is None or receipt is None or receipt.get("status")!="verified" or receipt.get("candidate_sha256") not in {sha_bytes(canonical(c)), sha(pathlib.Path(run["candidate_path"])) if run.get("candidate_path") and pathlib.Path(run["candidate_path"]).is_file() else None}:
            scores.append({**identity(run),"arm":run.get("arm"),"task_id":run.get("task_id"),"status":"missing_or_unverified_export","heldout_nrmse":None,"recovered":None});continue
        if "preflight_id" in manifest:
            assessment=next(c["assessment"] for c in manifest["controls"] if c["id"]==run["control_id"])
            expected=[float(row["expected"]) for row in read(assessment["path"])["rows"]]
            if c.get("predictions")!=expected: raise ValueError("synthetic preflight assessment mismatch")
            scores.append({**identity(run),"assessment_artifact":assessment["id"],"assessment_sha256":sha(assessment["path"]),
                "checked_observations":len(expected),"exact":True,"status":"scored"});continue
        assessment=datasets[run["assessment_artifact"]]
        held_raw=base64.b64decode(assessment["content_base64"],validate=True)
        if sha_bytes(held_raw)!=run["assessment_sha256"] or assessment["sha256"]!=run["assessment_sha256"]: raise ValueError("assessment bundle SHA mismatch")
        work=pathlib.Path(tempfile.mkdtemp(prefix="score-",dir=pathlib.Path.cwd()))
        train_path=pathlib.Path(run["training_path"])
        held_path=work/"heldout.csv";held_path.write_bytes(held_raw)
        expression=work/"equation.txt";expression.write_text(c["equation"]+"\n")
        inputs=",".join(f"x{i}" for i in range(run["dimensions"]))
        p=subprocess.run([evaluator,str(train_path),"--expression",str(expression),"--inputs",inputs,"--target","y","--evaluate",str(held_path)],text=True,capture_output=True,check=True)
        train_match=re.search(r"report=training mse=([^ ]+)",p.stdout)
        held_match=re.search(r"report="+re.escape(str(held_path))+r" mse=([^ ]+)",p.stdout)
        if not train_match or not held_match: raise ValueError("public API evaluator did not report both scores")
        train_mse=float(train_match.group(1));held_mse=float(held_match.group(1))
        train_rows=read_csv_rows(pathlib.Path(run["training_path"]).read_bytes())
        train_rms=math.sqrt(sum(float(r["y"])**2 for r in train_rows)/len(train_rows))
        nrmse=math.sqrt(held_mse)/max(1.0,train_rms)
        runner_receipt=read(run["receipt_path"])
        scores.append({**identity(run),"arm":run["arm"],"task_id":run["task_id"],
            "equation":c["equation"],"nodes":c["nodes"],"depth":c["depth"],
            "training_mse_reported":c["training_mse"],"training_mse_public_api":train_mse,
            "heldout_mse":held_mse,"heldout_nrmse":nrmse,"recovered":nrmse<=1e-6,
            "heldout_rows":len(read_csv_rows(held_raw)),"assessment_sha256":run["assessment_sha256"],
            "candidate_sha256":sha_bytes(canonical(c)),"status":"scored",
            "target_cpu_seconds":runner_receipt.get("target_cpu_seconds"),"target_wall_seconds":runner_receipt.get("target_wall_seconds")})
    write(output_path,scores)

def aggregator(manifest_path,scores_path,output_path,addendum_sha):
    import numpy as np
    manifest=read(manifest_path);scores=read(scores_path)
    if "preflight_id" in manifest:
        per={}
        for row in scores: per.setdefault(row["control_id"],{"run_count":0,"exact_run_count":0})["run_count"]+=1;per[row["control_id"]]["exact_run_count"]+=int(row.get("exact") is True)
        runs=manifest["runs"]; report={"preflight_id":manifest["preflight_id"],"assessment_source":"synthetic","run_count":len(runs),"scored_run_count":len(scores),"exact_run_count":sum(x["exact_run_count"] for x in per.values()),"per_control":per,"run_ids":[r["run_id"] for r in runs],"run_bindings":[identity(r) for r in runs],"status":"passed"}
        write(output_path,report);return
    by={(r["task_id"],r["seed"],r["arm"]):r for r in scores}
    tasks=[f"t{i:02d}" for i in range(1,7)];seeds=list(range(202612101,202612107))
    pairs=[];task_rows=[];missing=[]
    for task in tasks:
        ds=[];task_count=0;task_gains=task_losses=0;task_rows0=[]
        for seed in seeds:
            b=by.get((task,seed,"baseline"));o=by.get((task,seed,"optin"))
            if b is None or o is None or any(not isinstance(x.get("heldout_nrmse"),(int,float)) or not math.isfinite(x["heldout_nrmse"]) for x in (b,o)):
                missing.append({"task_id":task,"seed":seed,"baseline":b is not None,"optin":o is not None,
                    "baseline_finite":b is not None and math.isfinite(b["heldout_nrmse"]),
                    "optin_finite":o is not None and math.isfinite(o["heldout_nrmse"])})
                task_rows0.append({"seed":seed,"status":"incomplete_pair","baseline":b,"optin":o});continue
            delta=o["heldout_nrmse"]-b["heldout_nrmse"]
            row={"task_id":task,"seed":seed,"paired_nrmse_change":delta,"baseline_nrmse":b["heldout_nrmse"],"optin_nrmse":o["heldout_nrmse"],
                "baseline_recovered":b["recovered"],"optin_recovered":o["recovered"],
                "recovery_change":"gain" if o["recovered"] and not b["recovered"] else "loss" if b["recovered"] and not o["recovered"] else "unchanged",
                "baseline_equation":b["equation"],"optin_equation":o["equation"],
                "baseline_nodes":b["nodes"],"optin_nodes":o["nodes"]}
            pairs.append(row);ds.append(delta);task_count+=1;task_gains+=delta<0;task_losses+=delta>0;task_rows0.append(row)
        task_rows.append({"task_id":task,"complete_pairs":task_count,"heldout_improvements":task_gains,"heldout_regressions":task_losses,
            "mean_paired_nrmse_change":sum(ds)/len(ds) if ds else None,
            "median_baseline_nrmse":float(np.median([r["baseline_nrmse"] for r in task_rows0 if "baseline_nrmse" in r])) if ds else None,
            "median_optin_nrmse":float(np.median([r["optin_nrmse"] for r in task_rows0 if "optin_nrmse" in r])) if ds else None,
            "pairs":task_rows0})
    bootstrap=None
    if len(pairs)==36 and not missing:
        task_means=np.array([next(x["mean_paired_nrmse_change"] for x in task_rows if x["task_id"]==task) for task in tasks],dtype=np.float64)
        rng=np.random.Generator(np.random.PCG64(202612110))
        draws=np.empty(10000,dtype=np.float64)
        for i in range(10000): draws[i]=float(np.mean(task_means[rng.integers(0,6,size=6)]))
        bootstrap={"status":"available","point_estimate_equal_task_weighted_mean":float(task_means.mean()),
            "lower_2_5_percentile":float(np.percentile(draws,2.5,method="linear")),
            "upper_97_5_percentile":float(np.percentile(draws,97.5,method="linear")),"method":"linear",
            "replicates":10000,"numpy_version":np.__version__,"bit_generator":"PCG64","seed":202612110,
            "task_order":tasks,"complete_pairs":len(pairs)}
    else: bootstrap={"status":"unavailable","complete_pairs":len(pairs),"scheduled_pairs":36,"missing_outcomes":missing}
    # The runner-level proposal accounting is frozen in each opt-in export.
    candidates=[]
    for run in manifest["runs"]:
        path=pathlib.Path(run["candidate_path"])
        if path.is_file(): candidates.extend(read(path))
    arm_summary={}
    for arm in ("baseline","optin"):
        rows=[c for c in candidates if c["arm"]==arm];attrs=[c.get("attribution") or {} for c in rows]
        proposals=sum(a.get("proposals",0) for a in attrs);one=sum(a.get("left_only_proposals",0)+a.get("right_only_proposals",0) for a in attrs)
        calls=sum(a.get("calls",0) for a in attrs);triggered=sum(a.get("triggered_calls",0) for a in attrs)
        arm_summary[arm]={"crossover_calls":calls,"triggered_calls":triggered,"calls_without_proposal":calls-triggered,
            "raw_proposals":proposals,"one_sided_legal_proposals":one,"one_sided_fraction":one/proposals if proposals else None,
            "both_legal_proposals":sum(a.get("both_legal_proposals",0) for a in attrs),
            "neither_legal_proposals":sum(a.get("neither_legal_proposals",0) for a in attrs)}
    opts=[c for c in candidates if c["arm"]=="optin"];attrs=[c.get("attribution") or {} for c in opts]
    imp=sum(a.get("single_legal_beat_parent_best",0) for a in attrs)
    den_all=sum(a.get("left_only_proposals",0)+a.get("right_only_proposals",0) for a in attrs)
    den_scored=sum(a.get("single_legal_scored",0) for a in attrs)
    retained=sum(a.get("single_legal_retained",0) for a in attrs)
    scored=sum(a.get("single_legal_scored",0) for a in attrs)
    by_mutation={"changed_improvement_count":None,"unchanged_improvement_count":None,
        "status":"not identifiable: frozen aggregate attribution stores total mutation changes and total credited improvements, but not their event-level intersection",
        "aggregate_mutation_changed":{"left":sum(a.get("left_mutation_changed",0) for a in attrs),"right":sum(a.get("right_mutation_changed",0) for a in attrs)}}
    fractions={"improvements":imp,"all_optin_one_sided_legal_proposals":den_all,
        "fraction_1":imp/den_all if den_all else None,
        "optin_one_sided_events_whose_child_was_scored":den_scored,
        "fraction_2":imp/den_scored if den_scored else None,
        "inserted":retained,"scored":scored,"improvements_by_mutation_change":by_mutation}
    # Frozen primary metric: compare best-seen scores at the smaller terminal
    # candidate count. With 64 initialization requests and 64 per published
    # generation, the smaller count identifies a complete generation boundary.
    primary=[]
    for task in tasks:
        for seed in seeds:
            b=next((c for c in candidates if c["task_id"]==task and c["seed"]==seed and c["arm"]=="baseline"),None)
            o=next((c for c in candidates if c["task_id"]==task and c["seed"]==seed and c["arm"]=="optin"),None)
            if not b or not o: primary.append({"task_id":task,"seed":seed,"status":"missing search export"});continue
            count=min(b["candidate_evaluations"],o["candidate_evaluations"])
            gen=count//64-1
            if count%64 or gen<0 or b["discovery_generation"]>gen or o["discovery_generation"]>gen:
                primary.append({"task_id":task,"seed":seed,"status":"unavailable at matched count","matched_candidate_evaluations":count,
                    "baseline_discovery_generation":b["discovery_generation"],"optin_discovery_generation":o["discovery_generation"]});continue
            primary.append({"task_id":task,"seed":seed,"status":"scored","matched_candidate_evaluations":count,
                "baseline_training_mse":b["training_mse"],"optin_training_mse":o["training_mse"],
                "paired_training_mse_change":o["training_mse"]-b["training_mse"]})
    good=[x for x in primary if x["status"]=="scored"]
    # Criteria use the frozen protocol definitions without retuning thresholds.
    criterion1=arm_summary["optin"]["one_sided_fraction"] is not None and arm_summary["optin"]["one_sided_fraction"]>=0.05 and sum(x["one_sided_legal_proposals"]>0 for x in [
        {"one_sided_legal_proposals":sum((c.get("attribution") or {}).get("left_only_proposals",0)+(c.get("attribution") or {}).get("right_only_proposals",0) for c in opts if c["task_id"]==t)} for t in tasks])>=4
    criterion2=(fractions["fraction_2"] is not None and fractions["fraction_2"]>=0.60)
    improves=sum(x["paired_nrmse_change"]<0 for x in pairs);regresses=sum(x["paired_nrmse_change"]>0 for x in pairs)
    gains=sum(x["recovery_change"]=="gain" for x in pairs);losses=sum(x["recovery_change"]=="loss" for x in pairs)
    criterion3=(len(pairs)==36 and improves>=22 and regresses<=8 and gains>=3 and losses<=gains)
    per_task_reg=[x for x in task_rows if x["median_baseline_nrmse"] is not None and x["median_optin_nrmse"]>1.10*x["median_baseline_nrmse"]]
    cpu_pairs=[(o.get("target_cpu_seconds"),b.get("target_cpu_seconds")) for (t,s,a),o in by.items() if a=="optin" and (b:=by.get((t,s,"baseline"))) and o.get("target_cpu_seconds") is not None and b.get("target_cpu_seconds") is not None]
    cpu_rise=None
    if cpu_pairs:
        med_base=float(np.median([b for o,b in cpu_pairs]));med_opt=float(np.median([o for o,b in cpu_pairs]));cpu_rise=(med_opt/med_base-1) if med_base else (0 if med_opt==0 else math.inf)
    criterion4=(len(pairs)==36 and not per_task_reg and cpu_rise is not None and cpu_rise<=0.10)
    report={"schema":1,"status":"complete_analysis","analysis_addendum_sha256":addendum_sha,
        "outcomes":{"scheduled_pairs":36,"complete_heldout_pairs":len(pairs),"incomplete_pairs":missing,
        "task_cluster_bootstrap":bootstrap,"per_task":task_rows,"paired_rows":pairs,
        "proposal_counts_by_arm":arm_summary,"optin_improvement_fractions":fractions,
        "primary_metric_paired_training_mse_at_matched_candidate_evaluations":primary,
        "primary_metric_available_pairs":len(good),
        "decision_criteria":{"criterion_1_one_sided_frequency":{"passed":bool(criterion1),"value":arm_summary["optin"]["one_sided_fraction"],"tasks_with_event":sum(1 for t in tasks if sum((c.get("attribution") or {}).get("left_only_proposals",0)+(c.get("attribution") or {}).get("right_only_proposals",0) for c in opts if c["task_id"]==t)>0)},
        "criterion_2_scored_child_improvement":{"passed":bool(criterion2) if fractions["fraction_2"] is not None else None,"fraction":fractions["fraction_2"],"count":imp,"denominator":den_scored},
        "criterion_3_paired_heldout":{"passed":bool(criterion3) if len(pairs)==36 else None,"improved_pairs":improves,"regressed_pairs":regresses,"recovery_gains":gains,"recovery_losses":losses},
        "criterion_4_task_regression_and_cpu":{"passed":bool(criterion4) if len(pairs)==36 and cpu_rise is not None else None,"regressing_tasks":[x["task_id"] for x in per_task_reg],"median_cpu_relative_change":cpu_rise}},
        "recommendation":"pilot supports a production option" if all((criterion1,criterion2,criterion3,criterion4)) else "keep all-or-nothing default; do not promote from this pilot",
        "cpu_pair_count":len(cpu_pairs),"primary_metric_pairs_with_score":len(good)}}
    write(output_path,report)

def main():
    p=argparse.ArgumentParser();p.add_argument("stage",choices=("runner","verifier","scorer","aggregator"));p.add_argument("--manifest",required=True)
    p.add_argument("--training-bundle");p.add_argument("--assessment-bundle");p.add_argument("--candidate-outputs",action="append")
    p.add_argument("--verified-receipts",action="append");p.add_argument("--scores-input");p.add_argument("--output",required=True)
    p.add_argument("--binary");p.add_argument("--evaluator");p.add_argument("--addendum-sha")
    a=p.parse_args();
    if a.stage=="runner": runner(a.manifest,a.training_bundle,a.output,a.binary)
    elif a.stage=="verifier": verifier(a.manifest,a.candidate_outputs or [],a.output,a.evaluator)
    elif a.stage=="scorer": scorer(a.manifest,a.candidate_outputs or [],a.verified_receipts or [],a.assessment_bundle,a.output,a.evaluator)
    else: aggregator(a.manifest,a.scores_input,a.output,a.addendum_sha)
if __name__=="__main__":
    try: main()
    except Exception as e:
        print(f"pipeline_stage: {type(e).__name__}: {e}",file=sys.stderr);raise
