#!/usr/bin/env python3
"""Independent score, witness, parameter and paired summary of tolerance replay."""
import argparse
import ast
import csv
import importlib.util
import io
import json
import math
import re
import resource
import subprocess
import sys
import time
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ARMS = ("base", "gradient", "step", "both")
FRESH = list(range(2026129402, 2026129441)) + list(range(2026129501, 2026129528))
CONT = list(range(2026129528, 2026129541))
THRESHOLDS = (1e-12, 1e-18, 1e-24, 1e-28)


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def tsv(text):
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def median_or_none(xs):
    return median(xs) if xs else None


def pair_counts(a, b):
    w = l = t = 0
    for x, y in zip(a, b):
        if x and not y: w += 1
        elif y and not x: l += 1
        else: t += 1
    return {"wins": w, "losses": l, "ties": t, "net": w-l}


def exact_sign_p(w, l):
    from math import comb
    d = w+l
    if not d: return 1.0
    return min(1.0, 2*sum(comb(d, i) for i in range(min(w,l)+1))/2**d)


def family(seed):
    return "log_radical" if seed < 2026129500 else "exp_product3"


def load_targets(continuation_archive):
    with tarfile.open(continuation_archive, "r:gz") as tf:
        member = tf.getmember("./analysis/inputs.jsonl")
        if not member.isfile(): raise ValueError("retained inputs member not regular")
        result = {}
        for line in tf.extractfile(member):
            item = json.loads(line)
            seed = int(item["id"].split("/", 1)[0])
            result.setdefault(seed, item["target"])
    required = set(FRESH+CONT)
    if not required <= result.keys(): raise ValueError("missing target binding")
    return result


def wrong_control(seed, target):
    n = r"([0-9.eE+-]+)"
    if family(seed) == "log_radical":
        m = re.fullmatch(rf"{n}\*log\(x0 \+ 1\.1\) \+ {n}\*sqrt\(x1 \+ 1\.2\) \+ {n}", target)
        if not m: raise ValueError(f"bad log target {seed}")
        a,b,c = m.groups()
        return f"{a}*log(x0 + 1.1) + {b}*(x1 + 1.2) + {c}"
    m = re.fullmatch(rf"{n}\*exp\({n}\*x0\*x1\) \+ {n}\*sin\({n}\*x2\)", target)
    if not m: raise ValueError(f"bad exponential target {seed}")
    a,b,c,d = m.groups()
    return f"{a}*(1 + {b}*x0*x1) + {c}*sin({d}*x2)"


