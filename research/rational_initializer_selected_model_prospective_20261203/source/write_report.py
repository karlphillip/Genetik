#!/usr/bin/env python3
"""Render concise study report from frozen scorecard data."""
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
rows=list(csv.DictReader((ROOT/'results/scorecard.csv').open()))
pairs=list(csv.DictReader((ROOT/'results/paired-outcomes.csv').open()))
plan=json.loads((ROOT/'plan/frozen-study-plan.json').read_text())

def fmt(v):
    if v in ('',None): return '—'
    try: return f'{float(v):.12g}'
    except (ValueError,TypeError): return str(v)
def esc(s): return str(s or '—').replace('|','\\|')

parts=[]
parts += ["# Prospective rational-initializer comparison", "",
 f"Base SHA: `{plan['base_sha']}`. Protocol frozen at `{plan['protocol_frozen_at_utc']}` before target execution.",
 "The authorized campaign was 16 target searches: two tasks, four paired seeds per task, two arms. All 16 run IDs were launched once by the frozen bounded runner; all 16 produced a receipt and model output. No target launch was retried.",
 "",
 "The earlier invalidated 26-search study remains preserved in its prior worktree and ledger, with its closure note. It is not included in this scorecard.","",
 "## Protocol and qualification", "",
 "The pinned synthetic-only launcher, approved 31-row fixture, and existing write-once 3,800-unit budget lock were hash-verified before target CSVs were staged. The current binary reproduced the qualified synthetic result: initializer `resource_limit` / `design operation allowance`, 3,689 initializer work units, admitted fitted model, and a reduced denominator still dependent on `x`. The alternate-fixture rejection regression passed.",
 "",
 "Training used `x_i=-1+2*i/30`, 31 rows; held-out inputs were `x_j=-1+2*(j+0.5)/32`, 32 disjoint rows. Each call used the same binary and same 3,800 initializer work cap, 120 search candidate evaluations, 3,000 training-loss attempts, one reserved initializer slot, arithmetic +, −, ×, ÷, `sin`, and `powi`, continuous constants in [-8,8], and ordinary LM. Each invocation had one CPU, a 30-second CPU limit, and 60-second wall limit.",
 "",
 "The mean arm called the same rational fitter once and charged it, retained its selected model for audit, and offered the training-target mean divided by 1. The selected arm called the same fitter once and offered its selected model. The adapter captured the fitted model, offered expression, admission result, and final winner. Search and fitting received training rows only. Held-out scoring began after the 16 winners were frozen.",
 "",
 "## Targets", "",
 "- **A, pole-free rational:** `(0.71 - 0.23*x + 0.17*x^2) / (1.65 + 0.28*x - 0.11*x^2)` on closed [-1,1]. Its denominator minimum is 1.26.",
 "- **B, rational plus sine:** `(0.42 + 0.13*x - 0.07*x^2) / (1.8 + 0.18*x + 0.12*x^2) + 0.29*sin(1.35*x + 0.2)` on closed [-1,1]. The rational denominator minimum is 1.7325.",
 "",
 "## Fitted rational models", "",
 "Both arms selected the same training-only rational fit for each task on all four seeds. All 16 fitter calls stopped at `ResourceLimit` with detail `design operation allowance` and charged 3,689 initializer work units. Every offered expression was admitted.",
 "",
 "| Task | Fitter-selected equation | Reduced denominator | Depends on x after cancellation? | Original-divisor domain result |",
 "|---|---|---|---|---|"]
for task in 'AB':
    rr=next(r for r in rows if r['task']==task)
    parts.append(f"| {task} | `{rr['fitter_selected_equation']}` | `{rr['fitted_denominator_after_cancellation']}` | {rr['fitted_denominator_depends_on_x']} | {rr['fitted_original_divisor_status']} |")
