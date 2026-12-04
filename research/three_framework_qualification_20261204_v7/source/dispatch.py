#!/usr/bin/env python3
"""Identity-preserving adapters and post-search stages for synthetic qualification."""
import importlib.util,json,os,subprocess,sys,time,hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
STUDY=ROOT/'research/three_framework_qualification_20261204_v7'
PYSR_PY='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/pysr/bin/python'
OPERON_PY='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/operon/bin/python'
JULIA='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/runtimes/julia-1.10.3/bin/julia'
JULIA_PROJECT='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-project-1103'
JULIA_DEPOT='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-depot'
GENETIK=ROOT/'out/three-framework-qualification-v3-genetik'
RATIONAL=ROOT/'out/three-framework-qualification-v3-rational'

def assessor():
    p=STUDY/'source/assess.py';s=importlib.util.spec_from_file_location('qualification_assessor',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def search(c,started):
    fw=c['framework'];rid=c['run_id'];task=c['task'];seed=int(c['seed']);train=c['training_path']
    deadline=started+float(c.get('graceful_stop_seconds',100))
    if fw=='Genetik':cmd=[str(GENETIK),str(seed),train,str(max(.01,deadline-time.monotonic())),rid];env=os.environ.copy()
    elif fw=='PySR':
        out=c['output_directory'];Path(out).mkdir(parents=True,exist_ok=True)
        cmd=[PYSR_PY,str(STUDY/'source/run_pysr.py'),'--run-id',rid,'--seed',str(seed),'--task',task,'--train',train,'--output-dir',out,'--stop-deadline',str(deadline),'--launch-monotonic',str(started)]
        env=os.environ.copy();env.update({'PYTHON_JULIAPKG_EXE':JULIA,'PYTHON_JULIAPKG_PROJECT':JULIA_PROJECT,'PYTHON_JULIACALL_THREADS':'1','JULIA_NUM_THREADS':'1','JULIA_CPU_THREADS':'1','JULIA_DEPOT_PATH':JULIA_DEPOT})
    elif fw=='PyOperon':
        cmd=[OPERON_PY,str(STUDY/'source/run_operon.py'),'--run-id',rid,'--seed',str(seed),'--task',task,'--train',train,'--stop-deadline',str(deadline)];env=os.environ.copy()
    elif fw=='GenetikRationalControl':cmd=[str(RATIONAL),'rational_control','0',train,str(c.get('control_wall_seconds',60)),rid];env=os.environ.copy()
    elif fw=='ReplaySaved':
        archive=[json.loads(line) for line in Path(c['archive_path']).read_text().splitlines() if line]
        selected=next(r for r in archive if r['run_id']==c['source_run_id'])
        row=selected['native_result'];row['qualification_original_process_status']=selected.get('process_status');p=subprocess.CompletedProcess([],0,stdout=(json.dumps(row)+'\n').encode(),stderr=b'')
        child_start=started;finished=time.monotonic();elapsed=finished-started
        print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True);return 0
    else:raise ValueError('unknown framework '+fw)
    child_start=time.monotonic();p=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=False);finished=time.monotonic();elapsed=finished-started
    sys.stderr.buffer.write(p.stderr);sys.stderr.flush();raw=p.stdout.decode(errors='replace');row=None
    for line in reversed(raw.splitlines()):
        try:
            q=json.loads(line)
            if isinstance(q,dict):row=q;break
        except Exception:pass
    export_dir=c.get('output_directory');sidecar=Path(export_dir)/'native-export.json' if export_dir else None;marker=Path(export_dir)/'native-export.complete.json' if export_dir else None
    if fw=='PySR' and sidecar and marker and sidecar.is_file() and marker.is_file():
        try:
            data=sidecar.read_bytes();m=json.loads(marker.read_text())
            if hashlib.sha256(data).hexdigest()==m.get('sha256'):
                durable=json.loads(data);durable.update(m);durable['native_export_sha256']=m['sha256'];durable['export_durable']=True
                if row is None:row=durable
                elif row.get('run_id')!=durable.get('run_id') or row.get('expression')!=durable.get('expression'):raise RuntimeError('stdout/sidecar export disagreement')
                row['native_export_sha256']=m['sha256'];row['export_durable']=True
        except Exception as e:raise RuntimeError(f'{rid}: invalid atomic PySR export: {e}')
    if row is None:row={'run_id':rid,'task':task,'framework':fw,'seed':seed,'expression':None,'adapter_error':'no valid durable model export','adapter_stdout_tail':raw[-2000:]}
    # Bind identities in the adapter contract, then reject disagreement instead of relabeling it.
    for key,want in (('run_id',rid),('task',task),('framework',fw),('seed',seed)):
        if row.get(key)!=want:raise RuntimeError(f'{rid}: adapter {key} mismatch: {row.get(key)!r} != {want!r}')
    row.update({'adapter_exit_code':p.returncode,'process_tree_startup_seconds':None if row.get('startup_seconds') is None else child_start-started+float(row['startup_seconds']),'capture_elapsed_seconds':finished-started,'equation_saved_before_outer_deadline':elapsed<=120.0 and bool(row.get('expression'))})
    print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True);return p.returncode

def main():
    started=time.monotonic();c=json.load(sys.stdin);kind=c['kind']
    if kind in ('search','control','qualification_search','replay'):return search(c,started)
    result=assessor()
    if kind=='semantic_cases':out=result.check_semantic_cases(c)
    elif kind=='capture_boundary_cases':out=result.check_capture_boundaries(c)
    elif kind=='negative_missing_export_regression':out=result.negative_missing_export_regression(c)
    elif kind=='capture_hof':
        spec=importlib.util.spec_from_file_location('capture_hof',STUDY/'source/capture_hof.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);out=mod.capture(c)
        out['status']='captured'
    elif kind=='freeze':out=result.freeze_winners(c,Path(c['protocol_root']))
    elif kind=='score':out=result.score_frozen(c)
    elif kind=='aggregate':out=result.aggregate(c)
    elif kind=='verify':out=result.verify_package(c,Path(c['protocol_root']))
    else:raise ValueError('unknown stage kind '+kind)
    print(json.dumps(out,sort_keys=True,allow_nan=False),flush=True)
    return 0 if out.get('status') in ('passed','frozen','completed','captured') else 4

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print(json.dumps({'status':'stage_error','error':f'{type(e).__name__}: {e}'}),flush=True);raise
