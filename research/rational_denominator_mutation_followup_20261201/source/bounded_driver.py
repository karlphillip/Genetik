#!/usr/bin/env python3
"""Frozen bounded-program adapter; target invocations receive training CSV only."""
import json
import os
import pathlib
import resource
import subprocess
import sys
import tempfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=ROOT.parents[1]/"build"/"mutation"/"genetik-search-base-v2"
PROPOSAL=ROOT.parents[1]/"build"/"mutation"/"genetik-search-proposal-v2"

def execute(call):
    method=call["method"]
    exe=BASE if method=="ordinary_lm" else PROPOSAL
    proposal=call.get("proposal_probability",0.25)
    argv=[str(exe),method,str(call["seed"]),str(call["training_csv"]),
          str(call.get("internal_wall_seconds",114)),str(call.get("population",12)),
          str(call.get("max_evaluations",48)),str(call.get("max_training_losses",3072)),str(proposal)]
    try:
        proc=subprocess.run(argv,text=True,capture_output=True,timeout=call.get("external_wall_seconds",117),check=False)
        raw=proc.stdout.strip().splitlines()
        model=json.loads(raw[-1]) if raw else None
        status="completed" if proc.returncode==0 else ("no_candidate" if proc.returncode==4 else "process_error")
        return {"process_status":status,"exit_code":proc.returncode,"stderr":proc.stderr[-4096:],"model":model,"argv":argv}
    except subprocess.TimeoutExpired as e:
        return {"process_status":"timeout","exit_code":None,"stderr":str(e)[-4096:],"model":None,"argv":argv}

def main():
    cfg=json.loads(sys.argv[1])
    if cfg["stage"]=="target":
        record=execute(cfg)
        out=pathlib.Path(cfg["output_path"]);out.parent.mkdir(parents=True,exist_ok=True)
        data=json.dumps(record,sort_keys=True,separators=(",",":"))+"\n"
        with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=out.parent,delete=False) as f:
            f.write(data);tmp=pathlib.Path(f.name)
        tmp.replace(out)
        print(json.dumps(record,sort_keys=True,separators=(",",":")))
        return 0
    if cfg["stage"]=="rehearsal":
        verifier=ROOT/"source"/"freeze_and_verify_corrected.py"
        contract=subprocess.run([sys.executable,str(verifier),"--operator-self-test"],text=True,capture_output=True,timeout=10,check=False)
        if contract.returncode!=0:raise RuntimeError("expression verifier operator-contract preflight failed: "+contract.stderr[-1000:])
        calls=cfg["calls"];results=[]
        for call in calls:
            rec=execute(call);results.append({"method":call["method"],"process_status":rec["process_status"],"model":rec["model"]})
            if rec["process_status"] not in ("completed","no_candidate"):
                raise RuntimeError(f"synthetic rehearsal process failed: {call['method']} {rec['process_status']}")
            if rec["model"] is None:raise RuntimeError(f"synthetic rehearsal emitted no model JSON: {call['method']}")
        print(json.dumps({"stage":"rehearsal","operator_contract":contract.stdout.strip(),"results":results},sort_keys=True,separators=(",",":")))
        return 0
    if cfg["stage"] in ("verification","scoring","aggregation","recovery"):
        script={"verification":"freeze_and_verify.py","scoring":"assess_frozen.py",
                "aggregation":"aggregate.py","recovery":"verify_final.py"}[cfg["stage"]]
        path=ROOT/"source"/("freeze_and_verify_corrected.py" if cfg["stage"]=="verification" else script)
        proc=subprocess.run([sys.executable,str(path)],text=True,capture_output=True,timeout=cfg.get("stage_timeout",30),check=False)
        if proc.stdout:print(proc.stdout,end="")
        if proc.stderr:print(proc.stderr,file=sys.stderr,end="")
        return proc.returncode
    raise ValueError("unsupported stage")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print(f"bounded_driver_error={e}",file=sys.stderr);raise