parts += ["", "The denominator classification used exact rational arithmetic on the printed decimal coefficients after cancellation. Domain status checks each original source divisor over the full closed interval using the assessor's interval proof; both fitted models are `valid_proven`.",
 "",
 "## Paired held-out results", "",
 "Metric: held-out RMSE divided by `max(1, training-target RMS)`. Recovery threshold: <= 1e-6. A paired tie is an absolute score difference <= 1e-12. Delta is selected-arm final error minus mean-arm final error.",
 "",
 "| Task | Seed | Mean final NRMSE | Selected final NRMSE | Selected − mean | Pair | Mean recovered | Selected recovered |",
 "|---|---:|---:|---:|---:|---|---|---|"]
for p in pairs:
    parts.append(f"| {p['task']} | {p['seed']} | {fmt(p['mean_normalized_rmse'])} | {fmt(p['selected_normalized_rmse'])} | {fmt(p['selected_minus_mean'])} | {p['outcome']} | {p['mean_recovered']} | {p['selected_recovered']} |")
parts += ["", "The selected initializer improved the final held-out score in 4/4 pairs on A and 4/4 on B; there were no ties, losses, or incomplete pairs. Neither arm recovered either target at the 1e-6 threshold: 0/4 on each task in each arm.",
 "",
 "## Offered seed to winner", "",
 "Each row below gives offered-seed NRMSE -> final-winner NRMSE and the difference (winner minus offered). Full equations and per-run work/time counters are in [`scorecard.csv`](scorecard.csv). `selected` winners equal the fitter-selected equation for all seeds; `mean` offered seeds are the task-specific training mean divided by 1.",
 "",
 "| Task | Seed | Arm | Offered NRMSE | Winner NRMSE | Change | Offered admitted | Winner equation |",
 "|---|---:|---|---:|---:|---:|---|---|"]
for r in rows:
    parts.append(f"| {r['task']} | {r['seed']} | {r['arm']} | {fmt(r['offered_normalized_rmse'])} | {fmt(r['winner_normalized_rmse'])} | {fmt(r['winner_score_change_vs_offered'])} | {r['initializer_admitted']} | `{esc(r['winner_equation'])}` |")
parts += ["", "## Work and CPU", "",
 "The CSV reports per invocation: initializer work units and CPU, fitting-loss attempts, LM objective/Jacobian/math-operation counters, candidate evaluations, search loss/row attempts, search CPU, total executable CPU, and bounded charged CPU/wall time. The 3,689-unit initializer charge was identical across all arms. Aggregated by task/arm:",
 "", "| Task | Arm | Initializer work units | Fitting loss attempts | LM objective evals | LM Jacobians | LM math ops | Search loss attempts | Initializer CPU s | Search CPU s | Total CPU s |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for task in 'AB':
 for arm in ('mean','selected'):
    group=[r for r in rows if r['task']==task and r['arm']==arm]
    sums={k:sum(float(r[k] or 0) for r in group) for k in ('initializer_work_units','fitting_loss_attempts','lm_objective_evaluations','lm_jacobian_evaluations','lm_math_operations','search_loss_attempts','initializer_cpu_seconds','search_cpu_seconds','total_cpu_seconds')}
    parts.append(f"| {task} | {arm} | {int(sums['initializer_work_units'])} | {int(sums['fitting_loss_attempts'])} | {int(sums['lm_objective_evaluations'])} | {int(sums['lm_jacobian_evaluations'])} | {int(sums['lm_math_operations'])} | {int(sums['search_loss_attempts'])} | {fmt(sums['initializer_cpu_seconds'])} | {fmt(sums['search_cpu_seconds'])} | {fmt(sums['total_cpu_seconds'])} |")
parts += ["", "Search candidate evaluations were 120 per run. These figures keep initializer work separate from search work. End-to-end bounded charges, including supervisor overhead, are retained per run in the scorecard and receipts.",
 "", "## Evidence and verification", "",
 "The read-only `source/verify_evidence.py` checks the frozen protocol and artifact hashes, checks all 16 winner outputs against their receipts, independently recomputes offered and final model scores from saved rows, and recomputes paired decisions from those scores. The earlier closure note and ledger are pinned by hash and remain in the separate closed-study worktree.",
 ""]
(ROOT/'results/REPORT.md').write_text('\n'.join(parts))
print(ROOT/'results/REPORT.md')
