#!/usr/bin/env python3
"""Freeze raw bounded outputs after all target searches and controls finish."""
import hashlib,json,os,pathlib,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
RUNS=[(t,s,a) for s in (77101,77102,77103,77104) for t in ("task_A","task_B") for a in ("ordinary_lm","proposal_lm")]
RUNS += [(t,None,"rational_control") for t in ("task_A","task_B")]
OUT=ROOT/"outputs"/"frozen-winners"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    OUT.mkdir(parents=True,exist_ok=False)
    rows=[]
    for task,seed,arm in RUNS:
        name=f"{task}-{seed}-{arm}" if seed is not None else f"{task}-{arm}"
        src=ROOT/"outputs"/"raw"/(name+".json")
        if not src.is_file():
            data={"run_id":name,"process_status":"missing_output","model":None}
        else:data=json.loads(src.read_text(encoding="utf-8"))
        model=data.get("model") or {}
        run_id=name
        receipt_path=ROOT/"plan"/"frozen-program"/"runs"/run_id/"receipt.json"
        receipt=json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.is_file() else {}
        data={**model,"run_id":name,"process_status":data.get("process_status","missing_model"),
              "exit_code":data.get("exit_code"),"stderr":data.get("stderr",""),
              "bounded_charged_cpu_seconds":receipt.get("charged_cpu_seconds"),
              "bounded_charged_wall_seconds":receipt.get("charged_wall_seconds"),
              "supervisor_cpu_seconds":receipt.get("max_supervisor_cpu_seconds"),
              "work":{key:model.get(key,0) for key in (
                  "candidate_evaluations","training_loss_attempts","fitting_loss_attempts",
                  "lm_objective_evaluations","lm_jacobian_evaluations","lm_arithmetic")}}
        dst=OUT/(name+".json");blob=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
        with tempfile.NamedTemporaryFile(dir=OUT,delete=False) as f:f.write(blob);tmp=pathlib.Path(f.name)
        os.replace(tmp,dst)
        rows.append({"run_id":name,"path":dst.name,"sha256":sha(dst),"process_status":data.get("process_status","missing_output")})
    manifest={"frozen_before_heldout_scoring":True,"winners":rows}
    (OUT/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"frozen_count":len(rows),"manifest_sha256":sha(OUT/"manifest.json")},sort_keys=True))
if __name__=="__main__":main()
