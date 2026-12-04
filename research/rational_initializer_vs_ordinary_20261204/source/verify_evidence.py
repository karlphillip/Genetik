#!/usr/bin/env python3
"""Read-only verifier for the rational initializer vs ordinary search study."""
import csv, hashlib, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from assessor import assess

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path): return json.loads(Path(path).read_bytes())
def verify_manifest():
    manifest=ROOT/'EVIDENCE-SHA256SUMS'
    for line in manifest.read_text().splitlines():
        if not line.strip(): continue
        expected, rel=line.split('  ',1); path=ROOT/rel
        if not path.is_file() or digest(path)!=expected: raise RuntimeError(f'evidence checksum mismatch: {rel}')
def main():
    verify_manifest()
    plan=load(ROOT/'plan/study-plan.json'); protocol=ROOT/'frozen/program.json'
    protocol_digest=digest(protocol)
    if (ROOT/'frozen/PROGRAM.sha256').read_text().split()[0]!=protocol_digest: raise RuntimeError('bounded program digest mismatch')
    plan_digest=digest(ROOT/'plan/study-plan.json')
    if load(ROOT/'plan/freeze-record.json')['study_plan_sha256']!=plan_digest: raise RuntimeError('freeze record plan digest mismatch')
    for name,expected_hash in plan['data']['sha256'].items():
        if digest(ROOT/'inputs'/name)!=expected_hash: raise RuntimeError(f'dataset hash mismatch: {name}')
    expected={entry['run_id']:entry for entry in plan['balanced_run_order']}
    freeze=load(ROOT/'frozen/runs/freeze-winners/stdout.bin')
    frozen={row['run_id']:row for row in freeze['runs']}
    if set(expected)!=set(frozen) or len(frozen)!=16: raise RuntimeError('frozen run matrix mismatch')
    score_rows=[]; recomputed_by_id={}
    for task in ('A','B'):
        train=ROOT/'inputs'/f'task-{task}-training.csv'; held=(ROOT/'inputs'/f'task-{task}-heldout.csv').read_bytes()
        scored=load(ROOT/'frozen/runs'/f'score-{task}'/'stdout.bin')
        if len(scored['rows'])!=8: raise RuntimeError(f'{task}: expected 8 search rows')
        for row in scored['rows']:
            rid=row['run_id']; frozen_row=frozen[rid]; raw=ROOT/'frozen/runs'/rid/'stdout.bin'
            if digest(raw)!=frozen_row['source_stdout_sha256']: raise RuntimeError(f'{rid}: freeze hash mismatch')
            receipt=load(ROOT/'frozen/runs'/rid/'receipt.json')
            if receipt['status']!='completed': raise RuntimeError(f'{rid}: non-completed process')
            output=frozen_row['output']
            if not output or not output.get('equation'): raise RuntimeError(f'{rid}: missing winner')
            if output['arm']!=expected[rid]['arm'] or output['seed']!=expected[rid]['seed']: raise RuntimeError(f'{rid}: identity mismatch')
            fresh=assess(output['equation'],train,held,output.get('public_model_predictions'))
            for k in ('normalized_rmse','heldout_rmse'):
                if not math.isclose(fresh[k],row[k],rel_tol=0,abs_tol=1e-14): raise RuntimeError(f'{rid}: frozen score mismatch {k}')
            if fresh['recovered']!=row['recovered']: raise RuntimeError(f'{rid}: recovery mismatch')
            if fresh['training_prediction_check']['status']!='matched': raise RuntimeError(f'{rid}: native predictions differ')
            init=output.get('initializer_equation')
            if (output['arm']=='ordinary') != (init is None): raise RuntimeError(f'{rid}: ordinary/seeded offer mismatch')
            if output['arm']=='seeded' and not output.get('admitted'): raise RuntimeError(f'{rid}: seeded model not admitted')
            init=output.get('initializer_equation')
            if init:
                fresh_init=assess(init,train,held)
                stored_init=row.get('initializer_assessment')
                if not stored_init or not math.isclose(fresh_init['normalized_rmse'],stored_init['normalized_rmse'],rel_tol=0,abs_tol=1e-14): raise RuntimeError(f'{rid}: offered score mismatch')
            recomputed_by_id[rid]=(output,fresh)
            score_rows.append((task,output['seed'],output['arm'],fresh['normalized_rmse'],fresh['recovered']))
    assessment=load(ROOT/'results/assessment.json')
    if len(assessment['rows'])!=16 or len(assessment['pairs'])!=8: raise RuntimeError('derived row or pair count mismatch')
    with (ROOT/'results/scorecard.csv').open(newline='',encoding='utf-8') as stream: csv_rows=list(csv.DictReader(stream))
    if len(csv_rows)!=16 or {r['run_id'] for r in csv_rows}!={r['run_id'] for r in assessment['rows']}: raise RuntimeError('CSV search row matrix mismatch')
    for r in assessment['rows']:
        c=next(x for x in csv_rows if x['run_id']==r['run_id'])
        output,fresh=recomputed_by_id[r['run_id']]
        if r['final_equation']!=output['equation'] or r['initializer_equation']!=output.get('initializer_equation'): raise RuntimeError(f"assessment expression mismatch: {r['run_id']}")
        if c['final_equation']!=r['final_equation'] or not math.isclose(float(c['normalized_rmse']),r['normalized_rmse'],rel_tol=0,abs_tol=1e-14): raise RuntimeError(f"CSV score mismatch: {r['run_id']}")
    with (ROOT/'results/paired-outcomes.csv').open(newline='',encoding='utf-8') as stream: csv_pairs=list(csv.DictReader(stream))
    if len(csv_pairs)!=8: raise RuntimeError('CSV pair count mismatch')
    recomputed=[]
    for task,seeds in plan['seeds'].items():
        for seed in seeds:
            ordinary=next(r for r in assessment['rows'] if r['task']==task and r['seed']==seed and r['arm']=='ordinary')
            seeded=next(r for r in assessment['rows'] if r['task']==task and r['seed']==seed and r['arm']=='seeded')
            delta=seeded['normalized_rmse']-ordinary['normalized_rmse']
            label='tie' if abs(delta)<=1e-12 else ('seeded_better' if delta<0 else 'seeded_worse')
            stored=next(p for p in assessment['pairs'] if p['task']==task and p['seed']==seed)
            if stored['paired_outcome']!=label or not math.isclose(stored['seeded_minus_ordinary'],delta,rel_tol=0,abs_tol=1e-14): raise RuntimeError(f'{task}/{seed}: paired outcome mismatch')
            csv_pair=next(p for p in csv_pairs if p['task']==task and int(p['seed'])==seed)
            if csv_pair['paired_outcome']!=label: raise RuntimeError(f'{task}/{seed}: paired CSV outcome mismatch')
            recomputed.append(label)
    bounded_aggregate=load(ROOT/'frozen/runs/aggregation/stdout.bin')
    if len(bounded_aggregate.get('pairs',[]))!=8: raise RuntimeError('bounded aggregate pair count mismatch')
    for stored in assessment['pairs']:
        match=next(p for p in bounded_aggregate['pairs'] if p['task']==stored['task'] and p['seed']==stored['seed'])
        if match['outcome']!=stored['paired_outcome']: raise RuntimeError('bounded aggregate and offline paired outcome differ')
    if sum(r[4] for r in score_rows)!=0: raise RuntimeError('unexpected recovery')
    counts={label:recomputed.count(label) for label in ('seeded_better','tie','seeded_worse','incomplete')}
    if counts!={'seeded_better':6,'tie':0,'seeded_worse':2,'incomplete':0}: raise RuntimeError(f'paired tally mismatch: {counts}')
    result={'status':'verified','planned_searches':16,'frozen_winners':len(frozen),'scored_rows':len(score_rows),'paired_outcomes':counts,'recoveries':0,'seeded_initializer_offered_admitted':sum(r['initializer_admitted'] for r in assessment['rows'] if r['arm']=='seeded'),'ordinary_offers':sum(r['initializer_offered'] for r in assessment['rows'] if r['arm']=='ordinary'),'protocol_sha256':protocol_digest,'study_plan_sha256':plan_digest}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__': main()
