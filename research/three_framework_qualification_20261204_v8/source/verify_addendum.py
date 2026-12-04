#!/usr/bin/env python3
"""Read-only additive verifier for the full-duration PySR synthetic qualification."""
import ast,hashlib,importlib.util,json,math,operator,subprocess,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3];V8=ROOT/'research/three_framework_qualification_20261204_v8';V3=ROOT/'research/three_framework_qualification_20261204_v3';V5=ROOT/'research/three_framework_qualification_20261204_v5'
def loadjsonl(p):return [json.loads(x) for x in Path(p).read_text().splitlines() if x]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def independent_predictions(expression, x):
 tree=ast.parse(expression,mode='eval').body
 def go(n):
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):return np.full(len(x),float(n.value))
  if isinstance(n,ast.Name) and n.id=='x0':return x[:,0]
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
   v=go(n.operand);return -v if isinstance(n.op,ast.USub) else v
  if isinstance(n,ast.BinOp) and type(n.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow):
   a,b=go(n.left),go(n.right);return {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:operator.pow}[type(n.op)](a,b)
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='sin' and len(n.args)==1 and not n.keywords:return np.sin(go(n.args[0]))
  raise ValueError('unsupported HOF syntax in independent evaluator')
 return np.asarray(go(tree),dtype=float)
