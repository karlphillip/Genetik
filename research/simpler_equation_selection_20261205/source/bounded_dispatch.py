#!/usr/bin/env python3
"""Read-only bounded stages for the prospective simplicity screen."""
import json, os, subprocess, sys, hashlib
from pathlib import Path
from assess_select import select

def read_output(package, run_id):
    p=Path(package)/"runs"/run_id/"stdout.bin"
    return json.loads(p.read_bytes())

def main():
    if hasattr(os,"sched_getaffinity"): os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    stage=sys.argv[1]; cfg=json.load(sys.stdin)
    if stage=="preflight":
        q=Path(cfg["passed_synthetic_package"])
        search=json.loads((q/"runs"/"qualification-search"/"stdout.bin").read_bytes())
        scored=json.loads((q/"runs"/"qualification-score"/"stdout.bin").read_bytes())
        if search.get("adapter_exit_code")!=0 or search.get("candidate_evaluations",0)<=120:
            raise RuntimeError("synthetic bounded search was not successful or did not reach 120 candidates")
        if scored.get("status")!="passed" or len(scored.get("outputs",{}))!=2:
            raise RuntimeError("synthetic selector scoring package did not verify both outputs")
        print(json.dumps({"status":"passed","synthetic_search_candidates":search["candidate_evaluations"],"selector_candidate_count":scored["selector_candidate_count"],"outputs":scored["outputs"]},sort_keys=True,separators=(",",":")));return
    if stage in ("search","qualification"):
        args=[cfg["binary"],str(cfg["seed"]),cfg["training_csv"],str(cfg["stop_seconds"])]
        child=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        try: result=json.loads(child.stdout)
        except Exception: result={"status":"missing_model","stderr":child.stderr.decode("utf-8","replace")[:4000]}
        result["adapter_exit_code"]=child.returncode
        if child.returncode!=0 and result.get("lowest_training_loss") is None: result["status"]="missing_model"
        if stage=="qualification" and (child.returncode or not result.get("lowest_training_loss") or not result.get("selector_candidates")):
            raise RuntimeError("synthetic search did not return candidate records")
        print(json.dumps(result,sort_keys=True,separators=(",",":")));return
    if stage=="qualification_score":
        from assess_select import score
        raw=read_output(cfg["package"],cfg["search_run_id"])
        chosen=select(raw,cfg["training_csv"],"synthetic")
        outputs={}
        for key in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
            item=chosen[key]
            if item is None: raise RuntimeError("synthetic qualifier did not produce both selector outcomes")
            outputs[key]={"equation":item["equation"],"nodes":item["nodes"],"training_normalized_rmse":item["training_normalized_rmse"],
                          **score(item["equation"],cfg["training_csv"],cfg["heldout_csv"])}
        print(json.dumps({"status":"passed","selector_candidate_count":chosen["selector_candidate_count"],"outputs":outputs},sort_keys=True,separators=(",",":")));return
    if stage=="freeze_selectors":
        frozen=[]
        for item in cfg["runs"]:
            raw=read_output(cfg["package"],item["run_id"])
            receipt_path=Path(cfg["package"])/"runs"/item["run_id"]/"receipt.json"
            receipt=json.loads(receipt_path.read_text()) if receipt_path.is_file() else {}
            output_path=Path(cfg["package"])/"runs"/item["run_id"]/"stdout.bin"
            output_sha=hashlib.sha256(output_path.read_bytes()).hexdigest() if output_path.is_file() else None
            if not raw.get("lowest_training_loss") or not raw.get("selector_candidates"):
                frozen.append({"run_id":item["run_id"],"task":item["task"],"seed":item["seed"],"process_status":receipt.get("status","missing_receipt"),"missing_model":True})
                continue
            chosen=select(raw,item["training_csv"],item["task"])
            frozen.append({"run_id":item["run_id"],"task":item["task"],"seed":item["seed"],
                           "process_status":receipt.get("status","missing_receipt"),"search_output_sha256":output_sha,
                           "lowest_training_loss":chosen["ordinary_lowest_training_loss"],
                           "simplest_valid_training_qualifier":chosen["simplest_valid_training_qualifier"],
                           "simplest_empty_reason":chosen["simplest_empty_reason"],
                           "selector_candidate_count":chosen["selector_candidate_count"],
                           "candidate_set_scope":chosen["candidate_set_scope"],
                           "evaluated_structure_evidence":chosen["evaluated_structure_evidence"]})
        print(json.dumps({"status":"selectors_frozen","runs":frozen},sort_keys=True,separators=(",",":")));return
    if stage=="score_frozen":
        from assess_select import score
        frozen=json.loads((Path(cfg["package"])/"runs"/cfg["freeze_run_id"] /"stdout.bin").read_bytes())
        if frozen.get("status")!="selectors_frozen":raise RuntimeError("selector freeze missing")
        outputs=[]
        for r in frozen["runs"]:
            if r.get("missing_model"): continue
            for selector in ("lowest_training_loss","simplest_valid_training_qualifier"):
                candidate=r.get(selector)
                if candidate is None:
                    outputs.append({"run_id":r["run_id"],"task":r["task"],"seed":r["seed"],"selector":selector,"model_available":False,"score":None})
                else:
                    model_score=score(candidate["equation"],cfg["training_csvs"][r["task"]],cfg["heldout_csvs"][r["task"]])
                    outputs.append({"run_id":r["run_id"],"task":r["task"],"seed":r["seed"],"selector":selector,
                                    "model_available":True,"equation":candidate["equation"],"nodes":candidate["nodes"],"training_mse":candidate["training_mse"],**model_score})
        print(json.dumps({"status":"scored_frozen_models","rows":outputs},sort_keys=True,separators=(",",":")));return
    if stage=="aggregate":
        scored=json.loads((Path(cfg["package"])/"runs"/cfg["score_run_id"] /"stdout.bin").read_bytes())
        rows=scored.get("rows",[]);pairs=[]
        for task in ("A","B"):
            for seed in cfg["seeds"][task]:
                by={r["selector"]:r for r in rows if r["task"]==task and r["seed"]==seed}
                low=by.get("lowest_training_loss");simple=by.get("simplest_valid_training_qualifier")
                if not low or not simple or low.get("normalized_rmse") is None or simple.get("normalized_rmse") is None: outcome="incomplete"
                else:
                    d=simple["normalized_rmse"]-low["normalized_rmse"]
                    outcome="tie" if abs(d)<=1e-12 else ("simplest_lower_error" if d<0 else "simplest_higher_error")
                pairs.append({"task":task,"seed":seed,"outcome":outcome,
                              "lowest_loss_normalized_rmse":low.get("normalized_rmse") if low else None,
                              "simplest_normalized_rmse":simple.get("normalized_rmse") if simple else None,
                              "error_delta_simplest_minus_lowest":(simple["normalized_rmse"]-low["normalized_rmse"]) if low and simple and low.get("normalized_rmse") is not None and simple.get("normalized_rmse") is not None else None})
        print(json.dumps({"status":"aggregated","pairs":pairs,"rows":rows},sort_keys=True,separators=(",",":")));return
    if stage=="verify":
        expected=cfg["run_ids"]
        observed=[]
        for rid in expected:
            out=read_output(cfg["package"],rid)
            observed.append({"run_id":rid,"status":out.get("status"),"candidate_set":len(out.get("selector_candidates",[])),"winner":bool(out.get("lowest_training_loss"))})
        if len(set(expected))!=8 or len(observed)!=8:raise RuntimeError("expected eight unique target trajectory records")
        print(json.dumps({"status":"verified","target_runs":observed},sort_keys=True,separators=(",",":")));return
    raise RuntimeError("unknown bounded stage: "+stage)

if __name__=="__main__":
    try:main()
    except Exception as e:
        print("bounded_stage_error="+str(e),file=sys.stderr);raise
