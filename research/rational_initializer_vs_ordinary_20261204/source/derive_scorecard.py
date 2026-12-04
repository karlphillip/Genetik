#!/usr/bin/env python3
"""Offline-only scorecard derivation from frozen winners and bounded scorer outputs."""
import csv, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from assessor import assess
PACKAGE=ROOT/'frozen'

def read_json(path): return json.loads(Path(path).read_bytes())
def main():
    plan=read_json(ROOT/'plan/study-plan.json')
    freeze=read_json(PACKAGE/'runs/freeze-winners/stdout.bin')
    frozen={row['run_id']:row for row in freeze['runs']}
    rows=[]
    for task in ('A','B'):
        scored=read_json(PACKAGE/f'runs/score-{task}/stdout.bin')
        training=ROOT/'inputs'/f'task-{task}-training.csv'
        held=(ROOT/'inputs'/f'task-{task}-heldout.csv').read_bytes()
        for original in scored['rows']:
            rid=original['run_id']; frozen_row=frozen[rid]; output=frozen_row['output']; receipt=read_json(PACKAGE/'runs'/rid/'receipt.json')
            if output and output.get('equation'):
                final=assess(output['equation'],training,held,output.get('public_model_predictions'))
                init=assess(output['initializer_equation'],training,held) if output.get('initializer_equation') else None
                for field in ('normalized_rmse','recovered','heldout_rmse'):
                    if not math.isclose(final[field],original[field],rel_tol=0,abs_tol=1e-14): raise RuntimeError(f'{rid} scorer disagreement: {field}')
                if init:
                    for field in ('normalized_rmse','recovered','heldout_rmse'):
                        if not math.isclose(init[field],original['initializer_assessment'][field],rel_tol=0,abs_tol=1e-14): raise RuntimeError(f'{rid} offered model disagreement: {field}')
            else: final=init=None
            rows.append({'task':task,'seed':output.get('seed') if output else next(e['seed'] for e in plan['balanced_run_order'] if e['run_id']==rid),'arm':output.get('arm') if output else next(e['arm'] for e in plan['balanced_run_order'] if e['run_id']==rid),
              'run_id':rid,'process_status':receipt.get('status'),'adapter_exit_code':output.get('adapter_exit_code') if output else None,
              'initializer_status':output.get('initializer_status') if output else None,'initializer_detail':output.get('initializer_detail') if output else None,
              'initializer_work_units':output.get('initializer_work_units') if output else None,'initializer_cpu_seconds':output.get('initializer_cpu_seconds') if output else None,
              'initializer_offered':bool(output and output.get('initializer_equation')),'initializer_admitted':bool(output and output.get('admitted')),
              'initializer_equation':output.get('initializer_equation') if output else None,'initializer_normalized_rmse':init['normalized_rmse'] if init else None,'initializer_domain':init['domain'] if init else {'status':'not_assessed'},
              'final_equation':output.get('equation') if output else None,'normalized_rmse':final['normalized_rmse'] if final else None,'recovered':final['recovered'] if final else False,'final_domain':final['domain'] if final else {'status':'not_assessed'},
              'training_prediction_check':final['training_prediction_check'] if final else None,
              'candidate_evaluations':output.get('candidate_evaluations') if output else None,'loss_attempts':output.get('loss_attempts') if output else None,'row_attempts':output.get('row_attempts') if output else None,'fitting_loss_attempts':output.get('fitting_loss_attempts') if output else None,
              'lm_objective_evaluations':output.get('lm_objective_evaluations') if output else None,'lm_jacobian_evaluations':output.get('lm_jacobian_evaluations') if output else None,'lm_math_operations':output.get('lm_math_operations') if output else None,
              'search_stop':output.get('stop') if output else None,'search_cpu_seconds':output.get('search_cpu_seconds') if output else None,'binary_total_cpu_seconds':output.get('total_cpu_seconds') if output else None,
              'process_cpu_seconds':receipt.get('cpu_seconds'),'process_tree_cpu_seconds':receipt.get('worker_process_tree_cpu_seconds'),'supervisor_cpu_seconds':receipt.get('supervisor_cpu_seconds'),
              'elapsed_wall_seconds':receipt.get('total_invocation_wall_seconds'),'charged_cpu_seconds':receipt.get('charged_cpu_seconds'),'charged_wall_seconds':receipt.get('charged_wall_seconds'),
              'winner_stdout_sha256':frozen_row['source_stdout_sha256']})
    pairs=[]
    for task,seeds in plan['seeds'].items():
        for seed in seeds:
            a=next((x for x in rows if x['task']==task and x['seed']==seed and x['arm']=='ordinary'),None)
            b=next((x for x in rows if x['task']==task and x['seed']==seed and x['arm']=='seeded'),None)
            outcome='incomplete' if not a or not b or a['normalized_rmse'] is None or b['normalized_rmse'] is None else ('tie' if abs(b['normalized_rmse']-a['normalized_rmse'])<=1e-12 else ('seeded_better' if b['normalized_rmse']<a['normalized_rmse'] else 'seeded_worse'))
            init_delta=None if not b or b['initializer_normalized_rmse'] is None or b['normalized_rmse'] is None else b['normalized_rmse']-b['initializer_normalized_rmse']
            init_result='unavailable' if init_delta is None else ('improved' if init_delta < -1e-12 else ('worse' if init_delta > 1e-12 else 'tie'))
            pairs.append({'task':task,'seed':seed,'ordinary_normalized_rmse':a['normalized_rmse'] if a else None,'seeded_normalized_rmse':b['normalized_rmse'] if b else None,'seeded_minus_ordinary':None if not a or not b or a['normalized_rmse'] is None or b['normalized_rmse'] is None else b['normalized_rmse']-a['normalized_rmse'],'paired_outcome':outcome,'ordinary_recovered':a['recovered'] if a else None,'seeded_recovered':b['recovered'] if b else None,'offered_seed_normalized_rmse':b['initializer_normalized_rmse'] if b else None,'seeded_final_vs_offer':init_result,'offered_equation':b['initializer_equation'] if b else None,'offered_domain':b['initializer_domain'] if b else None,'seeded_winner_equation':b['final_equation'] if b else None,'ordinary_winner_equation':a['final_equation'] if a else None,'ordinary_domain':a['final_domain'] if a else None,'seeded_domain':b['final_domain'] if b else None})
    if len(rows)!=16 or len(pairs)!=8: raise RuntimeError('expected exactly 16 search rows and 8 pairs')
    if sum(r['recovered'] for r in rows)!=0: raise RuntimeError('unexpected recovery count')
    (ROOT/'results/assessment.json').write_text(json.dumps({'metric':'held-out RMSE / max(1, training-target RMS)','recovery_threshold':1e-6,'rows':rows,'pairs':pairs},sort_keys=True,indent=2)+'\n')
    csv_rows=[]
    for r in rows:
        check=r['training_prediction_check'] or {}
        csv_rows.append({k:v for k,v in r.items() if k not in ('initializer_domain','final_domain','training_prediction_check')} | {
          'initializer_domain_status':(r['initializer_domain'] or {}).get('status'),
          'initializer_divisor_count':(r['initializer_domain'] or {}).get('divisor_count'),
          'final_domain_status':(r['final_domain'] or {}).get('status'),
          'final_divisor_count':(r['final_domain'] or {}).get('divisor_count'),
          'training_prediction_rows':check.get('rows_compared'),'training_prediction_mismatches':check.get('mismatches'),
          'training_prediction_max_abs_difference':check.get('maximum_absolute_difference'),'training_prediction_status':check.get('status')})
    with (ROOT/'results/scorecard.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(csv_rows[0]),lineterminator='\n');w.writeheader();w.writerows(csv_rows)
    pair_rows=[]
    for p in pairs:
        pair_rows.append({k:v for k,v in p.items() if k not in ('offered_domain','ordinary_domain','seeded_domain')} | {
          'offered_domain_status':(p['offered_domain'] or {}).get('status'),
          'ordinary_domain_status':(p['ordinary_domain'] or {}).get('status'),
          'seeded_domain_status':(p['seeded_domain'] or {}).get('status')})
    with (ROOT/'results/paired-outcomes.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(pair_rows[0]),lineterminator='\n');w.writeheader();w.writerows(pair_rows)
    print(json.dumps({'status':'verified','search_rows':len(rows),'pairs':len(pairs),'recoveries':0,'paired_counts':{k:sum(p['paired_outcome']==k for p in pairs) for k in ('seeded_better','tie','seeded_worse','incomplete')},'seeded_final_vs_offer':{k:sum(p['seeded_final_vs_offer']==k for p in pairs) for k in ('improved','tie','worse','unavailable')}},sort_keys=True,indent=2))
if __name__=='__main__': main()
