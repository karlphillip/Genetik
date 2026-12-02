#!/usr/bin/env python3
import json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
rows=[json.loads(s) for s in (ROOT/'outputs/assessment-corrected-v1.jsonl').read_text().splitlines() if s]
for row in rows:
 row['assessment']=row.get('corrected_assessment',{})
def norm(r):return r.get('assessment',{}).get('heldout_normalized_rmse_rmse_over_max_1_training_rms')
def rec(r):return r.get('assessment',{}).get('recovered')
search=[r for r in rows if r.get('method')=='ordinary_search'];controls=[r for r in rows if r.get('method')=='rational_control']
ctl={r['task']:r for r in controls}
def fmt(v):return '—' if v is None else f'{v:.6g}'
def full_expr(s):return (s or '—').replace('|','\\|').replace('\n',' ')
lines=['# Three-framework symbolic search scorecard','','Retrospective scores use the additive bounded offline assessor; the originally frozen symbolic assessor exhausted resources on a simplification case and produced no output. See the report for the distinction.','','Native-prediction correction: the Genetik rational control uses the saved `public_model_predictions` field. All 96 training rows match the exported equation exactly (0 mismatches; maximum absolute difference 0). The mixed rational control has no exported model; its comparisons remain unavailable. This correction leaves all 19 held-out scores and paired outcomes unchanged.','',f"Base: `{json.loads((ROOT/'plan/study-protocol.json').read_text())['base_sha']}`. Scores are computed from the frozen winner file.",'','Normalized error is held-out RMSE divided by `max(1, RMS(training targets))`; recovery is `<= 1e-6`. Expression size counts each terminal and each unary/binary node once. Whole-domain checks preserve source division nodes and certify polynomial divisor roots on closed `[-1,1]` where supported; unsupported source divisors remain uncertain.','', '## Search outcomes','', '| Task | Framework | Seed | Process status | Equation | Norm. RMSE | Recovered | Nodes | Domain | Startup s | Search/fit s | End-to-end CPU s | Wall s | Native work |','|---|---|---:|---|---|---:|:---:|---:|---|---:|---:|---:|---:|---|']
for r in search:
 a=r.get('assessment',{});ad=r.get('adapter') or {};sup=r.get('supervisor') or {};native=ad.get('native_evaluation_counter')
 if r['framework']=='Genetik':native=f"{ad.get('candidate_evaluations','—')} candidates; {ad.get('training_loss_attempts','—')} loss attempts"
 elif r['framework']=='PySR':native='not exposed'
 elif native is not None:native=f"{native} candidate-fitness evals; {ad.get('native_residual_evaluations','—')} residual evals; {ad.get('native_jacobian_evaluations','—')} Jacobian evals"
 lines.append(f"| {r['task']} | {r['framework']} | {r['seed']} | {r['status']}; {'captured' if r.get('equation_captured') else 'missing'} | `{full_expr(r.get('expression'))}` | {fmt(norm(r))} | {'yes' if rec(r) is True else ('no' if rec(r) is False else '—')} | {a.get('common_expression_nodes_signed_numeric_literal_is_one_terminal','—')} | {a.get('domain',{}).get('status','—')} | {fmt(ad.get('startup_seconds'))} | {fmt(ad.get('search_seconds',ad.get('search_and_fit_seconds')))} | {fmt(sup.get('cpu_seconds'))} | {fmt(sup.get('wall_seconds'))} | {native or 'unavailable'} |")
lines += ['', '## Per-task framework totals','', '| Task | Framework | Usable models | Numerical recoveries | Structural exact proofs | Timeouts | Missing candidates | CPU s (sum) | Wall s (sum) |', '|---|---|---:|---:|---:|---:|---:|---:|---:|']
for task in ('rational','mixed'):
 for fw in ('Genetik','PySR','PyOperon'):
  rs=[r for r in search if r['task']==task and r['framework']==fw];cpu=sum((r.get('supervisor') or {}).get('cpu_seconds',0) for r in rs);wall=sum((r.get('supervisor') or {}).get('wall_seconds',0) for r in rs)
  lines.append(f"| {task} | {fw} | {sum(bool(r.get('equation_captured')) for r in rs)}/3 | {sum(rec(r) is True for r in rs)}/3 | {sum(r.get('assessment',{}).get('exact_equivalence')=='proved' for r in rs)}/3 | {sum(r.get('status')=='wall_timeout' for r in rs)} | {sum(not r.get('equation_captured') for r in rs)} | {cpu:.6g} | {wall:.6g} |")
