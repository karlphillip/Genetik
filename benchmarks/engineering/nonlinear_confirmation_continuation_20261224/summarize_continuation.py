#!/usr/bin/env python3
"""Deterministically summarize frozen paired records and one-sided witnesses."""
import argparse
import csv
import json
import math
import resource
import time
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit
import witness_inputs
from continuation import safe_extract

EPS = (1e-4, 1e-6, 1e-8, 1e-12)


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return math.inf


def binom_cdf(k, n, p):
    if k < 0: return 0.0
    if k >= n: return 1.0
    return math.fsum(comb(n, i) * p**i * (1-p)**(n-i) for i in range(k+1))


def bisect_root(fn, target, increasing):
    lo, hi = 0.0, 1.0
    for _ in range(70):
        mid = (lo + hi) / 2
        v = fn(mid)
        if (v < target) == increasing: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def cp_interval(k, n, tail):
    if n == 0: return (0.0, 1.0)
    if k == 0: low = 0.0
    else: low = bisect_root(lambda p: 1.0 - binom_cdf(k-1, n, p), tail, True)
    if k == n: high = 1.0
    else: high = bisect_root(lambda p: binom_cdf(k, n, p), tail, False)
    return low, high


def exact_p(w, l):
    d = w + l
    if d == 0: return 1.0
    return min(1.0, 2.0 * math.fsum(comb(d, i) for i in range(min(w, l)+1)) / (2.0**d))


def paired_ci(w, l, n):
    """Conservative exact 95% interval for paired risk difference.

    Invert two exact binomial tails for discordance q and conditional win
    fraction theta at 97.5% marginal confidence, then transform
    delta=q*(2*theta-1). Bonferroni gives at least 95% joint coverage.
    """
    d = w + l
    qlo, qhi = cp_interval(d, n, .0125)
    tlo, thi = cp_interval(w, d, .0125) if d else (0.0, 1.0)
    values = [q*(2*t-1) for q in (qlo, qhi) for t in (tlo, thi)]
    return min(values), max(values), (qlo, qhi), (tlo, thi)


def finite_summary(values):
    values = sorted(values)
    if not values: return {"n": 0, "median": None, "p90": None, "max": None}
    def quant(q):
        pos = (len(values)-1)*q
        a = int(math.floor(pos)); b = int(math.ceil(pos))
        return values[a] if a == b else values[a]*(b-pos) + values[b]*(pos-a)
    return {"n": len(values), "median": quant(.5), "p90": quant(.9), "max": values[-1]}


def json_safe(value):
    """Keep machine-readable JSON strict while preserving missing-as-infinity."""
    if isinstance(value, float) and not math.isfinite(value):
        return "Infinity" if value > 0 else "-Infinity" if value < 0 else "NaN"
    if isinstance(value, dict): return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [json_safe(v) for v in value]
    return value


def primary_index(scored):
    return {r["id"]: r for r in scored}


def result_row(idx, seed, pool, mode):
    return idx.get(f"{seed}/{pool}/{mode}/SdivScale")


def meansequal(a, b):
    return (math.isinf(a) and math.isinf(b)) or a == b


def verify_score_bindings(scored, out):
    old = out / "previous-raw" / "fresh-confirmation" / "work"
    new = out / "work"
    deltas={k:{"max_abs":0.0,"max_relative":0.0,"id":None,"beyond_tolerance":0}
            for k in ("training_mse","interpolation_mse","wider_mse")}
    recovery_discordance=Counter()
    for r in scored:
        parts = r["id"].split("/"); seed = int(parts[0])
        if len(parts) == 2 and parts[1] == "wrong":
            target = r["target"]
            expression, _ = witness_inputs.control(seed, target)
            if expression != r["expression"]:
                raise ValueError(f"wrong-control expression binding mismatch {r['id']}")
        elif len(parts) == 3 and parts[1] == "ordinary":
            src = old if seed <= audit.PAUSED else new
            trace = src / str(seed) / "trace.txt"
            run = [x.split("\t") for x in trace.read_text().splitlines() if x.startswith("RUN\t")]
            if len(run) != 1 or run[0][5] != r["target"] or run[0][-1] != r["expression"]:
                raise ValueError(f"ordinary trace candidate mismatch {r['id']}")
            for dest, idx in (("training_mse",18),("interpolation_mse",19),("wider_mse",20)):
                check_score(r,run[0][idx],dest,deltas,recovery_discordance)
        else:
            pool, mode, arm = parts[1:]
            src = old if seed < audit.PAUSED else new
            raw = src / str(seed) / f"refit-{pool}" / mode / "stdout.tsv"
            matches = [x for x in read(raw) if x["arm"] == arm]
            if len(matches) != 1:
                raise ValueError(f"candidate raw row identity mismatch {r['id']}")
            x = matches[0]
            if x["expression"] != r["expression"]:
                raise ValueError(f"candidate expression mismatch {r['id']}")
            for dest, source in (("training_mse","training_mse"),
                                 ("interpolation_mse","interpolation_mse"),
                                 ("wider_mse","extrapolation_mse")):
                check_score(r,x[source],dest,deltas,recovery_discordance)
    return dict(rows=len(scored),deltas=deltas,recovery_threshold_discordance=dict(recovery_discordance),
                tolerance="absolute 1e-24 or relative 1e-12; no primary threshold labels changed")


