#!/usr/bin/env python3
"""Read-only verifier for the prospective rational initializer evidence."""
import ast,csv,hashlib,json,math,sys
from pathlib import Path
import sympy as sp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from assessor import assess,divisor_domain,expression_tree

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def readj(path): return json.loads(Path(path).read_text())
def numeq(a,b,tol=1e-12):
    if a is None or b is None: return a is None and b is None
    return math.isfinite(float(a)) and math.isfinite(float(b)) and abs(float(a)-float(b))<=tol
def rational_classification(source):
    x=sp.Symbol('x0',real=True)
    root=ast.parse(source,mode='eval').body
    def cv(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)):
            return sp.Rational(ast.get_source_segment(source,n))
        if isinstance(n,ast.Name) and n.id=='x0': return x
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            value=cv(n.operand); return -value if isinstance(n.op,ast.USub) else value
        if isinstance(n,ast.BinOp):
            a,b=cv(n.left),cv(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:
            return cv(n.args[0])**cv(n.args[1])
        raise ValueError(f'unsupported rational model syntax: {ast.dump(n)}')
    expression=cv(root)
    denominator=sp.denom(sp.cancel(expression))
    return bool(denominator.has(x)),divisor_domain(expression_tree(source))

def main():
    manifest_path=ROOT/'results/EVIDENCE-SHA256SUMS'
    manifest={}
    for line in manifest_path.read_text().splitlines():
        if not line.strip(): continue
        digest,path=line.split('  ',1); manifest[path]=digest
    for path,digest in manifest.items():
        target=ROOT/path
        if not target.is_file() or sha(target)!=digest: raise SystemExit(f'evidence checksum mismatch: {path}')
    plan=readj(ROOT/'plan/frozen-study-plan.json')
    frec=readj(ROOT/'plan/freeze-record.json'); att=readj(ROOT/'plan/protocol-freeze-attestation.json')
    pins=readj(ROOT/'plan/pre-target-pin-record.json')
    program_path=ROOT/'frozen/program.json'; program_sha=(ROOT/'frozen/PROGRAM.sha256').read_text().split()[0]
    if sha(program_path)!=program_sha: raise SystemExit('bounded program checksum mismatch')
    if program_sha!=frec['bounded_program_sha256'] or plan['base_sha']!=frec['base_sha']:
        raise SystemExit('frozen plan and bounded program do not match freeze record')
    if att['target_launches_before_freeze']!=0 or frec['target_execution_started'] is not False:
        raise SystemExit('target execution was recorded before freeze')
    if pins['target_data_staged'] is not False or pins['base_sha']!=plan['base_sha']:
        raise SystemExit('pre-target pin record is invalid')
    for name,pin in pins['artifacts'].items():
        if sha(ROOT/pin['path'])!=pin['sha256']: raise SystemExit(f'pre-target pin mismatch: {name}')
    for name,digest in plan['inputs']['sha256'].items():
        if sha(ROOT/'inputs'/name)!=digest: raise SystemExit(f'target input hash mismatch: {name}')
    if att['bounded_program_sha256']!=program_sha: raise SystemExit('freeze attestation does not match package')
    expected=[entry['run_id'] for entry in plan['run_order']]
    if len(expected)!=16 or len(set(expected))!=16 or frec['run_order_count']!=16:
        raise SystemExit('frozen target run list is not exactly 16 unique calls')
    frozen=readj(ROOT/'results/frozen-winners/freeze-manifest.json')
    if frozen.get('heldout_scoring_started') is not False or frozen.get('target_launches_frozen')!=16:
        raise SystemExit('winners were not frozen before scoring')
    frows={r['run_id']:r for r in frozen['runs']}
    if set(frows)!=set(expected): raise SystemExit('winner freeze run ids differ from protocol')
    score_rows=[]
    with (ROOT/'results/scorecard.csv').open(newline='') as stream: score_rows=list(csv.DictReader(stream))
    if len(score_rows)!=16 or {r['run_id'] for r in score_rows}!=set(expected):
        raise SystemExit('scorecard does not contain all 16 unique searches')
    scores={}
    for task in 'AB':
        out=readj(ROOT/f'frozen/runs/score-task-{task}/stdout.bin')
        for row in out.get('rows',[]): scores[row['run_id']]=row
    if set(scores)!=set(expected): raise SystemExit('bounded scorer row set differs from protocol')
    row_by_id={r['run_id']:r for r in score_rows}
    for entry in plan['run_order']:
        rid=entry['run_id']; record=frows[rid]; row=row_by_id[rid]; run=ROOT/'frozen/runs'/rid
        receipt=readj(run/'receipt.json'); output=readj(run/'stdout.bin')
        if not record['receipt_present'] or sha(run/'receipt.json')!=record['receipt_sha256']:
            raise SystemExit(f'receipt mismatch for {rid}')
        if sha(run/'stdout.bin')!=record['stdout_sha256']:
            raise SystemExit(f'frozen output mismatch for {rid}')
        if record['process_status']!=receipt.get('status') or bool(receipt.get('timed_out'))!=bool(record['timed_out']):
            raise SystemExit(f'process status mismatch for {rid}')
        if row['fitter_selected_equation'] != record['fitter_selected_equation'] or row['offered_equation'] != record['initializer_equation'] or row['winner_equation'] != record['equation']:
            raise SystemExit(f'captured model fields mismatch for {rid}')
        scored=scores[rid]
        if scored.get('equation')!=record['equation'] or scored.get('initializer_equation')!=record['initializer_equation']:
            raise SystemExit(f'scored equation mismatch for {rid}')
        task=entry['task']; train=ROOT/f'inputs/task-{task}-training.csv'; held=(ROOT/f'inputs/task-{task}-heldout.csv').read_bytes()
        if record['initializer_equation']:
            recomputed=assess(record['initializer_equation'],train,held)
            if not numeq(recomputed['normalized_rmse'],float(row['offered_normalized_rmse'])):
                raise SystemExit(f'offered model score mismatch for {rid}')
            if not numeq(recomputed['normalized_rmse'],scored.get('initializer_heldout_assessment',{}).get('normalized_rmse')):
                raise SystemExit(f'offered model disagrees with bounded scorer for {rid}')
            if bool(recomputed['recovered']) != (row['offered_recovered']=='True'):
                raise SystemExit(f'offered model recovery mismatch for {rid}')
        elif row['offered_normalized_rmse']:
            raise SystemExit(f'missing offered model has a score for {rid}')
        if record['equation']:
            recomputed=assess(record['equation'],train,held,output.get('public_model_predictions'))
            if not numeq(recomputed['normalized_rmse'],float(row['winner_normalized_rmse'])):
                raise SystemExit(f'winner model score mismatch for {rid}')
            if not numeq(recomputed['normalized_rmse'],scored.get('normalized_rmse')):
                raise SystemExit(f'winner model disagrees with bounded scorer for {rid}')
            if bool(recomputed['recovered']) != (row['winner_recovered']=='True'):
                raise SystemExit(f'winner recovery mismatch for {rid}')
        if row['initializer_status'] != output.get('initializer_status') or row['initializer_detail'] != output.get('initializer_detail'):
            raise SystemExit(f'initializer status mismatch for {rid}')
        if row['initializer_admitted'] != str(output.get('admitted')):
            raise SystemExit(f'admission mismatch for {rid}')
        if record['fitter_selected_equation']:
            depends,domain=rational_classification(record['fitter_selected_equation'])
            if scored.get('fitter_selected_equation') != record['fitter_selected_equation']:
                raise SystemExit(f'fitter model capture mismatch for {rid}')
            if row['fitted_denominator_depends_on_x'] != str(depends):
                raise SystemExit(f'fitted denominator classification mismatch for {rid}')
            if row['fitted_original_divisor_status'] != domain['status']:
                raise SystemExit(f'fitted source-divisor validity mismatch for {rid}')
        elif row['fitted_denominator_depends_on_x'] not in ('', 'None'):
            raise SystemExit(f'missing fitter model has a denominator classification for {rid}')
    pairs=[]
    for task in 'AB':
        seeds=list(dict.fromkeys(e['seed'] for e in plan['run_order'] if e['task']==task))
        for seed in seeds:
            mean=row_by_id.get(f'task-{task}-{seed}-mean')
            selected=row_by_id.get(f'task-{task}-{seed}-selected')
            a=float(mean['winner_normalized_rmse']) if mean and mean['winner_normalized_rmse'] else None
            b=float(selected['winner_normalized_rmse']) if selected and selected['winner_normalized_rmse'] else None
            if a is None or b is None: outcome='incomplete'; delta=None
            else:
                delta=b-a; outcome='tie' if abs(delta)<=1e-12 else ('selected_better' if delta<0 else 'selected_worse')
            pairs.append({'task':task,'seed':seed,'mean_normalized_rmse':a,'selected_normalized_rmse':b,
               'selected_minus_mean':delta,'outcome':outcome,
               'mean_recovered':mean['winner_recovered']=='True' if mean else False,
               'selected_recovered':selected['winner_recovered']=='True' if selected else False})
    with (ROOT/'results/paired-outcomes.csv').open(newline='') as stream: saved=list(csv.DictReader(stream))
    if len(saved)!=len(pairs): raise SystemExit('paired outcome row count mismatch')
    for actual,recorded in zip(pairs,saved):
        if actual['task']!=recorded['task'] or actual['seed']!=int(recorded['seed']) or actual['outcome']!=recorded['outcome']:
            raise SystemExit('saved paired label differs from recomputed result')
        if not numeq(actual['selected_minus_mean'],float(recorded['selected_minus_mean'])):
            raise SystemExit('saved paired delta differs from recomputed result')
    aggregate=readj(ROOT/'frozen/runs/aggregation/stdout.bin')
    ap={(p['task'],int(p['seed'])):p for p in aggregate['pairs']}
    for pair in pairs:
        p=ap[(pair['task'],pair['seed'])]
        if p['outcome']!=pair['outcome'] or not numeq(p['selected_nrmse'],pair['selected_normalized_rmse']) or not numeq(p['mean_nrmse'],pair['mean_normalized_rmse']):
            raise SystemExit('bounded aggregation differs from independent paired recomputation')
    result={'status':'valid','read_only':True,'target_search_launches':16,
       'receipts_present':sum(bool(x['receipt_present']) for x in frozen['runs']),
       'score_rows':len(score_rows),'paired_decisions_recomputed':len(pairs),
       'pairs':{task:{outcome:sum(p['task']==task and p['outcome']==outcome for p in pairs)
                     for outcome in ('selected_better','tie','selected_worse','incomplete')}
                for task in 'AB'},
       'recoveries':{arm:sum((r['arm']==arm and r['winner_recovered']=='True') for r in score_rows)
                     for arm in ('mean','selected')},'manifest_files_verified':len(manifest)}
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__': main()
