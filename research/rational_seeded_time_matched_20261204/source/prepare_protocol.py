#!/usr/bin/env python3
"""Generate and freeze all benchmark artifacts before any target invocation."""
import hashlib,json,os,platform,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
BASE=os.popen('git rev-parse HEAD').read().strip()
BINARY=(REPO/'out/rational-seeded-time-matched-20261204/search_adapter').resolve()
PACKAGE=ROOT/'frozen'
SEEDS={'A':[202612501,202612502,202612503,202612504],'B':[202612511,202612512,202612513,202612514]}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def artifact(i,p,role):return {'id':i,'path':str(Path(p).resolve()),'role':role,'sha256':sha(p)}
def main():
 os.system(f'{sys.executable} "{ROOT / "source/generate_inputs.py"}"')
 inputs=ROOT/'inputs'; synthetic=ROOT/'rehearsal'
 order=[]
 for i in range(4):
  for task in ('A','B'):
   seed=SEEDS[task][i]
   arms=['ordinary','seeded'] if ((i+(task=='B'))%2==0) else ['seeded','ordinary']
   for arm in arms:order.append({'task':task,'seed':seed,'arm':arm,'run_id':f'{task}-{seed}-{arm}'})
 if len(order)!=16 or len({x['run_id'] for x in order})!=16:raise RuntimeError('invalid planned run matrix')
 plan={
  'study':'Time-matched public Genetik symbolic search: ordinary versus fixed rational initializer',
  'base_sha':BASE,
  'comparison':'Same public symbolicRegression call, grammar, search and fitting settings, and rational initializer configuration; ordinary arm supplies an empty reserved batch, seeded arm calls rationalInitialExpressionProvider.',
  'tasks':{
   'A':{'description':'fresh noiseless pole-free rational function','formula':'(0.71 - 0.23*x + 0.11*x^2)/(1.35 + 0.17*x + 0.08*x^2)','domain':[-1,1]},
   'B':{'description':'fresh noiseless rational plus sinusoidal function','formula':'(0.39 + 0.22*x)/(1.45 + 0.13*x^2) + 0.37*sin(1.45*x)','domain':[-1,1]}},
  'data':{'generator':'source/generate_inputs.py; binary64 evaluation, CSV .17g','training_rows':31,'heldout_rows':32,'training_grid':'x_i=-1+2*i/30, i=0..30','heldout_grid':'x_j=-1+2*(j+0.5)/32, j=0..31; disjoint','sha256':{p.name:sha(p) for p in sorted(inputs.glob('*.csv'))}},
  'seeds':SEEDS,'balanced_run_order':order,
  'build':{'compiler':os.popen('g++ --version').readline().strip(),'flags':'-std=c++20 -O3 -DNDEBUG -pthread','base_revision':BASE,'binary_sha256':sha(BINARY)},
  'runtime':{'one_core':True,'outer_limit_seconds_from_launch':120,'graceful_stop_seconds_from_launch':100,'bounded_worker_cpu_seconds':117,'bounded_worker_wall_seconds':117,'supervisor_allowance_seconds':3,'graceful_stop':'ExecutionContext::requestStop; serialize the current best after cancellation'},
  'search_config':{'population':24,'elites':2,'maxGenerationAttempts':1000000,'maxEvaluations':10000000,'maxTrainingLossAttempts':1000000000,'max_initializer_work_units':3800,'initializer_reserved_slots':1,'same_rng_seed_within_pairs':True,'grammar':{'operators':['+','-','*','/','sin','powi'],'integer_powers':[2],'continuous_literals':[-8,8],'limits':{'nodes':31,'depth':8,'absolute_constant':8,'other_limit':1024}},'constant_fit':{'method':'ordinary_LM','coefficient_bounds':[-8,8],'initial_step':1,'minimum_step':1e-6,'maxLossAttempts':64,'maxSweeps':16,'maxProposals':1024,'LM_iterations':64,'LM_objective_evaluations':64,'LM_jacobians':64,'LM_mathematical_operations':1000000,'loss_tolerance':1e-24}},
  'initializer':{'configuration':'fixed to #101','provider':'rationalInitialExpressionProvider','degree_ceilings':[2,2],'maximum_parameters':7,'maximum_absolute_coefficient':8,'maximum_work_units':3800,'maximum_arithmetic_operations':3800,'maximum_linear_algebra_operations':3800,'complexity_weight':0,'refine_with_lm':False,'reserved_slots':1,'ordinary_arm':'no fitter call; empty batch in reserved slot'},
  'scoring':{'winner_selection':'training-only search score; freeze all offered seeds and final winners before held-out assessment','metric':'held-out RMSE / max(1, training-target RMS)','recovery_threshold':1e-6,'pair_tie_tolerance':1e-12,'domain':'check every original source-level divisor on closed [-1,1]','refit':False},
  'failure_handling':{'failed_launch_consumes_slot':True,'missing_equation_is_no_recovery':True,'missing_pair_is_reported_incomplete':True,'process_status_separate_from_equation_availability':True},
  'qualification':{'synthetic_task':'(0.28 - 0.16*x + 0.09*x^2)/(1.25 + 0.2*x + 0.06*x^2) + 0.21*sin(0.9*x)','status':'passed','package':'rehearsal/qualification-program-v5/frozen','both_arms_exceeded_120_candidates_and_exported_equations':True,'program_sha256':(ROOT/'rehearsal/qualification-program-v5/frozen/PROGRAM.sha256').read_text().split()[0]},
  'supervised_budget':{'target_search_launches':16,'program_invocations':22,'target_program_cpu_ceiling_seconds':2300,'target_program_wall_ceiling_seconds':2300,'cumulative_study_cpu_ceiling_seconds':3200,'cumulative_study_wall_ceiling_seconds':3200,'program_id':'rational-seeded-time-matched-targets-20261204-v1','accounting':'target program ceiling covers sixteen timed searches, freeze, independent assessment, aggregation, verification, and 8-second-per-run supervisor allowance. Cumulative 3,200-second ceilings also include all preserved synthetic qualification attempts and Release builds.'}
 }
 planpath=ROOT/'plan/study-plan.json';write(planpath,plan)
 art=[artifact('study-plan',planpath,'study-protocol'),artifact('source-generator',ROOT/'source/generate_inputs.py','source'),artifact('source-adapter',ROOT/'source/search_adapter.cpp','source'),artifact('source-dispatch',ROOT/'source/bounded_dispatch.py','source'),artifact('source-assessor',ROOT/'source/assessor.py','assessor'),artifact('source-builder',ROOT/'source/prepare_protocol.py','source')]
 runs=[]; campaign=[]
 # Synthetic qualification was completed and frozen under a separate program before these targets are admitted.
 for e in order:
  rid=e['run_id'];cfgpath=ROOT/'plan/run-configs'/f'{rid}.json'
  write(cfgpath,{'binary':str(BINARY),'arm':e['arm'],'seed':e['seed'],'training_csv':str((inputs/f"task-{e['task']}-training.csv").resolve()),'initializer_work':3800,'max_evaluations':10000000,'max_loss_attempts':1000000000})
  aid='config-'+rid;art.append(artifact(aid,cfgpath,'run-config'))
  runs.append({'run_id':rid,'phase_id':'campaign','stdin_artifact':aid,'args':['search'],'max_cpu_seconds':117,'max_wall_seconds':117,'max_supervisor_cpu_seconds':8});campaign.append(rid)
 for task in ('A','B'):
  art.extend([artifact('training-'+task,inputs/f'task-{task}-training.csv','training'),artifact('assessment-'+task,inputs/f'task-{task}-heldout.csv','assessment')])
 allids=[x['run_id'] for x in order]
 vcfg=ROOT/'plan/verify-config.json';write(vcfg,{'package':str(PACKAGE.resolve()),'run_ids':allids});art.append(artifact('verify-config',vcfg,'run-config'))
 runs.append({'run_id':'verification','phase_id':'verification','stdin_artifact':'verify-config','args':['verify'],'max_cpu_seconds':30,'max_wall_seconds':30})
 fcfg=ROOT/'plan/freeze-config.json';write(fcfg,{'package':str(PACKAGE.resolve()),'run_ids':allids});art.append(artifact('freeze-config',fcfg,'run-config'))
 runs.append({'run_id':'freeze-winners','phase_id':'verification','stdin_artifact':'freeze-config','args':['freeze_winners'],'max_cpu_seconds':30,'max_wall_seconds':30})
 scores={}
 for task in ('A','B'):
  sid='score-'+task;scores[task]=sid
  cfg={'package':str(PACKAGE.resolve()),'freeze_run_id':'freeze-winners','training_csv':str((inputs/f'task-{task}-training.csv').resolve()),'run_ids':[e['run_id'] for e in order if e['task']==task]}
  runs.append({'run_id':sid,'phase_id':'scoring','stdin_artifact':'assessment-'+task,'args':['score',task,json.dumps(cfg,sort_keys=True,separators=(',',':'))],'max_cpu_seconds':30,'max_wall_seconds':30})
 acfg=ROOT/'plan/aggregate-config.json';write(acfg,{'package':str(PACKAGE.resolve()),'score_a_run_id':scores['A'],'score_b_run_id':scores['B'],'seeds':SEEDS});art.append(artifact('aggregate-config',acfg,'run-config'))
 runs.append({'run_id':'aggregation','phase_id':'aggregation','stdin_artifact':'aggregate-config','args':['aggregate'],'max_cpu_seconds':30,'max_wall_seconds':30})
 rcfg=ROOT/'plan/recovery-config.json';write(rcfg,{'package':str(PACKAGE.resolve()),'aggregate_run_id':'aggregation'});art.append(artifact('recovery-config',rcfg,'run-config'))
 runs.append({'run_id':'recovery','phase_id':'recovery','stdin_artifact':'recovery-config','args':['recovery'],'max_cpu_seconds':30,'max_wall_seconds':30})
 old=json.loads(Path('research/rational_initializer_vs_ordinary_20261204/plan/bounded-program.json').read_text())
 protocol={k:old[k] for k in ('schema','kind')}
 protocol.update({'source_commit':BASE,'protocol_id':'rational-seeded-time-matched-targets-20261204-v1','limits':{'max_address_space_bytes':536870912,'max_cpu_seconds':117,'max_file_bytes':16777216,'max_invocations':22,'max_output_bytes':8388608,'max_stdin_bytes':1048576,'max_total_cpu_seconds':2300,'max_total_wall_seconds':2300,'max_wall_seconds':117},
  'command':{'executable':sys.executable,'sha256':sha(sys.executable),'version':f'CPython {platform.python_version()}','args':[str((ROOT/'source/bounded_dispatch.py').resolve())],'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0'},'runtime_files':[{'path':str(p.resolve()),'sha256':sha(p)} for p in [ROOT/'source/bounded_dispatch.py',ROOT/'source/assessor.py',BINARY]]},
  'artifacts':art,'runs':runs,'phase_plan':[{'phase_id':'preflight','run_ids':[]},{'phase_id':'campaign','run_ids':allids},{'phase_id':'verification','run_ids':['verification','freeze-winners']},{'phase_id':'scoring','run_ids':[scores['A'],scores['B']]},{'phase_id':'aggregation','run_ids':['aggregation']},{'phase_id':'recovery','run_ids':['recovery']}],
  'program_budget':{'program_id':'rational-seeded-time-matched-targets-20261204-v1','ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers/rational-seeded-time-matched-targets-20261204-v1').resolve()),'max_lifetime_invocations':22,'max_lifetime_cpu_seconds':2320,'max_lifetime_wall_seconds':2320}})
 write(ROOT/'plan/bounded-program.json',protocol)
 print(json.dumps({'base_sha':BASE,'target_data_hashes':plan['data']['sha256'],'binary_sha256':sha(BINARY),'invocations':len(runs),'target_launches':16,'protocol':str(ROOT/'plan/bounded-program.json')},indent=2))
if __name__=='__main__':main()
