#!/usr/bin/env python3
"""Build and freeze the target campaign only after synthetic qualification."""
import csv,gzip,hashlib,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/accuracy_constrained_selection_20261205'
BASE='4e4b6c2de8581e65e5b44ce2e9cb174e37cb87ad';BIN=Path('/tmp/accuracy-capture-adapter-target')
FORMULAS={'A':'(0.47 + 0.29*x - 0.08*x^2)/(1.2 + 0.17*x + 0.05*x^2)',
 'B':'(0.38 - 0.14*x + 0.06*x^2)/(1.15 - 0.13*x + 0.04*x^2) + 0.23*sin(0.85*x)'}
SEEDS={'A':[202612701,202612702,202612703,202612704],'B':[202612711,202612712,202612713,202612714]}
ORDER=[('A',SEEDS['A'][0]),('B',SEEDS['B'][0]),('A',SEEDS['A'][1]),('B',SEEDS['B'][1]),('A',SEEDS['A'][2]),('B',SEEDS['B'][2]),('A',SEEDS['A'][3]),('B',SEEDS['B'][3])]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def run_id(task,seed):return f'{task}-{seed}'
def main():
 subprocess.run([sys.executable,str(STUDY/'source/generate_inputs.py')],cwd=ROOT,check=True,stdout=subprocess.PIPE)
 subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-pthread','-I',str(ROOT/'genetik'),str(STUDY/'source/capture_adapter.cpp'),'-o',str(BIN)],cwd=ROOT,check=True)
 binaries=STUDY/'binaries';binaries.mkdir(parents=True,exist_ok=True)
 with BIN.open('rb') as src,gzip.GzipFile(filename=str(binaries/'capture_adapter.gz'),mode='wb',compresslevel=9,mtime=0) as dst: dst.write(src.read())
 cpu=min(os.sched_getaffinity(0));py=Path(sys.executable).resolve();taskset=Path('/usr/bin/taskset')
 inputs=STUDY/'inputs';results=STUDY/'results';configs=STUDY/'plan/run-configs';configs.mkdir(parents=True,exist_ok=True)
 runs=[];phases={k:[] for k in ('preflight','campaign','verification','scoring','aggregation','recovery')};artifacts=[]
 def art(id,p,role):artifacts.append({'id':id,'path':str(Path(p).resolve()),'role':role,'sha256':sha(p)})
 source=[STUDY/'source/capture_adapter.cpp',STUDY/'source/bounded_dispatch.py',STUDY/'source/assess_select.py',STUDY/'source/generate_inputs.py',STUDY/'source/prepare_targets.py',BIN]
 source += sorted((ROOT/'genetik').rglob('*.hpp'))
 for i,p in enumerate(source):art(f'source-{i:03d}',p,'runtime-dependency')
 manifest=json.loads((inputs/'manifest.json').read_text())
 for name in sorted(manifest['sha256']):art('data-'+name.replace('.','-'),inputs/name,'training' if 'training' in name else 'assessment')
 art('data-manifest',inputs/'manifest.json','data-manifest')
 run_items=[]
 for task,seed in ORDER:
  rid=run_id(task,seed);train=inputs/f'task-{task}-training.csv';snap=results/'snapshots'/rid/'latest.json'
  cfg={'binary':str(BIN),'seed':seed,'training_csv':str(train.resolve()),'stop_seconds':100,'run_id':rid,'snapshot_path':str(snap.resolve())}
  cp=configs/f'{rid}.json';dump(cp,cfg);art('config-'+rid,cp,'run-config')
  item={'run_id':rid,'task':task,'seed':seed,'training_csv':str(train.resolve()),'snapshot_path':str(snap.resolve()),'config':str(cp.resolve())};run_items.append(item)
  runs.append({'run_id':rid,'phase_id':'campaign','stdin_artifact':'config-'+rid,'args':['search'],'max_cpu_seconds':107,'max_wall_seconds':115,'max_supervisor_cpu_seconds':8});phases['campaign'].append(rid)
 out_frozen=results/'frozen-selectors.json';out_scores=results/'assessment.json';out_agg=results/'aggregate.json'
 training={t:str((inputs/f'task-{t}-training.csv').resolve()) for t in ('A','B')};held={t:str((inputs/f'task-{t}-heldout.csv').resolve()) for t in ('A','B')}
 refs=FORMULAS
 stage_cfgs={
  'freeze':{'package':str((results/'frozen-v1').resolve()),'runs':run_items,'snapshots':{x['run_id']:x['snapshot_path'] for x in run_items},'training_paths':training,'frozen_path':str(out_frozen.resolve())},
  'score':{'frozen_path':str(out_frozen.resolve()),'training_paths':training,'heldout_paths':held,'references':refs,'scores_path':str(out_scores.resolve())},
  'aggregate':{'scores_path':str(out_scores.resolve()),'seeds':SEEDS,'aggregate_path':str(out_agg.resolve())},
  'verify':{'aggregate_path':str(out_agg.resolve()),'training_paths':training,'heldout_paths':held,'seeds':SEEDS}}
 stage_run_ids={'freeze':'freeze-selectors','score':'score-frozen','aggregate':'aggregate-results','verify':'verify-results'}
 for stage,rid in stage_run_ids.items():
  cp=configs/f'{rid}.json';dump(cp,stage_cfgs[stage]);art('config-'+rid,cp,'run-config')
  pid={'freeze':'verification','score':'scoring','aggregate':'aggregation','verify':'recovery'}[stage]
  runs.append({'run_id':rid,'phase_id':pid,'stdin_artifact':'config-'+rid,'args':[{'freeze':'freeze_targets','score':'score_targets','aggregate':'aggregate_targets','verify':'verify_targets'}[stage]],'max_cpu_seconds':20,'max_wall_seconds':30,'max_supervisor_cpu_seconds':3});phases[pid].append(rid)
 total_cpu=sum(x['max_cpu_seconds']+x['max_supervisor_cpu_seconds'] for x in runs);total_wall=sum(x['max_wall_seconds']+3 for x in runs)
 pid='accuracy-constrained-selection-targets-20261205-v1'
 program={'schema':1,'kind':'bounded_program','protocol_id':pid,'source_commit':BASE,'artifacts':artifacts,
  'command':{'executable':str(taskset),'sha256':sha(taskset),'version':'taskset single-core; Python '+platform.python_version(),
   'args':['-c',str(cpu),str(py),str((STUDY/'source/bounded_dispatch.py').resolve())],
   'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},
   'runtime_files':[{'path':str(Path(p).resolve()),'sha256':sha(p)} for p in (taskset,py,*source)]},
  'limits':{'max_invocations':len(runs),'max_address_space_bytes':2147483648,'max_cpu_seconds':120,'max_wall_seconds':120,'max_total_cpu_seconds':total_cpu,'max_total_wall_seconds':total_wall,'max_stdin_bytes':65536,'max_output_bytes':16777216,'max_file_bytes':1073741824},
  'program_budget':{'program_id':pid,'ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers'/pid).resolve()),'max_lifetime_invocations':len(runs),'max_lifetime_cpu_seconds':total_cpu,'max_lifetime_wall_seconds':total_wall},
  'phase_plan':[{'phase_id':k,'run_ids':phases[k]} for k in phases],'runs':runs}
 plan_dir=STUDY/'plan';dump(plan_dir/'bounded-program.json',program)
 study={'study':'accuracy-constrained equation selection from one ordinary Pareto search trajectory','base_sha':BASE,
  'tasks':{'A':{'family':'pole-free rational','domain':[-1,1],'formula':FORMULAS['A'],'source_denominator':'1.2 + 0.17*x + 0.05*x^2'},
           'B':{'family':'rational plus sinusoidal','domain':[-1,1],'formula':FORMULAS['B'],'source_denominator':'1.15 - 0.13*x + 0.04*x^2'}},
  'data':{'generator':'source/generate_inputs.py','training_rows':31,'heldout_rows':32,'grid':manifest['training_grid'],'heldout_grid':manifest['heldout_grid'],'sha256':manifest['sha256']},
  'seeds':SEEDS,'balanced_run_order':[{'task':t,'seed':s,'run_id':run_id(t,s)} for t,s in ORDER],
  'search':{'entry_point':'public symbolicRegression','one_core':True,'grammar':['+','-','*','/','sin','powi(x,2)'],'continuous_literal_bounds':[-8,8],
    'expression_limits':{'nodes':31,'depth':8,'absolute_constant':8},'population':48,'elites':2,'max_generation_attempts':1000000,
    'candidate_evaluation_limit':10000000,'training_loss_attempt_limit':1000000000,'coefficient_fit':'ordinary serial LM; bounds [-8,8]; max loss attempts 64; sweeps 16; proposals 1024; iterations/objective/Jacobian caps 64; math ops 1,000,000',
    'pareto':'prediction loss and node count, maximum frontier 48, same already-evaluated trajectory','stop':'return at first committed generation boundary at or after 100 seconds from launch; outer bounded wall cap 115 seconds with 8 CPU seconds reserved for supervisor'},
  'selectors':{'candidate_set':'union of public best-so-far candidate and public final Pareto frontier, identical inputs to all selectors; no fitting or prediction work during selection',
    'complexity':'Expression::nodeCount; every operator and terminal counts one; signed literal is one terminal',
    'lowest_loss':'minimum training MSE, ties by fewer nodes then canonical expression',
    'simple_selectors':'among source-domain-valid candidates with valid training fitness, minimize node count; tie by training MSE then canonical expression',
    'thresholds':{'training_normalized_rmse_0.01':0.01,'training_normalized_rmse_1e-6':1e-6},
    'missing_qualifier':'retain explicit missing result; no replacement candidate'},
  'assessment':{'metric':'held-out RMSE / max(1, training-target RMS)','recovery_threshold':1e-6,'heldout_access':'after all selector outputs per trajectory frozen',
    'pair_question':'strict 1e-6 selector has fewer nodes and held-out recovery at <=1e-6 relative to lowest-training-loss selector',
    'domain':'every original source-level divisor checked on closed [-1,1] before cancellation','structure':'exact SymPy identity after algebraic rearrangement and rational rescaling; approximate component coefficient agreement reported separately; undecidable labels remain uncertain'},
  'failure_handling':{'failed_launch_consumes_slot':True,'missing_stdout':'use latest atomically committed snapshot if present, with capture state/generation/elapsed; otherwise missing model','process_status_separate_from_capture':'true'},
  'budget':{'target_search_launches':8,'post_stages':4,'invocations':len(runs),'charged_cpu_ceiling_seconds':total_cpu,'charged_wall_ceiling_seconds':total_wall,'each_search_cpu_seconds':107,'each_search_wall_seconds':115,'supervisor_cpu_seconds':8}}
 dump(plan_dir/'study-plan.json',study)
 dump(plan_dir/'freeze-record.json',{'base_sha':BASE,'study_plan_sha256':sha(plan_dir/'study-plan.json'),'bounded_program_sha256':sha(plan_dir/'bounded-program.json'),'data_manifest_sha256':sha(inputs/'manifest.json'),'binary_sha256':sha(BIN),'binary_archive_sha256':sha(binaries/'capture_adapter.gz'),'candidate_search_launches':8,'total_program_invocations':len(runs),'charged_cpu_ceiling_seconds':total_cpu,'charged_wall_ceiling_seconds':total_wall,'freeze_complete_before_target_execution':True})
 print(json.dumps({'status':'frozen','base_sha':BASE,'run_count':len(run_items),'program_invocations':len(runs),'charged_cpu_ceiling':total_cpu,'charged_wall_ceiling':total_wall,'program_sha256':sha(plan_dir/'bounded-program.json'),'plan_sha256':sha(plan_dir/'study-plan.json'),'data_hashes':manifest['sha256']},sort_keys=True))
if __name__=='__main__':main()