def main():
 failures=[];manifest=V8/'results/ADDENDUM-SHA256SUMS';manifest_checked=0
 for line in manifest.read_text().splitlines():
  expected,rel=line.split('  ',1);path=(V8/rel).resolve();manifest_checked+=1
  if not path.is_file() or sha(path)!=expected:failures.append('addendum_checksum:'+rel)
 sp=importlib.util.spec_from_file_location('v8_assess',V8/'source/assess.py');ass=importlib.util.module_from_spec(sp);sp.loader.exec_module(ass)
 winners=loadjsonl(V8/'outputs/frozen-winners.jsonl');scores=loadjsonl(V8/'outputs/assessment.jsonl');ws={r['run_id']:r for r in winners};ss={r['run_id']:r for r in scores};expected={'qual-genetik','qual-pysr-full-duration','qual-pyoperon','qual-rational-control'}
 if set(ws)!=expected or set(ss)!=expected:failures.append('expected_four_identities')
 for rid,w in ws.items():
  fresh=ass.score_record(w,V8/'inputs/sinusoid-training.csv' if w['task']=='synthetic_sinusoid' else V8/'inputs/rational-training.csv',V8/'inputs/sinusoid-heldout.csv' if w['task']=='synthetic_sinusoid' else V8/'inputs/rational-heldout.csv')
  s=ss.get(rid,{})
  for field in ('normalized_heldout_rmse','recovered','native_prediction_check','expression','equation_available'):
   if fresh.get(field)!=s.get(field):failures.append(f'score:{rid}:{field}')
  if not w.get('equation_available') or s.get('native_prediction_check',{}).get('status')!='match' or s['native_prediction_check'].get('mismatches')!=0:failures.append('missing_or_mismatched_model:'+rid)
 capture=json.loads((V8/'frozen-program/runs/qual-pysr-hof-capture/stdout.bin').read_text().splitlines()[-1]);receipt=json.loads((V5/'frozen-program/runs/qual-pysr-full-duration/receipt.json').read_text());hof=Path(capture['durable_artifact_path'])
 if receipt.get('status')!='timed_out' or capture.get('process_status')!='timed_out':failures.append('process_status_not_preserved')
 if not hof.is_file() or sha(hof)!=capture.get('durable_artifact_sha256'):failures.append('hof_hash')
 elapsed=(hof.stat().st_mtime_ns-receipt['reserved_at_unix_ns'])/1e9
 if elapsed!=capture.get('capture_elapsed_seconds') or elapsed>120:failures.append('hof_deadline_bound')
 py=ws['qual-pysr-full-duration'];native=py['native_result']
 if py['process_status']!='timed_out' or not py['equation_available'] or native.get('selected_hall_of_fame_row',{}).get('equation')!=py['expression'] or native.get('run_id')!=py['run_id']:failures.append('pysr_selection_binding')
 if native.get('public_training_predictions') is None or native.get('export_durable') is not True:failures.append('pysr_prediction_or_durable_export')
 xtrain,ytrain=ass.readcsv(V8/'inputs/sinusoid-training.csv')
 independent=independent_predictions(py['expression'],xtrain)
 if not np.allclose(independent,np.asarray(native['public_training_predictions'],float),rtol=2e-7,atol=2e-7):failures.append('independent_hof_vector_reproduction')
 independent_mse=float(np.mean((independent-ytrain)**2))
 if not math.isclose(independent_mse,float(native['selected_hall_of_fame_row']['loss']),rel_tol=1e-8,abs_tol=1e-30):failures.append('independent_hof_training_loss')
 semantic=json.loads((V8/'frozen-program/runs/qual-semantic-cases/stdout.bin').read_text().splitlines()[-1]);negative=json.loads((V8/'frozen-program/runs/qual-negative-missing-export/stdout.bin').read_text().splitlines()[-1]);boundary=json.loads((V8/'frozen-program/runs/qual-capture-boundaries/stdout.bin').read_text().splitlines()[-1])
 if semantic.get('native_genetik_powi_scorer_regression',{}).get('prediction_check')!={'status':'match','rows_compared':4,'mismatches':0,'maximum_absolute_difference':0.0}:failures.append('powi_regression')
 if negative.get('status')!='passed' or 'expected_all_models' not in negative.get('rejected_for',[]):failures.append('negative_missing_export_regression')
 if boundary.get('status')!='passed':failures.append('deadline_boundary_regression')
 v=subprocess.run([sys.executable,str(ROOT/'scripts/research_execution.py'),'verify-program','--protocol-dir',str(V8/'frozen-program')],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
 try:prog=json.loads(v.stdout)
 except Exception:prog={}
 if v.returncode or prog.get('status')!='valid':failures.append('bounded_program_verification')
 # Reconcile every bounded receipt across preserved v1-v3 and additive v4-v8.
 package_rows=[]
 for i in (1,2):
  d=ROOT/('research/three_framework_qualification_20261204' if i==1 else f'research/three_framework_qualification_20261204_v{i}')
  fs=sorted(d.rglob('receipt.json'));rs=[json.loads(p.read_text()) for p in fs]
  package_rows.append({'package':f'v{i}','invocations':len(rs),'cpu':sum(x.get('charged_cpu_seconds',0) or 0 for x in rs),'wall':sum(x.get('charged_wall_seconds',0) or 0 for x in rs)})
 d=ROOT/'research/three_framework_qualification_20261204_v3';audit=json.loads((d/'results/receipt-charge-audit.json').read_text())
 package_rows.append({'package':'v3','invocations':audit['invocations'],'cpu':audit['cpu_seconds_charged'],'wall':audit['wall_seconds_charged']})
 for i in range(4,9):
  fs=sorted((ROOT/f'research/three_framework_qualification_20261204_v{i}'/'frozen-program/runs').glob('*/receipt.json'));rs=[json.loads(p.read_text()) for p in fs]
  package_rows.append({'package':f'v{i}','invocations':len(rs),'cpu':sum(x.get('charged_cpu_seconds',0) or 0 for x in rs),'wall':sum(x.get('charged_wall_seconds',0) or 0 for x in rs)})
 totals={'invocations':sum(x['invocations'] for x in package_rows),'cpu':sum(x['cpu'] for x in package_rows),'wall':sum(x['wall'] for x in package_rows)}
 saved_audit=json.loads((V8/'results/attempt-charge-audit.json').read_text())
 if totals['invocations']!=saved_audit['total_invocations'] or totals['cpu']!=saved_audit['total_charged_cpu_seconds'] or totals['wall']!=saved_audit['total_charged_wall_seconds']:failures.append('cumulative_charge_audit')
 result={'status':'passed' if not failures else 'failed','addendum_manifest_entries_checked':manifest_checked,'recomputed_scores':len(ss),'models_with_matching_vectors':sum(1 for s in scores if s['native_prediction_check']['status']=='match' and s['native_prediction_check']['mismatches']==0),'independent_hof_vector_rows':len(independent),'independent_hof_training_mse':independent_mse,'pysr_process_status':receipt.get('status'),'pysr_capture_elapsed_upper_bound_seconds':elapsed,'pysr_hof_sha256':sha(hof),'powi_scorer_regression':'passed' if 'powi_regression' not in failures else 'failed','negative_missing_export':'passed' if negative.get('status')=='passed' else 'failed','bounded_program_status':prog.get('status'),'cumulative_bounded_receipts':totals,'failures':failures}
 print(json.dumps(result,sort_keys=True));return 0 if not failures else 1
if __name__=='__main__':sys.exit(main())
