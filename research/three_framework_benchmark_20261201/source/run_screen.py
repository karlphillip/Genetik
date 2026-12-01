#!/usr/bin/env python3
"""Frozen serial runner: training-only inputs, one CPU, per-process outer cap."""
import csv,hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
STUDY=ROOT/'research/three_framework_benchmark_20261201'
FREEZE=json.loads((STUDY/'plan/freeze-record.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check_frozen():
 proto=STUDY/'plan/study-protocol.json'
 if sha(proto)!=FREEZE['protocol_sha256']:raise SystemExit('frozen protocol bytes changed')
 if subprocess.run(['git','merge-base','--is-ancestor',FREEZE['base_sha'],'HEAD'],cwd=ROOT,check=False).returncode:
  raise SystemExit('frozen base SHA is not an ancestor of checkout')
 if subprocess.run(['git','merge-base','--is-ancestor',FREEZE['protocol_commit'],'HEAD'],cwd=ROOT,check=False).returncode:
  raise SystemExit('frozen protocol commit is not an ancestor of checkout')
 for rel,expected in FREEZE['source_sha256'].items():
  if sha(STUDY/rel)!=expected:raise SystemExit(f'frozen source changed: {rel}')
 if sha(ROOT/'out/three-framework-genetik')!=FREEZE['genetik_binary_sha256']:raise SystemExit('Genetik adapter binary changed')
 for key,hash_key in [('pysr_python','pysr_python_sha256'),('operon_python','operon_python_sha256'),('julia_exe','julia_exe_sha256'),('pyoperon_extension_path','pyoperon_extension_sha256')]:
  if sha(FREEZE[key])!=FREEZE[hash_key]:raise SystemExit(f'frozen runtime changed: {key}')
 if sha(Path(FREEZE['julia_project'])/'Project.toml')!=FREEZE['julia_project_sha256']:raise SystemExit('frozen Julia project changed')
 if sha(Path(FREEZE['julia_project'])/'Manifest.toml')!=FREEZE['julia_manifest_sha256']:raise SystemExit('frozen Julia manifest changed')
 for rel,expected in FREEZE['input_sha256'].items():
  if sha(STUDY/rel)!=expected:raise SystemExit(f'frozen input changed: {rel}')
def supervisor(command,run_dir,extra_env):
 run_dir.mkdir(parents=True,exist_ok=False)
 args=[sys.executable,str(ROOT/'docs/d7/supervise_run.py'),'--wall-cap','120','--memory-cap-gib','6','--cpu','0','--stdout',str(run_dir/'stdout.bin'),'--stderr',str(run_dir/'stderr.bin'),'--result',str(run_dir/'supervisor.json'),'--cwd',str(ROOT)]
 for k,v in extra_env.items():args += ['--env',f'{k}={v}']
 args += ['--',*map(str,command)]
 outer=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,text=True)
 if not (run_dir/'supervisor.json').exists():raise RuntimeError('supervisor failed to write result: '+outer.stderr)
 return json.loads((run_dir/'supervisor.json').read_text()),outer.returncode
def best_from_pysr_hof(path):
 import pandas as pd
 p=Path(path)
 if not p.exists():return None
 try:df=pd.read_csv(p)
 except Exception:return None
 if df.empty:return None
 best=df.sort_values(['Loss','Complexity','Equation'],kind='mergesort').iloc[0]
 return {'expression':str(best['Equation']),'native_training_loss':float(best['Loss']),'native_complexity':int(best['Complexity']),'candidate_provenance':'latest persisted PySR hall-of-fame row; process status retained'}
def run_one(task,framework,seed,method='ordinary_search'):
 train=STUDY/'inputs'/f'{task}-training.csv'
 if method=='rational_control':
  framework='Genetik';run_id=f'{task}-Genetik-rational-control';cmd=[ROOT/'out/three-framework-genetik','rational_control',str(seed),train,'20'];env={}
 else:
  run_id=f'{task}-{framework}-seed-{seed}'
  if framework=='Genetik':cmd=[ROOT/'out/three-framework-genetik','ordinary_lm',str(seed),train,'20','128'];env={}
  elif framework=='PySR':
   adapter=STUDY/'outputs/raw'/run_id/'adapter.json'
   cmd=[FREEZE['pysr_python'],STUDY/'source/run_pysr.py','--seed',str(seed),'--task',task,'--train',train,'--output',adapter,'--seconds','20']
   env={'PYTHON_JULIAPKG_EXE':FREEZE['julia_exe'],'PYTHON_JULIAPKG_PROJECT':FREEZE['julia_project'],'PYTHON_JULIACALL_THREADS':'auto','JULIA_DEPOT_PATH':FREEZE['julia_depot']}
  elif framework=='PyOperon':
   adapter=STUDY/'outputs/raw'/run_id/'adapter.json'
   cmd=[FREEZE['operon_python'],STUDY/'source/run_operon.py','--seed',str(seed),'--train',train,'--output',adapter,'--seconds','20'];env={}
  else:raise ValueError(framework)
 run_dir=STUDY/'outputs/raw'/run_id;run_dir.parent.mkdir(parents=True,exist_ok=True)
 sup,supervisor_rc=supervisor(cmd,run_dir,env)
 expression=None;adapter_data={};capture=None
 if framework=='Genetik':
  lines=(run_dir/'stdout.bin').read_text(errors='replace').splitlines()
  for line in reversed(lines):
   try:
    obj=json.loads(line)
    if 'equation' in obj:adapter_data=obj;expression=obj.get('equation');capture='final_return' if expression else None;break
   except json.JSONDecodeError:pass
 elif framework=='PySR':
  path=run_dir/'adapter.json'
  if path.exists():
   adapter_data=json.loads(path.read_text());expression=adapter_data.get('expression');capture='adapter_selected_equation' if expression else None
  if not expression:
   h=best_from_pysr_hof(run_dir/'pysr'/f'{task}-{seed}'/'hall_of_fame.csv')
   if h:adapter_data.update(h);expression=h['expression'];capture='persisted_hall_of_fame'
 else:
  path=run_dir/'adapter.json'
  if path.exists():adapter_data=json.loads(path.read_text());expression=adapter_data.get('expression');capture='adapter_selected_equation' if expression else None
 status='completed' if sup.get('outcome')=='completed' and sup.get('exit_code')==0 else sup.get('outcome','failed')
 if sup.get('outcome')=='completed' and sup.get('exit_code')!=0:status='nonzero_exit'
 rec={'task':task,'framework':framework,'method':method,'seed':seed,'status':status,'exit_code':sup.get('exit_code'),'equation_captured':bool(expression),'capture_source':capture,'expression':expression,'adapter':adapter_data,'supervisor':sup,'supervisor_wrapper_exit':supervisor_rc,'run_directory':str(run_dir.relative_to(ROOT)),'training_sha256':sha(train),'heldout_opened':False}
 (run_dir/'run-record.json').write_text(json.dumps(rec,sort_keys=True,allow_nan=False)+'\n')
 return rec
# Frozen ordering: rotate framework order for each paired seed and task.
def schedule():
 bases=[['Genetik','PySR','PyOperon'],['PySR','PyOperon','Genetik'],['PyOperon','Genetik','PySR']]
 for task in ('rational','mixed'):
  for i,seed in enumerate(FREEZE['frozen_seed_matrix']):
   for framework in bases[i]:yield task,framework,seed

def main():
 if '--check-only' in sys.argv:
  check_frozen();planned=list(schedule())
  expected=2*3*3
  if len(planned)!=expected or len({(t,f,s) for t,f,s in planned})!=expected:raise SystemExit('frozen run schedule is incomplete or duplicated')
  print(json.dumps({'freeze_check':'passed','planned_searches':len(planned),'target_execution_started':False}));return
 check_frozen();out=STUDY/'outputs';out.mkdir(exist_ok=True)
 run_path=out/'run-records.jsonl';rows=[]
 for task,framework,seed in schedule():
  rec=run_one(task,framework,seed);rows.append(rec)
  with run_path.open('a') as f:f.write(json.dumps(rec,sort_keys=True,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
  print(json.dumps({'task':task,'framework':framework,'seed':seed,'status':rec['status'],'equation_captured':rec['equation_captured']},sort_keys=True),flush=True)
 # Two separately charged deterministic controls, never inserted into a search population.
 controls=[]
 for task in ('rational','mixed'):
  rec=run_one(task,'Genetik',0,'rational_control');controls.append(rec)
  with run_path.open('a') as f:f.write(json.dumps(rec,sort_keys=True,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
  print(json.dumps({'task':task,'framework':'Genetik','method':'rational_control','status':rec['status'],'equation_captured':rec['equation_captured']},sort_keys=True),flush=True)
 candidates=[r for r in rows+controls]
 (out/'frozen-winners.jsonl').write_text(''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in candidates))
 (out/'frozen-winners.sha256').write_text(sha(out/'frozen-winners.jsonl')+'  frozen-winners.jsonl\n')
 print(json.dumps({'frozen_winners':len(candidates),'sha256':sha(out/'frozen-winners.jsonl')}))
if __name__=='__main__':main()
