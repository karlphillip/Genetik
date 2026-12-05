#!/usr/bin/env python3
"""Freeze a bounded synthetic qualification for the live snapshot path."""
import hashlib,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/accuracy_constrained_selection_20261205'
TRAIN=STUDY/'qualification/training.csv';HELD=STUDY/'qualification/heldout.csv';BIN=Path('/tmp/accuracy-capture-adapter')
LEDGER=Path('/home/karlphillip/workspaces/primeResearcher/Genetik/Genetik-data/research-runs/accuracy-constrained-selection-20261205/process-ledgers/qualification-v2')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def main():
 subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-pthread','-I',str(ROOT/'genetik'),str(STUDY/'source/capture_adapter.cpp'),'-o',str(BIN)],cwd=ROOT,check=True)
 cpu=min(os.sched_getaffinity(0)); py=Path(sys.executable).resolve(); taskset=Path('/usr/bin/taskset')
 snapshots={rid:str((STUDY/'qualification/snapshots'/rid/'latest.json').resolve()) for rid in ('qual-full-100s','qual-forced-timeout')}
 configs={
 'qual-full-100s':{'binary':str(BIN),'seed':7900123,'training_csv':str(TRAIN.resolve()),'stop_seconds':100,'run_id':'qual-full-100s','snapshot_path':snapshots['qual-full-100s']},
 'qual-forced-timeout':{'binary':str(BIN),'seed':7900124,'training_csv':str(TRAIN.resolve()),'stop_seconds':110,'run_id':'qual-forced-timeout','snapshot_path':snapshots['qual-forced-timeout']},
 'qual-freeze':{'package':str((STUDY/'qualification/frozen').resolve()),'snapshots':snapshots,'training_csv':str(TRAIN.resolve()),'frozen_path':str((STUDY/'qualification/frozen-selection.json').resolve())},
 'qual-score':{'frozen_path':str((STUDY/'qualification/frozen-selection.json').resolve()),'training_csv':str(TRAIN.resolve()),'heldout_csv':str(HELD.resolve()),'scores_path':str((STUDY/'qualification/scores.json').resolve())},
 'qual-aggregate':{'frozen_path':str((STUDY/'qualification/frozen-selection.json').resolve()),'scores_path':str((STUDY/'qualification/scores.json').resolve()),'aggregate_path':str((STUDY/'qualification/aggregate.json').resolve())}}
 config_paths={}
 for rid,c in configs.items():
  p=STUDY/'qualification/configs'/f'{rid}.json';dump(p,c);config_paths[rid]=p
 source_files=[STUDY/'source/capture_adapter.cpp',STUDY/'source/bounded_dispatch.py',STUDY/'source/assess_select.py',ROOT/'genetik/SymbolicRegression.hpp',BIN,TRAIN,HELD]
 artifacts=[]
 def art(id,p,role):artifacts.append({'id':id,'path':str(Path(p).resolve()),'role':role,'sha256':sha(p)})
 for i,p in enumerate(source_files):art('runtime-'+str(i),p,'runtime-dependency')
 runs=[];phase={k:[] for k in ('campaign','verification','scoring','aggregation')}
 def add(rid,pid,stage,cpu_s,wall_s,sup=3):
  cp=config_paths[rid];art('config-'+rid,cp,'run-config')
  runs.append({'run_id':rid,'phase_id':pid,'stdin_artifact':'config-'+rid,'args':[stage],
               'max_cpu_seconds':cpu_s,'max_wall_seconds':wall_s,'max_supervisor_cpu_seconds':sup})
  phase[pid].append(rid)
 add('qual-full-100s','campaign','search',107,115,8)
 add('qual-forced-timeout','campaign','search',5,6,3)
 add('qual-freeze','verification','freeze_qualification',20,30,3)
 add('qual-score','scoring','score_qualification',20,30,3)
 add('qual-aggregate','aggregation','aggregate_qualification',20,30,3)
 maxcpu=sum(r['max_cpu_seconds']+r['max_supervisor_cpu_seconds'] for r in runs)
 maxwall=sum(r['max_wall_seconds']+3 for r in runs)
 program={'schema':1,'kind':'bounded_program','protocol_id':'accuracy-constrained-selection-qualification-20261205-v2',
  'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'artifacts':artifacts,
  'command':{'executable':str(taskset),'sha256':sha(taskset),'version':'taskset single-core; Python '+platform.python_version(),
   'args':['-c',str(cpu),str(py),str((STUDY/'source/bounded_dispatch.py').resolve())],
   'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},
   'runtime_files':[{'path':str(Path(p).resolve()),'sha256':sha(p)} for p in (taskset,py,*source_files)]},
  'limits':{'max_invocations':len(runs),'max_address_space_bytes':2147483648,'max_cpu_seconds':120,'max_wall_seconds':120,'max_total_cpu_seconds':maxcpu,'max_total_wall_seconds':maxwall,'max_stdin_bytes':65536,'max_output_bytes':16777216,'max_file_bytes':1073741824},
  'program_budget':{'program_id':'accuracy-constrained-selection-qualification-20261205-v2','ledger_dir':str(LEDGER.resolve()),'max_lifetime_invocations':len(runs),'max_lifetime_cpu_seconds':maxcpu,'max_lifetime_wall_seconds':maxwall},
  'phase_plan':[{'phase_id':k,'run_ids':phase[k]} for k in phase],'runs':runs}
 plan=STUDY/'qualification/program.json';dump(plan,program)
 protocol={'kind':'synthetic_capture_qualification','synthetic_target':'0.41 + 0.33*sin(0.73*x)','training_rows':31,'heldout_rows':32,
  'full_run':'100-second internal stop under actual bounded runner','forced_timeout':'6-second outer wall cap; internal stop at 110 seconds; stdout expected empty; atomic snapshot must remain usable',
  'selector_thresholds':[0.01,1e-6],'work_budget':{'max_charged_cpu_seconds':maxcpu,'max_charged_wall_seconds':maxwall,'invocations':len(runs)},
  'program_sha256':sha(plan),'binary_sha256':sha(BIN),'adapter_source_sha256':sha(STUDY/'source/capture_adapter.cpp'),
  'snapshot_contract':'atomic latest JSON tagged by run_id, generation, and elapsed seconds; only already-scored candidates'}
 dump(STUDY/'qualification/protocol.json',protocol)
 frozen=STUDY/'qualification/frozen';frozen.mkdir(parents=True,exist_ok=True)
 print(json.dumps({'program':str(plan),'runs':len(runs),'charged_cpu_ceiling':maxcpu,'charged_wall_ceiling':maxwall,'binary_sha256':sha(BIN),'program_sha256':sha(plan)},sort_keys=True))
if __name__=='__main__':main()
