#!/usr/bin/env python3
"""Summarize frozen per-ID selected models and process accounting."""
import argparse
import ast
import csv
import json
import io
import tarfile
import math
import random
from collections import Counter, defaultdict
from pathlib import Path


def read_tsv(p):
    with Path(p).open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def p_sign(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def holm(items):
    ordered = sorted(items, key=lambda x: x[1])
    out = {}
    prior = 0.0
    m = len(ordered)
    for i, (name, p) in enumerate(ordered):
        adj = min(1.0, max(prior, (m - i) * p))
        out[name] = adj
        prior = adj
    return out


def quantile(values, q):
    v = sorted(values)
    if not v:
        return None
    x = (len(v) - 1) * q
    lo = int(x); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (x - lo)


def bootstrap_delta(ds, seed, reps=20000):
    rng = random.Random(seed)
    n = len(ds)
    vals = []
    for _ in range(reps):
        vals.append(sum(rng.choice(ds) for _ in range(n)) / n)
    return [quantile(vals, .025), quantile(vals, .975)]


def expr_complexity(text):
    tree = ast.parse(text, mode="eval").body
    def visit(node):
        if isinstance(node, (ast.Name, ast.Constant)):
            return 1, 1
        if isinstance(node, ast.BinOp):
            a, da = visit(node.left); b, db = visit(node.right)
            return 1 + a + b, 1 + max(da, db)
        if isinstance(node, ast.UnaryOp):
            a, da = visit(node.operand)
            return 1 + a, 1 + da
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            parts = [visit(x) for x in node.args]
            return 1 + sum(n for n, _ in parts), 1 + max((d for _, d in parts), default=0)
        raise ValueError(f"unsupported expression syntax in complexity count: {type(node).__name__}")
    return visit(tree)


def fnum(x):
    if x in (None, ""):
        return math.inf
    return float(x)


def main(raw, out):
    raw, out = Path(raw), Path(out)
    out.mkdir(parents=True, exist_ok=False)
    selected = read_tsv(raw / "selected-corrected.tsv")
    scores = [json.loads(x) for x in (raw / "scoring-final" / "scored-candidates.jsonl").read_text().splitlines()]
    scoremap = {x["candidate_id"]: x for x in scores}
    require_ids = {f'{int(r["seed"])}/{a}' for r in selected for a in ("D", "P", "R") if r[a.lower()+"_expression"]}
    if not require_ids <= scoremap.keys():
        raise ValueError(f"missing score bindings {sorted(require_ids-scoremap.keys())[:5]}")
    procs = [json.loads(x) for x in (raw / "process-accounting.jsonl").read_text().splitlines()]
    pmap = {r["label"]: r for r in procs}
    def cost(label):
        p = pmap[label]
        return p["process_tree_cpu_s"] + p["supervisor_cpu_s"]
    per = []
    metrics = defaultdict(lambda: defaultdict(list))
    joint = defaultdict(dict)
    witnesses = defaultdict(Counter)
    for sr in selected:
        seed = int(sr["seed"]); fam = sr["family"]
        for arm in ("D", "P", "R"):
            expr = sr[arm.lower()+"_expression"]
            if not expr:
                continue
            sc = scoremap[f"{seed}/{arm}"]
            hit24 = sc["boundary_valid"] and all(fnum(sc[k]) <= 1e-24 for k in ("mse_train","mse_interpolation","mse_wide"))
            hit12 = sc["boundary_valid"] and all(fnum(sc[k]) <= 1e-12 for k in ("mse_train","mse_interpolation","mse_wide"))
            dfit = cost(f"fit-D-{seed}")
            ownfit = cost(f"fit-{arm}-{seed}") if arm != "D" and f"fit-{arm}-{seed}" in pmap else (dfit if arm == "D" else 0.0)
            policy_labels = [f"trace-{seed}", f"screen-{arm}-{seed}", f"fit-D-{seed}"]
            if arm != "D" and f"fit-{arm}-{seed}" in pmap:
                policy_labels.append(f"fit-{arm}-{seed}")
            policy_cpu = sum(cost(label) for label in policy_labels)
            peak_rss = max(pmap[label]["peak_rss_kib"] for label in policy_labels)
            selected_start = ("primary" if arm == "D" else sr[arm.lower()+"_decision"])
            generation = sr["d_generation"] if selected_start == "primary" else sr[arm.lower()+"_fit_winner_generation"]
            rank = sr["d_rank"] if selected_start == "primary" else sr[arm.lower()+"_fit_winner_rank"]
            nodes, depth = expr_complexity(expr)
            row = {"seed":seed,"family":fam,"arm":arm,"hit_1e-24":int(hit24),"hit_1e-12":int(hit12),
                   "training_mse":sc["mse_train"],"interpolation_mse":sc["mse_interpolation"],
                   "wide_mse":sc["mse_wide"],"outside_mse":sc["mse_outside"],
                   "boundary_valid":int(sc["boundary_valid"]),"boundary_checked":sc["boundary_checked"],
                   "witness":sc["witness"],"generation":generation,"rank":rank,"selected_start":selected_start,
                   "reserve_triggered":int(sr["reserve_triggered"]),"policy_attributed_cpu_s":policy_cpu,
                   "policy_over_6s":int(policy_cpu>6.0),"peak_rss_kib":peak_rss,"expression_nodes":nodes,"expression_depth":depth}
            per.append(row)
            for k in ("training_mse","interpolation_mse","wide_mse","outside_mse","policy_attributed_cpu_s"):
                metrics[(fam,arm)][k].append(fnum(row[k]))
            metrics[(fam,arm)]["hit_1e-24"].append(int(hit24)); metrics[(fam,arm)]["hit_1e-12"].append(int(hit12))
            metrics[(fam,arm)]["boundary_invalid"].append(not sc["boundary_valid"])
            witnesses[(fam,arm)][sc["witness"]]+=1
            joint[seed][arm]=int(hit24)
    fields=list(per[0])
    with (out/"per-run.tsv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(per)
    scorecard=[]
    for (fam,arm), data in sorted(metrics.items()):
        n=len(data["hit_1e-24"])
        scorecard.append({"family":fam,"arm":arm,"n":n,"hits_1e-24":sum(data["hit_1e-24"]),"hits_1e-12":sum(data["hit_1e-12"]),
            "boundary_invalid":sum(data["boundary_invalid"]),"train_only_le_1e-24":sum(fnum(x["training_mse"])<=1e-24 for x in per if x["family"]==fam and x["arm"]==arm),
            "train_only_le_1e-12":sum(fnum(x["training_mse"])<=1e-12 for x in per if x["family"]==fam and x["arm"]==arm),
            "witness_disproved":witnesses[(fam,arm)]["disproved"],
            "witness_unresolved":witnesses[(fam,arm)]["unresolved"],"witness_proved":witnesses[(fam,arm)]["proved"],
            "median_train_mse":quantile(data["training_mse"],.5),"median_interp_mse":quantile(data["interpolation_mse"],.5),
            "median_wide_mse":quantile(data["wide_mse"],.5),"median_outside_mse":quantile(data["outside_mse"],.5),
            "median_attributed_cpu_s":quantile(data["policy_attributed_cpu_s"],.5),"per_policy_id_over_6s":sum(1 for x in data["policy_attributed_cpu_s"] if x>6),
            "median_expression_nodes":quantile([x["expression_nodes"] for x in per if x["family"]==fam and x["arm"]==arm],.5),
            "max_expression_nodes":max(x["expression_nodes"] for x in per if x["family"]==fam and x["arm"]==arm),
            "median_expression_depth":quantile([x["expression_depth"] for x in per if x["family"]==fam and x["arm"]==arm],.5)})
    with (out/"scorecard.tsv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(scorecard[0]),delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(scorecard)
    unqualified=[x for x in per if fnum(x["training_mse"])<=1e-24 and not x["hit_1e-24"]]
    with (out/"unqualified-low-error.tsv").open("x",newline="") as f:
        keys=list(unqualified[0]) if unqualified else list(per[0])
        w=csv.DictWriter(f,fieldnames=keys,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(unqualified)
    comparisons=[]
    for left, right in (("P","D"),("P","R")):
        pairs=[(joint[int(r["seed"])][left],joint[int(r["seed"])][right]) for r in selected if r["family"]=="exp_product3"]
        wins=sum(a>b for a,b in pairs); losses=sum(a<b for a,b in pairs); ties=sum(a==b for a,b in pairs)
        diffs=[a-b for a,b in pairs]
        comparisons.append({"comparison":f"{left}-{right}","family":"exp_product3","n":len(pairs),"wins":wins,"losses":losses,"ties":ties,
            "net_hits":wins-losses,"exact_two_sided_sign_p":p_sign(wins,losses),"paired_bootstrap_95pct_delta":bootstrap_delta(diffs,20261225+(0 if right=="D" else 1))})
    adjusted=holm([(x["comparison"],x["exact_two_sided_sign_p"]) for x in comparisons])
    for x in comparisons:x["holm_adjusted_p"] = adjusted[x["comparison"]]
    with (out/"paired-tests.json").open("x") as f:json.dump(comparisons,f,indent=2,sort_keys=True);f.write("\n")
    disagreements=[]
    for r in selected:
        if r["family"] != "exp_product3":
            continue
        d,pv,rv=(joint[int(r["seed"])][x] for x in ("D","P","R"))
        if len({d,pv,rv}) > 1:
            disagreements.append({"seed":r["seed"],"D_hit":d,"P_hit":pv,"R_hit":rv,
                "P_decision":r["p_decision"],"R_decision":r["r_decision"],
                "D_train_mse":r["d_training_mse"],"P_selected_train_mse":r["p_selected_training_mse"],
                "R_selected_train_mse":r["r_selected_training_mse"]})
    with (out/"primary-disagreements.tsv").open("x",newline="") as f:
        keys=list(disagreements[0]) if disagreements else ["seed","D_hit","P_hit","R_hit"]
        w=csv.DictWriter(f,fieldnames=keys,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(disagreements)
    preservation={}
    for fam in ("exp_product3","log_radical"):
        for threshold in ("hit_1e-24","hit_1e-12"):
            by={a:{x["seed"]:int(x[threshold]) for x in per if x["family"]==fam and x["arm"]==a} for a in ("D","P","R")}
            preservation[f"{fam}/{threshold}"]={"counts":{a:sum(v.values()) for a,v in by.items()},
                "D_hits_lost_by_P":sum(d and not by["P"][seed] for seed,d in by["D"].items()),
                "D_hits_lost_by_R":sum(d and not by["R"][seed] for seed,d in by["D"].items())}
    with (out/"guardrail-preservation.json").open("x") as f:json.dump(preservation,f,indent=2,sort_keys=True);f.write("\n")
    reserve_winners=[]
    for r in selected:
        seed=int(r["seed"])
        for arm in ("P","R"):
            if r[arm.lower()+"_decision"] != "reserve":
                continue
            hist=read_tsv(raw/"fits"/arm/str(seed)/"fit-history.tsv")
            expr=r[arm.lower()+"_expression"]
            match=next((i+1 for i,h in enumerate(hist) if h["expression"]==expr),None)
            reserve_winners.append({"seed":seed,"family":r["family"],"arm":arm,"fit_history_ordinal":match,
                "winner_generation":r[arm.lower()+"_fit_winner_generation"],"winner_rank":r[arm.lower()+"_fit_winner_rank"],
                "selected_training_mse":r[arm.lower()+"_selected_training_mse"]})
    with (out/"reserve-winners.tsv").open("x",newline="") as f:
        keys=list(reserve_winners[0]) if reserve_winners else ["seed","family","arm"]
        w=csv.DictWriter(f,fieldnames=keys,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(reserve_winners)
    # R vs D is descriptive only and does not enter the preregistered Holm family.
    pairs=[(joint[int(r["seed"])]["R"],joint[int(r["seed"])]["D"]) for r in selected if r["family"]=="exp_product3"]
    w=sum(a>b for a,b in pairs); l=sum(a<b for a,b in pairs); diffs=[a-b for a,b in pairs]
    with (out/"supplementary-paired-tests.json").open("x") as f:
        json.dump({"R-D":{"wins":w,"losses":l,"ties":sum(a==b for a,b in pairs),"net_hits":w-l,
            "exact_two_sided_sign_p_unadjusted":p_sign(w,l),"paired_bootstrap_95pct_delta":bootstrap_delta(diffs,20261227),
            "multiplicity_note":"supplementary, not part of the frozen Holm family"}},f,indent=2,sort_keys=True);f.write("\n")
    controls=[x for x in scores if x["kind"]=="negative_control"]
    control_summary=[]
    for arm in sorted({x["arm"] for x in controls}):
        xs=[x for x in controls if x["arm"]==arm]
        control_summary.append({"control":arm,"n":len(xs),"train_le_1e-24":sum(fnum(x["mse_train"])<=1e-24 for x in xs),
            "joint_le_1e-24":sum(x["boundary_valid"] and all(fnum(x[k])<=1e-24 for k in ("mse_train","mse_interpolation","mse_wide")) for x in xs),
            "witness_disproved":sum(x["witness"]=="disproved" for x in xs),"witness_unresolved":sum(x["witness"]=="unresolved" for x in xs),
            "median_train_mse":quantile([fnum(x["mse_train"]) for x in xs],.5),"median_interp_mse":quantile([fnum(x["mse_interpolation"]) for x in xs],.5),
            "median_wide_mse":quantile([fnum(x["mse_wide"]) for x in xs],.5)})
    with (out/"negative-controls.tsv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(control_summary[0]),delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(control_summary)
    total_cpu=sum(x["process_tree_cpu_s"]+x["supervisor_cpu_s"] for x in procs)
    fit_details={}
    for arm in ("D","P","R"):
        history=[]
        invocations=0
        for seed in (r["seed"] for r in selected):
            hp=raw/"fits"/arm/seed/"fit-history.tsv"
            if hp.exists():
                invocations += 1
                history.extend(read_tsv(hp))
        fit_details[arm]={"fit_invocations":invocations,"fitting_starts":len(history),
            "loss_attempts":sum(int(x["loss_attempts"]) for x in history),
            "jacobian_evaluations":sum(int(x["jacobians"]) for x in history),
            "linear_solves":sum(int(x["linear_solves"]) for x in history),
            "gradient_tolerance_stops":sum(x["stop"]=="gradient_tolerance" for x in history),
            "singular_system_stops":sum(x["stop"]=="singular_system" for x in history)}
    with (out/"work-details.json").open("x") as f:json.dump(fit_details,f,indent=2,sort_keys=True);f.write("\n")
    stage_details={}
    for kind in ("trace","screen","fit"):
        xs=[x for x in procs if x["label"].startswith(kind+"-")]
        stage_details[kind]={"processes":len(xs),"child_and_local_supervisor_cpu_s":sum(x["process_tree_cpu_s"]+x["supervisor_cpu_s"] for x in xs),
            "child_elapsed_s_sum":sum(x["elapsed_s"] for x in xs),"max_child_peak_rss_kib":max(x["peak_rss_kib"] for x in xs)}
    with (out/"stage-costs.json").open("x") as f:json.dump(stage_details,f,indent=2,sort_keys=True);f.write("\n")
    policy_cpu_totals={arm:sum(x["policy_attributed_cpu_s"] for x in per if x["arm"]==arm) for arm in ("D","P","R")}
    policy_peak_rss={arm:max(x["peak_rss_kib"] for x in per if x["arm"]==arm) for arm in ("D","P","R")}
    shared={arm:Counter() for arm in ("P","R")}
    keys=("terms","original_terms","projections","original_finite","augmented_finite","unique_trials","qr_solves","qr_work","feature_rows","public_rows","hits","misses","ranking_bytes")
    screens_dir=raw/"screens"
    if screens_dir.is_dir():
        for arm in ("P","R"):
            for path in (screens_dir/arm).glob("*/shared-work.tsv"):
                for row in read_tsv(path):
                    for key in keys:shared[arm][key]+=int(row[key])
    else:
        archive_path=raw/"screens.tar.gz"
        with tarfile.open(archive_path,"r:gz") as archive:
            for member in archive.getmembers():
                parts=Path(member.name).parts
                if len(parts)<4 or parts[0]!="screens" or parts[1] not in shared or not parts[-1].endswith("shared-work.tsv"):
                    continue
                stream=archive.extractfile(member)
                if stream is None:raise ValueError(f"missing archived member {member.name}")
                for row in csv.DictReader(io.TextIOWrapper(stream,encoding="utf-8"),delimiter="\t"):
                    for key in keys:shared[parts[1]][key]+=int(row[key])
    shared_summary={arm:dict(v) for arm,v in shared.items()}
    summary={"scheduled":len(selected),"per_screen_processes":len([x for x in procs if x["label"].startswith("screen-")]),
             "traces":len([x for x in procs if x["label"].startswith("trace-")]),"fits":len([x for x in procs if x["label"].startswith("fit-")]),
             "physical_runner_cpu_s":total_cpu,"runner_reported_cpu_s":json.loads((raw/"runner-totals.json").read_text())["total_cpu_s"],
             "runner_elapsed_s":json.loads((raw/"runner-totals.json").read_text())["elapsed_s"],
             "all_children_success":all(x["returncode"]==0 for x in procs),"six_second_violations_by_arm_id":sum(x["policy_over_6s"] for x in per),
             "policy_attributed_cpu_totals_s":policy_cpu_totals,"policy_peak_rss_kib":policy_peak_rss,
             "conditional_triggers":sum(int(x["reserve_triggered"]) for x in selected),"shared_work_totals":shared_summary,
             "scoring":json.loads((raw/"scoring-final"/"scoring-totals.json").read_text()),
             "paired_tests":comparisons}
    with (out/"summary.json").open("x") as f:json.dump(summary,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("out",type=Path);a=p.parse_args();main(a.raw,a.out)
