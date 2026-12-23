#!/usr/bin/env python3
"""Frozen analysis for the quadratic-refit confirmation."""
from collections import Counter
import csv
import importlib.util
import math
import random
import statistics
import sys
from pathlib import Path

DIMS={"poly2":2,"lograd2":2,"poly3_sparse":3,"poly3_correlated":3,"nested3":3,
      "exp_product3":3,"rational3":3,"trig3":3,"feynman5":5,"sparsepoly8":8,
      "outclass3":3,"poly5_sparse":5,"poly3_cubic":3,"poly5_interactions":5}
QUADRATIC={"poly2","poly3_sparse","poly3_correlated","sparsepoly8","poly5_sparse","poly5_interactions"}
POLYNOMIAL=QUADRATIC|{"poly3_cubic"}
ARMS="BPQR"
THRESHOLDS=(1e-4,1e-6,1e-12)

def read(path):
    with path.open(newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
def write(path,header,rows):
    with path.open("w",newline="") as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n");w.writerow(header);w.writerows(rows)
def quantile(values,p):
    x=sorted(values)
    if not x:return float("nan")
    z=(len(x)-1)*p;lo=math.floor(z);hi=math.ceil(z)
    return x[lo]+(x[hi]-x[lo])*(z-lo)
def fmt(x):
    return "NA" if not math.isfinite(float(x)) else f"{float(x):.12g}"
def exact_binomial_two_sided(wins,losses):
    n=wins+losses
    if n==0:return 1.0
    k=min(wins,losses)
    return min(1.0,2.0*sum(math.comb(n,i) for i in range(k+1))/(2.0**n))
def holm_two(p1,p2):
    vals=sorted([(p1,0),(p2,1)])
    out=[0.0,0.0];prev=0.0
    for rank,(p,idx) in enumerate(vals):
        value=min(1.0,(2-rank)*p)
        prev=max(prev,value);out[idx]=prev
    return out
def boot_net(pairs, workloads, a, b, predicate, reps=20000, seed=441923):
    """Equal-weight workload-stratified paired bootstrap, reported as recovery-count difference."""
    blocks={w:[int(predicate(pairs[(w,ds)][a]))-int(predicate(pairs[(w,ds)][b]))
               for ww,ds in pairs if ww==w] for w in workloads}
    rng=random.Random(seed); out=[]
    for _ in range(reps):
        total=0
        for w in workloads:
            block=blocks[w]; n=len(block)
            for _j in range(n): total += block[rng.randrange(n)]
        out.append(total)
    return quantile(out,.025),quantile(out,.975)
def mcnemar(pairs,workloads,a,b,predicate):
    wins=losses=ties=sa=sb=0
    for w in workloads:
        for (ww,_),p in pairs.items():
            if ww!=w:continue
            av,bv=predicate(p[a]),predicate(p[b]);sa+=av;sb+=bv
            if av and not bv:wins+=1
            elif bv and not av:losses+=1
            else:ties+=1
    return wins,losses,ties,sa,sb,exact_binomial_two_sided(wins,losses)
def pct(v):return f"{100*v:.1f}%"

def main(root):
    root=Path(root)
    raw=read(root/"results/confirmation_runs.tsv")
    sr=read(root/"results/independent_score_replay.tsv")
    with (root/"results/fresh_one_solve_ablation.tsv").open(newline="") as f:
        one=list(csv.reader(f,delimiter="\t"))
    spec=importlib.util.spec_from_file_location("poly",root/"source/polynomial_refit_audit_20261223/polynomial_identity.py")
    poly=importlib.util.module_from_spec(spec);spec.loader.exec_module(poly)
    byindex={int(x["schedule_index"]):x for x in raw}
    score={}
    for x in sr:
        score.setdefault((x["schedule_index"],x["arm"]),{})[x["model"]]=x
    pairs={}
    for x in raw:pairs.setdefault((x["workload"],x["dataset_seed"]),{})[x["arm"]]=x
    require=len(raw)==1120 and len(pairs)==280 and all(set(p)==set(ARMS) for p in pairs.values())
    if not require:raise ValueError("primary matrix incomplete")

    def polyclass(workload,target_text,candidate_text):
        if workload not in POLYNOMIAL:return "not_applicable_nonpolynomial"
        d=DIMS[workload];target=poly.parse_polynomial(target_text,d);candidate=poly.parse_polynomial(candidate_text,d)
        if target is None:return "unresolved_target"
        if candidate is None:return "unresolved_expression"
        if target==candidate:return "proved_exact_real_polynomial_equality"
        ts,cs=set(target),set(candidate)
        if ts==cs:return "correct_polynomial_support_coefficient_difference"
        if ts.issubset(cs):return "target_support_plus_extra_terms"
        if cs.issubset(ts):return "target_support_missing_terms"
        return "different_polynomial_support"

    # Stage dispositions are mathematical real-polynomial checks, not binary64 equivalence.
    stage_rows=[]
    stages=("raw_initial","prepared_initial","generation0_best","evolution_incumbent",
            "baseline_final","quadratic_proposal","post_search_refit","selected")
    stage_values=Counter()
    for x in raw:
        w=x["workload"]; target=x["target_equation"]
        raw_items=[q.strip() for q in x["raw_initial_expressions"].split(" || ") if q.strip()]
        prep_items=[q.strip() for q in x["prepared_initial_expressions"].split(" || ") if q.strip()]
        candidates={
          "raw_initial":raw_items,"prepared_initial":prep_items,
          "generation0_best":[x["generation0_best_expression"]] if x["generation0_best_expression"] else [],
          "evolution_incumbent":[x["evolution_incumbent_expression"]] if x["evolution_incumbent_expression"] else [],
          "baseline_final":[x["baseline_final_expression"]] if x["baseline_final_expression"] else [],
          "quadratic_proposal":[x["proposal_expression"]] if x["proposal_expression"] else [],
          "post_search_refit":[x["refitted_expression"]] if x["refitted_expression"] else [],
          "selected":[x["selected_expression"]] if x["selected_expression"] else [],
        }
        dispositions={}
        for stage in stages:
            vals=[polyclass(w,target,c) for c in candidates[stage]]
            # A stage has any exact or same-support representation in its retained visible candidates.
            dispositions[stage+"_exact"]="proved_exact_real_polynomial_equality" if "proved_exact_real_polynomial_equality" in vals else "none"
            dispositions[stage+"_support"]="correct_polynomial_support_coefficient_difference" if "correct_polynomial_support_coefficient_difference" in vals else "none"
            if w in POLYNOMIAL:
                stage_values[(stage,"exact")] += dispositions[stage+"_exact"]!="none"
                stage_values[(stage,"support")] += dispositions[stage+"_support"]!="none"
        first_exact=next((s for s in stages if dispositions[s+"_exact"]!="none"),"not_observed")
        first_support=next((s for s in stages if dispositions[s+"_support"]!="none"),"not_observed")
        stage_rows.append([x["schedule_index"],w,x["arm"],x["dataset_seed"],x["search_seed"],first_exact,first_support,
                           *[dispositions[s+"_exact"] for s in stages],*[dispositions[s+"_support"] for s in stages]])
    write(root/"results/exact_stage_dispositions.tsv",
          ["schedule_index","workload","arm","dataset_seed","search_seed","first_exact_stage","first_correct_support_stage"]+
          [s+"_exact" for s in stages]+[s+"_support" for s in stages],stage_rows)

    # Target expression structural eligibility under the configured tree bounds.
    import ast
    def tree_size_depth(node):
        if isinstance(node,(ast.Constant,ast.Name)):return 1,1
        if isinstance(node,ast.UnaryOp):
            n,d=tree_size_depth(node.operand);return n,d
        if isinstance(node,ast.BinOp):
            a,da=tree_size_depth(node.left);b,db=tree_size_depth(node.right);return 1+a+b,1+max(da,db)
        return 10**9,10**9
    targets={}
    for (w,ds),p in pairs.items():
        t=p["B"]["target_equation"]
        try:size,depth=tree_size_depth(ast.parse(t,mode="eval").body)
        except Exception:size,depth=10**9,10**9
        targets[(w,ds)]=(size,depth,t)
    poly_targets=[(k,v) for k,v in targets.items() if k[0] in POLYNOMIAL]
    outside=[(k,v) for k,v in poly_targets if v[0]>31 or v[1]>6]

    # Validate independent score replay against driver-selected metrics.
    replay_mismatches=[]
    selected_by_index={}
    for (idx,arm),models in score.items():
        if "selected" not in models:continue
        z=models["selected"];x=byindex[int(idx)]
        for a,b,field in ((float(z["train_mse"]),float(x["selected_train_mse"]),"train"),
                          (float(z["interp_mse"]),float(x["interpolation_mse"]),"interp"),
                          (float(z["wider_mse"]),float(x["wider_domain_mse"]),"wider")):
            if math.isfinite(a)!=math.isfinite(b) or (math.isfinite(a) and not math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-14)):
                replay_mismatches.append((idx,arm,field,a,b))
        selected_by_index[int(idx)]=z
    if replay_mismatches:raise ValueError(f"independent score replay mismatch: {replay_mismatches[:5]}")

    # Primary exact classification.
    exact_rows=[]
    for x in raw:
        cls=polyclass(x["workload"],x["target_equation"],x["selected_expression"])
        if x["workload"] in POLYNOMIAL:
            exact_rows.append([x["schedule_index"],x["workload"],x["dataset_seed"],x["arm"],cls,
                               x["selected_nodes"],x["selected_train_mse"],x["interpolation_mse"],x["wider_domain_mse"]])
    write(root/"results/polynomial_dispositions.tsv",
          ["schedule_index","workload","dataset_seed","arm","disposition","nodes","train_mse","interpolation_mse","wider_domain_mse"],exact_rows)

    # Per workload/per arm outcomes.
    summary=[]; worklist=sorted(DIMS)
    for w in worklist:
        block=[x for x in raw if x["workload"]==w]
        for arm in ARMS:
            q=[x for x in block if x["arm"]==arm]
            selected=[selected_by_index[int(x["schedule_index"])] for x in q]
            exact=[polyclass(w,x["target_equation"],x["selected_expression"])=="proved_exact_real_polynomial_equality" for x in q]
            vals=[float(x["selected_train_mse"]) for x in q]
            interp=[float(x["interpolation_mse"]) for x in q]
            wider=[float(x["wider_domain_mse"]) for x in q]
            nmse_t=[float(z["train_nmse"]) for z in selected]
            nmse_i=[float(z["interp_nmse"]) for z in selected]
            nmse_w=[float(z["wider_nmse"]) for z in selected]
            joint=lambda t:sum(float(x["selected_train_mse"])<=t and float(x["interpolation_mse"])<=t for x in q)
            summary.append([w,arm,len(q),*[joint(t) for t in THRESHOLDS],
                sum(exact) if w in POLYNOMIAL else "NA",
                sum(polyclass(w,x["target_equation"],x["selected_expression"])=="correct_polynomial_support_coefficient_difference" for x in q) if w in POLYNOMIAL else "NA",
                fmt(statistics.median(vals)),fmt(statistics.median(interp)),fmt(statistics.median(wider)),
                fmt(statistics.median(nmse_t)),fmt(statistics.median(nmse_i)),fmt(statistics.median(nmse_w)),
                fmt(statistics.median(float(x["process_cpu_s"]) for x in q)),fmt(sum(float(x["process_cpu_s"]) for x in q)),
                fmt(statistics.median(float(x["selected_nodes"]) for x in q)),fmt(statistics.median(float(x["selected_depth"]) for x in q)),
                fmt(statistics.median(float(x["candidate_evaluations"]) for x in q)),
                fmt(statistics.median(float(x["unique_structures_observed"]) for x in q)),
                sum(x["selection"]=="refit" for x in q),
                sum(x["initializer_status"]=="resource_limit" for x in q),
                sum(x["initializer_status"].startswith("released=") for x in q),
                sum(x["proposal_status"]=="success" for x in q),
                sum(x["proposal_status"]=="resource_limit" for x in q),
                sum(x["refit_status"]=="success" for x in q),
                sum(x["refit_status"]=="coefficient_bound" for x in q),
                fmt(statistics.median(float(x["initializer_cpu_s"] or 0) for x in q)),
                fmt(statistics.median(float(x["proposal_cpu_s"] or 0) for x in q)),
                fmt(statistics.median(float(x["support_refit_cpu_s"] or 0) for x in q)),
                fmt(statistics.median(float(x["final_refinement_cpu_s"] or 0) for x in q)),
                fmt(statistics.median(float(x["supervisor_elapsed_s"]) for x in q)),
                sum(int(selected_by_index[int(x["schedule_index"])]["interp_invalid"])>0 for x in q),
                sum(int(selected_by_index[int(x["schedule_index"])]["wider_invalid"])>0 for x in q)])
    write(root/"results/per_workload_summary.tsv",
          ["workload","arm","n","joint_1e-4","joint_1e-6","joint_1e-12","exact_polynomial","same_support_coeff_diff",
           "median_train_mse","median_interp_mse","median_wider_mse","median_train_nmse","median_interp_nmse","median_wider_nmse",
           "median_cpu_s","total_cpu_s","median_nodes","median_depth","median_candidate_evals","median_unique_structures",
           "accepted_refits","provider_resource_limit","compound_provider_status","proposal_success","proposal_resource_limit",
           "support_refit_success","support_refit_coefficient_bound","median_initializer_cpu_s","median_proposal_cpu_s",
           "median_support_refit_cpu_s","median_final_refinement_cpu_s","median_supervisor_elapsed_s","invalid_interp","invalid_wider"],summary)

    # Aggregate counts and paired results.
    agg=[]
    for arm in ARMS:
        q=[x for x in raw if x["arm"]==arm]
        j=lambda t:sum(float(x["selected_train_mse"])<=t and float(x["interpolation_mse"])<=t for x in q)
        ex=sum(polyclass(x["workload"],x["target_equation"],x["selected_expression"])=="proved_exact_real_polynomial_equality" for x in q if x["workload"] in POLYNOMIAL)
        support=sum(polyclass(x["workload"],x["target_equation"],x["selected_expression"])=="correct_polynomial_support_coefficient_difference" for x in q if x["workload"] in POLYNOMIAL)
        agg.append([arm,len(q),j(1e-4),j(1e-6),j(1e-12),ex,support,
                    fmt(sum(float(x["process_cpu_s"]) for x in q)),fmt(statistics.median(float(x["process_cpu_s"]) for x in q)),
                    fmt(statistics.median(float(x["selected_nodes"]) for x in q)),
                    sum(x["selection"]=="refit" for x in q),
                    fmt(statistics.median(float(x["initializer_cpu_s"] or 0) for x in q)),
                    fmt(statistics.median(float(x["final_refinement_cpu_s"] or 0) for x in q)),
                    sum(x["initializer_status"]=="resource_limit" for x in q),
                    sum(x["initializer_status"].startswith("released=") for x in q),
                    sum(x["proposal_status"]=="success" for x in q),
                    sum(x["proposal_status"]=="resource_limit" for x in q),
                    sum(x["refit_status"]=="success" for x in q),
                    sum(x["refit_status"]=="coefficient_bound" for x in q),
                    fmt(statistics.median(float(x["proposal_cpu_s"] or 0) for x in q)),
                    fmt(statistics.median(float(x["support_refit_cpu_s"] or 0) for x in q)),
                    fmt(statistics.median(float(x["public_search_cpu_s"] or 0) for x in q)),
                    fmt(statistics.median(float(x["supervisor_elapsed_s"]) for x in q)),
                    fmt(sum(float(x["elapsed_s"]) for x in q)),
                    fmt(statistics.median(float(x["elapsed_s"]) for x in q)),
                    fmt(sum(int(x["total_loss_attempts"]) for x in q)),
                    fmt(statistics.median(float(x["total_loss_attempts"]) for x in q)),
                    fmt(statistics.median(float(x["final_refinement_loss_attempts"]) for x in q)),
                    fmt(max(int(x["combined_initializer_work"]) for x in q)),
                    fmt(max(int(x["estimated_workspace_bytes"]) for x in q))])
    write(root/"results/aggregate_summary.tsv",
          ["arm","runs","joint_1e-4","joint_1e-6","joint_1e-12","exact_polynomial","same_support_coeff_diff",
           "total_cpu_s","median_cpu_s","median_nodes","accepted_refits","median_initializer_cpu_s","median_final_refinement_cpu_s",
           "provider_resource_limit","compound_provider_status","proposal_success","proposal_resource_limit","support_refit_success",
           "support_refit_coefficient_bound","median_proposal_cpu_s","median_support_refit_cpu_s","median_public_search_cpu_s",
           "median_supervisor_elapsed_s","sum_process_elapsed_s","median_process_elapsed_s","sum_loss_attempts","median_loss_attempts",
           "median_final_refinement_attempts","max_combined_initializer_work","max_estimated_workspace_bytes"],agg)

    primary_keys=[(w,ds) for w,ds in pairs if w in QUADRATIC]
    pair_rows=[]
    exact_pred=lambda x:polyclass(x["workload"],x["target_equation"],x["selected_expression"])=="proved_exact_real_polynomial_equality"
    def joint_pred(t):return lambda x:float(x["selected_train_mse"])<=t and float(x["interpolation_mse"])<=t
    comparisons=[]
    for a,b in (("Q","B"),("Q","R"),("Q","P"),("P","B"),("R","B")):
        for endpoint,pred,ws in [("exact_primary",exact_pred,sorted(QUADRATIC)),
                                 ("joint_1e-4",joint_pred(1e-4),sorted(DIMS)),
                                 ("joint_1e-6",joint_pred(1e-6),sorted(DIMS)),
                                 ("joint_1e-12",joint_pred(1e-12),sorted(DIMS))]:
            if endpoint=="exact_primary":
                temp={k:p for k,p in pairs.items() if k[0] in QUADRATIC}
            else:temp=pairs
            w,l,t,sa,sb,pv=mcnemar(temp,ws,a,b,pred)
            use_ci=(endpoint=="exact_primary" and (a,b) in (("Q","B"),("Q","R"))) or (endpoint=="joint_1e-12" and (a,b) in (("Q","B"),("Q","R")))
            if use_ci: lo,hi=boot_net(temp,ws,a,b,pred,seed=441923+sum(ord(c) for c in (a+b+endpoint)))
            else: lo=hi=float("nan")
            comparisons.append([endpoint,a,b,sa,sb,w,l,t,sa-sb,fmt(pv),fmt(lo),fmt(hi)])
            if endpoint=="exact_primary":pair_rows.append([a,b,sa,sb,w,l,t,sa-sb,fmt(pv),fmt(lo),fmt(hi)])
    h1,h2=holm_two(float(pair_rows[0][8]),float(pair_rows[1][8]))
    pair_rows[0].append(fmt(h1));pair_rows[1].append(fmt(h2))
    write(root/"results/paired_recovery_tests.tsv",
          ["endpoint","arm_a","arm_b","success_a","success_b","wins_a","losses_a","ties","net_a_minus_b",
           "exact_p_two_sided","stratified_bootstrap_95ci_net_low","stratified_bootstrap_95ci_net_high","holm_p_primary"],pair_rows)
    write(root/"results/all_paired_comparisons.tsv",
          ["endpoint","arm_a","arm_b","success_a","success_b","wins_a","losses_a","ties","net_a_minus_b",
           "exact_p_two_sided","stratified_bootstrap_95ci_net_low","stratified_bootstrap_95ci_net_high"],comparisons)

    # Pair outcomes at all thresholds for concise report.
    agg_counts={a:[sum(joint_pred(t)(x) for x in raw if x["arm"]==a) for t in THRESHOLDS] for a in ARMS}
    exact_counts={a:sum(exact_pred(x) for x in raw if x["arm"]==a and x["workload"] in QUADRATIC) for a in ARMS}
    support_counts={a:sum(polyclass(x["workload"],x["target_equation"],x["selected_expression"])=="correct_polynomial_support_coefficient_difference" for x in raw if x["arm"]==a and x["workload"] in QUADRATIC) for a in ARMS}
    cpu={a:[float(x["process_cpu_s"]) for x in raw if x["arm"]==a] for a in ARMS}

    # Fresh direct-first-coefficient vs second refit ablation.
    one_by={(x[0],x[1]):x for x in one}
    direct_exact=refit_exact=direct_primary=refit_primary=0
    direct_12=refit_12=direct_1e4=refit_1e4=0
    direct_all_12=refit_all_12=direct_all_1e4=refit_all_1e4=0
    direct_wins=direct_losses=primary_direct_wins=primary_direct_losses=0
    direct_train=[];refit_train=[];direct_interp=[];refit_interp=[];direct_wider=[];refit_wider=[]
    direct_records=[]
    for key in one_by:
        x=one_by[key];w=key[0]
        target=pairs[key]["Q"]["target_equation"]
        dtrain,dint,dwide=map(float,x[2:5]);rtrain,rint,rwide=map(float,x[6:9])
        direct_all_12+=dtrain<=1e-12 and dint<=1e-12;refit_all_12+=rtrain<=1e-12 and rint<=1e-12
        direct_all_1e4+=dtrain<=1e-4 and dint<=1e-4;refit_all_1e4+=rtrain<=1e-4 and rint<=1e-4
        if w not in POLYNOMIAL:continue
        dc=polyclass(w,target,x[5]);rc=polyclass(w,target,x[9])
        direct_exact+=dc=="proved_exact_real_polynomial_equality"
        refit_exact+=rc=="proved_exact_real_polynomial_equality"
        if w in QUADRATIC:
            direct_primary+=dc=="proved_exact_real_polynomial_equality"
            refit_primary+=rc=="proved_exact_real_polynomial_equality"
            if dc=="proved_exact_real_polynomial_equality" and rc!="proved_exact_real_polynomial_equality":primary_direct_losses+=1
            if rc=="proved_exact_real_polynomial_equality" and dc!="proved_exact_real_polynomial_equality":primary_direct_wins+=1
        if dc=="proved_exact_real_polynomial_equality" and rc!="proved_exact_real_polynomial_equality":direct_losses+=1
        if rc=="proved_exact_real_polynomial_equality" and dc!="proved_exact_real_polynomial_equality":direct_wins+=1
        direct_train.append(dtrain);refit_train.append(rtrain);direct_interp.append(dint);refit_interp.append(rint);direct_wider.append(dwide);refit_wider.append(rwide)
        direct_12+=dtrain<=1e-12 and dint<=1e-12;refit_12+=rtrain<=1e-12 and rint<=1e-12
        direct_1e4+=dtrain<=1e-4 and dint<=1e-4;refit_1e4+=rtrain<=1e-4 and rint<=1e-4
        direct_records.append([w,key[1],dc,rc,dtrain,dint,dwide,rtrain,rint,rwide])
    write(root/"results/fresh_direct_vs_refit.tsv",
          ["workload","dataset_seed","direct_disposition","refit_disposition","direct_train_mse","direct_interp_mse","direct_wider_mse",
           "refit_train_mse","refit_interp_mse","refit_wider_mse"],direct_records)

    # Secondary fixed-prediction scale arithmetic. Both targets and predictions are scaled; no refit occurs here.
    scale_rows=[]
    for exponent in (0,-10,-20):
        factor=2.0**(2*exponent)
        chosen=eligible=worse=0
        for key,p in pairs.items():
            x=p["Q"]
            z=score.get((x["schedule_index"],"Q"),{})
            if "refit" not in z:continue
            base=float(x["baseline_final_train_mse"]); cand=float(x["proposal_train_mse"])
            if not (math.isfinite(base) and math.isfinite(cand)):continue
            take=cand*factor<=1e-12 and cand<base
            if take:
                chosen+=1
                b=float(z["baseline"]["wider_mse"]);c=float(z["refit"]["wider_mse"])
                worse+=c>b
            eligible+=1
        scale_rows.append([exponent,eligible,chosen,worse,"fixed recorded predictions; no retraining"])
    write(root/"results/scale_sensitivity_secondary.tsv",
          ["response_and_prediction_scale_power_of_two","Q_rows_with_baseline_and_refit","threshold_selected_refits","selected_refits_worse_on_wider","interpretation"],scale_rows)

    target_shapes=read(root/"results/target_feasibility.tsv")
    target_failures=[x for x in target_shapes if x["configured_legal"]!="true"]
    target_failures_poly=[x for x in target_failures if x["workload"] in POLYNOMIAL]
    target_by_workload=Counter(x["workload"] for x in target_failures)

    # Acceptance criteria and readable report.
    per={ (r[0],r[1]):r for r in summary }
    checks=[]
    net_qb=exact_counts["Q"]-exact_counts["B"];net_qr=exact_counts["Q"]-exact_counts["R"]
    checks.append(("Q exact polynomial net gain >=24 vs B",net_qb>=24,f"{net_qb}"))
    checks.append(("Q exact polynomial net gain >=24 vs R",net_qr>=24,f"{net_qr}"))
    checks.append(("Q vs B exact McNemar Holm p < .05",h1<.05,fmt(h1)))
    checks.append(("Q vs R exact McNemar Holm p < .05",h2<.05,fmt(h2)))
    checks.append(("Q joint 1e-12 count exceeds B",agg_counts["Q"][2]>agg_counts["B"][2],f"{agg_counts['Q'][2]} vs {agg_counts['B'][2]}"))
    checks.append(("Q joint 1e-12 count exceeds R",agg_counts["Q"][2]>agg_counts["R"][2],f"{agg_counts['Q'][2]} vs {agg_counts['R'][2]}"))
    no_family_loss=all(int(per[(w,"Q")][3])>=int(per[(w,"B")][3]) for w in DIMS)
    checks.append(("Q retains B 1e-4 count in every family",no_family_loss,str(no_family_loss)))
    med_nodes={a:statistics.median(float(x["selected_nodes"]) for x in raw if x["arm"]==a) for a in ARMS}
    node_ratio=med_nodes["Q"]/med_nodes["B"]
    checks.append(("Q pooled median nodes <=1.10x B",node_ratio<=1.10,fmt(node_ratio)))
    interp_bad=[];wider_bad=[]
    for w in DIMS:
        for field,arr,bad in (("median_interp_mse",None,interp_bad),("median_wider_mse",None,wider_bad)):
            col=9 if field=="median_interp_mse" else 10
            qmed=max(1e-12,float(per[(w,"Q")][col]));bmed=max(1e-12,float(per[(w,"B")][col]))
            if qmed/bmed>1.10:bad.append((w,qmed/bmed))
    checks.append(("Q every-family interpolation median <=1.10x B",not interp_bad,repr(interp_bad)))
    checks.append(("Q every-family wider median <=1.10x B",not wider_bad,repr(wider_bad)))
    cpu_violations=sum(float(x["process_cpu_s"])>float(x["budget_cpu_s"]) for x in raw)
    complete=len(raw)==1120 and all(x["execution_status"]=="complete" for x in raw)
    checks.append(("complete matrix with successful executions",complete,f"{len(raw)} rows; failures={sum(x['execution_status']!='complete' for x in raw)}"))
    checks.append(("all searches within 10 CPU seconds",cpu_violations==0,f"violations={cpu_violations}"))
    check_rows=[[name,"PASS" if ok else "FAIL",val] for name,ok,val in checks]
    write(root/"results/acceptance_criteria.tsv",["criterion","disposition","observed"],check_rows)

    # Stage summary visible only for polynomial families.
    stage_summary=[]
    primary_rows=[r for r in stage_rows if r[1] in QUADRATIC]
    polynomial_rows=[r for r in stage_rows if r[1] in POLYNOMIAL]
    for arm in ARMS:
        for label,source in (("primary_120",primary_rows),("all_polynomial_140",polynomial_rows)):
            rr=[r for r in source if r[2]==arm]
            for stage in stages:
                for kind in ("exact","support"):
                    col=7+stages.index(stage) if kind=="exact" else 7+len(stages)+stages.index(stage)
                    stage_summary.append([arm,label,stage,kind,sum(r[col]!="none" for r in rr)])
    write(root/"results/stage_summary.tsv",["arm","endpoint","stage","disposition_kind","cases_with_any"],stage_summary)

    report=[]
    report += ["# Fresh quadratic-refit confirmation results","",
      "The 1,120-run schedule was fully locked before this analysis. All result selection used training MSE only. Interpolation and wider-domain rows were evaluated after the candidate was selected. The wider domain overlaps the training interval and is not pure extrapolation.","",
      "## Frozen design and execution","",
      "- 14 workloads × 20 independently seeded datasets × four arms B/P/Q/R = 1,120 searches; one search seed per dataset and arm.",
      "- Strict optimized Release build, GCC 13.3.0, AArch64 Jetson, single CPU affinity (CPU 0), 10 process-CPU-second arm cap.",
      f"- Total process CPU: {sum(sum(v) for v in cpu.values()):.3f} seconds; total measured single-search CPU by arm: "+", ".join(f"{a} {sum(cpu[a]):.3f}s (median {statistics.median(cpu[a]):.3f}s)" for a in ARMS)+".",
      f"- Completed rows: {len(raw)}; execution failures: {sum(x['execution_status']!='complete' for x in raw)}; CPU cap violations: {cpu_violations}; max search CPU: {max(float(x['process_cpu_s']) for x in raw):.6f}s; sum of per-run supervisor elapsed: {sum(float(x['supervisor_elapsed_s']) for x in raw):.3f}s.",
      "- B uses released initializer plus evolution and final refinement. P is signed-unit quadratic insertion plus evolution/refinement. Q/R preserve B's search path, then run a separate quadratic/random monomial proposal and support refit; they select that result only when training loss is strictly lower and at most 1e-12.",
      "- Exact polynomial classification treats each printed binary64 coefficient as an exact rational and proves equality of the represented real polynomial. It does not prove equal strict binary64 evaluation. Non-polynomial identities remain unresolved by this checker.","",
      "## Aggregate outcomes","",
      "| Arm | joint 1e-4 | joint 1e-6 | joint 1e-12 | exact real polynomial (140 poly cases) | correct support, coeffs differ | median nodes | total CPU s |",
      "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for a in ARMS:
        report.append(f"| {a} | {agg_counts[a][0]} | {agg_counts[a][1]} | {agg_counts[a][2]} | {exact_counts[a]} | {support_counts[a]} | {med_nodes[a]:.1f} | {sum(cpu[a]):.3f} |")
    report += ["",
      f"Primary 120 quadratic identity cases: Q exact {exact_counts['Q']} / 120, B {exact_counts['B']} / 120, R {exact_counts['R']} / 120. Q net gains: {net_qb} vs B and {net_qr} vs R.",
      f"Q versus P approximation tradeoff: at joint 1e-4 Q={agg_counts['Q'][0]}, P={agg_counts['P'][0]}; at joint 1e-12 Q={agg_counts['Q'][2]}, P={agg_counts['P'][2]}.",
      "",
      "## Target representability under configured limits","",
      f"The dataset-specific target expressions were checked against 31 nodes and depth 6. {len(target_failures)} of 280 printed target forms exceed one of those direct-expression limits; {len(target_failures_poly)} are in the polynomial families, of which {sum(x['workload'] in QUADRATIC for x in target_failures_poly)} are in the primary 120-case quadratic endpoint. These cases remain in every scheduled denominator as preregistered. An expanded target form over the configured limit does not rule out a smaller algebraically equivalent expression; exact identities are still classified on all cases.",
      "Per-workload out-of-limit counts: " + ", ".join(f"{w} {target_by_workload[w]}" for w in sorted(target_by_workload)) + ". See results/target_feasibility.tsv for every dataset, direct node/depth count and parser rejection reason.",
      "",
      "## Primary paired tests and criteria","",
      "| Comparison | Q successes | comparator | Q-only wins | losses | ties | net | exact McNemar p | Holm-adjusted primary p | stratified 95% CI net |",
      "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in pair_rows[:2]:
        report.append(f"| Q vs {row[1]} | {row[2]} | {row[3]} | {row[4]} | {row[5]} | {row[6]} | {row[7]} | {row[8]} | {row[11] if len(row)>11 else "NA"} | [{row[9]}, {row[10]}] |")
    report += ["",
      "The bootstrap resamples paired dataset units within each workload stratum (20 per family, 20,000 replicates, fixed seed), then sums paired recovery differences. The exact McNemar tests use discordant pairs only. Holm is applied to the two preregistered primary tests Q-vs-B and Q-vs-R. The six polynomial families are previously studied workload definitions, so this is fresh-seed confirmation, not new-family validation.","",
      "Acceptance criteria:",
      *[f"- {'PASS' if ok else 'FAIL'} — {name}: {val}" for name,ok,val in checks],
      "",
      "## Workload detail","",
      "See results/per_workload_summary.tsv for per-workload 1e-4/1e-6/1e-12 joint recovery, exact polynomial/support counts, raw and normalized train/interpolation/wider errors, CPU, node/depth, candidate and structure counts, refit selection, resource statuses, and invalid assessment evaluations.","",
      "## Stage attribution","",
      "See results/exact_stage_dispositions.tsv and stage_summary.tsv. Stage observations distinguish raw initial candidates, prepared generation-zero candidates, generation-zero best, evolutionary incumbent, baseline final refinement, post-search quadratic proposal, support-refit result, and selected expression. Only retained expressions and the generation summary are visible; rejected/uncommitted individual proposals are not captured by this benchmark driver. A not-observed target component is not proof that no rejected proposal ever contained it.","",
      "## Direct coefficient versus second-refit (secondary; after primary lock)","",
      f"On {len(one)} fresh Q supports, first-QR coefficients produced {direct_exact} exact identities and the second retained-support refit produced {refit_exact} among 140 polynomial datasets; among the primary 120 quadratic cases counts were {direct_primary} and {refit_primary}. Across primary quadratic cases, the refit had {primary_direct_wins} exact wins and {primary_direct_losses} losses; over all 140 polynomial cases it had {direct_wins} wins and {direct_losses} losses. Joint train/interpolation <=1e-12 among all 280 fixed supports was {direct_all_12} direct and {refit_all_12} refit; at <=1e-4 it was {direct_all_1e4} and {refit_all_1e4}. The polynomial-only 140-case counts are <=1e-12 {direct_12}/{refit_12} and <=1e-4 {direct_1e4}/{refit_1e4}. Full records are in results/fresh_direct_vs_refit.tsv. This is a fixed-support offline comparison and is not an end-to-end search comparison.","",
      "## Cost and limitations","",
      "- CPU includes public symbolicRegression, its initializer/evolution/final refinement, and Q/R's post-search proposal/refit and final training selection. Input generation, process startup, and offline held-out scoring are outside the driver's search CPU timer; per-run supervisor elapsed includes process startup and scoring.",
      "- The reported workspace is the proposal/refit conservative estimate; the released provider does not expose a compatible peak allocator measurement. No allocator instrumentation was used in headline timings.",
      "- Bounded wall clock at 10 CPU seconds can stop equivalent Q/R public searches at slightly different points due runtime variation. Their fixed-work trajectory equivalence was checked on archived cases; timed outcome differences are reported as configured-policy comparisons.",
      "- Accepted refit selection is governed by an absolute training MSE threshold. Scale-sensitivity arithmetic is secondary and uses fixed recorded predictions, not retraining; it is not evidence that rescaled training would produce the same models.",
      "- All polynomial identity outcomes are real-polynomial proofs from the printed expression grammar. They are distinct from binary64 execution equivalence. Numerical agreement on non-polynomial workloads is not described as symbolic equivalence.",
      "",
      "## Reproduction","",
      "Build and rerun commands, including the schedule digest, are in REPRODUCE.md. Raw primary rows are unchanged in results/confirmation_runs.tsv; SHA-256 is recorded alongside. No production code or defaults were changed."]
    (root/"results/REPORT.md").write_text("\n".join(report)+"\n")
    print("wrote analysis for",len(raw),"rows")
    print("aggregate",agg_counts,"exact",exact_counts,"support",support_counts)
    print("criteria",[(n,"PASS" if ok else "FAIL",v) for n,ok,v in checks])
    print("direct/refit primary exact",direct_primary,refit_primary,primary_direct_wins,primary_direct_losses,
          "all polynomial exact",direct_exact,refit_exact,direct_wins,direct_losses,
          "joint all",direct_all_12,refit_all_12,direct_all_1e4,refit_all_1e4)
if __name__=="__main__":
    main(Path(sys.argv[1]))
