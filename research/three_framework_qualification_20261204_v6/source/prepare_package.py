#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/three_framework_qualification_20261204_v6';BASE='d5b637a839cdc27a0ca423839a07da0abfb0f66a'
PY='/usr/bin/python3';TASKSET='/usr/bin/taskset';PYSR='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/pysr/bin/python';JULIA='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/runtimes/julia-1.10.3/bin/julia';JPROJ='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-project-1103';JDEPOT='/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-depot'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def main():
 for x in ('outputs/raw/qual-pysr','plan/run-configs','results'): (STUDY/x).mkdir(parents=True,exist_ok=True)
 art=[];runs=[];phase={k:[] for k in ('preflight','campaign','verification','scoring','aggregation','recovery')}
 def artifact(i,p,role):art.append({'id':i,'path':str(Path(p).resolve()),'role':role,'sha256':sha(p)})
 for s in ('source/dispatch.py','source/assess.py','source/run_pysr.py','source/capture_hof.py','source/prepare_package.py','environment-lock.json','inputs/manifest.json'):
  artifact('src-'+Path(s).stem,STUDY/s,'source')
 for n in ('sinusoid-training.csv','sinusoid-heldout.csv','rational-training.csv','rational-heldout.csv'):artifact('data-'+n.replace('.csv',''),STUDY/'inputs'/n,'training' if 'training' in n else 'assessment')
 # Reuse the exact saved v3 framework/control records, without launching them again.
 expected=[
  {'run_id':'qual-genetik','task':'synthetic_sinusoid','framework':'Genetik','seed':74012001,'method':'ordinary_search','training_path':str((STUDY/'inputs/sinusoid-training.csv').resolve())},
  {'run_id':'qual-pysr-full-duration','task':'synthetic_sinusoid','framework':'PySR','seed':74012002,'method':'ordinary_search','training_path':str((STUDY/'inputs/sinusoid-training.csv').resolve()),'output_directory':str((ROOT/'research/three_framework_qualification_20261204_v5/outputs/raw/qual-pysr').resolve()),'graceful_stop_seconds':100},
  {'run_id':'qual-pyoperon','task':'synthetic_sinusoid','framework':'PyOperon','seed':74012003,'method':'ordinary_search','training_path':str((STUDY/'inputs/sinusoid-training.csv').resolve())},
  {'run_id':'qual-rational-control','task':'synthetic_rational','framework':'GenetikRationalControl','seed':0,'method':'specialist_control','training_path':str((STUDY/'inputs/rational-training.csv').resolve())}]
 def add(rid,pid,conf,cpu,wall,sup=3):
  conf['protocol_root']=str((STUDY/'frozen-program').resolve());cp=STUDY/'plan/run-configs'/f'{rid}.json';dump(cp,conf);aid='cfg-'+rid;artifact(aid,cp,'run-config');runs.append({'run_id':rid,'phase_id':pid,'stdin_artifact':aid,'max_cpu_seconds':cpu,'max_wall_seconds':wall,'max_supervisor_cpu_seconds':sup});phase[pid].append(rid)
 old=ROOT/'research/three_framework_qualification_20261204_v3/outputs/frozen-winners.jsonl'
 prior=ROOT/'research/three_framework_qualification_20261204_v5'
 hof=prior/'outputs/raw/qual-pysr/synthetic_sinusoid-74012002/hall_of_fame.csv'
 search_receipt=prior/'frozen-program/runs/qual-pysr-full-duration/receipt.json'
 artifact('saved-pysr-hof',hof,'synthetic_model')
 artifact('saved-pysr-search-receipt',search_receipt,'receipt')
 for item in expected:
  rid=item['run_id']
  if item['framework']=='PySR':
   item['receipt_source_run_id']='qual-pysr-hof-capture'
   add('qual-pysr-hof-capture','preflight',{'kind':'capture_hof','run_id':rid,'task':item['task'],'framework':item['framework'],'seed':item['seed'],'hall_of_fame_path':str(hof.resolve()),'search_receipt_path':str(search_receipt.resolve()),'training_path':item['training_path'],'deadline_seconds':120},20,20,3)
  else:
   add(rid,'preflight',{'kind':'replay','framework':'ReplaySaved','run_id':rid,'task':item['task'],'seed':item['seed'],'training_path':item['training_path'],'source_run_id':rid,'archive_path':str(old.resolve())},20,20,3)
 cases=[
 {'name':'constant','expression':'0.375','nvar':1,'points':[[0.0],[1.0],[-1.0]],'expected':[0.375,0.375,0.375],'expected_domain':'valid_no_source_divisors'},
 {'name':'sinusoidal','expression':'sin(x0)','nvar':1,'points':[[0.0],[1.5707963267948966],[-1.5707963267948966]],'expected':[0.0,1.0,-1.0],'expected_domain':'valid_no_source_divisors'},
 {'name':'integer-power','expression':'x0**2','nvar':1,'points':[[0.0],[1.0],[-1.0],[0.5]],'expected':[0.0,1.0,1.0,0.25],'expected_domain':'valid_no_source_divisors'},
 {'name':'native-genetik-powi','expression':'powi(x0,2)','nvar':1,'points':[[0.0],[1.0],[-1.0],[0.5]],'expected':[0.0,1.0,1.0,0.25],'expected_domain':'valid_no_source_divisors'},
 {'name':'multivariate-rational','expression':'(1+x0*x1)/(3+x0**2+x1**2)','nvar':2,'points':[[0,0],[1,1],[-1,1]],'expected':[1/3,0.4,0.0],'expected_domain':'valid'},
 {'name':'multivariate-rational-source-hole','expression':'(x0-x1)/(x0-x1)','nvar':2,'points':[[1,0],[0,1]],'expected':[1.0,1.0],'expected_domain':'invalid'}]
 add('qual-semantic-cases','preflight',{'kind':'semantic_cases','cases':cases},20,20)
 add('qual-capture-boundaries','preflight',{'kind':'capture_boundary_cases','deadline_seconds':120},20,20)
 add('qual-negative-missing-export','preflight',{'kind':'negative_missing_export_regression','expected_run_ids':[x['run_id'] for x in expected]},20,20)
 frozen=STUDY/'outputs/frozen-winners.jsonl';scores=STUDY/'outputs/assessment.jsonl';card=STUDY/'results/SCORECARD.md';agg=STUDY/'results/aggregate.json';sums=STUDY/'results/DERIVED-SHA256SUMS'
 add('qual-freeze-v4','verification',{'kind':'freeze','expected_runs':expected,'output_path':str(frozen.resolve())},30,30)
 add('qual-score-v4','scoring',{'kind':'score','frozen_winners_path':str(frozen.resolve()),'assessment_path':str(scores.resolve()),'training_paths':{'synthetic_sinusoid':str((STUDY/'inputs/sinusoid-training.csv').resolve()),'synthetic_rational':str((STUDY/'inputs/rational-training.csv').resolve())},'heldout_paths':{'synthetic_sinusoid':str((STUDY/'inputs/sinusoid-heldout.csv').resolve()),'synthetic_rational':str((STUDY/'inputs/rational-heldout.csv').resolve())}},30,30)
 add('qual-aggregate-v4','aggregation',{'kind':'aggregate','assessment_path':str(scores.resolve()),'scorecard_path':str(card.resolve()),'aggregate_path':str(agg.resolve())},20,20)
 add('qual-verify-v6','recovery',{'kind':'verify','study_root':str(STUDY.resolve()),'frozen_winners_path':str(frozen.resolve()),'assessment_path':str(scores.resolve()),'scorecard_path':str(card.resolve()),'aggregate_path':str(agg.resolve()),'checksum_path':str(sums.resolve()),'source_run_ids':['qual-genetik','qual-pysr-hof-capture','qual-pyoperon','qual-rational-control','qual-semantic-cases','qual-capture-boundaries','qual-negative-missing-export'],'expected_run_ids':[x['run_id'] for x in expected]},20,20)
 env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','HOME':'/home/karlphillip','PYTHON_JULIAPKG_EXE':JULIA,'PYTHON_JULIAPKG_PROJECT':JPROJ,'PYTHON_JULIACALL_THREADS':'1','JULIA_NUM_THREADS':'1','JULIA_CPU_THREADS':'1','JULIA_DEPOT_PATH':JDEPOT}
 runtime=[PY,TASKSET,STUDY/'source/dispatch.py',STUDY/'source/assess.py',STUDY/'source/run_pysr.py',STUDY/'source/capture_hof.py',PYSR,JULIA,Path(JPROJ)/'Project.toml',Path(JPROJ)/'Manifest.toml',STUDY/'environment-lock.json']
 runtime_files=[{'path':str(Path(x).resolve()),'sha256':sha(x)} for x in dict.fromkeys(str(Path(x).resolve()) for x in runtime)]
 max_total=1800;planned_cpu=sum(r['max_cpu_seconds']+r['max_supervisor_cpu_seconds'] for r in runs);planned_wall=sum(r['max_wall_seconds']+3 for r in runs)
 program={'schema':1,'kind':'bounded_program','protocol_id':'three-framework-synthetic-qualification-20261204-v6','source_commit':BASE,'artifacts':art,'command':{'executable':str(Path(TASKSET).resolve()),'sha256':sha(TASKSET),'version':'taskset single-core; Python bounded dispatcher','args':['-c','0',PY,str((STUDY/'source/dispatch.py').resolve())],'environment':env,'runtime_files':runtime_files},'limits':{'max_invocations':len(runs),'max_address_space_bytes':12884901888,'max_cpu_seconds':120,'max_wall_seconds':120,'max_total_cpu_seconds':max_total,'max_total_wall_seconds':max_total,'max_stdin_bytes':65536,'max_output_bytes':16777216,'max_file_bytes':1073741824},'program_budget':{'program_id':'three-framework-synthetic-qualification-20261204-v6','ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers/three-framework-synthetic-qualification-20261204-v6').resolve()),'max_lifetime_invocations':len(runs),'max_lifetime_cpu_seconds':max_total,'max_lifetime_wall_seconds':max_total},'phase_plan':[{'phase_id':p,'run_ids':phase[p]} for p in phase],'runs':runs}
 dump(STUDY/'plan/bounded-program.json',program)
 protocol={'qualification':'post-timeout capture of the exact full-duration PySR HOF row, followed by freeze, score and verification; synthetic only','base_sha':BASE,'deadline_policy':{'process_launch_clock':True,'graceful_stop_seconds':100,'outer_seconds':120,'long_search_supervisor_cpu_seconds':8,'PySR_iterations':1000000,'PySR_timeout_seconds':'remaining time until launch+100 seconds','capture':'complete HOF CSV with file timestamp conservatively bounded from the pre-launch reservation; independently evaluate the exact selected row after timeout'},'expected_runs':expected,'reused_saved_runs':['qual-genetik','qual-pyoperon','qual-rational-control'],'budget':{'runs':len(runs),'worst_case_charged_cpu_seconds':planned_cpu,'worst_case_charged_wall_seconds':planned_wall,'max_total_each_seconds':max_total},'output_contract':{'identity_fields':['run_id','task','framework','seed'],'pysr_selection':'minimum training loss, complexity, equation in the saved HOF CSV; exact row index retained','equation_vector_binding':'selected row, expression, independently evaluated predictions, run identity, HOF hash and conservative save-time bound'},'input_hashes':{x.name:sha(x) for x in sorted((STUDY/'inputs').glob('*.csv'))}}
 dump(STUDY/'plan/qualification-protocol.json',protocol)
 dump(STUDY/'plan/freeze-record.json',{'base_sha':BASE,'protocol_sha256':sha(STUDY/'plan/qualification-protocol.json'),'bounded_program_sha256':sha(STUDY/'plan/bounded-program.json'),'invocations':len(runs),'phase_counts':{k:len(v) for k,v in phase.items()},'planned_charged_cpu_seconds':planned_cpu,'planned_charged_wall_seconds':planned_wall})
 print(json.dumps({'status':'prepared','invocations':len(runs),'planned_cpu':planned_cpu,'planned_wall':planned_wall}))
if __name__=='__main__':main()
