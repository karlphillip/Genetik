#!/usr/bin/env python3
"""Read-only clean-checkout validation for the successor campaign evidence."""
import ast,csv,gzip,hashlib,json,math,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parent
E=ROOT/'evidence'
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_text())
def fail(msg):raise SystemExit('FAIL: '+msg)
def eval_node(n,x):
 if isinstance(n,ast.Expression):return eval_node(n.body,x)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
 if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return x[int(n.id[1:])]
 if isinstance(n,ast.UnaryOp):
  v=eval_node(n.operand,x);return v if isinstance(n.op,ast.UAdd) else -v
 if isinstance(n,ast.BinOp):
  a,b=eval_node(n.left,x),eval_node(n.right,x)
  if isinstance(n.op,ast.Add):return a+b
  if isinstance(n.op,ast.Sub):return a-b
  if isinstance(n.op,ast.Mult):return a*b
  if isinstance(n.op,ast.Div):return a/b
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='sin':return math.sin(eval_node(n.args[0],x))
 raise ValueError(ast.dump(n))
def csv_data(path):
 with open(path,newline='') as f: rows=list(csv.DictReader(f))
 if not rows or list(rows[0])!=['x0','x1','x2','x3','x4','y']:fail('CSV columns/rows')
 return [[float(r[f'x{i}']) for i in range(5)] for r in rows],[float(r['y']) for r in rows]
def main():
 manifest=ROOT/'EVIDENCE.SHA256'
 for line in manifest.read_text().splitlines():
  h,rel=line.split('  ',1);p=ROOT/rel
  if not p.is_file() or sha(p)!=h:fail('manifest '+rel)
 result=read(E/'assessment/RESULTS.json'); scores=read(E/'assessment/selected-equation-scores.json'); plan=read(E/'package/assessment_plan.json'); study=read(E/'package/study.json'); inventory=read(E/'assessment/export-freeze.json')
 if len(result['slots'])!=12 or len(scores['slots'])!=12 or len(inventory['slots'])!=12:fail('expected twelve slot records')
 if study['source_revision']!='fa0de4bb396bbf113dd1f160a91293baca554997':fail('source revision')
 train={};held={};taskmap=plan['tasks']
 for task in taskmap:
  train[task]=csv_data(E/'inputs'/f'{task}-training.csv');held[task]=csv_data(E/'inputs'/f'{task}-heldout.csv')
 sm={x['run_id']:x for x in scores['slots']}; rm={x['run_id']:x for x in result['slots']}; im={x['run_id']:x for x in inventory['slots']}; count=0
 for slot in plan['slots']:
  rid=slot['run_id']; sr=read(E/'captures'/rid/'selection.json'); ix=im[rid]; score=sm[rid]; rr=rm[rid]
  trpath=E/'captures'/rid/'lineage.jsonl.gz'
  with gzip.open(trpath,'rb') as f: trace=f.read()
  if hashlib.sha256(trace).hexdigest()!=sr['trace_sha256']:fail('trace digest '+rid)
  if trace.count(b'\n')!=sr['trace_complete_lines']:fail('trace complete-line count '+rid)
  if sr['candidate_available']:
   candidate=E/'captures'/rid/'selected-candidate.json'
   if sha(candidate)!=sr['candidate_sha256'] or sha(candidate)!=ix['candidate_sha256']:fail('candidate hash '+rid)
   c=read(candidate);ack=sr['cutoff_evidence']
   if c['candidate_id']!=sr['candidate_id'] or c['expression']!=sr['equation'] or c['training_mse']!=sr['training_mse']:fail('candidate binding '+rid)
   if ack['ack_run_id']!=rid or ack['ack_candidate_sha256']!=sha(candidate) or not ack['eligible_by_cutoff'] or ack['acknowledgement_complete_monotonic_ns']>ack['cutoff_monotonic_ns']:fail('cutoff ack '+rid)
   if ix['export_status']!='verified':fail('inventory export '+rid)
   hx,hy=held[slot['task']];tx,ty=train[slot['task']];tree=ast.parse(c['expression'],mode='eval');pred=[eval_node(tree,x) for x in hx]
   mse=math.fsum((u-v)**2 for u,v in zip(pred,hy))/len(hy);rms=math.sqrt(math.fsum(y*y for y in ty)/len(ty));nrmse=math.sqrt(mse)/max(1.0,rms)
   if not math.isclose(mse,score['heldout_mse'],rel_tol=1e-12,abs_tol=1e-14):fail('heldout MSE '+rid)
   if not math.isclose(nrmse,score['heldout_nrmse'],rel_tol=1e-12,abs_tol=1e-14):fail('heldout NRMSE '+rid)
   if not math.isclose(nrmse,rr['heldout_nrmse'],rel_tol=1e-12,abs_tol=1e-14):fail('aggregated NRMSE '+rid)
   count+=1
  elif score['score_status']!='missing':fail('missing export score state '+rid)
 # Check event-chain and immutable gate receipts.
 ledger=read(E/'ledger/process-budget.json');events=[json.loads(x) for x in (E/'ledger/process-events.jsonl').read_text().splitlines()];prev='0'*64;completed={}
 for ev in events:
  claimed=ev.get('event_sha256');payload={k:v for k,v in ev.items() if k!='event_sha256'}
  if ev.get('previous_hash')!=prev or claimed!=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest():fail('ledger event chain')
  prev=claimed
  if ev.get('event')=='completed':completed[ev['run_id']]=ev
 if prev!=ledger['ledger_head'] or len(completed)!=17 or ledger['pending'] is not None:fail('ledger head/receipt count/pending')
 for rid,ev in completed.items():
  rp=E/'gate-runs'/rid/'receipt.json'
  if not rp.is_file() or sha(rp)!=ev['receipt_sha256']:fail('receipt hash '+rid)
 checkpoint=[json.loads(x) for x in (E/'assessment/exact-checkpoint.jsonl').read_text().splitlines()]
 if len(checkpoint)!=489 or result['exact_discovery']['checkpoint_records']!=len(checkpoint):fail('symbolic checkpoint count')
 if result['ledger']['ledger_head']!=ledger['ledger_head'] or result['ledger']['invocations_reserved']!=17:fail('result ledger binding')
 print(json.dumps({'status':'verified','heldout_scores_recomputed':count,'exports':sum(x['export_status']=='verified' for x in inventory['slots']),'target_slots':12,'gate_receipts':len(completed),'symbolic_checkpoint_records':len(checkpoint),'ledger_head':ledger['ledger_head']},sort_keys=True))
if __name__=='__main__':main()
