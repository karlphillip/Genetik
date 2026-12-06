#!/usr/bin/env python3
"""Pinned direct bounded-program command for search, verification and scoring."""
from __future__ import annotations
import ast,csv,hashlib,json,math,os,pathlib,resource,subprocess,sys,time
ADAPTER=pathlib.Path(os.environ['GENETIK_RESIDUAL_ADAPTER']).resolve()
def canon(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def readj(p): return json.loads(pathlib.Path(p).read_text())
def writej(x): sys.stdout.buffer.write(canon(x)+b'\n')
def csvrows(p):
    with pathlib.Path(p).open(newline='',encoding='utf-8') as f:return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
def xrow(r): return [r[k] for k in sorted(k for k in r if k.startswith('x'))]
def ev(txt,xs):
    tree=ast.parse(txt,mode='eval')
    def go(n):
        if isinstance(n,ast.Expression):return go(n.body)
        if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return xs[int(n.id[1:])]
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            y=go(n.operand);return y if isinstance(n.op,ast.UAdd) else -y
        if isinstance(n,ast.BinOp):
            a,b=go(n.left),go(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
            a=[go(z) for z in n.args]
            if n.func.id=='sin' and len(a)==1:return math.sin(a[0])
            if n.func.id=='powi' and len(a)==2 and int(a[1])==a[1]:return a[0]**int(a[1])
        raise ValueError('unsupported expression syntax')
    y=go(tree)
    if not math.isfinite(y):raise ValueError('nonfinite prediction')
    return y

def search(argv):
    if len(argv)!=6:raise SystemExit('search SEED ARM TRAINING STOP OUTER SNAPSHOT')
    seed,arm,train,stop,outer,snapshot=argv; train=pathlib.Path(train); pathlib.Path(snapshot).parent.mkdir(parents=True,exist_ok=True)
    try:
        allowed=os.sched_getaffinity(0); os.sched_setaffinity(0,{min(allowed)})
    except (AttributeError,OSError,ValueError):pass
    before=resource.getrusage(resource.RUSAGE_CHILDREN); start=time.monotonic()
    cmd=[str(ADAPTER),seed,arm,str(train),stop,snapshot]
    try:
        child=subprocess.run(cmd,capture_output=True,text=True,timeout=float(outer)-1,check=False)
        elapsed=time.monotonic()-start; after=resource.getrusage(resource.RUSAGE_CHILDREN); cpu=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
        try: q=json.loads(child.stdout.strip().splitlines()[-1])
        except Exception:q={'equation':None,'training_mse':None,'stop_reason':'no_export'}
        q.update({'child_process_status':'completed' if child.returncode==0 else f'exit_{child.returncode}','child_cpu_seconds':cpu,'child_elapsed_seconds':elapsed,'child_stderr_tail':child.stderr[-4000:]})
    except subprocess.TimeoutExpired:
        elapsed=time.monotonic()-start; after=resource.getrusage(resource.RUSAGE_CHILDREN); cpu=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
        q=readj(snapshot) if pathlib.Path(snapshot).exists() else {'equation':None,'training_mse':None,'stop_reason':'no_export'}
        q.update({'child_process_status':'timeout','child_cpu_seconds':cpu,'child_elapsed_seconds':elapsed,'child_stderr_tail':''})
    writej(q)

def load_matrix(program):
    p=readj(program/'program.json'); artifact=next(a for a in p['artifacts'] if a['id']=='run-matrix'); return readj(artifact['path'])['runs']
def outputs(program,runs):
    result=[]
    for r in runs:
        path=program/'runs'/r['run_id']/'stdout.bin'; receipt=readj(program/'runs'/r['run_id']/'receipt.json')
        try:q=json.loads(path.read_bytes())
        except Exception:q={'equation':None,'training_mse':None}
        result.append((r,q,receipt,path.read_bytes()))
    return result

def verify(argv):
    if len(argv)!=1:raise SystemExit('verify FROZEN_PROGRAM_DIR')
    program=pathlib.Path(argv[0]); runs=load_matrix(program)
    records=[]
    for r,q,receipt,raw in outputs(program,runs):
        if q.get('equation') is None:
            records.append({'run_id':r['run_id'],'candidate_sha256':sha(raw),'status':'missing_model'});continue
        rr=csvrows(r['training_path']); mse=sum((ev(q['equation'],xrow(z))-z['y'])**2 for z in rr)/len(rr)
        if not math.isclose(mse,q['training_mse'],rel_tol=1e-10,abs_tol=1e-12):raise RuntimeError('independent training MSE differs')
        if sha(pathlib.Path(r['training_path']).read_bytes())!=r['training_sha256']:raise RuntimeError('training input checksum differs')
        records.append({'run_id':r['run_id'],'candidate_sha256':sha(raw),'status':'verified','recomputed_training_mse':mse})
    writej({'status':'verified','records':records})

def score(argv):
    if len(argv)!=2:raise SystemExit('score FROZEN_PROGRAM_DIR VERIFIER_STDOUT')
    program=pathlib.Path(argv[0]); runs=load_matrix(program); ver=readj(argv[1]); vmap={r['run_id']:r for r in ver['records']}; scored=[]
    for r,q,receipt,raw in outputs(program,runs):
        if q.get('equation') is None:
            scored.append({'run_id':r['run_id'],'task':r['task'],'method':r['method'],'seed':r['seed'],'equation':None,'normalized_rmse':None,'recovered':False,'process_status':q.get('child_process_status','missing_output'),'bounded_status':receipt.get('status')});continue
        if vmap[r['run_id']].get('candidate_sha256')!=sha(raw):raise RuntimeError('verification receipt does not bind frozen winner')
        tr=csvrows(r['training_path']); he=csvrows(r['heldout_path']); pred=[ev(q['equation'],xrow(z)) for z in he]; mse=sum((a-z['y'])**2 for a,z in zip(pred,he))/len(he); rms=math.sqrt(sum(z['y']**2 for z in tr)/len(tr)); nr=math.sqrt(mse)/max(1,rms)
        scored.append({'run_id':r['run_id'],'task':r['task'],'method':r['method'],'seed':r['seed'],'equation':q['equation'],'heldout_rmse':math.sqrt(mse),'normalized_rmse':nr,'recovered':nr<=1e-6,'training_target_rms':rms,'nodes':q.get('nodes'),'candidate_evaluations':q.get('candidate_evaluations'),'training_loss_attempts':q.get('training_loss_attempts'),'ordinary_loss_attempts':q.get('ordinary_loss_attempts'),'fitting_loss_attempts':q.get('fitting_loss_attempts'),'fitting_row_attempts':q.get('fitting_row_attempts'),'proposal':{k:q.get(k,0) for k in ('residual_attempts','residual_generated','residual_fitted','residual_useful','residual_rejections','residual_invalid_fits','residual_proposal_node_visits','residual_lm_objectives','residual_lm_jacobians')},'lineage':q.get('residual_lineage','unknown'),'child_process_status':q.get('child_process_status'),'bounded_status':receipt.get('status'),'process_tree_cpu_seconds':receipt.get('worker_process_tree_cpu_seconds'),'charged_cpu_seconds':receipt.get('charged_cpu_seconds'),'process_tree_wall_seconds':receipt.get('worker_process_tree_wall_seconds'),'charged_wall_seconds':receipt.get('charged_wall_seconds'),'search_stop':q.get('stop_reason')})
    writej({'scores':scored,'score_count':len(scored)})
def aggregate(argv):
    if len(argv)!=1:raise SystemExit('aggregate SCORE_STDOUT')
    scored=readj(argv[0])['scores']; by={(r['task'],r['seed'],r['method']):r for r in scored}; pairs=[]
    for task in sorted({r['task'] for r in scored}):
        for seed in sorted({r['seed'] for r in scored if r['task']==task}):
            a=by.get((task,seed,'ordinary')); b=by.get((task,seed,'residual'))
            if not a or not b:pairs.append({'task':task,'seed':seed,'status':'incomplete','ordinary':a,'residual':b});continue
            x,y=a['normalized_rmse'],b['normalized_rmse']; delta=None if x is None or y is None else y-x
            outcome='incomplete' if delta is None else ('tie' if abs(delta)<=1e-12 else 'residual_better' if delta<0 else 'ordinary_better')
            pairs.append({'task':task,'seed':seed,'status':outcome,'ordinary_error':x,'residual_error':y,'residual_minus_ordinary':delta,'ordinary_recovered':a['recovered'],'residual_recovered':b['recovered']})
    writej({'pairs':pairs,'scores':scored,'complete':len(scored)==16})

def main():
    if len(sys.argv)<2:raise SystemExit('command required')
    op=sys.argv[1]; {'search':search,'verify':verify,'score':score,'aggregate':aggregate}[op](sys.argv[2:])
if __name__=='__main__':main()
