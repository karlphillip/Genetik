#!/usr/bin/env python3
"""Validate and summarize the paired B/P/Q/R synthetic refit screen."""
import csv
import math
import pathlib
import random
import statistics
import sys
from collections import defaultdict
from polynomial_identity import parse_polynomial, classify

THRESHOLDS = (1e-4, 1e-6, 1e-12)
ARMS = "BPQR"
POLY_WORKLOADS = {"poly2", "poly3_sparse", "poly3_correlated", "sparsepoly8",
                  "poly5_sparse", "poly3_cubic", "poly5_interactions"}
CUBIC_WORKLOADS = {"poly3_cubic"}


def num(row, name):
    return float(row[name])


def joint(row, prefix, threshold):
    return num(row, prefix + "train_mse") <= threshold and num(row, "interpolation_mse") <= threshold


def mcnemar(wins, losses):
    n = wins + losses
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / (2 ** n))


def bootstrap_ci(by, pairs, a, b, threshold, iterations=40000):
    groups = defaultdict(list)
    for w,d in pairs:
        x=by[(w,d,a)]; y=by[(w,d,b)]
        xr=num(x,"selected_train_mse")<=threshold and num(x,"interpolation_mse")<=threshold
        yr=num(y,"selected_train_mse")<=threshold and num(y,"interpolation_mse")<=threshold
        groups[w].append(int(xr)-int(yr))
    rng=random.Random(20261223); draws=[]
    for _ in range(iterations):
        draws.append(sum(sum(vals[rng.randrange(len(vals))] for __ in vals) for vals in groups.values())/sum(map(len,groups.values())))
    draws.sort(); return draws[int(.025*iterations)],draws[int(.975*iterations)]


