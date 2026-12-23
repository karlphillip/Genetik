#!/usr/bin/env python3
"""Integrity and resource checks for the frozen primary confirmation matrix."""
import csv, hashlib, math, sys
from pathlib import Path
SCHEDULE_SHA="733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68"

def rows(p):
    with p.open(newline="") as f: return list(csv.DictReader(f,delimiter="\t"))
def require(ok,msg):
    if not ok: raise ValueError(msg)
def main(schedule_path,runs_path):
    require(hashlib.sha256(schedule_path.read_bytes()).hexdigest()==SCHEDULE_SHA,"schedule digest")
    s=rows(schedule_path); r=rows(runs_path)
    require(len(s)==1120 and len(r)==1120,"row count")
    ids=set()
    pairs={}
    by_index={}
    for i,(a,b) in enumerate(zip(s,r)):
        expected=(str(i),a["workload_index"],a["workload"],a["replicate"],a["arm"],a["dataset_seed"],a["search_seed"])
        got=(b["schedule_index"],b["workload_index"],b["workload"],b["replicate"],b["arm"],b["dataset_seed"],b["search_seed"])
        require(expected==got,f"schedule identity mismatch at {i}")
        require(b["execution_status"]=="complete",f"failed execution at {i}: {b['execution_error']}")
        require(b["execution_returncode"]=="0",f"nonzero rc {i}")
        require(b["workload"]==a["workload"] and b["arm"]==a["arm"],f"driver binding {i}")
        require(math.isfinite(float(b["process_cpu_s"])) and float(b["process_cpu_s"])>0,f"CPU missing {i}")
        require(float(b["supervisor_elapsed_s"])>0,f"elapsed missing {i}")
        require(int(b["total_loss_attempts"])<=600000,f"loss ceiling {i}")
        work=int(b["combined_initializer_work"])
        if b["arm"] in ("Q","R"): work+=int(b["proposal_work"])+int(b["refit_work"])
        require(work<=100000000,f"combined work ceiling {i}")
        key=(b["workload"],b["dataset_seed"],b["search_seed"])
        ids.add((key,b["arm"]))
        pairs.setdefault(key,{})[b["arm"]]=b
        by_index[i]=b
    require(len(pairs)==280 and all(set(x)==set("BPQR") for x in pairs.values()),"paired identity set")
    q_choice=0
    for key,p in pairs.items():
        require(len({x["target_equation"] for x in p.values()})==1,f"target mismatch {key}")
        require(p["P"]["proposal_expression"]==p["Q"]["proposal_expression"],f"P/Q scaffold mismatch {key}")
        for arm in "QR":
            x=p[arm]
            candidate=float(x["proposal_train_mse"]); base=float(x["baseline_final_train_mse"])
            take=math.isfinite(candidate) and candidate<=1e-12 and candidate<base
            require((x["selection"]=="refit")==take,f"training-only selection mismatch {key}/{arm}")
            require(x["selected_expression"]==(x["refitted_expression"] if take else x["baseline_final_expression"]),
                    f"expression/fitness binding {key}/{arm}")
            q_choice += (arm=="Q" and take)
    over=[b for b in r if float(b["process_cpu_s"])>float(b["budget_cpu_s"])]
    if over: print("CPU_CAP_VIOLATIONS",len(over),[(x["workload"],x["arm"],x["replicate"],x["process_cpu_s"]) for x in over[:20]])
    cpus=[float(x["process_cpu_s"]) for x in r]
    elapsed=[float(x["supervisor_elapsed_s"]) for x in r]
    print("verified schedule and run identities: 1120/1120; pairs 280; arm rows 280 each")
    print("execution failures: 0; loss ceiling violations: 0; combined-work violations: 0")
    print("Q accepted training-selected refits:",q_choice)
    print("CPU seconds total/min/median/max:",sum(cpus),min(cpus),sorted(cpus)[len(cpus)//2],max(cpus))
    print("supervisor elapsed total/max:",sum(elapsed),max(elapsed))
    print("process-CPU cap violations:",len(over))
    if over: raise ValueError("one or more process-CPU caps exceeded; preserve and report without rerunning")
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
