#!/usr/bin/env python3
"""Read-only verification for the frozen residual-additive evidence package."""
import csv,hashlib,json,math,pathlib
from assess_models import float_eval
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def need(condition,message):
    if not condition: raise SystemExit(message)
def rows(path):
    with path.open(newline='',encoding='utf-8') as f:return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
def main():
    root=ROOT; plan=root/'plan/target-v1'; program=plan/'frozen-program'
    expected=plan/'pre-target-admission.json'; admission=json.loads(expected.read_text())
    need(admission['status']=='frozen_before_target_execution','freeze was not prior to target execution')
    need(admission['base_sha']=='c1332905371cf28a375cd45fb65a851fba34e580','unexpected base SHA')
    program_sha=sha(program/'program.json')
    need((program/'PROGRAM.sha256').read_text().split()[0]==program_sha and admission['program_sha256']==program_sha,'program pin mismatch')
    matrix=json.loads((plan/'run-matrix.json').read_text())['runs']
    need(len(matrix)==16 and len({r['run_id'] for r in matrix})==16,'expected 16 unique frozen runs')
    stored=json.loads((root/'evidence/v1/heldout-scores.json').read_text())['scores']
    assessed=json.loads((root/'evidence/v1/independent-assessment.json').read_text())['scores']
    v2=json.loads((root/'evidence/v2/domain-and-structure.json').read_text())['scores']
    need(len(stored)==len(assessed)==len(v2)==16,'score row count mismatch')
    data={t:(rows(root/f'inputs/target-v1/task-{t}-training.csv'),rows(root/f'inputs/target-v1/task-{t}-heldout.csv')) for t in ('A','B')}
    keys=set()
    for spec in matrix:
        run=program/'runs'/spec['run_id']; receipt=json.loads((run/'receipt.json').read_text()); raw=(run/'stdout.bin').read_bytes()
        need(receipt.get('status')=='completed' and receipt.get('returncode')==0,'bounded run incomplete: '+spec['run_id'])
        need(receipt['stdout_sha256']==sha(run/'stdout.bin'),'raw winner hash mismatch: '+spec['run_id'])
        result=json.loads(raw); need(result.get('equation') and result.get('child_process_status')=='completed','missing candidate: '+spec['run_id'])
        train_path=root/f"inputs/target-v1/task-{spec['task']}-training.csv"
        held_path=root/f"inputs/target-v1/task-{spec['task']}-heldout.csv"
        need(sha(train_path)==spec['training_sha256'],'training input changed')
        need(sha(held_path)==spec['heldout_sha256'],'heldout input changed')
        key=(spec['task'],spec['method'],spec['seed']); keys.add(key)
        s=next(r for r in stored if (r['task'],r['method'],r['seed'])==key)
        train,held=data[spec['task']]
        mse=sum((float_eval(result['equation'],[row[k] for k in sorted(k for k in row if k.startswith('x'))])-row['y'])**2 for row in held)/len(held)
        norm=math.sqrt(mse)/max(1.0,math.sqrt(sum(row['y']**2 for row in train)/len(train)))
        need(math.isclose(norm,s['normalized_rmse'],rel_tol=1e-12,abs_tol=1e-14),'heldout score mismatch: '+spec['run_id'])
        a=next(r for r in assessed if (r['task'],r['method'],r['seed'])==key)
        b=next(r for r in v2 if (r['task'],r['method'],r['seed'])==key)
        need(a['assessor_score_agrees'] is True and b['full_structure_recovery']==('recovered' if a['exact_equivalence'] is True else 'not_recovered' if a['exact_equivalence'] is False else 'uncertain'),'assessor evidence mismatch')
    need(len(keys)==16,'duplicate outcome rows')
    pairdata=json.loads((root/'evidence/v1/paired-outcomes.json').read_text())['pairs']
    need(len(pairdata)==8,'expected 8 complete pairs')
    for pair in pairdata:
        o=next(r for r in stored if r['task']==pair['task'] and r['seed']==pair['seed'] and r['method']=='ordinary')
        r=next(r for r in stored if r['task']==pair['task'] and r['seed']==pair['seed'] and r['method']=='residual')
        delta=r['normalized_rmse']-o['normalized_rmse']
        need(math.isclose(delta,pair['residual_minus_ordinary'],rel_tol=1e-12,abs_tol=1e-14),'paired score difference mismatch')
    manifest_count=0
    for manifest in (root/'checksums/frozen.sha256',root/'checksums/derived.sha256'):
        for line in manifest.read_text().splitlines():
            expected_hash,rel=line.split('  ',1); need(sha(root/rel)==expected_hash,'checksum mismatch: '+rel)
        manifest_count+=1
    print(json.dumps({'status':'passed','target_runs':16,'score_rows':16,'paired_rows':8,'checksum_manifests':manifest_count}))
if __name__=='__main__':main()