def main(path):
    path = pathlib.Path(path)
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    by = {}
    for r in rows:
        k = (r["workload"], r["dataset_seed"], r["arm"])
        if k in by:
            raise ValueError(f"duplicate identity {k}")
        by[k] = r
    datasets = sorted({(w, d) for w, d, _ in by})
    if len(rows) != 280 or len(datasets) != 70:
        raise ValueError(f"expected 280 rows and 70 paired datasets, got {len(rows)} / {len(datasets)}")
    for w, d in datasets:
        if {a for ww, dd, a in by if ww == w and dd == d} != set(ARMS):
            raise ValueError(f"incomplete pair {(w,d)}")
        seeds = {by[w,d,a]["search_seed"] for a in ARMS}
        targets = {by[w,d,a]["target_equation"] for a in ARMS}
        if len(seeds) != 1 or len(targets) != 1:
            raise ValueError(f"paired input mismatch {(w,d)}")
    for w in {x[0] for x in datasets}:
        if sum(ww == w for ww, _ in datasets) != 5:
            raise ValueError(f"not five datasets for {w}")

    paired_path = path.with_name("paired_recovery.tsv")
    with paired_path.open("w", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n")
        out.writerow(["scope","arm_a","arm_b","threshold","n","recover_a","recover_b","wins_a","losses_a","ties","exact_two_sided_mcnemar_p","risk_difference","stratified_paired_bootstrap_95_low","stratified_paired_bootstrap_95_high"])
        for scope in ["ALL"] + sorted({w for w,_ in datasets}):
            group = [k for k in datasets if scope == "ALL" or k[0] == scope]
            for threshold in THRESHOLDS:
                for a,b in [("Q","B"),("Q","R"),("P","B"),("R","B"),("Q","P")]:
                    av=[]; bv=[]
                    for w,d in group:
                        ra=by[w,d,a]; rb=by[w,d,b]
                        av.append(num(ra,"selected_train_mse")<=threshold and num(ra,"interpolation_mse")<=threshold)
                        bv.append(num(rb,"selected_train_mse")<=threshold and num(rb,"interpolation_mse")<=threshold)
                    wins=sum(x and not y for x,y in zip(av,bv)); losses=sum(y and not x for x,y in zip(av,bv))
                    out.writerow([scope,a,b,threshold,len(group),sum(av),sum(bv),wins,losses,len(group)-wins-losses,
                                  f"{mcnemar(wins,losses):.12g}",f"{(sum(av)-sum(bv))/len(group):.8g}",
                                  *(bootstrap_ci(by,group,a,b,threshold) if scope=="ALL" else ("", ""))])

    identities=[]
    for r in rows:
        target=parse_polynomial(r["target_equation"],8)
        if r["workload"] in POLY_WORKLOADS:
            if target is None: raise ValueError(f"expected polynomial target {r['workload']}")
            for name,text in [("generation0",r["generation0_best_expression"]),
                              ("evolution_incumbent",r["evolution_incumbent_expression"]),
                              ("baseline_final",r["baseline_final_expression"]),
                              ("proposal",r["proposal_expression"]),
                              ("refitted",r["refitted_expression"]),
                              ("selected_final",r["selected_expression"])]:
                candidate=parse_polynomial(text,8) if text else None
                identities.append([r["workload"],r["dataset_seed"],r["arm"],name,
                                   "cubic" if r["workload"] in CUBIC_WORKLOADS else "quadratic",
                                   classify(target,candidate),len(target),len(candidate) if candidate is not None else ""])
    identpath=path.with_name("symbolic_dispositions.tsv")
    with identpath.open("w",newline="") as f:
        out=csv.writer(f,delimiter="\t",lineterminator="\n")
        out.writerow(["workload","dataset_seed","arm","stage","target_degree_family","disposition","target_terms","candidate_terms"])
        out.writerows(identities)

    metric_path = path.with_name("per_workload_summary.tsv")
    with metric_path.open("w", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n")
        out.writerow(["workload", "arm", "n", "joint_1e-4", "joint_1e-6", "joint_1e-12",
                      "median_process_cpu_s", "median_selected_train_mse", "median_interpolation_mse",
                      "median_wider_domain_mse", "median_selected_nodes", "median_selected_depth"])
        for workload in sorted({w for w, _ in datasets}):
            for arm in ARMS:
                group = [by[workload, d, arm] for w, d in datasets if w == workload]
                metrics = [sum(joint(r, "selected_", t) for r in group) for t in THRESHOLDS]
                out.writerow([workload, arm, len(group), *metrics,
                              statistics.median(num(r, "process_cpu_s") for r in group),
                              statistics.median(num(r, "selected_train_mse") for r in group),
                              statistics.median(num(r, "interpolation_mse") for r in group),
                              statistics.median(num(r, "wider_domain_mse") for r in group),
                              statistics.median(int(r["selected_nodes"]) for r in group),
                              statistics.median(int(r["selected_depth"]) for r in group)])

    print("rows",len(rows),"paired datasets",len(datasets))
    print("overall recovery counts (joint training + interpolation)")
    for t in THRESHOLDS:
        print(f" threshold={t:g}", {a:sum(num(by[w,d,a],"selected_train_mse")<=t and num(by[w,d,a],"interpolation_mse")<=t for w,d in datasets) for a in ARMS})
    print("per-workload counts at 1e-4, 1e-6, 1e-12 (B/P/Q/R)")
    for w in sorted({x[0] for x in datasets}):
        group=[(w,d) for ww,d in datasets if ww==w]
        print(w,*["/".join(str(sum(num(by[ww,d,a],"selected_train_mse")<=t and num(by[ww,d,a],"interpolation_mse")<=t for ww,d in group)) for a in ARMS) for t in THRESHOLDS])
    print("overall median CPU/complexity/refinement (B/P/Q/R)")
    for a in ARMS:
        g=[by[w,d,a] for w,d in datasets]
        print(a,"cpu",statistics.median(num(r,"process_cpu_s") for r in g),"max",max(num(r,"process_cpu_s") for r in g),
              ">10",sum(num(r,"process_cpu_s")>10 for r in g),"nodes",statistics.median(int(r["selected_nodes"]) for r in g),
              "refine",statistics.median(int(r["final_refinement_loss_attempts"]) for r in g),
              "loss max",max(int(r["total_loss_attempts"]) for r in g))
    for comp in ("B","R"):
        av=[num(by[w,d,"Q"],"selected_train_mse")<=1e-12 and num(by[w,d,"Q"],"interpolation_mse")<=1e-12 for w,d in datasets]
        bv=[num(by[w,d,comp],"selected_train_mse")<=1e-12 and num(by[w,d,comp],"interpolation_mse")<=1e-12 for w,d in datasets]
        wins=sum(x and not y for x,y in zip(av,bv)); losses=sum(y and not x for x,y in zip(av,bv))
        ci=bootstrap_ci(by,datasets,"Q",comp,1e-12)
        print("Q vs",comp,"1e-12 exact McNemar",wins,losses,mcnemar(wins,losses),"stratified paired bootstrap risk CI",ci)
    poly=[r for r in identities if r[3] in ("baseline_final","proposal","refitted","selected_final")]
    for arm in ARMS:
        stages=[r for r in poly if r[2]==arm]
        print("exact polynomial dispositions",arm,{stage:sum(x[3]==stage and x[5]=="proved_exact_real_polynomial_equality" for x in stages) for stage in ("generation0","evolution_incumbent","baseline_final","proposal","refitted","selected_final")})
    both_success=[(w,d) for w,d in datasets if by[w,d,"P"]["proposal_status"]=="success" and by[w,d,"Q"]["proposal_status"]=="success"]
    p_only=sum(by[w,d,"P"]["proposal_status"]=="success" and by[w,d,"Q"]["proposal_status"]!="success" for w,d in datasets)
    q_only=sum(by[w,d,"Q"]["proposal_status"]=="success" and by[w,d,"P"]["proposal_status"]!="success" for w,d in datasets)
    print("support matching P/Q proposals",sum(by[w,d,"P"]["proposal_expression"]==by[w,d,"Q"]["proposal_expression"] for w,d in both_success),"/",len(both_success),"both succeed; P-only",p_only,"Q-only",q_only)
    print("Q per-family guardrails at 1e-4")
    guard=True
    for w in sorted({x[0] for x in datasets}):
        group=[(w,d) for ww,d in datasets if ww==w]
        b=sum(num(by[ww,d,"B"],"selected_train_mse")<=1e-4 and num(by[ww,d,"B"],"interpolation_mse")<=1e-4 for ww,d in group)
        q=sum(num(by[ww,d,"Q"],"selected_train_mse")<=1e-4 and num(by[ww,d,"Q"],"interpolation_mse")<=1e-4 for ww,d in group)
        guard &= q>=b
        print(w,"B",b,"Q",q,"pass",q>=b)
    polyexact={a:sum(r[2]==a and r[5]=="proved_exact_real_polynomial_equality" and r[3]=="selected_final" for r in identities) for a in ARMS}
    strict={a:sum(num(by[w,d,a],"selected_train_mse")<=1e-12 and num(by[w,d,a],"interpolation_mse")<=1e-12 for w,d in datasets) for a in ARMS}
    print("polynomial exact",polyexact,"strict joint1e-12",strict,"family_guard",guard)
    floor=1e-12
    node_ratio=statistics.median(int(by[w,d,"Q"]["selected_nodes"]) for w,d in datasets)/max(1,statistics.median(int(by[w,d,"B"]["selected_nodes"]) for w,d in datasets))
    print("global median node ratio Q/B",node_ratio)
    for w in sorted({x[0] for x in datasets}):
        group=[(w,d) for ww,d in datasets if ww==w]
        med=lambda a,k:statistics.median(max(num(by[ww,d,a],k),floor) for ww,d in group)
        print("median ratios Q/B",w,"interp",med("Q","interpolation_mse")/med("B","interpolation_mse"),
              "wider",med("Q","wider_domain_mse")/med("B","wider_domain_mse"),
              "nodes",statistics.median(int(by[ww,d,"Q"]["selected_nodes"]) for ww,d in group)/max(1,statistics.median(int(by[ww,d,"B"]["selected_nodes"]) for ww,d in group)))
    print("wrote",paired_path,identpath,metric_path)

if __name__ == "__main__":
    main(sys.argv[1])