lines += ['', '## Paired held-out comparisons','', 'Pairwise search comparisons use the same task and seed. `Incomplete` counts pairs with a missing or unscorable normalized error.','', '| Task | Pair | Better | Tied | Worse | Incomplete |', '|---|---|---:|---:|---:|---:|']
paired={}
for task in ('rational','mixed'):
 paired[task]={}
 for i,left in enumerate(('Genetik','PySR','PyOperon')):
  for right in ('Genetik','PySR','PyOperon')[i+1:]:
   counts={'better':0,'tied':0,'worse':0,'incomplete':0}
   for seed in (98231,98232,98233):
    a=next(r for r in search if r['task']==task and r['framework']==left and r['seed']==seed);b=next(r for r in search if r['task']==task and r['framework']==right and r['seed']==seed);x,y=norm(a),norm(b)
    if x is None or y is None:counts['incomplete']+=1
    elif math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-15):counts['tied']+=1
    elif x<y:counts['better']+=1
    else:counts['worse']+=1
   paired[task][f'{left}_vs_{right}']=counts
   lines.append(f"| {task} | {left} vs {right} | {counts['better']} | {counts['tied']} | {counts['worse']} | {counts['incomplete']} |")
lines += ['', '## Search versus standalone rational fitter','', 'The fitter ran once per task, outside every evolutionary population.','', '| Task | Control equation | Control norm. RMSE | Control recovered | Search beating control | Ties | Worse | Incomplete |', '|---|---|---:|:---:|---:|---:|---:|---:|']
control_comp={}
for task in ('rational','mixed'):
 c=ctl[task];cn=norm(c);group=[r for r in search if r['task']==task];counts={'better':0,'tied':0,'worse':0,'incomplete':0}
 for r in group:
  n=norm(r)
  if n is None or cn is None:counts['incomplete']+=1
  elif math.isclose(n,cn,rel_tol=1e-12,abs_tol=1e-15):counts['tied']+=1
  elif n<cn:counts['better']+=1
  else:counts['worse']+=1
 control_comp[task]=counts
 lines.append(f"| {task} | `{full_expr(c.get('expression'))}` | {fmt(cn)} | {'yes' if rec(c) else 'no'} | {counts['better']} | {counts['tied']} | {counts['worse']} | {counts['incomplete']} |")
lines += ['', '## Separate control cost','', '| Task | Equation | Norm. RMSE | Recovered | Process | CPU s | Wall s | Fitting loss attempts | LM objective/Jacobian |', '|---|---|---:|:---:|---|---:|---:|---:|---|']
for c in controls:
 a=c.get('adapter') or {};sup=c.get('supervisor') or {}
 lines.append(f"| {c['task']} | `{full_expr(c.get('expression'))}` | {fmt(norm(c))} | {'yes' if rec(c) else 'no'} | {c['status']} | {fmt(sup.get('cpu_seconds'))} | {fmt(sup.get('wall_seconds'))} | {a.get('fitting_loss_attempts','—')} | {a.get('lm_objective_evaluations','—')}/{a.get('lm_jacobian_evaluations','—')} |")
lines += ['', 'Structural recovery means symbolic equality was proved while source-level divisors remained valid. Operator-family recognition is reported separately in the JSON assessment; held-out numerical recovery does not establish exact structure. A domain result of `uncertain` is retained where the assessor cannot certify all source-level restrictions.','', 'The saved PyOperon native-vector mismatches remain: rational seed `98232`, training row 11 (zero-based; max difference `2.27165595e-7`), and mixed seed `98231`, rows 3, 4, 5, 8, 10, 18, 25, 28, 35, 38, 42, 44, 47, 53, 68, 73, 75, 82, 94 (max difference `5.65740820e-7`), under `rtol=2e-7`, `atol=2e-7`.','']
(ROOT/'results').mkdir(exist_ok=True);(ROOT/'results/SCORECARD.md').write_text('\n'.join(lines))
(ROOT/'outputs/aggregation.json').write_text(json.dumps({'paired_comparisons':paired,'search_vs_rational_control':control_comp,'rows':len(rows)},indent=2)+'\n')
print(json.dumps({'scorecard':'results/SCORECARD.md','assessment_rows':len(rows),'searches':len(search),'controls':len(controls)}))
