#!/usr/bin/env python3
"""Render the frozen study scorecard and narrative from derived evidence."""
import csv,json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
plan=json.loads((R/"plan/study-plan.json").read_text())
frozen=json.loads((R/"results/frozen-selectors.json").read_text())
assess=json.loads((R/"results/assessment.json").read_text())
struct=json.loads((R/"results/structure-assessment.json").read_text())
statuses={}
for x in frozen["runs"]:
    receipt=json.loads((R/"frozen"/"runs"/x["run_id"]/"receipt.json").read_text())
    x["process_group_cpu_seconds"]=receipt.get("worker_process_tree_cpu_seconds")
    x["elapsed_seconds"]=receipt.get("total_invocation_wall_seconds")
    statuses[x["run_id"]]=x
scoremap={(x["run_id"],x["selector"]):x for x in assess["rows"]}
structmap={x["run_id"]:x for x in struct["structural_rows"]}

def fmt(v):return "—" if v is None else format(v,".9g")
def esc(s):return str(s).replace("|","\\|").replace("\n"," ")
lines=["# Scorecard: simplest valid candidate from the same search", "",
       f"Base SHA: `{plan['base_sha']}`. All results are evidence-only; no production defaults changed.", "",
       "## Per-seed outcomes", "",
       "The table includes both selections from every trajectory, including timeout/missing records. Node size is `Expression::nodeCount`: each operator and terminal costs one node; signed numeric literals count as one terminal. Held-out NRMSE is held-out RMSE / max(1, training-target RMS). Recovery is NRMSE ≤ 1e-6. `valid_proven` checks every original source-level divisor on closed [-1,1].", "",
       "| Task/seed | Process | Search stop | Candidate evals | Process-tree CPU s | Elapsed s | Selector | Nodes | Training NRMSE | Held-out NRMSE | Recovery | Original divisors | Equation |",
       "|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---|"]
for item in plan["balanced_run_order"]:
    rid=item["run_id"];f=statuses[rid]
    for selector,label in (("ordinary_lowest_training_loss","lowest training loss"),("simplest_valid_training_qualifier","simplest valid qualifier")):
        s=scoremap[(rid,selector)]
        eq="—" if not s["equation"] else "`"+esc(s["equation"])+"`"
        lines.append(f"| {item['task']}/{item['seed']} | {f['process_status']} | {f.get('search_stop') or 'unknown'} | {f.get('candidate_evaluations') if f.get('candidate_evaluations') is not None else 'unknown'} | {fmt(f.get('process_group_cpu_seconds'))} | {fmt(f.get('elapsed_seconds'))} | {label} | {s['nodes'] if s['nodes'] is not None else '—'} | {fmt(s['training_normalized_rmse'])} | {fmt(s['normalized_rmse'])} | {'yes' if s['recovered'] else 'no'} | {s['domain']['status']} | {eq} |")
lines += ["", "## Paired decisions", "", "A pair is complete only when both selectors produced an equation. Absolute NRMSE differences ≤ 1e-12 are ties.", "",
          "| Task | Seed | Lowest-loss NRMSE | Simplest NRMSE | Δ simplest − lowest | Result |", "|---|---:|---:|---:|---:|---|"]
for task in ("A","B"):
    for p in assess["pairs"][task]:lines.append(f"| {task} | {p['seed']} | {fmt(p['lowest_normalized_rmse'])} | {fmt(p['simplest_normalized_rmse'])} | {fmt(p['delta_simplest_minus_lowest'])} | {p['outcome']} |")

lines += ["", "## Summary", "",
          "| Task | Planned seeds | Search equations captured | Lowest-loss recoveries | Simplest-selector recoveries | Complete pairs (simpler lower / tie / higher) | Incomplete |",
          "|---|---:|---:|---:|---:|---:|---:|"]
for task in ("A","B"):
    taskruns=[x for x in frozen["runs"] if x["task"]==task]
    pairs=assess["pairs"][task]
    complete=[x for x in pairs if x["outcome"]!="incomplete"]
    parts=[sum(x["outcome"]==n for x in complete) for n in ("simplest_lower_error","tie","simplest_higher_error")]
    lowrec=sum(scoremap[(x["run_id"],"ordinary_lowest_training_loss")]["recovered"] for x in taskruns)
    simplerec=sum(scoremap[(x["run_id"],"simplest_valid_training_qualifier")]["recovered"] for x in taskruns)
    captured=sum(x["equation_available"] for x in taskruns)
    lines.append(f"| {task} | 4 | {captured}/4 | {lowrec}/4 | {simplerec}/4 | {parts[0]} / {parts[1]} / {parts[2]} | {4-len(complete)} |")