def run_score(exe, items, out):
    payload = "".join(f"{seed}\t{expr}\n" for seed,expr in items)
    before_cpu = time.process_time()
    before_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    before_wall = time.monotonic()
    p = subprocess.run([str(exe), "--score"], input=payload, text=True,
                       capture_output=True, check=False)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    cost = {"parent_cpu_s": time.process_time()-before_cpu,
            "child_cpu_s": child.ru_utime+child.ru_stime-before_child.ru_utime-before_child.ru_stime,
            "elapsed_s": time.monotonic()-before_wall}
    if p.returncode: raise RuntimeError(f"independent scorer failed: {p.stderr}")
    result = tsv("seed\ttraining\tinterpolation\twider\toutside\toutside_rows\n" + p.stdout)
    if len(result) != len(items): raise ValueError("scorer row count mismatch")
    for item,row in zip(items,result):
        if int(row["seed"]) != item[0]: raise ValueError("scorer ID mismatch")
    out.write_text(p.stdout)
    return result,cost


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--continuation-archive", type=Path, required=True)
    ap.add_argument("--fresh-archive", type=Path, required=True)
    ap.add_argument("--probe", type=Path, required=True)
    ap.add_argument("--witness", type=Path, required=True)
    ap.add_argument("--diagnose", type=Path, required=True)
    ap.add_argument("--domain-check", type=Path, required=True)
    ap.add_argument("--reuse-diagnostics", action="store_true",
                    help="reuse already independently generated rescore/witness/domain files")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    dspec = importlib.util.spec_from_file_location("pinned_diagnose", args.diagnose)
    diag = importlib.util.module_from_spec(dspec)
    sys.modules[dspec.name] = diag
    dspec.loader.exec_module(diag)
    targets = load_targets(args.continuation_archive)

    # Bind exact selected rows, fit histories, and expected cardinalities.
    selected, histories, fits = {}, {}, {}
    for seed in FRESH+CONT:
        for arm in ARMS:
            base = args.raw / str(seed) / arm
            data = rows(base/"stdout.tsv")
            match = [r for r in data if r.get("arm") == "SdivScale" and r.get("mode") == "fixed"]
            if len(match) != 1: raise ValueError(f"selected row missing/duplicated {seed}/{arm}")
            if int(match[0]["seed"]) != seed: raise ValueError("candidate seed mismatch")
            selected[(seed,arm)] = match[0]
            hist = rows(base/"fit-history.tsv")
            hist = [r for r in hist if r["arm"] == "SdivScale" and r["mode"] == "fixed"]
            if len(hist) != 2: raise ValueError(f"expected exactly two starts {seed}/{arm}: {len(hist)}")
            keys = {(r["generation"],r["rank"]) for r in hist}
            if len(keys) != 2: raise ValueError("duplicate fitted start")
            histories[(seed,arm)] = hist
            fits[(seed,arm)] = (base/"stderr.txt").read_text()

    # Independently score every selected native expression on the pinned rows.
    score_costs = {}
    rescored = {}
    for arm in ARMS:
        items = [(seed,selected[(seed,arm)]["expression"]) for seed in FRESH+CONT]
        score_path=args.output/f"rescore-{arm}.tsv"
        if args.reuse_diagnostics and score_path.is_file():
            result=tsv("seed\ttraining\tinterpolation\twider\toutside\toutside_rows\n"+score_path.read_text())
            cost={"reused":True}
        else: result,cost = run_score(args.probe,items,score_path)
        score_costs[arm] = cost
        for seed,row in zip(FRESH+CONT,result):
            raw = selected[(seed,arm)]
            for name in ("training", "interpolation", "wider"):
                original = float(raw["extrapolation_mse" if name == "wider" else f"{name}_mse"])
                if float(row[name]) != original:
                    raise ValueError(f"independent score differs: {seed}/{arm}/{name}")
            if int(row["outside_rows"]) < 0: raise ValueError("bad outside row count")
            rescored[(seed,arm)] = row
    if any(len({seed for seed in FRESH+CONT}) != 79 for _ in ARMS): raise ValueError("case cardinality")

    # Negative controls are deterministic, wrong-family forms, independently scored.
    controls = [(seed,wrong_control(seed,targets[seed])) for seed in FRESH+CONT]
    control_path=args.output/"negative-controls.tsv"
    if args.reuse_diagnostics and control_path.is_file():
        control_rows=tsv("seed\ttraining\tinterpolation\twider\toutside\toutside_rows\n"+control_path.read_text())
        control_cost={"reused":True}
    else: control_rows, control_cost = run_score(args.probe,controls,control_path)
    control_records = []
    for (seed,expression),row in zip(controls,control_rows):
        control_records.append({"seed":seed,"family":family(seed),"expression":expression,
            "training":float(row["training"]),"interpolation":float(row["interpolation"]),
            "wider":float(row["wider"]),"outside_rows":int(row["outside_rows"])})

    # Interval counterexamples are post-selection diagnostics, not fit inputs.
    witness_input = args.output/"witness-inputs.jsonl"
    with witness_input.open("w") as stream:
        for seed in FRESH+CONT:
            fam = family(seed)
            box = [[.02,2.5]]*2 if fam == "log_radical" else [[-1.44,1.44]]*3
            for arm in ARMS:
                print(json.dumps({"id":f"{seed}/{arm}","target":targets[seed],
                    "expression":selected[(seed,arm)]["expression"],"box":box},allow_nan=False),file=stream)
            print(json.dumps({"id":f"{seed}/wrong","target":targets[seed],
                "expression":wrong_control(seed,targets[seed]),"box":box},allow_nan=False),file=stream)
    witness_path=args.output/"witnesses.jsonl"
    if args.reuse_diagnostics and witness_path.is_file():
        witness_text=witness_path.read_text(); witness_cost={"reused":True}
    else:
        witness_started=time.monotonic(); witness_cpu=time.process_time()
        witness_proc=subprocess.run([sys.executable,str(args.witness),str(witness_input)],text=True,
                                    capture_output=True,check=True)
        witness_text=witness_proc.stdout; witness_path.write_text(witness_text)
        witness_cost={"parent_cpu_s":time.process_time()-witness_cpu,
                      "elapsed_s":time.monotonic()-witness_started}
    witnesses={}
    for line in witness_text.splitlines():
        row=json.loads(line); witnesses[row["id"]]=row
    if len(witnesses)!=79*5: raise ValueError("witness cardinality")

    # Native runtime-domain controls on center/faces; wider interior and zero axes.
    domain_in=args.output/"domain-inputs.tsv"
    with domain_in.open("w") as f:
        for seed in FRESH+CONT:
            for arm in ARMS:
                print(seed,targets[seed],selected[(seed,arm)]["expression"],sep="\t",file=f)
    domain_path=args.output/"domain-check.tsv"
    if args.reuse_diagnostics and domain_path.is_file():
        domain=rows(domain_path); domain_cost={"reused":True}
    else:
        domain_started=time.monotonic(); domain_cpu=time.process_time()
        domain_proc=subprocess.run([str(args.domain_check)],input=domain_in.read_text(),text=True,
                                   capture_output=True,check=True)
        domain_path.write_text(domain_proc.stdout)
        domain_cost={"parent_cpu_s":time.process_time()-domain_cpu,
                     "elapsed_s":time.monotonic()-domain_started}
        domain=tsv(domain_proc.stdout)
    if len(domain)!=316: raise ValueError("domain check count")

    # Family and pooled summaries.
    records={}
    for arm in ARMS:
        records[arm]={}
        for seed in FRESH+CONT:
            row=rescored[(seed,arm)]
            vals=[float(row[k]) for k in ("training","interpolation","wider")]
            records[arm][seed]={"worst":max(vals),"hit":{str(t):all(x<=t for x in vals) for t in THRESHOLDS},
                "values":vals,"expression":selected[(seed,arm)]["expression"]}
    summary={"n_observed":79,"families":{},"pooled":{},"arms":{},"paired":{},
             "baseline_archive_check":{},"starts":{},"domain":{},"controls":control_records,
             "witness":{},"parameter":{},"scoring_cost":score_costs,
             "negative_control_scoring_cost":control_cost,"witness_cost":witness_cost,
             "domain_cost":domain_cost}
    for group_name,seeds in [("pooled",FRESH+CONT),("log_radical",[s for s in FRESH+CONT if family(s)=="log_radical"]),
                             ("exp_product3",[s for s in FRESH+CONT if family(s)=="exp_product3"])]:
        data={}
        for arm in ARMS:
            worst=[records[arm][s]["worst"] for s in seeds]
            data[arm]={"n":len(seeds),"hits":{str(t):sum(records[arm][s]["hit"][str(t)] for s in seeds) for t in THRESHOLDS},
                "median_worst_mse":median(worst),"p90_worst_mse":sorted(worst)[math.ceil(.9*len(worst))-1],
                "median_training_mse":median(records[arm][s]["values"][0] for s in seeds),
                "median_interpolation_mse":median(records[arm][s]["values"][1] for s in seeds),
                "median_wider_mse":median(records[arm][s]["values"][2] for s in seeds),
                "min_worst_mse":min(worst),"max_worst_mse":max(worst)}
        pairs={}
        for arm in ARMS[1:]:
            pairs[arm]={}
            for threshold in THRESHOLDS:
                x=[records[arm][s]["hit"][str(threshold)] for s in seeds]
                y=[records["base"][s]["hit"][str(threshold)] for s in seeds]
                count=pair_counts(x,y); count["exact_two_sided_sign_p"]=exact_sign_p(count["wins"],count["losses"])
                count["win_ids"]=[s for s in seeds if records[arm][s]["hit"][str(threshold)] and not records["base"][s]["hit"][str(threshold)]]
                count["loss_ids"]=[s for s in seeds if records["base"][s]["hit"][str(threshold)] and not records[arm][s]["hit"][str(threshold)]]
                pairs[arm][str(threshold)]=count
            diffs=[records[arm][s]["worst"]-records["base"][s]["worst"] for s in seeds]
            pairs[arm]["worst_split_mse_change"]={"improved":sum(x<0 for x in diffs),
                "worsened":sum(x>0 for x in diffs),"exact_ties":sum(x==0 for x in diffs),
                "worsened_ids":[s for s,diff in zip(seeds,diffs) if diff>0],
                "median_log10_ratio":median(math.log10(max(records[arm][s]["worst"],1e-300)/
                    max(records["base"][s]["worst"],1e-300)) for s in seeds)}
        data["paired_vs_base"]=pairs
        summary["pooled" if group_name=="pooled" else "families"][group_name]=data

    # Winner identity changes and per-start refit changes.
    for arm in ARMS:
        fit_cpu=[]; attempts=[]; jac=[]; solves=[]; stop_all=Counter(); stop_winner=Counter()
        same_winner=[]; same_winner_delta=[]; exact_expression_match=0
        same_start_deltas=[]; same_structure=[]; changed_expression=0
        for seed in FRESH+CONT:
            row=selected[(seed,arm)]; base=selected[(seed,"base")]
            same=(row["generation"],row["rank"])==(base["generation"],base["rank"])
            same_winner.append(same)
            if same: same_winner_delta.append(math.log10(max(float(row["training_mse"]),1e-300)/max(float(base["training_mse"]),1e-300)))
            if row["expression"] != base["expression"]: changed_expression += 1
            def structure(expr):
                tree=ast.parse(expr,mode="eval")
                for node in ast.walk(tree):
                    if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)):
                        node.value="NUM"
                return ast.dump(tree,include_attributes=False)
            same_structure.append(structure(row["expression"])==structure(base["expression"]))
            basefit={(h["generation"],h["rank"]):h for h in histories[(seed,"base")]}
            for h in histories[(seed,arm)]:
                stop_all[h["stop"]]+=1
                attempts.append(int(h["loss_attempts"])); jac.append(int(h["jacobians"]))
                solves.append(int(h["linear_solves"]))
                if h["expression"]==row["expression"]: stop_winner[h["stop"]]+=1
                if arm != "base":
                    old=basefit[(h["generation"],h["rank"])]
                    same_start_deltas.append(float(h["finish_mse"])-float(old["finish_mse"]))
            stderr=fits[(seed,arm)]
            m=re.search(r"refit_cpu_s=([0-9.eE+-]+)",stderr)
            if not m: raise ValueError(f"missing process CPU record {seed}/{arm}")
            fit_cpu.append(float(m.group(1)))
        summary["arms"][arm]={"winner_generation_rank_changed_from_base":sum(not x for x in same_winner),
            "winner_identity_same_as_base":sum(same_winner),"median_log10_training_ratio_when_same_winner":median_or_none(same_winner_delta),
            "exact_expression_changed_from_base":changed_expression,
            "same_operator_structure_as_base":sum(same_structure),
            "same_start_finish_mse_deltas_vs_base":({"improved":sum(x<0 for x in same_start_deltas),
                "worsened":sum(x>0 for x in same_start_deltas),"exact_ties":sum(x==0 for x in same_start_deltas),
                "median_log10_ratio":median(math.log10(max(float(histories[(seed,arm)][i]["finish_mse"]),1e-300)/
                    max(float(next(h for h in histories[(seed,"base")] if (h["generation"],h["rank"]) ==
                    (histories[(seed,arm)][i]["generation"],histories[(seed,arm)][i]["rank"]))["finish_mse"]),1e-300))
                    for seed in FRESH+CONT for i in range(2))} if arm!="base" else None),
            "refit_process_cpu_sum_s":sum(fit_cpu),"refit_process_cpu_median_s":median(fit_cpu),
            "loss_attempts_sum_all_starts":sum(attempts),"jacobians_sum_all_starts":sum(jac),
            "linear_solves_sum_all_starts":sum(solves),
            "fit_stop_by_start":dict(stop_all),"fit_stop_for_selected_expression":dict(stop_winner)}
    summary["paired"]["both_vs_base_refit_process_cpu_ratio"]=(summary["arms"]["both"]["refit_process_cpu_sum_s"]/
        summary["arms"]["base"]["refit_process_cpu_sum_s"])
    summary["family_costs"]={}
    for fam in ("log_radical","exp_product3"):
        summary["family_costs"][fam]={}
        for arm in ARMS:
            seeds=[s for s in FRESH+CONT if family(s)==fam]
            process_cpu=[]; attempts=[]; jac=[]; solves=[]; stop=Counter(); nodes=[]; depths=[]
            for seed in seeds:
                m=re.search(r"refit_cpu_s=([0-9.eE+-]+)",fits[(seed,arm)])
                if not m: raise ValueError(f"missing process CPU {seed}/{arm}")
                process_cpu.append(float(m.group(1)))
                rr=selected[(seed,arm)]; nodes.append(int(rr["nodes"])); depths.append(int(rr["depth"]))
                for h in histories[(seed,arm)]:
                    attempts.append(int(h["loss_attempts"])); jac.append(int(h["jacobians"])); solves.append(int(h["linear_solves"])); stop[h["stop"]]+=1
            hit24=sum(records[arm][s]["hit"]["1e-24"] for s in seeds)
            summary["family_costs"][fam][arm]={"n":len(seeds),"refit_process_cpu_sum_s":sum(process_cpu),
                "refit_process_cpu_median_s":median(process_cpu),"loss_attempts":sum(attempts),
                "jacobians":sum(jac),"linear_solves":sum(solves),"stops_all_starts":dict(stop),
                "median_nodes":median(nodes),"median_depth":median(depths),
                "joint_1e-24_hits":hit24,"joint_1e-24_hits_per_refit_cpu_second":hit24/sum(process_cpu)}
    summary["score_contract"]={"selected_expressions":316,"train_rows_per_score":128,
        "interpolation_rows_per_score":256,"wider_rows_per_score":256,
        "wider_score_recomputed_by_unchanged_probe":True}

    # Compare base to the previously archived full fixed primary and bind its two starts.
    archive_checks=[]; start_checks=[]
    with tarfile.open(args.continuation_archive,"r:gz") as cont_tf, tarfile.open(args.fresh_archive,"r:gz") as fresh_tf:
        cont_names=set(cont_tf.getnames()); fresh_names=set(fresh_tf.getnames())
        for seed in FRESH+CONT:
            sid=str(seed)
            if seed in FRESH:
                tf=fresh_tf; names=fresh_names
                prefix=f"fresh-confirmation/work/{sid}/refit-full/fixed/"
                # The paused ID's original full fixed output is retained only in continuation.
                if seed==2026129527:
                    tf=cont_tf; names=cont_names; prefix=f"./work/{sid}/refit-full/fixed/"
            else:
                tf=cont_tf; names=cont_names; prefix=f"./work/{sid}/refit-full/fixed/"
            name=prefix+"stdout.tsv"
            if name not in names: raise ValueError(f"missing archived fixed primary {seed}")
            oldstdout=tsv(tf.extractfile(name).read().decode())
            name=prefix+"fit-history.tsv"
            if name not in names: raise ValueError(f"missing archived fit history {seed}")
            oldhist=tsv(tf.extractfile(name).read().decode())
            old=[x for x in oldstdout if x.get("arm")=="SdivScale" and x.get("mode")=="fixed"]
            cur=selected[(seed,"base")]
            if len(old)!=1 or old[0]["expression"]!=cur["expression"]:
                raise ValueError(f"base winner changed from archive {seed}")
            archive_checks.append({"seed":seed,"status":"exact_expression_match"})
            oldstarts=[x for x in oldhist if x.get("arm")=="SdivScale" and x.get("mode")=="fixed"]
            newstarts=histories[(seed,"base")]
            if len(oldstarts)!=len(newstarts) or any((a["generation"],a["rank"],float(a["start_mse"]),float(a["finish_mse"]),a["expression"]) !=
                (b["generation"],b["rank"],float(b["start_mse"]),float(b["finish_mse"]),b["expression"]) for a,b in zip(oldstarts,newstarts)):
                raise ValueError(f"baseline start/fit binding differs from archived start records {seed}")
            start_checks.append(seed)
    summary["baseline_archive_check"]={"rows":archive_checks,"exact_start_fit_rows":len(start_checks),
        "starts_checked":start_checks,"note":"baseline winner plus both start/fit records compared to retained fixed-primary archive rows"}

    # Per-candidate interval witness counts and strict parameter recognizer summary.
    witness_counts={arm:Counter(witnesses[f"{s}/{arm}"]["status"] for s in FRESH+CONT) for arm in ARMS}
    summary["witness"]={arm:dict(v) for arm,v in witness_counts.items()}
    for fam in ("log_radical","exp_product3"):
        summary["parameter"][fam]={}
        for arm in ARMS:
            records2=[]
            param_errors=defaultdict(list)
            for seed in FRESH+CONT:
                if family(seed)!=fam: continue
                row=selected[(seed,arm)]
                rec={"id":str(seed),"seed":str(seed),"expression":row["expression"],"target":targets[seed],
                    "training_mse":row["training_mse"],"interpolation_mse":row["interpolation_mse"],
                    "wider_mse":row["extrapolation_mse"],"outside_mse":row["extrapolation_mse"]}
                diagrec=diag.analyze(rec,witnesses[f"{seed}/{arm}"]["status"])
                if diagrec["form"]=="family_with_free_bias":
                    records2.append(diagrec)
                    cand=diag.shape(rec["expression"],fam); target=diag.shape(rec["target"],fam)
                    for key in target: param_errors[key].append(float(abs(cand[key]-target[key])))
            summary["parameter"][fam][arm]={"classifiable":len(records2),
                "max_parameter_error_min_median_max":[min(x["max_abs_error"] for x in records2),
                    median(x["max_abs_error"] for x in records2),max(x["max_abs_error"] for x in records2)] if records2 else [],
                "bias_min_median_max":[min(x["bias"] for x in records2),median(x["bias"] for x in records2),max(x["bias"] for x in records2)] if records2 else [],
                "largest_error_parameter":dict(Counter(x["max_error_parameter"] for x in records2)),
                "absolute_error_by_parameter":{k:{"min":min(v),"median":median(v),"max":max(v)}
                    for k,v in param_errors.items() if v}}
    # domain-check rows retain input order: seed-major, then frozen arm order.
    domain_by_arm={arm:[] for arm in ARMS}
    domain_ids={arm:[] for arm in ARMS}
    for i,r in enumerate(domain):
        arm=ARMS[i%4]
        if r["valid"]!="1": domain_ids[arm].append(int(r["seed"]))
        domain_by_arm[arm].append(r)
    sampled_nonfinite={arm:[] for arm in ARMS}
    for arm in ARMS:
        for seed in FRESH+CONT:
            if not all(math.isfinite(x) for x in records[arm][seed]["values"]): sampled_nonfinite[arm].append(seed)
    baseline_invalid=set(domain_ids["base"])
    summary["domain"]={"checked_candidates":len(domain),"invalid_by_arm":{a:{"count":len(domain_ids[a]),"ids":domain_ids[a]} for a in ARMS},
        "new_invalid_ids_vs_base":{a:sorted(set(domain_ids[a])-baseline_invalid) for a in ARMS},
        "sampled_nonfinite_ids_by_arm":sampled_nonfinite,
        "point_counts":dict(Counter(r["checked"] for r in domain))}
    summary["negative_controls"]={fam:{"n":sum(x["family"]==fam for x in control_records),
        "hits_1e-4_train_and_interpolation":sum(x["family"]==fam and max(x["training"],x["interpolation"])<=1e-4 for x in control_records),
        "hits_1e-6_train_and_interpolation":sum(x["family"]==fam and max(x["training"],x["interpolation"])<=1e-6 for x in control_records),
        "hits_1e-4_all_three":sum(x["family"]==fam and max(x["training"],x["interpolation"],x["wider"])<=1e-4 for x in control_records),
        "hits_1e-6_all_three":sum(x["family"]==fam and max(x["training"],x["interpolation"],x["wider"])<=1e-6 for x in control_records),
        "median_training_mse":median(x["training"] for x in control_records if x["family"]==fam),
        "median_interpolation_mse":median(x["interpolation"] for x in control_records if x["family"]==fam),
        "median_wider_mse":median(x["wider"] for x in control_records if x["family"]==fam),
        "median_worst_split":median(max(x["training"],x["interpolation"],x["wider"]) for x in control_records if x["family"]==fam),
        "witness":dict(Counter(witnesses[f"{s}/wrong"]["status"] for s in FRESH+CONT if family(s)==fam))}
        for fam in ("log_radical","exp_product3")}
    (args.output/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
