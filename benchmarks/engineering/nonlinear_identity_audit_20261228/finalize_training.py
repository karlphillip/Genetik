"""Repair the raw TSV field split and complete policies from frozen fit outputs.

This program makes no fit calls and has no target/assessment access. It only
reuses candidate expressions already written by the one-pass runner.
"""
import json, math, os, resource, subprocess, sys, time
from pathlib import Path
from proposals import proposals

BIN=Path(sys.argv[1]).resolve(); RAW=Path(sys.argv[2]); OUT=Path(sys.argv[3])
OUT.parent.mkdir(parents=True,exist_ok=True)
if OUT.exists(): raise FileExistsError(OUT)

def child_cpu():
    u=resource.getrusage(resource.RUSAGE_CHILDREN); return u.ru_utime+u.ru_stime
def call(args,data=None):
    before=child_cpu(); start=time.monotonic()
    p=subprocess.run(args,input=data,text=True,capture_output=True,timeout=10)
    return p,child_cpu()-before,time.monotonic()-start
def rows(case_id):
    p,_,_=call([BIN,'train',str(case_id),'-'])
    if p.returncode: raise RuntimeError(f'train fixture {case_id}: {p.stderr}')
    return p.stdout
def score(expr,data,case_id):
    p,cpu,wall=call([BIN,'score','-',expr],data)
    if p.returncode: return {'status':'score_error','probes':False,'mse':None,'relative':None,'l2':None,'cpu':cpu,'wall':wall,'error':p.stderr}
    f=p.stdout.strip().split('\t')
    if len(f)!=5: return {'status':'score_protocol_error','probes':False,'mse':None,'relative':None,'l2':None,'cpu':cpu,'wall':wall,'output':p.stdout}
    number=lambda s: (lambda x: x if math.isfinite(x) else None)(float(s))
    return {'status':f[0],'probes':f[1]=='1','mse':number(f[2]),'relative':number(f[3]),'l2':number(f[4]),'cpu':cpu,'wall':wall}

def main():
    raw=[json.loads(line) for line in RAW.read_text().splitlines()]
    if len(raw)!=238 or [r['id'] for r in raw]!=list(range(2,240)):
        raise ValueError('raw record IDs/count drift; no searches repeated')
    with OUT.open('x') as out:
      for r in raw:
        ident=r['id']; raw_expr=r.get('expression') or ''
        # Original runner split maxFeatures and expression into one final field.
        pieces=raw_expr.split('\t',1)
        if len(pieces)!=2: raise ValueError(f'cannot recover original expression ID={ident}')
        max_features,original=pieces
        r['work']['max_features']=int(max_features)
        r['expression']=original or None
        if r['status']!='accepted' or not original:
            r['arms']={a:{'selected':None,'changed':False,'attempted':0,'admitted':0,'candidates':[]} for a in 'AZRD'}
            out.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n');out.flush();continue
        data=rows(ident); base=score(original,data,ident)
        r['arms']={'A':{'selected':original,'changed':False,'attempted':0,'admitted':int(base['status']=='admitted'),
                       'candidates':[],'selected_score':base,'policy_eval_cpu':0.0,
                       'standalone_cpu':r['solver_cpu']+base['cpu']}}
        for arm,policy in [('Z','offset'),('R','simple'),('D','decimal')]:
            try: proposed=list(proposals(original,policy)); error=None
            except (ValueError,SyntaxError,RecursionError) as e: proposed=[];error=str(e)
            candidates=[]
            for radius,text in proposed: candidates.append({'radius':radius,'expression':text,**score(text,data,ident)})
            best_expr=original;best=base;admitted=0
            for c in candidates:
                if c['status']=='admitted':
                    admitted+=1
                    if c['l2'] is not None and best['l2'] is not None and c['l2']<best['l2']:
                        best_expr,best=c['expression'],c
            r['arms'][arm]={'selected':best_expr,'changed':best_expr!=original,'attempted':len(candidates),
                'admitted':admitted,'candidates':candidates,'selected_score':best,'proposal_error':error,
                'policy_eval_cpu':sum(c['cpu'] for c in candidates),
                'standalone_cpu':r['solver_cpu']+base['cpu']+sum(c['cpu'] for c in candidates)}
        r['shared_original_score']={k:base[k] for k in ('mse','relative','l2','cpu','wall')}
        out.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n');out.flush()
        if ident%10==0: print(f'finalized training policies through ID {ident}',file=sys.stderr,flush=True)

if __name__=='__main__': main()
