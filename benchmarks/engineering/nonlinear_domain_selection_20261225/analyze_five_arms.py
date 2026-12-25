#!/usr/bin/env python3
"""Summarize the frozen replay without feeding any result back into selection."""
import argparse
import csv
import json
import math
import statistics
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("A", "D", "T", "P", "R")
FAMILIES = ("log_radical", "exp_product3")
MISSING_PRODUCT = (31418010,31418012,31418017,31418022,31418025,31418029,31418002)
MISSED_STARTS = (31417018,31418013,31418015,31418021,31418023)
BOUNDARY_INVALID = (31418010,31418013,31418021,31418029)


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def exact_sign(w, l):
    n=w+l
    if not n:return 1.0
    tail=sum(math.comb(n,k) for k in range(min(w,l)+1))/(2**n)
    return min(1.0,2.0*tail)


def quantile(xs, q):
    if not xs:return None
    z=sorted(xs); i=(len(z)-1)*q; a=math.floor(i); b=math.ceil(i)
    return z[a] if a==b else z[a]+(z[b]-z[a])*(i-a)


def result_lookup(rows):
    return {r["candidate_id"]:r for r in rows}


def hit(score, threshold):
    return accuracy_hit(score,threshold) and bool(score["boundary_valid"])


def accuracy_hit(score, threshold):
    if score is None:return False
    vs=(score["mse_train"],score["mse_interpolation"],score["mse_wide"])
    return all(v is not None and v<=threshold for v in vs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--result",type=Path,required=True)
    p.add_argument("--scored",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--diagnose",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); root=a.result.resolve(); out=a.out.resolve(); out.mkdir(parents=True,exist_ok=False)
    manifest=read(a.scored/"candidate-manifest.tsv")
    scores=json.loads((a.scored/"scored-candidates.json").read_text())
    sched=read(a.result/"schedule.tsv")
    seeds=[r["seed"] for r in sched]
    if len(seeds)!=72 or len(set(seeds))!=72:raise ValueError("schedule drift")
    m={r["candidate_id"]:r for r in manifest}
    spec=importlib.util.spec_from_file_location("pinned_shape_diagnostic",a.diagnose.resolve())
    diagnostic=importlib.util.module_from_spec(spec);spec.loader.exec_module(diagnostic)
    ids={f"{s}/{arm}" for s in seeds for arm in ARMS}
    if not ids.issubset(m):raise ValueError("arm manifest incomplete")
    per=[]
    for seed in seeds:
        for arm in ARMS:
            cid=f"{seed}/{arm}"; row=m[cid]; score=scores.get(cid)
            rawrows=read(root/"fits"/arm/seed/"stdout.tsv")
            selected=[x for x in rawrows if x.get("arm")=="SdivScale"]
            if len(selected)>1:raise ValueError(f"duplicate native winner {cid}")
            winner=selected[0] if selected else {}
            rec={"seed":int(seed),"family":row["family"],"arm":arm,"status":row["status"],
                 "generation":int(row.get("generation") or -1),"rank":int(row.get("rank") or -1),
                 "fits":int(row.get("fits") or 0),"loss_attempts":int(row.get("loss_attempts") or 0),
                 "expression":row.get("expression","")}
            if score:
                rec.update(score)
                rec["hit_1e-24"]=hit(score,1e-24)
                rec["hit_1e-12"]=hit(score,1e-12)
                rec["raw_1e-24"]=accuracy_hit(score,1e-24)
                rec["raw_1e-12"]=accuracy_hit(score,1e-12)
                rec["witness"]=score["witness"]
                rec["nodes"]=int(winner["nodes"]) if winner.get("nodes") else None
                rec["depth"]=int(winner["depth"]) if winner.get("depth") else None
            else:
                rec.update({"hit_1e-24":False,"hit_1e-12":False,"raw_1e-24":False,"raw_1e-12":False,
                            "boundary_valid":False,"witness":"missing"})
            per.append(rec)
    with (out/"per-run.tsv").open("w",newline="") as f:
        fields=tuple(dict.fromkeys(k for r in per for k in r))
        w=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(per)
    by={(r["seed"],r["arm"]):r for r in per}
    counts={}
    pairs={}
    for fam in FAMILIES+("pooled",):
        ss=[int(x["seed"]) for x in sched if fam=="pooled" or
            ("log_radical" if x["pair_family"]=="0" else "exp_product3")==fam]
        counts[fam]={}
        for arm in ARMS:
            group=[by[(s,arm)] for s in ss]
            shaped=0
            for r in group:
                if r["status"]!="ok":continue
                try:diagnostic.shape(r["expression"],fam if fam!="pooled" else r["family"]);shaped+=1
                except ValueError:pass
            counts[fam][arm]={
                "n":len(ss),"missing":sum(r["status"]!="ok" for r in group),
                "boundary_invalid":sum(r["status"]=="ok" and not r["boundary_valid"] for r in group),
                "witness_disproved":sum(r["witness"]=="disproved" for r in group),
                "witness_unresolved":sum(r["witness"]=="unresolved" for r in group),
                "raw_1e-24":sum(r["raw_1e-24"] for r in group),
                "raw_1e-12":sum(r["raw_1e-12"] for r in group),
                "primary_1e-24":sum(r["hit_1e-24"] for r in group),
                "qualified_1e-12":sum(r["hit_1e-12"] for r in group),
                "restricted_target_argument_form":shaped,
                "mse":{field:{"median":statistics.median(v) if v else None,"q25":quantile(v,.25),"q75":quantile(v,.75)}
                       for field in ("mse_train","mse_interpolation","mse_wide")
                       for v in [[r[field] for r in group if isinstance(r.get(field),(int,float))]]},
                "median_nodes":statistics.median([r["nodes"] for r in group if r.get("nodes") is not None]) if any(r.get("nodes") is not None for r in group) else None,
                "median_depth":statistics.median([r["depth"] for r in group if r.get("depth") is not None]) if any(r.get("depth") is not None for r in group) else None,
                "node_range":[min(r["nodes"] for r in group if r.get("nodes") is not None),max(r["nodes"] for r in group if r.get("nodes") is not None)] if any(r.get("nodes") is not None for r in group) else None,
                "depth_range":[min(r["depth"] for r in group if r.get("depth") is not None),max(r["depth"] for r in group if r.get("depth") is not None)] if any(r.get("depth") is not None for r in group) else None,
                "loss_attempts":sum(r["loss_attempts"] for r in group),
            }
        for lhs,rhs in (("D","A"),("T","D"),("P","D"),("R","D"),("P","R"),("P","A")):
            key=f"{lhs}/{rhs}"; pairs.setdefault(fam,{})[key]={}
            for measure in ("hit_1e-24","hit_1e-12"):
                w=l=t=0
                for s in ss:
                    x,y=by[(s,lhs)][measure],by[(s,rhs)][measure]
                    if x and not y:w+=1
                    elif y and not x:l+=1
                    else:t+=1
                pairs[fam][key][measure]={"wins":w,"losses":l,"ties":t,"net":w-l,"exact_two_sided_sign_p":exact_sign(w,l)}

    # Full-pool screen work is shared A/D/T; pair screens P and R are independent.
    process=[json.loads(line) for line in (a.result/"process-accounting.jsonl").read_text().splitlines()]
    if len(process)!=576 or any(r["returncode"]!=0 for r in process):raise ValueError("incomplete/failed process ledger")
    proc={r["label"]:r for r in process}
    oldproc=[json.loads(line) for line in (a.archive/"process.jsonl").read_text().splitlines()]
    trace_cpu={}
    trace_wall={}
    for r in oldproc:
        name=r.get("output","")
        if name.endswith("/trace.tsv"):
            trace_cpu[name.split("/")[0]]=r["cpu_s"]
            trace_wall[name.split("/")[0]]=r["elapsed_s"]
    operational={arm:{"per_seed":[],"elapsed_per_seed":[],"screen_borrowed_from_A":arm in ("D","T")} for arm in ARMS}
    for seed in seeds:
        trace=trace_cpu.get(seed)
        if trace is None:raise ValueError(f"missing archived trace CPU for {seed}")
        tw=trace_wall[seed]
        for arm in ARMS:
            screen_arm="A" if arm in ("A","D","T") else arm
            s=proc[f"screen-{screen_arm}-{seed}"]["process_tree_cpu_s"]
            f=proc[f"fit-{arm}-{seed}"]["process_tree_cpu_s"]
            operational[arm]["per_seed"].append(trace+s+f)
            sw=proc[f"screen-{screen_arm}-{seed}"]["elapsed_s"]
            fw=proc[f"fit-{arm}-{seed}"]["elapsed_s"]
            operational[arm]["elapsed_per_seed"].append(tw+sw+fw)
    for arm in ARMS:
        xs=operational[arm]["per_seed"]
        operational[arm].update({"total_charged_cpu_including_archived_trace":sum(xs),
            "median_charged_cpu_per_seed":statistics.median(xs),"max_charged_cpu_per_seed":max(xs),
            "total_charged_elapsed_including_archived_trace":sum(operational[arm]["elapsed_per_seed"]),
            "median_charged_elapsed_per_seed":statistics.median(operational[arm]["elapsed_per_seed"]),
            "max_charged_elapsed_per_seed":max(operational[arm]["elapsed_per_seed"])})
    work_fields=("raw_proposals","raw_terms","exact_duplicates","invalid_terms","domain_invalid_features",
        "single_fit_rejections","coefficient_bound_rejections","single_expression_rejections",
        "single_score_rejections","valid_features","possible_pairs","nonsingular_pairs","qr_solves",
        "qr_work_units","feature_row_evaluations","public_score_rows","feature_cache_hits",
        "feature_cache_misses","pair_vector_peak_bytes")
    screen_work={}
    for arm in ARMS:
        screen_arm="A" if arm in ("A","D","T") else arm
        aggregate=Counter(); peak=0
        for seed in seeds:
            path=root/screen_arm/seed/"full"/f"pair-work-{seed}.tsv"
            for record in read(path):
                for field in work_fields:
                    if field in record:
                        aggregate[field]+=int(float(record[field]))
                peak=max(peak,int(float(record.get("pair_vector_peak_bytes",0))))
        screen_work[arm]={"screen_source":screen_arm,"totals":dict(aggregate),
                          "max_single_generation_pair_vector_bytes":peak}
    # Intervention-specific sets supplied by the diagnostic README.
    special={}
    for label, ss in (("missing_product",MISSING_PRODUCT),("missed_starts",MISSED_STARTS),
                      ("baseline_boundary_invalid",BOUNDARY_INVALID)):
        special[label]={str(s):{arm:{"hit_1e-24":by[(s,arm)]["hit_1e-24"],
            "hit_1e-12":by[(s,arm)]["hit_1e-12"],"boundary_valid":by[(s,arm)]["boundary_valid"],
            "expression":by[(s,arm)]["expression"]} for arm in ARMS} for s in ss}

    summary={"counts":counts,"paired":pairs,"charged_process_cpu":operational,"screen_work":screen_work,
             "focused_cases":special,
             "total_actual_new_child_cpu_s":sum(r["process_tree_cpu_s"] for r in process),
             "total_actual_new_child_elapsed_s":sum(r["elapsed_s"] for r in process),
             "screen_invocations":sum(r["label"].startswith("screen-") for r in process),
             "fit_invocations":sum(r["label"].startswith("fit-") for r in process)}
    (out/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"summary":str(out/"summary.json"),"screen":summary["screen_invocations"],
        "fits":summary["fit_invocations"],"new_cpu_s":summary["total_actual_new_child_cpu_s"]},sort_keys=True))


if __name__=="__main__":main()
