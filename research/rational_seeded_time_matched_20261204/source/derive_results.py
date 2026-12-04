#!/usr/bin/env python3
"""Recompute scores and paired outcomes from frozen search outputs only."""
import csv,importlib.util,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; FROZEN=ROOT/'frozen'; RUNS=FROZEN/'runs'; RESULTS=ROOT/'results'
sys.path.insert(0,str(ROOT/'source'))
from assessor import assess
PLAN=json.loads((ROOT/'plan/study-plan.json').read_text())
def load(run):return json.loads((RUNS/run/'stdout.bin').read_text())
def receipt(run):return json.loads((RUNS/run/'receipt.json').read_text())
def main():
 score_docs={t:load('score-'+t) for t in ('A','B')}
 frozen=json.loads((RUNS/'freeze-winners'/'stdout.bin').read_text())
 assert frozen['status']=='frozen'
 frozen_by={x['run_id']:x for x in frozen['runs']}
 entries=[]
 for task in ('A','B'):
  training=ROOT/'inputs'/f'task-{task}-training.csv'; held=(ROOT/'inputs'/f'task-{task}-heldout.csv').read_bytes()
  score_by={r['run_id']:r for r in score_docs[task]['rows']}
  for seed in PLAN['seeds'][task]:
   for arm in ('ordinary','seeded'):
    rid=f'{task}-{seed}-{arm}';fr=frozen_by[rid];out=fr['output'];rec=receipt(rid)
    assert fr['process_status']=='completed' and rec['status']=='completed'
    assert out and out.get('adapter_exit_code')==0 and out.get('equation')
    assert out['stop']=='cancelled' and out['candidate_evaluations']>120
    score=assess(out['equation'],training,held,out.get('public_model_predictions'))
    if arm=='seeded':
     assert out['initializer_offered'] and out['admitted']
     seed_score=assess(out['initializer_equation'],training,held)
    else:
     assert not out['initializer_offered'] and out['initializer_work_units']==0
     seed_score=None
    archived=score_by[rid]
    assert abs(score['normalized_rmse']-archived['normalized_rmse'])<=1e-15
    if seed_score:
     assert abs(seed_score['normalized_rmse']-archived['initializer_assessment']['normalized_rmse'])<=1e-15
    assert score['training_prediction_check']['status']=='matched'
    entries.append({'run_id':rid,'task':task,'seed':seed,'arm':arm,'process_status':rec['status'],'adapter_exit_code':out['adapter_exit_code'],'stop':out['stop'],'equation':out['equation'],'final_normalized_rmse':score['normalized_rmse'],'final_heldout_rmse':score['heldout_rmse'],'final_recovered':score['recovered'],'final_domain':score['domain']['status'],'offered_equation':out['initializer_equation'],'offered':out['initializer_offered'],'admitted':out['admitted'],'offered_normalized_rmse':seed_score['normalized_rmse'] if seed_score else None,'offered_recovered':seed_score['recovered'] if seed_score else None,'offered_domain':seed_score['domain']['status'] if seed_score else None,'initializer_status':out['initializer_status'],'initializer_detail':out['initializer_detail'],'initializer_work_units':out['initializer_work_units'],'initializer_cpu_seconds':out['initializer_cpu_seconds'],'candidate_evaluations':out['candidate_evaluations'],'loss_attempts':out['loss_attempts'],'row_attempts':out['row_attempts'],'fitting_loss_attempts':out['fitting_loss_attempts'],'lm_objective_evaluations':out['lm_objective_evaluations'],'lm_jacobian_evaluations':out['lm_jacobian_evaluations'],'lm_math_operations':out['lm_math_operations'],'target_cpu_seconds':rec['target_cpu_seconds'],'process_tree_cpu_seconds':rec['worker_process_tree_cpu_seconds'],'elapsed_seconds':rec['total_invocation_wall_seconds'],'search_elapsed_seconds':out['total_wall_seconds'],'charged_cpu_seconds':rec['charged_cpu_seconds'],'charged_wall_seconds':rec['charged_wall_seconds'],'public_prediction_check':score['training_prediction_check']})
 by={(r['task'],r['seed'],r['arm']):r for r in entries}; pairs=[]
 for t in ('A','B'):
  for seed in PLAN['seeds'][t]:
   o=by[(t,seed,'ordinary')];s=by[(t,seed,'seeded')]
   delta=s['final_normalized_rmse']-o['final_normalized_rmse']
   outcome='tie' if abs(delta)<=1e-12 else ('seeded_better' if delta<0 else 'seeded_worse')
   seed_delta=(s['final_normalized_rmse']-s['offered_normalized_rmse'])
   seed_change='improved' if seed_delta < -1e-12 else ('tied' if abs(seed_delta)<=1e-12 else 'worse')
   pairs.append({'task':t,'seed':seed,'ordinary_normalized_rmse':o['final_normalized_rmse'],'seeded_normalized_rmse':s['final_normalized_rmse'],'seeded_minus_ordinary':delta,'paired_outcome':outcome,'ordinary_recovered':o['final_recovered'],'seeded_recovered':s['final_recovered'],'offered_seed_normalized_rmse':s['offered_normalized_rmse'],'seeded_winner_minus_seed':seed_delta,'seed_improvement':seed_change,'offered_equation':s['offered_equation'],'final_seeded_equation':s['equation'],'ordinary_equation':o['equation'],'offered_domain':s['offered_domain'],'seeded_winner_domain':s['final_domain'],'ordinary_winner_domain':o['final_domain']})
 # Match the bounded aggregator's frozen pair decisions exactly.
 archived_pairs=load('aggregation')['pairs']
 for p in pairs:
  a=next(x for x in archived_pairs if x['task']==p['task'] and x['seed']==p['seed'])
  assert a['outcome']==p['paired_outcome']
 RESULTS.mkdir(parents=True,exist_ok=True)
 csvfields=list(entries[0].keys());
 with (RESULTS/'scorecard.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=csvfields);w.writeheader();w.writerows(entries)
 with (RESULTS/'paired-outcomes.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(pairs[0].keys()));w.writeheader();w.writerows(pairs)
 assessment={'source':'frozen winner package; independently reassessed from frozen equations and CSV datasets','metric':'held-out RMSE / max(1, training-target RMS)','recovery_threshold':1e-6,'pair_tie_tolerance':1e-12,'rows':entries,'pairs':pairs,'bounded_aggregator_crosscheck':'all 8 paired decisions matched'}
 (RESULTS/'assessment.json').write_text(json.dumps(assessment,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'rows':len(entries),'pairs':len(pairs),'recoveries':{t:{a:sum(r['task']==t and r['arm']==a and r['final_recovered'] for r in entries) for a in ('ordinary','seeded')} for t in ('A','B')},'pair_outcomes':{t:{o:sum(p['task']==t and p['paired_outcome']==o for p in pairs) for o in ('seeded_better','tie','seeded_worse')} for t in ('A','B')},'seed_improvements':{t:{o:sum(p['task']==t and p['seed_improvement']==o for p in pairs) for o in ('improved','tied','worse')} for t in ('A','B')}},indent=2))
if __name__=='__main__':main()