lines += ["", "## Qualification and interpretation", "",
          "Synthetic-only bounded qualification used a distinct 31-row `0.41 + 0.33*sin(0.73*x)` training fixture and 32 disjoint held-out rows. The actual Release adapter ran 18,537 candidate evaluations in 5.00 seconds, returned 25 shared selector candidates, and the independent synthetic scorer confirmed both outputs. The lowest-loss equation had 8 nodes and NRMSE 1.17e-16; the simplest qualifying equation had 5 nodes and NRMSE 0.003156. Both were valid on the domain. No additional fitting or prediction work was charged for selecting between the already-scored candidates.", "",
          "The frozen candidate set is the union of public best-seen and final committed Pareto-frontier records. It is not a full historical evaluation log. A recognizable formula found in this set can establish that search generated it and selection passed it over. No matching form appeared in the returned sets for the two captured target searches. Their absence cannot establish that the search never evaluated such a form earlier; that distinction remains unresolved.", "",
          "For the two captured target pairs, the simplest selector reduced expression size from 31 to 5 nodes (A/202612602) and 24 to 8 (B/202612611). Both simplest equations were source-domain-valid but had worse held-out NRMSE than their lowest-loss companions: 0.00593476 vs 2.45e-8 for A, and 0.00358466 vs 5.32e-8 for B. Both lowest-loss models met numerical recovery; neither simplest model did. The six other pairs are incomplete because the process timed out before exporting an equation. Thus this screen shows smaller valid candidates at modest finite error in two captured trajectories, but does not show comparable accuracy at the 1e-6 recovery threshold.", "",
          "Exact generating-form identity was false for all four captured selections. For task A the denominator-scale-normalized maximum coefficient differences were 0.11 and 0.4014 for the lowest-loss and simplest outputs. Task B coefficient agreement was not decidable for those equations because their sine terms did not match the target frequency structure. No approximate coefficient match met the frozen 0.01 criterion.", "",
          "## Process and work accounting", "",
          "Eight target launches consumed all eight authorized slots. Two processes completed at the planned 100-second cooperative stop; six reached the 117-second worker cutoff (outer receipts about 120 seconds) without an equation. No timeout was replaced or rerun. Receipt-reconciled bounded-runner charges were 932.662 CPU seconds and 931.541 wall seconds across nine reserved invocations (one preflight and eight searches); the per-invocation values are preserved in `ledger-reconciliation.json`. Four planned post-search package invocations remained unused because the original stage wrapper could not read empty stdout from timeout receipts. The captured selectors were frozen in the additive offline file before held-out assessment, then scored independently. Missing candidates remain no recovery. For timed-out processes the adapter-native stop and candidate count are unknown; process-tree CPU and elapsed are in the raw receipts.", "",
          "## Structural and domain evidence", "",
          "The assessor checks equations before cancellation. All four captured outputs were `valid_proven` on [-1,1]. The exact symbolic checker allows algebraic rearrangement and rational rescaling while retaining source-divisor checks. It found no exact identity with either generating form. Candidate-record coverage is explicitly partial; no claim that a form was never evaluated is supported.", "",
          "## Recommendation", "",
          "Keep the ordinary lowest-loss selector as the default. Offer a complexity threshold selector only as an explicit user choice with the accuracy tolerance shown: in the two complete pairs it reduced node count substantially but traded away numerical recovery. The six missing trajectories and incomplete historical trace prevent a stronger claim.", ""]
(R/"results/SCORECARD.md").write_text("\n".join(lines))

with (R/"results/scorecard.csv").open("w",newline="") as f:
    w=csv.writer(f,lineterminator="\n");w.writerow(["task","seed","process_status","selector","candidate_evaluations","equation_available","equation","nodes","training_normalized_rmse","heldout_rmse","normalized_rmse","recovered","domain_status","identity_after_cancellation","approximate_coefficient_difference"])
    for item in plan["balanced_run_order"]:
        rid=item["run_id"];fr=statuses[rid];st=structmap[rid]
        for selector in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
            s=scoremap[(rid,selector)];sv=st["selected_outputs"][selector]
            w.writerow([item["task"],item["seed"],fr["process_status"],selector,fr["candidate_evaluations"],s["model_available"],s["equation"],s["nodes"],s["training_normalized_rmse"],s["heldout_rmse"],s["normalized_rmse"],s["recovered"],s["domain"]["status"],sv["identity_after_cancellation"] if sv else None,sv["approximate_coefficient_agreement"].get("max_abs_coefficient_difference") if sv else None])

with (R/"results/paired-outcomes.csv").open("w",newline="") as f:
    w=csv.writer(f,lineterminator="\n");w.writerow(["task","seed","lowest_loss_normalized_rmse","simplest_normalized_rmse","delta_simplest_minus_lowest","outcome"])
    for task in ("A","B"):
        for p in assess["pairs"][task]:w.writerow([task,p["seed"],p["lowest_normalized_rmse"],p["simplest_normalized_rmse"],p["delta_simplest_minus_lowest"],p["outcome"]])

(R/"results/REPORT.md").write_text("\n".join(lines))
print("rendered 16 model rows and 8 paired decisions")
