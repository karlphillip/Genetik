#!/usr/bin/env python3
"""Reconcile original PySR deadline captures without consulting checkout mtimes."""
import csv, hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'outputs'
RUNS = ROOT / 'frozen-program' / 'runs'
old = {r['run_id']: r for r in map(json.loads, (BASE/'final-v10/frozen-winners.jsonl').read_text().splitlines()) if r['framework']=='PySR'}
captured = {r['run_id']: r for r in map(json.loads, (BASE/'final-v3/frozen-winners.jsonl').read_text().splitlines()) if r['framework']=='PySR'}
assert set(old) == set(captured) and len(captured)==20
out=[]
for run_id, record in sorted(captured.items()):
    n=record.get('native_result') or {}
    prior=(old[run_id].get('native_result') or {})
    receipt=json.loads((RUNS/run_id/'receipt.json').read_text())
    row={'run_id':run_id,'task':record['task'],'seed':record['seed'],'process_status':receipt['status'],'receipt_sha256':hashlib.sha256((RUNS/run_id/'receipt.json').read_bytes()).hexdigest(),'prior_v10_capture_error':prior.get('capture_error')}
    if record.get('expression'):
        elapsed=n.get('capture_elapsed_seconds')
        assert receipt['status']=='timed_out' and elapsed is not None and elapsed<=120.0
        assert n.get('export_durable') is True
        hof_matches=list((BASE/'raw'/run_id/'pysr').rglob('hall_of_fame.csv'))
        assert len(hof_matches)==1
        raw=hof_matches[0].read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert digest==n['durable_artifact_sha256']
        parsed=list(csv.DictReader(raw.decode('utf-8').splitlines()))
        chosen=min(((float(x['Loss']),int(x['Complexity']),x['Equation'],i) for i,x in enumerate(parsed)),key=lambda x:(x[0],x[1],x[2]))
        assert chosen[2]==record['expression']==n['selected_expression']
        sr=n['selected_hall_of_fame_row']
        assert chosen[0]==sr['loss'] and chosen[1]==sr['complexity'] and chosen[3]==sr['index']
        row.update({'eligibility':'eligible_saved_before_120s','capture_elapsed_seconds_original_record':elapsed,'capture_time_basis':n.get('capture_time_basis'),'durable_hof_sha256':digest,'selected_row_index':chosen[3],'selected_training_loss':chosen[0],'selected_complexity':chosen[1],'selected_equation':chosen[2],'selection_rule':n['selected_by'],'v10_numerical_evaluation_failure':bool(prior.get('capture_error','').startswith('TypeError:'))})
    else:
        err=n.get('capture_error')
        assert err and 'saved after deadline' in err, (run_id,err)
        row.update({'eligibility':'ineligible_deadline_check_failed','capture_error_original_record':err,'capture_elapsed_seconds_original_record':None,'v10_numerical_evaluation_failure':False})
    out.append(row)
assert sum(r['eligibility']=='eligible_saved_before_120s' for r in out)==16
assert sum(r['eligibility']=='ineligible_deadline_check_failed' for r in out)==4
assert sum(r.get('v10_numerical_evaluation_failure',False) for r in out)==10
path=ROOT/'outputs/final-v13/pysr-capture-reconciliation.json'
path.write_text(json.dumps({'rule':'Use saved original capture record elapsed time and its HOF byte digest; never use current or Git checkout mtimes. Select minimum HOF Loss, then Complexity, then Equation using training-only HOF fields.','eligible_count':16,'deadline_failures':4,'prior_numerical_evaluation_failures_after_passed_deadline_check':10,'rows':out},indent=2,sort_keys=True)+'\n')
print(path)
print('eligible=16 deadline_failures=4 earlier_numeric_sin_failures=10')
