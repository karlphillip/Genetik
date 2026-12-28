#!/usr/bin/env python3
"""Training-only policy runner. It never requests target or assessment data."""
import json, math, os, resource, subprocess, sys, time
from pathlib import Path
from proposals import proposals

HERE=Path(__file__).resolve().parent
BIN=Path(sys.argv[1]).resolve()
OUT=Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True,exist_ok=False)

def child_cpu():
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime+u.ru_stime

def call(args, data=None, limit=False):
    def limits():
        if limit:
            resource.setrlimit(resource.RLIMIT_CPU,(6,6))
    before=child_cpu(); start=time.monotonic()
    try:
        p=subprocess.run(args,input=data,text=True,capture_output=True,timeout=10,
                         preexec_fn=limits if limit else None)
    except subprocess.TimeoutExpired as e:
        cpu=child_cpu()-before
        return subprocess.CompletedProcess(args,124,e.stdout or '',e.stderr or 'wall timeout'),cpu,time.monotonic()-start
    cpu=child_cpu()-before
    return p,cpu,time.monotonic()-start

def rows_for(case_id):
    p,_,_=call([BIN,'train',str(case_id),'-'])
    if p.returncode: raise RuntimeError(f'fixture {case_id}: {p.stderr}')
    return p.stdout

def score(expr, rows, case_id):
    p,cpu,wall=call([BIN,'score','-',expr],rows)
    if p.returncode: return dict(status='score_error',probes=False,mse=None,relative=None,l2=None,cpu=cpu,wall=wall,error=p.stderr)
    fields=p.stdout.strip().split('\t')
    if len(fields)!=5: return dict(status='score_protocol_error',probes=False,mse=None,relative=None,l2=None,cpu=cpu,wall=wall,output=p.stdout)
    number=lambda s: (lambda x: x if math.isfinite(x) else None)(float(s))
    return dict(status=fields[0],probes=fields[1]=='1',mse=number(fields[2]),
                relative=number(fields[3]),l2=number(fields[4]),cpu=cpu,wall=wall)

def main():
    results=[]
    start_id=int(os.environ.get('START_ID','0'))
    if not 0<=start_id<240: raise ValueError('START_ID out of range')
    with (OUT/'training_decisions.jsonl').open('x') as out:
      for case_id in range(start_id,240):
        rows=rows_for(case_id)
        p,solver_cpu,solver_wall=call([BIN,'solve','-', '-'],rows,True)
        if p.returncode not in (0,):
            # Preserve a genuine hard-limit or execution failure as a miss, never retry it.
            status='solver_timeout' if p.returncode<0 else 'solver_failure'
            result={'id':case_id,'status':status,'exit':p.returncode,'stderr':p.stderr,
                    'solver_cpu':solver_cpu,'solver_wall':solver_wall,'arms':{}}
            results.append(result); out.write(json.dumps(result,sort_keys=True,allow_nan=False)+'\n');out.flush();continue
        fields=p.stdout.rstrip('\n').split('\t',7)
        if len(fields)!=8: raise RuntimeError(f'malformed solver output ID={case_id}: {p.stdout!r}')
        status=fields[0]; work=dict(zip(('pair_visits','starts','fit_loss_attempts','projection_checks','rejected_projections','max_features'),map(int,fields[1:7])))
        original=fields[7]
        arms={}
        if status=='accepted' and original:
            original_score=score(original,rows,case_id)
            arms['A']={'selected':original,'changed':False,'admitted':1,'attempted':0,
                       'candidates':[],'selected_score':original_score,
                       'policy_eval_cpu':0.0,'standalone_cpu':solver_cpu+original_score['cpu']}
            for arm,policy in [('Z','offset'),('R','simple'),('D','decimal')]:
                candidates=[]
                proposal_error=None
                try:
                    proposed=list(proposals(original,policy))
                except (ValueError, SyntaxError, RecursionError) as e:
                    proposed=[]; proposal_error=str(e)
                for radius,text in proposed:
                    sc=score(text,rows,case_id)
                    candidates.append({'radius':radius,'expression':text,**sc})
                best_expr=original; best_score=original_score; admitted=0
                for c in candidates:
                    if c['status']=='admitted':
                        admitted+=1
                        if c['l2'] is not None and best_score['l2'] is not None and c['l2']<best_score['l2']:
                            best_expr=c['expression']; best_score=c
                arms[arm]={'selected':best_expr,'changed':best_expr!=original,'admitted':admitted,
                           'attempted':len(candidates),'candidates':candidates,'selected_score':best_score,
                           'proposal_error':proposal_error,
                           'policy_eval_cpu':sum(c['cpu'] for c in candidates),
                           'standalone_cpu':solver_cpu+original_score['cpu']+sum(c['cpu'] for c in candidates)}
            shared_score={'mse':original_score['mse'],'relative':original_score['relative'],
                          'l2':original_score['l2'],'cpu':original_score['cpu'],'wall':original_score['wall']}
        else:
            for arm in 'AZRD': arms[arm]={'selected':None,'changed':False,'admitted':0,'attempted':0,'candidates':[],'selected_score':None}
        result={'id':case_id,'status':status,'expression':original or None,'work':work,
                'solver_cpu':solver_cpu,'solver_wall':solver_wall,'arms':arms}
        if status=='accepted' and original: result['shared_original_score']=shared_score
        results.append(result);out.write(json.dumps(result,sort_keys=True,allow_nan=False)+'\n');out.flush()
        if (case_id+1)%10==0: print(f'completed {case_id+1}/240',file=sys.stderr,flush=True)
    print(json.dumps({'cases':len(results),'accepted':sum(r['status']=='accepted' for r in results),
        'solver_cpu':sum(r['solver_cpu'] for r in results),'solver_wall':sum(r['solver_wall'] for r in results)},indent=2))
if __name__=='__main__': main()