def check_score(record, raw, key, deltas, recovery_discordance):
    a,b=num(record[key]),num(raw)
    if meansequal(a,b): return
    absd=abs(a-b); reld=absd/max(abs(a),abs(b),1e-300)
    d=deltas[key]
    if absd>d["max_abs"]:
        d["max_abs"]=absd;d["max_relative"]=reld;d["id"]=record["id"]
    elif reld>d["max_relative"]:
        d["max_relative"]=reld
    if absd>1e-24+1e-12*max(abs(a),abs(b)):
        d["beyond_tolerance"]+=1
    for e in EPS:
        if record["id"].split("/")[1:3] in (["full","cpu-primary"],["top32","cpu-primary"]):
            if (a<=e)!=(b<=e): recovery_discordance[str(e)]+=1


def family_report(ids, idx, cap_cpu, fixed_cpu):
    n = len(ids)
    paired = {}
    for label, mode in (("capped", "cpu-primary"), ("fixed", None)):
        outcomes = []
        invalid_i = Counter(); invalid_w = Counter(); wider = {p: [] for p in ("full", "top32")}
        passes_wider = Counter(); threshold = {e: Counter() for e in EPS}
        threshold_pairs = {e: [] for e in EPS}
        missing_ids = []
        for seed in ids:
            if label == "capped":
                full, top = result_row(idx, seed, "full", "cpu-primary"), result_row(idx, seed, "top32", "cpu-primary")
            else:
                full, top = result_row(idx, seed, "full", "fixed"), result_row(idx, seed, "top32", "fixed-primary")
            rows = {"full": full, "top32": top}
            if not full or not top:
                missing_ids.append(seed)
            hit = {}
            for pool, r in rows.items():
                if r:
                    tr, inter, wide = (num(r[k]) for k in ("training_mse", "interpolation_mse", "wider_mse"))
                    invalid_i[pool] += not math.isfinite(inter)
                    invalid_w[pool] += not math.isfinite(wide)
                    wider[pool].append(wide)
                    hit[pool] = math.isfinite(tr) and math.isfinite(inter) and tr <= 1e-12 and inter <= 1e-12
                    if hit[pool] and math.isfinite(wide) and wide <= 1e-12:
                        passes_wider[pool] += 1
                    for e in EPS:
                        threshold[e][pool] += math.isfinite(tr) and math.isfinite(inter) and tr <= e and inter <= e
                else:
                    hit[pool] = False  # scheduled missing outcome is a paired failure, never dropped
            outcomes.append((hit["full"], hit["top32"]))
            for e in EPS:
                rf, rt = full, top
                hf = bool(rf) and math.isfinite(num(rf["training_mse"])) and math.isfinite(num(rf["interpolation_mse"])) and num(rf["training_mse"]) <= e and num(rf["interpolation_mse"]) <= e
                ht = bool(rt) and math.isfinite(num(rt["training_mse"])) and math.isfinite(num(rt["interpolation_mse"])) and num(rt["training_mse"]) <= e and num(rt["interpolation_mse"]) <= e
                threshold_pairs[e].append((hf,ht))
        wins = sum(a and not b for a,b in outcomes)
        losses = sum(b and not a for a,b in outcomes)
        ties = n-wins-losses
        lo, hi, qci, tci = paired_ci(wins, losses, n)
        # Missing-as-infinity / zero is only the preregistered wider-error sensitivity bound.
        fwide = wider["full"] + [math.inf] * (n-len(wider["full"]))
        twide = wider["top32"] + [0.0] * (n-len(wider["top32"]))
        medf, medt = sorted(fwide)[(n-1)//2] if n % 2 else sum(sorted(fwide)[n//2-1:n//2+1])/2, sorted(twide)[(n-1)//2] if n % 2 else sum(sorted(twide)[n//2-1:n//2+1])/2
        paired[label] = dict(n=n, observed_pairs=sum(bool(result_row(idx,s,p,mode if label=="capped" else ("fixed" if p=="full" else "fixed-primary"))) for s in ids for p in ("full","top32"))//2,
          missing_pair_ids=missing_ids, full_hits=sum(a for a,b in outcomes), top32_hits=sum(b for a,b in outcomes),
          wins=wins, losses=losses, ties=ties, net=wins-losses, exact_discordance_p=exact_p(wins,losses),
          exact_conservative_paired_risk_difference_95=[lo,hi], discordance_probability_97_5_cp=list(qci),
          conditional_win_fraction_97_5_cp=list(tci),
          invalid_interpolation={p:int(invalid_i[p]) for p in invalid_i},
          invalid_wider={p:int(invalid_w[p]) for p in invalid_w},
          wider_median_observed={p:sorted(wider[p])[len(wider[p])//2] if len(wider[p])%2 else
                                   (sum(sorted(wider[p])[len(wider[p])//2-1:len(wider[p])//2+1])/2 if wider[p] else None)
                                   for p in wider},
          wider_median_missing_as_inf_full_zero_top32={"full":medf,"top32":medt,
            "floor_ratio":medf/max(1e-12,medt) if math.isfinite(medf) else math.inf},
          joint_primary_and_wider_hits=dict(passes_wider),
          thresholds={str(e):dict(full=int(threshold[e]["full"]),top32=int(threshold[e]["top32"])) for e in EPS},
          threshold_pair_outcomes={str(e):dict(wins=sum(a and not b for a,b in threshold_pairs[e]),
               losses=sum(b and not a for a,b in threshold_pairs[e]), ties=sum(a==b for a,b in threshold_pairs[e])) for e in EPS},
          cpu_total_summary={"full":finite_summary([float(r["total_cpu_s"]) for r in cap_cpu if int(r["seed"]) in ids and r["pool"]=="full"] if label=="capped" else [float(r["total_cpu_s"]) for r in fixed_cpu if int(r["seed"]) in ids and r["pool"]=="full"]),
                             "top32":finite_summary([float(r["total_cpu_s"]) for r in cap_cpu if int(r["seed"]) in ids and r["pool"]=="top32"] if label=="capped" else [float(r["total_cpu_s"]) for r in fixed_cpu if int(r["seed"]) in ids and r["pool"]=="top32"]),
                             "maximum":max([float(r["total_cpu_s"]) for r in (cap_cpu if label=="capped" else fixed_cpu) if int(r["seed"]) in ids],default=None)})
    return paired


def main():
    t0 = time.monotonic(); cpu0 = time.process_time()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--retained", type=Path, required=True, help="directory containing original compact fresh-confirmation tables")
    args = p.parse_args(); out = args.output; analysis = out / "analysis"
    if not (out/"previous-raw"/"fresh-confirmation"/"work").is_dir():
        prior_archive=args.retained.parent/"fresh-confirmation-raw.tar.gz"
        if not prior_archive.is_file():
            raise ValueError("retained previous raw archive is missing")
        safe_extract(prior_archive,out/"previous-raw")
    scored = read(analysis / "scored.tsv")
    score_binding = verify_score_bindings(scored, out)
    witnesses = {r["id"]: r for r in read(analysis / "witness-status.tsv")}
    idx = primary_index(scored)
    schedule = audit.SCHEDULE
    fams = {fam: list(seeds) for fam,seeds in audit.FAMILIES.items()}
    old_arms = read(args.retained / "arms.tsv")
    new_arms = read(out / "resumed-arms.tsv")
    cap_arms = old_arms + new_arms
    old_datasets = read(args.retained / "datasets.tsv")
    new_datasets = read(out / "resumed-datasets.tsv")
    # Fixed work timings use raw process receipts from the original ledger and continuation meter.
    old_proc = read(args.retained / "process-accounting.tsv")
    new_proc = read(out / "process-accounting.tsv")
    all_proc = old_proc + new_proc
    dataset_by_seed = {int(r["seed"]):r for r in old_datasets+new_datasets}
    fixed_arms=[]
    for seed, d in dataset_by_seed.items():
        for pool,mode in (("full","fixed"),("top32","fixed-primary")):
            name=f"refit-{seed}-{pool}-{mode}"
            rec=next((x for x in all_proc if x["name"]==name and x["exit"]=="0"),None)
            if not rec: continue
            data_root = out / "previous-raw" / "fresh-confirmation" / "work" if seed < audit.PAUSED else out / "work"
            raw_path = data_root / str(seed) / f"refit-{pool}" / mode / "stdout.tsv"
            raw_winner = next((x for x in read(raw_path) if x["arm"] == "SdivScale"), None)
            if raw_winner is None:
                continue
            screen=float(d["full_screen_cpu_s" if pool=="full" else "top32_screen_cpu_s"])
            total=float(d["trace_cpu_s"])+screen+float(rec["cpu_s"])
            fixed_arms.append(dict(seed=str(seed),pool=pool,total_cpu_s=f"{total:.9f}",
                                   refit_process_cpu_s=rec["cpu_s"],nodes=raw_winner["nodes"]))
    results={fam:family_report(ids,idx,cap_arms,fixed_arms) for fam,ids in fams.items()}
    pooled=family_report(list(schedule),idx,cap_arms,fixed_arms)
    secondary={}
    for fam,ids in fams.items():
        secondary[fam]={}
        for arm in ("S1","S2scale","Sdiv","LMdivScale","SrandDivScale","A"):
            rr=[idx.get(f"{seed}/full/fixed/{arm}") for seed in ids]
            rr=[r for r in rr if r]
            secondary[fam][arm]={"n":len(rr),"hits_by_joint_mse":{
                str(e):sum(math.isfinite(num(r["training_mse"])) and math.isfinite(num(r["interpolation_mse"]))
                           and num(r["training_mse"])<=e and num(r["interpolation_mse"])<=e for r in rr)
                for e in EPS},
                "median_training_mse":finite_summary([num(r["training_mse"]) for r in rr])["median"],
                "median_interpolation_mse":finite_summary([num(r["interpolation_mse"]) for r in rr])["median"],
                "median_wider_mse":finite_summary([num(r["wider_mse"]) for r in rr])["median"]}
        base=[result_row(idx,seed,"full","fixed") for seed in ids]
        rand=[idx.get(f"{seed}/full/fixed/SrandDivScale") for seed in ids]
        pairs=[(bool(a) and num(a["training_mse"])<=1e-12 and num(a["interpolation_mse"])<=1e-12,
                bool(b) and num(b["training_mse"])<=1e-12 and num(b["interpolation_mse"])<=1e-12)
               for a,b in zip(base,rand)]
        wins=sum(a and not b for a,b in pairs); losses=sum(b and not a for a,b in pairs)
        secondary[fam]["SdivScale_vs_SrandDivScale"]={"n":len(ids),"wins":wins,"losses":losses,
            "ties":len(ids)-wins-losses,"net":wins-losses,"exact_p":exact_p(wins,losses)}
    old_primary=read(args.retained / "completed-primary.tsv")
    complexity={"capped":{},"fixed":{}}
    for label, src in (("capped",cap_arms),("fixed",fixed_arms)):
        complexity[label]={p:finite_summary([float(r["nodes"]) for r in src
            if r["pool"]==p and r.get("nodes") not in (None, "")]) for p in ("full","top32")}
    # Historical compact records supply node counts for the original 65 capped pairs.
    for p in ("full","top32"):
        values=[float(r[f"{p}_nodes"]) for r in old_primary]
        values.extend(float(r["nodes"]) for r in new_arms if r["pool"]==p)
        complexity["capped"][p]=finite_summary(values)
    raw_roots={"old":out/"previous-raw"/"fresh-confirmation"/"work","new":out/"work"}
    slot_counts=defaultdict(Counter); rank_counts=defaultdict(Counter); fit_cost=defaultdict(list)
    for seed,fam in schedule.items():
        root=raw_roots["old"] if seed < audit.PAUSED else raw_roots["new"]
        if seed > audit.PAUSED and not (root/str(seed)).exists():
            continue
        for pool in ("full","top32"):
            slot=root/str(seed)/"pairs"/pool/f"pair-slots-{seed}.tsv"
            if slot.exists():
                for r in read(slot): slot_counts[fam,pool][r["status"]]+=1
        for pool,mode in (("full","fixed"),("full","cpu-primary"),
                          ("top32","fixed-primary"),("top32","cpu-primary")):
            path=root/str(seed)/f"refit-{pool}"/mode/"stdout.tsv"
            if not path.exists(): continue
            r=next((x for x in read(path) if x["arm"]=="SdivScale"),None)
            if r is None: continue
            kind=f"{pool}/{mode}"
            rank_counts[fam,kind][f"generation-{r['generation']}/rank-{r['rank']}"]+=1
            fit_cost[fam,kind].append({k:r[k] for k in ("loss_attempts","jacobians","linear_solves","fits","scales","stops","generation","rank","nodes","depth")})
    slot_summary={f"{fam}/{pool}":dict(counts) for (fam,pool),counts in slot_counts.items()}
    rank_summary={f"{fam}/{kind}":dict(counts) for (fam,kind),counts in rank_counts.items()}
    fit_summary={}
    for (fam,kind),rr in fit_cost.items():
        fit_summary[f"{fam}/{kind}"]={
            "n":len(rr),
            "totals":{k:sum(int(r[k]) for r in rr) for k in ("loss_attempts","jacobians","linear_solves","fits","scales")},
            "stop_reasons":dict(Counter(s for r in rr for s in r["stops"].split(",") if s)),
            "selected_generation_rank_counts":dict(rank_counts[fam,kind])}
    trace_summary=defaultdict(list)
    pair_work_stats=defaultdict(list)
    for seed,fam in schedule.items():
        root=raw_roots["old"] if seed < audit.PAUSED else raw_roots["new"]
        trace=root/str(seed)/"trace.txt"
        if trace.exists():
            run=[x.split("\t") for x in trace.read_text().splitlines() if x.startswith("RUN\t")]
            if len(run)==1:
                trace_summary[fam].append(dict(seed=seed,candidates=int(run[0][15]),generations=int(run[0][16]),
                                                evolution_loss_attempts=int(run[0][14]),
                                                expression_nodes=int(run[0][23]),expression=run[0][-1]))
        for pool in ("full","top32"):
            path=root/str(seed)/"pairs"/pool/f"pair-work-{seed}.tsv"
            if path.exists():
                rr=read(path)
                if rr:
                    pair_work_stats[fam,pool].append(dict(seed=seed,eligible_terms=max(int(r["valid_features"]) for r in rr),
                       pair_opportunities=sum(int(r["possible_pairs"]) for r in rr),
                       qr_solves=sum(int(r["qr_solves"]) for r in rr),
                       qr_work_units=sum(int(r["qr_work_units"]) for r in rr),
                       pair_vector_peak_bytes=max(int(r["pair_vector_peak_bytes"]) for r in rr)))
    pair_work_summary={f"{fam}/{pool}":{
       "datasets":len(rr),"total_pair_opportunities":sum(x["pair_opportunities"] for x in rr),
       "total_qr_solves":sum(x["qr_solves"] for x in rr),"total_qr_work_units":sum(x["qr_work_units"] for x in rr),
       "maximum_eligible_terms":max(x["eligible_terms"] for x in rr),
       "maximum_pair_vector_bytes":max(x["pair_vector_peak_bytes"] for x in rr)}
       for (fam,pool),rr in pair_work_stats.items()}
    stage_cpu=Counter(); peak_rss=0
    for r in new_proc:
        name=r["name"]
        group=name.split("-",1)[0]
        stage_cpu[group]+=float(r["cpu_s"])
        peak_rss=max(peak_rss,int(r["peak_rss_kb"]))
    for r in old_proc: peak_rss=max(peak_rss,int(r["peak_rss_kb"]))
    error_distributions={}
    for fam,ids in fams.items():
        error_distributions[fam]={}
        for name,selector in (("ordinary-evolution",lambda s:idx.get(f"{s}/ordinary/evolution")),
                              ("full-fixed",lambda s:result_row(idx,s,"full","fixed")),
                              ("top32-fixed",lambda s:result_row(idx,s,"top32","fixed-primary")),
                              ("full-cpu-primary",lambda s:result_row(idx,s,"full","cpu-primary")),
                              ("top32-cpu-primary",lambda s:result_row(idx,s,"top32","cpu-primary"))):
            selected=[selector(s) for s in ids]; selected=[r for r in selected if r]
            distribution={"observed_n":len(selected)}
            distribution.update({split:finite_summary([num(r[key]) for r in selected])
                for split,key in (("training_mse","training_mse"),("interpolation_mse","interpolation_mse"),
                                  ("wider_mse","wider_mse"),("outside_mse","outside_mse"))})
            error_distributions[fam][name]=distribution
    # Direct evidence categories: interval checking is one-sided and cannot prove identity.
    dispositions=defaultdict(Counter)
    score_by_id={r["id"]:r for r in scored}
    for ident,w in witnesses.items():
        parts=ident.split("/"); seed=int(parts[0]); fam=schedule[seed]
        if len(parts)==2 and parts[1]=="wrong": kind="wrong-control"
        elif len(parts)==3 and parts[1]=="ordinary": kind="ordinary-evolution"
        else: kind=f"assembled-{parts[1]}-{parts[2]}"
        dispositions[fam,kind][w["status"]]+=1
    ordinary={fam:dict(rows=0,hits={str(e):0 for e in EPS},invalid_interp=0,invalid_wider=0) for fam in fams}
    controls={fam:dict(rows=0,hits={str(e):0 for e in EPS},invalid_interp=0,invalid_wider=0) for fam in fams}
    for r in scored:
        parts=r["id"].split("/"); seed=int(parts[0]); fam=schedule[seed]
        group=ordinary[fam] if len(parts)>=3 and parts[1]=="ordinary" else controls[fam] if len(parts)==2 and parts[1]=="wrong" else None
        if group is None: continue
        group["rows"]+=1; ti=num(r["training_mse"]); ii=num(r["interpolation_mse"]); wi=num(r["wider_mse"])
        group["invalid_interp"]+=not math.isfinite(ii); group["invalid_wider"]+=not math.isfinite(wi)
        for e in EPS: group["hits"][str(e)]+=math.isfinite(ti) and math.isfinite(ii) and ti<=e and ii<=e
    for fam,group in controls.items():
        rr=[r for r in scored if len(r["id"].split("/"))==2 and r["id"].endswith("/wrong")
            and schedule[int(r["seed"])]==fam]
        for key in ("training_mse","interpolation_mse","wider_mse","outside_mse"):
            group[key]=finite_summary([num(r[key]) for r in rr])
    disp={f"{fam}/{kind}":dict(v) for (fam,kind),v in dispositions.items()}
    summary=dict(archive_reproduction={"top32_joint":10,"full_joint":31,"net":21,
                      "fresh_record_reconciliation":"audited before continuation; source tables preserved"},
      scheduled={"log_radical":40,"exp_product3":40,"pooled":80},
      observed_primary_pairs={fam:results[fam]["capped"]["observed_pairs"] for fam in fams},
      failed_or_missing_ids=[audit.FIRST], per_family=results, pooled=pooled,
      ordinary_evolution=ordinary, wrong_law_controls=controls,
      secondary_full_fixed=secondary,
      expression_node_counts=complexity,
      error_distributions=error_distributions,
      pair_slot_status_counts=slot_summary,
      selected_pair_component_ranks=rank_summary,
      primary_fit_work=fit_summary,
      trace_counts={fam:{"traces":len(rr),"candidate_evaluations_total":sum(x["candidates"] for x in rr),
                         "candidate_evaluations_median":finite_summary([x["candidates"] for x in rr])["median"],
                         "evolution_loss_attempts_total":sum(x["evolution_loss_attempts"] for x in rr),
                         "generation_counts":dict(Counter(x["generations"] for x in rr))} for fam,rr in trace_summary.items()},
      pair_work=pair_work_summary,
      continuation_stage_cpu_s=dict(stage_cpu),
      maximum_sampled_process_rss_kb=peak_rss,
      capped_arm_ceiling_violations=sum(r["within_ceiling"]=="0" for r in cap_arms),
      fixed_work_arm_ceiling_violations=sum(float(r["total_cpu_s"])>6.0 for r in fixed_arms),
      witness_dispositions=disp,
      witness_unresolved_ids=[ident for ident,row in witnesses.items() if row["status"]=="unresolved"],
      witness_proved_equivalent=0,
      continuation_process_cpu_s=float(json.loads((out/"summary.json").read_text())["meter_cpu_s"]),
      continuation_process_elapsed_s=float(json.loads((out/"summary.json").read_text())["meter_wall_s"]),
      raw_score_rows=len(scored), witness_rows=len(witnesses),
      score_binding=score_binding,
      preflight_failure_charge_s={"cpu":2,"elapsed":2})
    (analysis/"summary.json").write_text(json.dumps(json_safe(summary),indent=2,allow_nan=False)+"\n")
    text=render(summary)
    (analysis/"summary.md").write_text(text)
    elapsed=time.monotonic()-t0; cpu=time.process_time()-cpu0
    (analysis/"analysis-runtime.tsv").write_text("process_cpu_s\telapsed_s\n"+f"{cpu:.9f}\t{elapsed:.9f}\n")
    print(f"summary={analysis/'summary.json'} analysis_cpu_s={cpu:.9f} elapsed_s={elapsed:.9f}")


def render(s):
    out=["# Nonlinear full-pool continuation results", "",
         "The fixed scheduled denominator is 40 datasets per family / 80 pooled. Missing scores remain separate from invalid predictions. `1e-12` recovery is joint training and interpolation numerical agreement, not equation identity. The interval checker can disprove a real-function identity, never prove one.",
         "", "## Capped primary results", "", "| Family | Scheduled | Observed pairs | Full/top32 hits | Wins/losses/ties | Exact p | Net | Missing | Invalid interp full/top32 | Invalid wider full/top32 | Outside median full/top32 | Missing-as-inf/zero ratio |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for fam, v in s["per_family"].items():
        x=v["capped"]; med=x["wider_median_observed"]; sens=x["wider_median_missing_as_inf_full_zero_top32"]
        out.append(f"| {fam} | {x['n']} | {x['observed_pairs']} | {x['full_hits']}/{x['top32_hits']} | {x['wins']}/{x['losses']}/{x['ties']} | {x['exact_discordance_p']:.6g} | {x['net']} | {len(x['missing_pair_ids'])} | {x['invalid_interpolation'].get('full',0)}/{x['invalid_interpolation'].get('top32',0)} | {x['invalid_wider'].get('full',0)}/{x['invalid_wider'].get('top32',0)} | {med.get('full')}/{med.get('top32')} | {sens['floor_ratio']} |")
    x=s["pooled"]["capped"]
    out += ["",f"Pooled capped result: {x['full_hits']}/{x['top32_hits']} hits; paired wins/losses/ties {x['wins']}/{x['losses']}/{x['ties']}; exact two-sided discordance p={x['exact_discordance_p']:.8g}; net {x['net']}; conservative exact paired risk-difference 95% interval `{x['exact_conservative_paired_risk_difference_95']}`.",
            "", "The confidence interval is the frozen conservative construction: exact Clopper–Pearson inversion for discordance and conditional win probability, each at 97.5%, transformed as `q*(2*theta-1)` with Bonferroni coverage. It is intentionally wider than a score interval; it is not a bootstrap.",
            "", "## Fixed-work comparison", "", "| Family | Full/top32 hits | Wins/losses/ties | Exact p | Net | Missing |", "|---|---:|---:|---:|---:|---:|"]
    for fam,v in s["per_family"].items():
        z=v["fixed"]; out.append(f"| {fam} | {z['full_hits']}/{z['top32_hits']} | {z['wins']}/{z['losses']}/{z['ties']} | {z['exact_discordance_p']:.6g} | {z['net']} | {len(z['missing_pair_ids'])} |")
    out += ["", "## Identity and controls", "", "No expression was proved equivalent. See `witness-status.tsv` and `scored.tsv` for every candidate ID, score and interval disposition. `ordinary-evolution` is the published ordinary trajectory incumbent; `assembled-full` / `assembled-top32` are independently fitted two-feature assembly outputs. Wrong-law control outcomes are separate and never enter candidate selection.", "", f"Interval checker dispositions: {json.dumps(s['witness_dispositions'],sort_keys=True)}.", f"Unresolved IDs: {s['witness_unresolved_ids']}.", "", "## Resource accounting", "", f"Continuation meter (including four-second pre-meter charge): {s['continuation_process_cpu_s']:.9f} process CPU seconds and {s['continuation_process_elapsed_s']:.9f} elapsed seconds. The original task charge of 1,200.288636 CPU seconds is unchanged and separately reported. Per-arm CPU and fixed-work totals are in `summary.json`; all raw process entries are preserved.", "", "## Decision", "", "Acceptance is evaluated against every frozen gate, including family guards and outside-domain errors. The report retains the failed `2026129401` as missing; it was not retried. See the accompanying `REPORT.md` for the final gate-by-gate decision and limitations.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
