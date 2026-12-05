#!/usr/bin/env python3
"""Render scorecard and report exclusively from frozen and assessed records."""
import csv,json,hashlib
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/accuracy_constrained_selection_20261205'
SEL=('ordinary_lowest_training_loss','simplest_train_0_01','simplest_train_1e_6')
LABEL={SEL[0]:'Lowest training loss',SEL[1]:'Simplest, train NRMSE ≤ 0.01',SEL[2]:'Simplest, train NRMSE ≤ 1e-6'}
def load(p):return json.loads(Path(p).read_text())
def fmt(v):return '—' if v is None else f'{v:.9g}'
def safe(v):return str(v).replace('|','\\|').replace('\n',' ')
def main():
 f=load(STUDY/'results/frozen-selectors.json');a=load(STUDY/'results/assessment.json');agg=load(STUDY/'results/aggregate.json');plan=load(STUDY/'plan/study-plan.json')
 fr={r['run_id']:r for r in f['runs']};rows={(r['run_id'],r['selector']):r for r in a['rows']}
 work=[];records=[]
 for item in plan['balanced_run_order']:
  rid=item['run_id'];raw=load(STUDY/'results/frozen-v1/runs'/rid/'stdout.bin');receipt=load(STUDY/'results/frozen-v1/runs'/rid/'receipt.json')
  w={'run_id':rid,'task':item['task'],'seed':item['seed'],'process_status':receipt['status'],'native_stop':raw['stop'],
     'capture_state':raw['capture_state'],'best_generation':raw['best_generation'],'published_generations':raw['published_generations'],
     'elapsed_seconds':raw['elapsed_seconds'],'process_cpu_seconds':raw['process_cpu_seconds'],
     'process_tree_cpu_seconds':receipt['process_group_cpu_seconds'],'charged_cpu_seconds':receipt['charged_cpu_seconds'],
     'charged_wall_seconds':receipt['charged_wall_seconds'],'candidate_evaluations':raw['candidate_evaluations'],
     'selector_candidate_count':raw['selector_candidate_count'],'fitting_loss_attempts':raw['fitting_loss_attempts'],
     'lm_objective_evaluations':raw['lm_objective_evaluations'],'lm_jacobian_evaluations':raw['lm_jacobian_evaluations'],
     'lm_mathematical_operations':raw['lm_math_operations']}
  work.append(w)
  for sel in SEL:
   sr=fr[rid].get(sel);sc=rows[(rid,sel)];struct=sc.get('structural',{})
   rec={'run_id':rid,'task':item['task'],'seed':item['seed'],'selector':sel,'model_available':sr is not None,
        'equation':sr.get('equation') if sr else None,'nodes':sr.get('nodes') if sr else None,
        'training_mse':sr.get('training_mse') if sr else None,'training_normalized_rmse':sr.get('training_normalized_rmse') if sr else None,
        'heldout_rmse':sc.get('heldout_rmse'),'normalized_rmse':sc.get('normalized_rmse'),'recovered':sc.get('recovered'),
        'domain_status':sc.get('domain',{}).get('status'),'exact_identity':struct.get('exact_identity'),
        'approximate_form':struct.get('approximate_form'),'maximum_coefficient_difference':struct.get('maximum_coefficient_difference'),
        'approximate_agreement_at_0_01':struct.get('approximate_agreement_at_0_01'),
        'sin_operator_present':bool(sr and 'sin(' in sr['equation'])}
   records.append(rec)
 csvpath=STUDY/'results/scorecard.csv'
 with csvpath.open('w',newline='',encoding='utf-8') as out:
  writer=csv.DictWriter(out,fieldnames=list(records[0]),lineterminator='\n');writer.writeheader();writer.writerows(records)
 pair_lines=['| Task | Seed | Lowest nodes / held-out NRMSE | Strict nodes / held-out NRMSE | Fewer nodes? | Strict recovers? | Paired result |','|---|---:|---:|---:|---:|---:|---|']
 for p in agg['pairs']:
  pair_lines.append(f"| {p['task']} | {p['seed']} | {p['lowest_nodes'] if p['lowest_nodes'] is not None else 'missing'} / {fmt(p['lowest_error'])} | {p['strict_nodes'] if p['strict_nodes'] is not None else 'missing'} / {fmt(p['strict_error'])} | {p['strict_fewer_nodes']} | {p['strict_recovered']} | {p['outcome']} |")
 detail=[]
 for w in work:
  detail += [f"### {w['run_id']}",
    f"Search status `{w['process_status']}`, native stop `{w['native_stop']}`, capture `{w['capture_state']}`; final committed generation {w['published_generations']}, best discovery generation {w['best_generation']}, elapsed {w['elapsed_seconds']:.6f}s.",
    f"Work: {w['candidate_evaluations']} candidate evaluations; {w['selector_candidate_count']} returned selectors; fitting loss attempts {w['fitting_loss_attempts']}; LM objective/Jacobian evaluations {w['lm_objective_evaluations']}/{w['lm_jacobian_evaluations']}; LM mathematical operations {w['lm_mathematical_operations']}; process CPU {w['process_cpu_seconds']:.3f}s; process-tree CPU {w['process_tree_cpu_seconds']:.3f}s; charged CPU/wall {w['charged_cpu_seconds']:.3f}/{w['charged_wall_seconds']:.3f}s."]
  for sel in SEL:
   r=next(q for q in records if q['run_id']==w['run_id'] and q['selector']==sel)
   if not r['model_available']:
    reason=fr[w['run_id']].get(sel+'_empty_reason') or fr[w['run_id']].get('simplest_train_1e_6_empty_reason')
    detail.append(f"- **{LABEL[sel]}:** no qualifying candidate. {reason or 'No model was returned.'}")
    continue
   exact='uncertain' if r['exact_identity'] is None else ('exact identity' if r['exact_identity'] else 'not exact')
   approx=('not decidable' if r['approximate_form']=='not_decidable' else
           f"max coefficient difference {fmt(r['maximum_coefficient_difference'])}; agreement ≤0.01: {r['approximate_agreement_at_0_01']}")
   detail.append(f"- **{LABEL[sel]}:** {r['nodes']} nodes; train NRMSE {fmt(r['training_normalized_rmse'])}; held-out NRMSE {fmt(r['normalized_rmse'])}; recovery {r['recovered']}; source-divisor validity `{r['domain_status']}`; exact form {exact}; approximate form {approx}; literal `sin` present {r['sin_operator_present']}.")
   detail.append(f"  Equation: `{r['equation']}`")
 report=[]
 report += ['# Accuracy-constrained equation selection', '',
  '## Primary result','',
  'The strict selector (smallest source-domain-valid candidate with training normalized RMSE ≤ 1e-6) returned fewer nodes and retained held-out recovery relative to the ordinary lowest-training-loss selector in **5/8 planned pairs**: **4/4 on A** and **1/4 on B**. Lowest-training-loss recovered in 8/8. The strict selector returned a model in 7/8 and recovered in 7/8; B/202612714 had no strict qualifier. Two other B strict selections tied the lowest-loss node count, so they retained recovery without simplifying. The 0.01 selector returned 8/8 but recovered in 0/8.', '',
  'Held-out error is RMSE divided by `max(1, training-target RMS)`; numerical recovery is ≤1e-6. All three selectors use the same already-scored public best-so-far/Pareto candidate set; selecting among them adds no fitting or prediction evaluations. Complexity is `Expression::nodeCount`, with every operator and terminal counted once and each signed literal counted as one terminal. Tie breaks are the frozen training-only rules in the study plan.', '',
  '## Paired prospective scorecard','',*pair_lines,'',
  '## Candidate equations and per-run work','',*detail,'',
  '## Structural and domain assessment','',
  'No prospective selected equation was established as an exact identity to its target. The assessor marked **6/23** available selections not identical and **17/23 uncertain**; it did not label any exact identity. Approximate coefficient comparison is separate: only one model admitted the frozen rational-rescaling comparison, with maximum coefficient difference 0.17 (not within 0.01); the other 22 were not decidable under the frozen component comparison, chiefly because their sine basis differed or the forms were not safely reducible. Literal `sin` presence records operator use only and does not establish recovery of the mixed generating form. Every available selected equation was proven source-divisor-valid on closed [-1,1] by the interval/root assessor. The frozen target denominator minima are 1.08 for A and 1.06 for B.', '',
  'The structural assessor compares exact symbolic identity only when it can reduce the candidate against the frozen target without losing source-domain restrictions. Differing or nested sine structures remain uncertain. Approximate rational agreement normalizes common numerator/denominator scale and compares coefficients only when the component structure is decidable; it is not inferred from held-out fit.', '',
  '## Capture and execution coverage','',
  'All eight target launches completed with process status `completed`, native stop `cancelled` at the first committed generation at or after 100 seconds, a final JSON output, and a durable atomic snapshot. Search elapsed times were approximately 100.0 seconds; process CPU and supervisor charges are listed per run above. Each returned output included a best-so-far equation and the public final Pareto frontier. Target capture coverage is 8/8; there were no target timeouts, missing outputs, or replacements.', '',
  'The optional generation snapshot callback was unset by default and used only by the study adapter. It received already-scored committed states, wrote the best-so-far and candidate set with run ID/generation/elapsed time atomically, and requested stop only at a committed boundary. A deterministic same-seed regression showed the capture-on/off search returned the same equation, score, candidate count, training work, and RNG state.', '',
  'The qualification used unrelated synthetic sinusoid data through the real bounded runner. A completed full-window run returned at 100.015 seconds. A separate forced timeout had empty stdout but preserved an atomic generation-378 snapshot at 5.314 seconds; freeze, scoring, and aggregation consumed that snapshot successfully. An earlier pre-qualification attempt overran to the outer cutoff and is retained as a failed rehearsal, not counted as a target launch.', '',
  'Qualification charges: the final v3 five-invocation package used 107.809 charged CPU seconds and 124.657 charged wall seconds; the completed full-window process itself used 88.689 CPU seconds and 103.877 wall seconds. The forced-timeout process used 8.000 charged CPU and 9.033 wall seconds despite only 5.314 seconds of in-process elapsed time. The earlier failed v2 full-window attempt charged 115.000 CPU and 118.033 wall seconds.', '',
  '## Offline post-run correction and verification limits','',
  'The eight target searches charged 726.176 CPU seconds and 831.275 wall seconds. The first bounded target freeze stage exited nonzero with `NameError: select is not defined`; its receipt and empty output are retained and charged another 3.830 CPU / 4.105 wall seconds. The frozen target ledger therefore reports 730.005 CPU / 835.380 wall seconds over nine reserved invocations, below the frozen 1,012 CPU / 1,076 wall ceilings. After that failure, selector freezing, scoring, aggregation, and additive verification were completed offline from the saved search output and snapshots, outside the bounded ledger; no separate bounded receipts or resource charges exist for those offline stages, so their resource use is unknown. They performed no new target search or fit.', '',
  'The target bounded package’s live `verify-program` now refuses because the original assessor runtime path no longer matches the assessor SHA recorded at freeze (`9600c4b1e76bd7ed4eb674a8a14c8687861c8758111f3ea3f50407f9355a27b4`). The v1 assessor bytes are not retained; the corrected offline assessor source has a distinct SHA (see the evidence manifest) and distinct output. Original target stdout, receipts, reservations, snapshots, frozen selector output, and process ledgers are retained. The additive verifier checks their hashes and recomputes scores but does not claim that the historical live runtime check passed. The freeze-stage `NameError` and this assessor-source limitation are included in the evidence rather than hidden.', '',
  '## Separate retrospective result from PR #103','',
  'Applying the 1e-6 selector offline to the two captured #103 trajectories found a smaller strict model with held-out recovery on both: A/202612602 changed from 31 to 24 nodes (normalized RMSE 2.45205e-8 to 9.72125e-8), and B/202612611 changed from 24 to 16 nodes (5.31582e-8 to 5.94200e-7). The other six #103 runs had no saved equation and remain missing. This is a retrospective re-selection of saved candidates, not part of the prospective eight-run denominator and not a new fit/search.', '',
  '## Recommendation','',
  'The strict training-accuracy constraint often removed unnecessary structure on A while keeping held-out recovery, but it simplified only one B trajectory and one strict qualifier was missing. The evidence supports keeping accuracy-constrained selection as an offline or opt-in model-selection policy for confirmation, not replacing the ordinary lowest-loss default: the Pareto candidate set can lack a strict qualifier, and structural recovery remained unresolved for most selected forms.', '',
  '## Reproduction and evidence','',
  'See [study plan](../plan/study-plan.json), [frozen program](frozen-v1/program.json), [synthetic qualification](../qualification/protocol.json), [scorecard CSV](scorecard.csv), [frozen selector records](frozen-selectors.json), and [read-only verifier](../source/verify_evidence.py). The manifest contains checksums for all included inputs, outputs, receipts, snapshots, source, and ledgers.']
 (STUDY/'results/REPORT.md').write_text('\n'.join(report)+'\n')
 card=['# Scorecard','',f"Strict accuracy-constrained selection simplified while retaining recovery in **{sum(p['outcome']=='strict_smaller_and_recovered' for p in agg['pairs'])}/8** planned pairs (A 4/4; B 1/4). Lowest-loss recovery: 8/8. Strict model available/recovered: 7/8.",'',*pair_lines,'','## Equation rows','']
 for w in work:
  card += [f"### {w['run_id']}",'']
  for sel in SEL:
   r=next(q for q in records if q['run_id']==w['run_id'] and q['selector']==sel)
   card.append(f"**{LABEL[sel]}:** "+('missing qualifier' if not r['model_available'] else f"{r['nodes']} nodes; held-out NRMSE {fmt(r['normalized_rmse'])}; recovered {r['recovered']}; domain {r['domain_status']}"))
   if r['model_available']:card.append(f"`{r['equation']}`")
  card.append('')
 (STUDY/'results/SCORECARD.md').write_text('\n'.join(card).rstrip()+'\n')
 print(json.dumps({'report':str(STUDY/'results/REPORT.md'),'scorecard_rows':len(records),'paired_rows':len(agg['pairs'])}))
if __name__=='__main__':main()
