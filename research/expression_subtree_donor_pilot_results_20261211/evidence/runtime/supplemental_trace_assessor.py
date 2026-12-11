#!/usr/bin/env python3
"""Bounded read-only exact-law checks over saved partial lineage traces only."""
import collections,hashlib,json,os,pathlib,signal,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'python-deps'))
import assessment_stage as a
CAP=ROOT/'assessment';INPUT=ROOT/'captures'
CPU_CAP=150.0;WALL_CAP=190.0;PER_CHECK_CPU=0.2
class BudgetStop(BaseException):pass
def stop(_sig,_frame):raise BudgetStop()
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def main():
 start=time.monotonic();cpu0=time.process_time();deadline=start+WALL_CAP
 checkpoint=CAP/'supplemental-trace-exact-checkpoint.jsonl';out=CAP/'supplemental-trace-exact-results.json'
 cached={}
 if checkpoint.exists():
  for line in checkpoint.read_text().splitlines():
   try:
    r=json.loads(line);cached[(r['task'],r['expression_sha256'])]=r
   except Exception:continue
 signal.signal(signal.SIGPROF,stop)
 slots=[];checks=0;hit_budget=False
 with checkpoint.open('ab') as ck:
  for slot in a.SLOTS:
   folder=INPUT/slot['run_id'];trace=folder/'lineage.jsonl'
   if not trace.exists():
    slots.append({'run_id':slot['run_id'],'task':slot['task'],'seed':slot['seed'],'pool_status':'no_trace','observations':0,'unique_equations':0,'inspected':0,'proved':0,'disproved':0,'unresolved':0,'exact_discovery':'unresolved'})
    continue
   equations=[];malformed=0;all_events=0;last_sequence=None
   with trace.open(encoding='utf-8') as stream:
    for line in stream:
     try:r=json.loads(line);all_events+=1;last_sequence=r.get('sequence')
     except Exception:malformed+=1;continue
     if r.get('stage') in {'before_fit','scored','final_selected'} and isinstance(r.get('expression'),str):
      equations.append({'equation':r['expression'],'candidate_id':r.get('candidate_id'),'sequence':r.get('sequence'),'stage':r.get('stage'),'training_mse':r.get('training_mse'),'fitness_state':r.get('fitness_state')})
   unique={}
   for row in equations:unique.setdefault(sha_bytes(row['equation'].encode()),row)
   results=[]
   for digest,row in unique.items():
    key=(slot['task'],digest)
    if key in cached:checked=cached[key]
    else:
     cpu_used=time.process_time()-cpu0;wall_used=time.monotonic()-start
     remaining=min(PER_CHECK_CPU,CPU_CAP-cpu_used)
     if remaining<=0 or wall_used>=WALL_CAP:
      hit_budget=True;break
     signal.setitimer(signal.ITIMER_PROF,remaining)
     try:checked={'task':slot['task'],'expression_sha256':digest,'equation':row['equation'],**a.exact_one(slot['task'],row['equation'])}
     except a.SymbolicDeadline:checked={'task':slot['task'],'expression_sha256':digest,'equation':row['equation'],'source_divisor_status':'unresolved','symbolic_status':'deadline','exact_status':'unresolved'}
     except BudgetStop:
      if time.process_time()-cpu0 >= CPU_CAP-0.01 or time.monotonic() >= deadline:
       hit_budget=True;break
      checked={'task':slot['task'],'expression_sha256':digest,'equation':row['equation'],'source_divisor_status':'unresolved','symbolic_status':'per_expression_cpu_deadline','exact_status':'unresolved'}
     except Exception as e:checked={'task':slot['task'],'expression_sha256':digest,'equation':row['equation'],'source_divisor_status':'unresolved','symbolic_status':'error','exact_status':'unresolved','detail':f'{type(e).__name__}: {e}'}
     finally:signal.setitimer(signal.ITIMER_PROF,0)
     ck.write((json.dumps(checked,sort_keys=True,separators=(',',':'))+'\n').encode());ck.flush();os.fsync(ck.fileno());cached[key]=checked;checks+=1
    results.append({**row,'expression_sha256':digest,'source_divisor_status':checked['source_divisor_status'],'symbolic_status':checked['symbolic_status'],'exact_status':checked['exact_status']})
   proved=sum(r['exact_status']=='proved' for r in results);disproved=sum(r['exact_status']=='disproved' for r in results);unresolved=sum(r['exact_status']=='unresolved' for r in results)
   witness=next((r for r in results if r['exact_status']=='proved'),None)
   slots.append({'run_id':slot['run_id'],'task':slot['task'],'seed':slot['seed'],'pool_status':'partial_trace_only','trace_events':all_events,'trace_bytes':trace.stat().st_size,'trace_malformed_lines':malformed,'last_sequence':last_sequence,'observations':len(equations),'unique_equations':len(unique),'inspected':len(results),'proved':proved,'disproved':disproved,'unresolved':unresolved,'exact_discovery':'proved' if witness else 'unresolved','earliest_witness':witness,'uninspected_unique_equations':len(unique)-len(results),'trace_tail':'incomplete: process stopped at worker CPU cap; no final export'})
   if hit_budget:break
 elapsed=time.monotonic()-start;cpu=time.process_time()-cpu0
 while len(slots)<len(a.SLOTS):
  slot=a.SLOTS[len(slots)];trace=INPUT/slot['run_id']/'lineage.jsonl'
  slots.append({'run_id':slot['run_id'],'task':slot['task'],'seed':slot['seed'],'pool_status':'assessment_budget_unreached','observations':0,'unique_equations':0,'inspected':0,'proved':0,'disproved':0,'unresolved':0,'exact_discovery':'unresolved','trace_present':trace.exists()})
 summary={'schema':'subtree-donor-trace-only-symbolic-assessment/1','classification':'supplemental offline read-only analysis; not a gate invocation; only archived partial lineage expressions; does not alter original receipts or bounded-stage outputs','source_divisor_rule':'original source divisors must be interval-proved nonzero on [1,5]^5; uncertain divisors remain unresolved','per_expression_cpu_cap_seconds':PER_CHECK_CPU,'overall_cpu_cap_seconds':CPU_CAP,'overall_wall_cap_seconds':WALL_CAP,'cpu_seconds':cpu,'elapsed_seconds':elapsed,'new_symbolic_checks':checks,'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'slots':slots,'assessment_budget_exhausted':hit_budget,'all_scheduled_slots_present':len(slots)==len(a.SLOTS)}
 tmp=out.with_suffix('.json.tmp');tmp.write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n');os.replace(tmp,out)
 print(json.dumps({k:summary[k] for k in ('cpu_seconds','elapsed_seconds','new_symbolic_checks','assessment_budget_exhausted','all_scheduled_slots_present','checkpoint_sha256')}))
if __name__=='__main__':main()
