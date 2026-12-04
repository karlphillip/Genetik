#!/usr/bin/env python3
"""One fixed bounded entry point for rehearsals, searches, controls, and post-run stages."""
import hashlib,importlib.util,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
STUDY=ROOT/'research/three_framework_benchmark_20261204'
PYSR_PY='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/pysr/bin/python'
OPERON_PY='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/operon/bin/python'
JULIA='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/runtimes/julia-1.10.3/bin/julia'
JULIA_PROJECT='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-project-1103'
JULIA_DEPOT='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-depot'
GENETIK=ROOT/'out/three-framework-genetik-20261204'
RATIONAL=ROOT/'out/three-framework-rational-control-20261204'
def load_assessor():
 p=STUDY/'source/assess_postrun_v12.py';s=importlib.util.spec_from_file_location('study_assessor_postrun_v12',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def search(config, started):
 framework=config['framework'];task=config['task'];seed=int(config['seed']);run_id=config['run_id'];train=config['training_path'];deadline=started+float(config.get('graceful_stop_seconds',100))
 if framework=='Genetik':cmd=[str(GENETIK),str(seed),train,str(max(0.01,deadline-time.monotonic()))];env=os.environ.copy()
 elif framework=='PySR':
  outdir=config['output_directory'];Path(outdir).mkdir(parents=True,exist_ok=True);cmd=[PYSR_PY,str(STUDY/'source/run_pysr.py'),'--run-id',run_id,'--launch-monotonic',str(started),'--seed',str(seed),'--task',task,'--train',train,'--output-dir',outdir,'--stop-deadline',str(deadline)];env=os.environ.copy();env.update({'PYTHON_JULIAPKG_EXE':JULIA,'PYTHON_JULIAPKG_PROJECT':JULIA_PROJECT,'PYTHON_JULIACALL_THREADS':'1','JULIA_NUM_THREADS':'1','JULIA_CPU_THREADS':'1','JULIA_DEPOT_PATH':JULIA_DEPOT})
 elif framework=='PyOperon':
  cmd=[OPERON_PY,str(STUDY/'source/run_operon.py'),'--run-id',run_id,'--seed',str(seed),'--task',task,'--train',train,'--stop-deadline',str(deadline)];env=os.environ.copy()
 elif framework=='GenetikRationalControl':cmd=[str(RATIONAL),'rational_control','0',train,str(config.get('control_wall_seconds',60))];env=os.environ.copy()
 else:raise ValueError(f'unknown framework {framework}')
 child_started=time.monotonic();p=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=False);elapsed=time.monotonic()-started
 sys.stderr.buffer.write(p.stderr);sys.stderr.flush()
 result=None
 for line in reversed(p.stdout.decode(errors='replace').splitlines()):
  try:
   candidate=json.loads(line)
   if isinstance(candidate,dict):result=candidate;break
  except Exception:pass
 if not isinstance(result,dict):result={'framework':framework,'task':task,'seed':seed,'expression':None,'adapter_error':'no valid JSON model export','adapter_stdout_tail':p.stdout.decode(errors='replace')[-2000:]}
 result.update({'run_id':run_id,'task':task,'framework':framework,'seed':seed,'adapter_exit_code':p.returncode,'process_tree_startup_seconds':None if result.get('startup_seconds') is None else child_started-started+float(result['startup_seconds']),'capture_elapsed_seconds':elapsed,'requested_graceful_stop_deadline_seconds':config.get('graceful_stop_seconds',100) if framework!='GenetikRationalControl' else None,'equation_saved_before_outer_deadline':elapsed<=120.0 and bool(result.get('expression'))})
 print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
 return p.returncode

def main():
 started=time.monotonic();c=json.load(sys.stdin);kind=c['kind']
 if kind in ('search','control','preflight_search'):
  rc=search(c,started);return rc
 if kind=='preflight_score':
  result=load_assessor().verify_preflight(c,Path(c['protocol_root']));print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 3
 if kind=='capture_hof':
  spec=importlib.util.spec_from_file_location('study_capture_hof',STUDY/'source/capture_hof.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);result=mod.capture(c);print(json.dumps(result,sort_keys=True,allow_nan=False));return 0
 if kind=='schema_score':
  result=load_assessor().check_two_input_capture(c,Path(c['protocol_root']));print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 4
 if kind=='saved_framework_preflight_score':
  result=load_assessor().check_saved_framework_preflight(c);print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 4
 if kind=='capture_boundary_cases':
  result=load_assessor().check_capture_boundaries(c);print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 4
 if kind=='freeze_winners':
  result=load_assessor().freeze_winners(c,Path(c['protocol_root']));print(json.dumps(result,sort_keys=True,allow_nan=False));return 0
 if kind=='score':
  result=load_assessor().score_frozen(c);print(json.dumps(result,sort_keys=True,allow_nan=False));return 0
 if kind=='aggregate':
  result=load_assessor().aggregate(c);print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 4
 if kind=='verify':
  result=load_assessor().verify_package(c,Path(c['protocol_root']));print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='passed' else 5
 raise ValueError(f'unknown stage kind {kind}')
if __name__=='__main__':
 try:sys.exit(main())
 except Exception as e:
  print(json.dumps({'status':'adapter_error','error':f'{type(e).__name__}: {e}'}),flush=True);raise
