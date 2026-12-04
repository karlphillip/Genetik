#!/usr/bin/env python3
"""Freeze the 16-invocation bounded rational initializer comparison."""
import hashlib, json, os, platform, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
BASE=os.popen('git rev-parse HEAD').read().strip()
BINARY=(REPO/'out/rational-initializer-vs-ordinary-20261204/genetik-search').resolve()
PACKAGE=ROOT/'frozen'
SEEDS={'A':[202612401,202612402,202612403,202612404], 'B':[202612411,202612412,202612413,202612414]}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(path,value): Path(path).parent.mkdir(parents=True,exist_ok=True); Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def artifact(aid,path,role): return {'id':aid,'path':str(Path(path).resolve()),'role':role,'sha256':sha(path)}
def main():
    generator=ROOT/'source/generate_inputs.py'
    os.system(f'{sys.executable} "{generator}"')
    inputs=ROOT/'inputs'
    data_hashes={p.name:sha(p) for p in sorted(inputs.glob('*.csv'))}
    order=[]
    for i in range(4):
        for task in ('A','B'):
            seed=SEEDS[task][i]
            arms=['ordinary','seeded'] if ((i+(task=='B'))%2==0) else ['seeded','ordinary']
            for arm in arms:
                order.append({'task':task,'seed':seed,'arm':arm,'run_id':f'{task}-{seed}-{arm}'})
    if len(order)!=16 or len({r['run_id'] for r in order})!=16: raise RuntimeError('invalid run matrix')
    plan={
      'study':'Prospective public symbolic search comparison: ordinary Genetik vs training-only rational initializer',
      'base_sha':BASE,'comparison':'same public symbolicRegression entry point/configuration and reserved slot; ordinary arm supplies an empty batch, seeded arm calls rationalInitialExpressionProvider',
      'tasks':{'A':{'formula':'(0.62 - 0.21*x + 0.14*x^2)/(1.3 + 0.24*x + 0.09*x^2)','domain':[-1,1],'description':'fresh noiseless pole-free rational function'},'B':{'formula':'(0.48 + 0.27*x)/(1.6 + 0.18*x^2) + 0.42*sin(1.7*x)','domain':[-1,1],'description':'fresh noiseless rational plus sinusoidal function'}},
      'data':{'generator':'source/generate_inputs.py; binary64 evaluation, CSV with .17g','training_rows':31,'heldout_rows':32,'training_grid':'x_i=-1+2*i/30, i=0..30','heldout_grid':'x_j=-1+2*(j+0.5)/32, j=0..31; disjoint','sha256':data_hashes,'generator_sha256':sha(generator)},
      'seeds':SEEDS,'balanced_run_order':order,
      'search_config':{'population':24,'elites':2,'maxGenerationAttempts':20,'maxEvaluations':120,'maxTrainingLossAttempts':3000,'one_core':True,'outer_wall_seconds_from_launch':120,'bounded_worker_wall_cap_seconds':117,'bounded_worker_cpu_cap_seconds':117,'supervisor_allowance_seconds':3,'threads':1,'initializer_reserved_slots':1,'grammar':{'operators':['+','-','*','/','sin','powi'],'integer_powers':[2],'continuous_literals':[-8,8],'limits':{'nodes':31,'depth':8,'absolute_constant':8,'other_limit':1024}},'constant_fit':{'method':'ordinary_LM','coefficient_bounds':[-8,8],'initial_step':1,'minimum_step':1e-6,'maxLossAttempts':64,'maxSweeps':16,'maxProposals':1024,'LM_iterations':64,'LM_objective_evaluations':64,'LM_jacobians':64,'LM_mathematical_operations':1000000,'loss_tolerance':1e-24}},
      'initializer':{'arm':'seeded only; ordinary arm has no rational fitter call and offers no seed','provider':'rationalInitialExpressionProvider','one_shared_configuration':True,'reserved_slots':1,'maximum_work_units':3800,'maximum_arithmetic_operations':3800,'maximum_linear_algebra_operations':3800,'maximum_numerator_degree':2,'maximum_denominator_degree':2,'maximum_parameters':7,'maximum_absolute_coefficient':8,'complexity_weight':0,'refine_with_lm':False},
      'scoring':{'winner_selection':'training-only search fitness; no held-out use until after freeze_winners stage','metric':'held-out RMSE / max(1, training-target RMS)','recovery':'normalized RMSE <= 1e-6','paired_decision':'seeded minus ordinary normalized RMSE; tie if absolute difference <= 1e-12','domain':'assess all original source-level divisors on closed [-1,1]; report proved-valid, sampled-invalid, or uncertain','no_refit':True},
      'failure_handling':{'failed_search_launch_consumes_slot':True,'missing_equation_reported_as_missing_and_no_recovery':True,'missing_pair_reported_incomplete':True,'timeout_status_separate_from_equation_availability':True},
      'qualification':{'status':'passed','program_sha256':(ROOT/'rehearsal/qualification-v5/package/PROGRAM.sha256').read_text().split()[0],'protocol_sha256':hashlib.sha256((ROOT/'rehearsal/qualification-v5/package/program.json').read_bytes()).hexdigest(),'synthetic_records':'rehearsal/qualification-v5/package'},
      'source_sha256':{p.name:sha(p) for p in sorted((ROOT/'source').glob('*')) if p.is_file()},
      'binary_sha256':sha(BINARY),'build':{'compiler':'g++ 13.3.0','flags':'-std=c++20 -O0 -pthread','base_revision':BASE},
      'supervised_budget':{'search_launches':16,'total_program_invocations':22,'max_charged_cpu_seconds':2118,'max_charged_wall_seconds':2118,'program_id':'rational-initializer-vs-ordinary-targets-20261204-v1'}
    }
    planpath=ROOT/'plan/study-plan.json'; write(planpath,plan)
    art=[artifact('study-plan',planpath,'study-protocol'),artifact('source-generator',generator,'source'),artifact('source-adapter',ROOT/'source/search_adapter.cpp','source'),artifact('source-dispatch',ROOT/'source/bounded_dispatch.py','source'),artifact('source-assessor',ROOT/'source/assessor.py','assessor'),artifact('source-protocol-builder',ROOT/'source/prepare_target_protocol.py','source')]
    runs=[]; campaign=[]
    for e in order:
        rid=e['run_id']; arm=e['arm']; task=e['task']; seed=e['seed']; cfgpath=ROOT/'plan/run-configs'/f'{rid}.json'
        cfg={'binary':str(BINARY),'arm':arm,'seed':seed,'training_csv':str((inputs/f'task-{task}-training.csv').resolve()),'initializer_work':3800,'max_evaluations':120,'max_loss_attempts':3000}
        write(cfgpath,cfg); aid=f'config-{rid}'; art.append(artifact(aid,cfgpath,'run-config'))
        runs.append({'run_id':rid,'phase_id':'campaign','stdin_artifact':aid,'args':['search'],'max_cpu_seconds':117,'max_wall_seconds':117}); campaign.append(rid)
    for task in ('A','B'):
        art += [artifact(f'training-{task}',inputs/f'task-{task}-training.csv','training'),artifact(f'assessment-{task}',inputs/f'task-{task}-heldout.csv','assessment')]
    allids=campaign
    vcfg=ROOT/'plan/verify-config.json'; write(vcfg,{'package':str(PACKAGE.resolve()),'run_ids':allids}); art.append(artifact('verify-config',vcfg,'run-config'))
    runs.append({'run_id':'verification','phase_id':'verification','stdin_artifact':'verify-config','args':['verify'],'max_cpu_seconds':30,'max_wall_seconds':30})
    fcfg=ROOT/'plan/freeze-config.json'; write(fcfg,{'package':str(PACKAGE.resolve()),'run_ids':allids}); art.append(artifact('freeze-config',fcfg,'run-config'))
    runs.append({'run_id':'freeze-winners','phase_id':'verification','stdin_artifact':'freeze-config','args':['freeze_winners'],'max_cpu_seconds':30,'max_wall_seconds':30})
    scores={}
    for task in ('A','B'):
        sid=f'score-{task}'; scores[task]=sid
        cfg={'package':str(PACKAGE.resolve()),'freeze_run_id':'freeze-winners','training_csv':str((inputs/f'task-{task}-training.csv').resolve()),'run_ids':[e['run_id'] for e in order if e['task']==task]}
        runs.append({'run_id':sid,'phase_id':'scoring','stdin_artifact':f'assessment-{task}','args':['score',task,json.dumps(cfg,sort_keys=True,separators=(',',':'))],'max_cpu_seconds':30,'max_wall_seconds':30})
    acfg=ROOT/'plan/aggregate-config.json'; write(acfg,{'package':str(PACKAGE.resolve()),'score_a_run_id':scores['A'],'score_b_run_id':scores['B'],'seeds':SEEDS}); art.append(artifact('aggregate-config',acfg,'run-config'))
    runs.append({'run_id':'aggregation','phase_id':'aggregation','stdin_artifact':'aggregate-config','args':['aggregate'],'max_cpu_seconds':30,'max_wall_seconds':30})
    rcfg=ROOT/'plan/recovery-config.json'; write(rcfg,{'package':str(PACKAGE.resolve()),'aggregate_run_id':'aggregation'}); art.append(artifact('recovery-config',rcfg,'run-config'))
    runs.append({'run_id':'recovery','phase_id':'recovery','stdin_artifact':'recovery-config','args':['recovery'],'max_cpu_seconds':30,'max_wall_seconds':30})
    # Additive source and qualification details are all pinned in the protocol artifact set.
    old=json.loads(Path('research/pr93_rational_initializer_heldout_20261203/frozen/program.json').read_text())
    protocol={k:v for k,v in old.items() if k in ('schema','kind')}
    protocol.update({'source_commit':BASE,'protocol_id':'rational-initializer-vs-ordinary-targets-20261204-v1','limits':{'max_address_space_bytes':536870912,'max_cpu_seconds':117,'max_file_bytes':16777216,'max_invocations':22,'max_output_bytes':8388608,'max_stdin_bytes':1048576,'max_total_cpu_seconds':2118,'max_total_wall_seconds':2118,'max_wall_seconds':117},
      'command':{'executable':sys.executable,'sha256':sha(sys.executable),'version':f'CPython {platform.python_version()}','args':[str((ROOT/'source/bounded_dispatch.py').resolve())],'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0'},'runtime_files':[{'path':str(p.resolve()),'sha256':sha(p)} for p in [ROOT/'source/bounded_dispatch.py',ROOT/'source/assessor.py',BINARY]]},
      'artifacts':art,'runs':runs,'phase_plan':[{'phase_id':ph,'run_ids':ids} for ph,ids in [('preflight',[]),('campaign',campaign),('verification',['verification','freeze-winners']),('scoring',[scores['A'],scores['B']]),('aggregation',['aggregation']),('recovery',['recovery'])]],
      'program_budget':{'program_id':'rational-initializer-vs-ordinary-targets-20261204-v1','ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers/rational-initializer-vs-ordinary-targets-20261204-v1').resolve()),'max_lifetime_invocations':22,'max_lifetime_cpu_seconds':2128,'max_lifetime_wall_seconds':2148}})
    write(ROOT/'plan/bounded-program.json',protocol)
if __name__=='__main__': main()
