#!/usr/bin/env python3
"""Freeze pretarget identities and produce the bounded six-search protocol."""
import hashlib,json,os,platform,shutil,sys
import subprocess,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
STUDY=ROOT/'research/missed_law_search_diagnosis_20261206'
BASE='a877a41b9ec34dc8c2e8d7509f2283c1545a569f'
SEEDS=[202612061,202612062,202612063]
TASKS=['feynman_I_13_12','feynman_I_12_11']
PY=Path(sys.executable).resolve();TASKSET=Path(shutil.which('taskset')).resolve()
BIN=(ROOT/'out/missed-law-search-diagnosis-20261206/search_adapter').resolve()
CPU=min(os.sched_getaffinity(0))
STAGES=STUDY/'source/bounded_stage.py'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
def dump(p,o):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
def addart(items,seen,ident,path,role,**extra):
 p=Path(path).resolve();item={'id':ident,'path':str(p),'role':role,'sha256':sha(p),**extra};items.append(item);seen[ident]=item;return item

def main():
 studyplan={
  'study':'ordinary Genetik search diagnosis for the two misses in PR #109',
  'base_sha':BASE,'source_commit':BASE,'task_order':TASKS,'seeds':SEEDS,
  'run_order':[{'task':t,'seed':s,'run_id':f'{t}-{s}'} for t in TASKS for s in SEEDS],
  'target_search_slots':6,'search_retry_policy':'none; every scheduled run remains recorded, including missing exports and timeouts',
  'existing_inputs':{'source_study':'research/pmlb_external_discovery_20261206',
    'training_sha256':{t:sha(STUDY/'inputs'/f'{t}-training.csv') for t in TASKS},
    'heldout_sha256':{t:sha(STUDY/'inputs'/f'{t}-heldout.csv') for t in TASKS},
    'training_rows':512,'heldout_rows':2048,'shared_frozen_split':True,
    'search_receives_training_only':True,'anonymous_columns':['x0','x1','x2','x3','x4']},
  'configuration':{'entrypoint':'public symbolicRegression', 'selection':'ordinary PredictionLoss ordering and best-seen candidate; fitting does not select over candidates',
    'population':128,'elites':2,'crossover_rate':0.9,'mutation_rate':0.35,'max_nodes':25,'max_depth':8,'max_abs_constant':8,
    'operators':['+','-','*','/','sin'],'continuous_literals':{'probability':1.0,'range':[-8,8]},
    'initial_max_depth':8,'mutation_max_depth':8,'max_generation_attempts':4294967295,
    'candidate_evaluation_limit':18446744073709551615,'training_loss_attempt_limit':18446744073709551615,
    'fitter':'ordinary serial Levenberg-Marquardt','fit_bounds':[-8,8],'fit_initial_step':1.0,'fit_minimum_step':1e-6,
    'fit_loss_attempts':64,'fit_sweeps':32,'fit_proposals':2048,'LM_iterations':64,'LM_objective_evaluations':64,
    'LM_jacobian_evaluations':64,'LM_mathematical_operations':1000000,'LM_loss_tolerance':1e-24,'rank_tolerance':1e-10,
    'internal_graceful_stop_seconds':110},
  'capture':{'hook':'RefinementDiagnostics::trace on ConstantRefinement::prepare plus SymbolicRegressionConfig::generationSnapshot',
    'record_fields':['generation','elapsed_seconds','pre_fit_expression','pre_fit_training_fitness','post_fit_expression','post_fit_training_fitness','fit_completed'],
    'snapshot':'fsync append of committed population at each generation plus atomic latest.json',
    'trace_max_records_per_run':1000000,'trace_output':'line-oriented JSON, write-through system call; dropped records explicitly counted'},
  'resources':{'single_core':CPU,'outer_elapsed_seconds_per_target_search_including_startup':120,
    'bounded_worker_wall_seconds':117,'bounded_supervisor_reserve_seconds':3,'target_max_elapsed_seconds':720,
    'max_address_space_bytes':536870912,'OMP_NUM_THREADS':1,'OPENBLAS_NUM_THREADS':1,'MKL_NUM_THREADS':1,
    'qualification_and_scoring_costs_separate_from_target_search_budget':True},
  'assessment':{'whole_law':'exact symbolic equivalence after algebraic rearrangement and only if all candidate source divisors are certified nonzero over [1,5]^5',
    'subtrees':'search each captured pre-fit and post-fit expression for predeclared law constituents; exact match separately from whole-law match',
    'heldout':'score frozen public-API winner after all six winners frozen; RMSE/max(1,RMS(training y)) <= 1e-6',
    'accurate_lost_candidate':'screen all saved observations with finite training score and normalized training RMSE <= 1e-3, plus every symbolic match; independent held-out score after selection freeze',
    'unknown_policy':'a missing trace row or inconclusive symbolic/domain result remains unknown',
    'pareto':'not configured by the ordinary prediction-loss search; report not applicable'},
  'recommendation_basis':'earliest verified whole-law stage or strongest partial expression observed; compare accuracy, validity, training scores, retained population and final winner; no production defaults change'}
 dump(STUDY/'plan/PRETARGET_FREEZE.json',studyplan)

 # One synthetic file per control with five anonymous inputs and zero labels. The
 # separate capture rehearsal uses a nontrivial five-input generated function.
 controls=[];spec_controls=[]
 for ti,t in enumerate(TASKS):
  tr_id=f'{t}-training';as_id=f'{t}-assessment'
  tp=STUDY/'inputs'/f'{t}-training.csv';ap=STUDY/'inputs'/f'{t}-heldout.csv'
  controls.append({'id':t,'training_artifact':tr_id,'training_sha256':sha(tp),
                   'assessment_artifact':as_id,'assessment_sha256':sha(ap)})
  synth_train=[];synth_assess=[]
  for i in range(10):synth_train.append({'inputs':[float((i+j+ti)%7-3) for j in range(5)],'expected':0.0})
  for i in range(4):synth_assess.append({'inputs':[float((i+j+ti+2)%7-3) for j in range(5)],'expected':0.0})
  spec_controls.append({'id':t,'protocol_training_artifact':tr_id,'protocol_training_sha256':sha(tp),
    'protocol_assessment_artifact':as_id,'protocol_assessment_sha256':sha(ap),
    'training':{'id':f'synthetic-{t}-training','synthetic_rows':synth_train},
    'assessment':{'id':f'synthetic-{t}-assessment','synthetic_rows':synth_assess}})
 run_matrix=[]
 for t in TASKS:
  for seed in SEEDS:
   run_matrix.append({'run_id':f'{t}-{seed}','control_id':t,'method':'ordinary_lm_trace','seed':seed,
      'training_artifact':f'{t}-training','assessment_artifact':f'{t}-assessment'})

 # Pinned pipeline command identities.
 stage_env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC','PYTHONHASHSEED':'0',
   'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
   'GENETIK_SEARCH_ADAPTER':str(BIN),'GENETIK_STUDY_ROOT':str(STUDY)}
 pycmd=[str(TASKSET),'-c',str(CPU),str(PY),str(STAGES)]
 stages={
  'runner':{'argv':pycmd+['runner','--manifest','{run_manifest}','--output','{candidate_outputs}'],
    'input_roles':['run_manifest'],'output_roles':['candidate_outputs'],'executable_artifact':'taskset','entrypoint_artifact':'bounded-stage',
  'dependencies':['python-runtime','search-adapter']},
  'verifier':{'argv':pycmd+['verifier','--manifest','{run_manifest}','--candidate-output','{candidate_outputs}','--output','{verified_receipts}'],
    'input_roles':['run_manifest','candidate_outputs'],'output_roles':['verified_receipts'],'executable_artifact':'taskset','entrypoint_artifact':'bounded-stage','dependencies':['python-runtime','search-adapter']},
  'scorer':{'argv':pycmd+['scorer','--manifest','{run_manifest}','--candidate-output','{candidate_outputs}','--verified-receipts','{verified_receipts}','--assessment-bundle','{assessment_bundle}','--output','{scores_output}'],
    'input_roles':['run_manifest','candidate_outputs','verified_receipts','assessment_bundle'],'output_roles':['scores_output'],'executable_artifact':'taskset','entrypoint_artifact':'bounded-stage','dependencies':['python-runtime','search-adapter']},
  'aggregator':{'argv':pycmd+['aggregator','--manifest','{run_manifest}','--scores-input','{scores_input}','--output','{report_output}'],
    'input_roles':['run_manifest','scores_input'],'output_roles':['report_output'],'executable_artifact':'taskset','entrypoint_artifact':'bounded-stage','dependencies':['python-runtime','search-adapter']}}
 for st in stages.values():st.update({'environment':stage_env,'version':'study-stage-v1',
   'runtime_identity':f'CPython {platform.python_version()}, Genetik adapter {sha(BIN)}, one-core taskset',
   'dependencies':['python-runtime','search-adapter']})
 from importlib.util import spec_from_file_location,module_from_spec
 specmod=spec_from_file_location('research_pipeline',ROOT/'scripts/research_pipeline.py');m=module_from_spec(specmod);sys.modules[specmod.name]=m;specmod.loader.exec_module(m)
 descriptor={'schema':1,'stages':stages}

 artifacts=[];by={}
 addart(artifacts,by,'python-runtime',PY,'pipeline-dependency')
 addart(artifacts,by,'taskset',TASKSET,'pipeline-executable')
 addart(artifacts,by,'bounded-stage',STAGES,'pipeline-dependency')
 addart(artifacts,by,'search-adapter',BIN,'pipeline-dependency')
 addart(artifacts,by,'search-adapter-source',STUDY/'source/search_adapter.cpp','pipeline-dependency')
 addart(artifacts,by,'protocol-preparer',STUDY/'source/prepare_protocol.py','pipeline-dependency')
 addart(artifacts,by,'pretarget-freeze',STUDY/'plan/PRETARGET_FREEZE.json','study-protocol')
 addart(artifacts,by,'source-split-manifest',STUDY/'inputs/source-manifest.json','data-manifest')
 addart(artifacts,by,'execution-gate',ROOT/'scripts/research_execution.py','execution-gate')
 addart(artifacts,by,'admission-tool',ROOT/'scripts/scientific_pipeline_preflight.py','admission-tool')
 addart(artifacts,by,'pipeline-module',ROOT/'scripts/research_pipeline.py','pipeline-dependency')
 runtime_paths=set()
 for binary in (BIN,PY,TASKSET):
  deps=subprocess.check_output(['ldd',str(binary)],text=True,stderr=subprocess.STDOUT)
  for line in deps.splitlines():
   match=re.search(r'=>\s+(/[^ ]+)',line)
   if match and Path(match.group(1)).is_file():runtime_paths.add(Path(match.group(1)).resolve())
 for i,p in enumerate(sorted(runtime_paths)):addart(artifacts,by,f'runtime-library-{i:02d}',p,'pipeline-dependency')
 dependency_ids=['python-runtime','search-adapter',*[f'runtime-library-{i:02d}' for i,_ in enumerate(sorted(runtime_paths))]]
 for st in stages.values():st['dependencies']=dependency_ids
 # Dependency pinning is part of the descriptor identity; hash only after the
 # final dependency lists have been installed.
 descriptor['sha256']=m.descriptor_digest(descriptor)
 pipeline_identity=m.pipeline_identity(descriptor)
 # Pin every installed Genetik header that compiled into the adapter.
 for i,p in enumerate(sorted((ROOT/'genetik').rglob('*.hpp'))):addart(artifacts,by,f'genetik-header-{i:03d}',p,'pipeline-dependency')
 for t in TASKS:
  addart(artifacts,by,f'{t}-training',STUDY/'inputs'/f'{t}-training.csv','training',control_id=t)
  addart(artifacts,by,f'{t}-assessment',STUDY/'inputs'/f'{t}-heldout.csv','assessment',control_id=t)

 # Create run configs/manifests, all search-visible files contain training only.
 raw=STUDY/'outputs/raw';raw.mkdir(parents=True,exist_ok=True)
 target_runs=[];target_configs={}
 for t in TASKS:
  for seed in SEEDS:
   rid=f'{t}-{seed}';train=STUDY/'inputs'/f'{t}-training.csv'
   run={'run_id':rid,'control_id':t,'method':'ordinary_lm_trace','seed':seed,
     'training_artifact':f'{t}-training','training_sha256':sha(train),'training_path':str(train.resolve()),
     'capture':{'trace_path':str((raw/rid/'trace.jsonl').resolve()),'snapshot_path':str((raw/rid/'snapshots.jsonl').resolve())}}
   cfg=STUDY/'plan/run-configs'/f'{rid}.json';dump(cfg,{'mode':'campaign','runs':[run]})
   target_configs[rid]=cfg;addart(artifacts,by,f'config-{rid}',cfg,'run-config')
   target_runs.append(run)
 verify_manifest=STUDY/'plan/manifests/verify.json';dump(verify_manifest,{'mode':'verify','runs':target_runs})
 addart(artifacts,by,'manifest-verify',verify_manifest,'run-manifest')
 score_manifests={}
 for t in TASKS:
  ap=STUDY/'inputs'/f'{t}-heldout.csv'
  for r in target_runs:
   if r['control_id']==t:r['assessment_artifact']=f'{t}-assessment';r['assessment_sha256']=sha(ap)
 bundle=STUDY/'plan/manifests/heldout-bundle.json'
 dump(bundle,{'datasets':{t:{'path':str((STUDY/'inputs'/f'{t}-heldout.csv').resolve()),
     'id':f'{t}-assessment','sha256':sha(STUDY/'inputs'/f'{t}-heldout.csv')} for t in TASKS}})
 addart(artifacts,by,'assessment-bundle',bundle,'assessment')
 score_manifest=STUDY/'plan/manifests/score-all.json'
 dump(score_manifest,{'mode':'score','runs':target_runs})
 score_manifests['all']=score_manifest;addart(artifacts,by,'manifest-score-all',score_manifest,'run-manifest')
 aggregate_manifest=STUDY/'plan/manifests/aggregate.json';dump(aggregate_manifest,{'mode':'aggregate','runs':target_runs})
 addart(artifacts,by,'manifest-aggregate',aggregate_manifest,'run-manifest')

 # Pipeline stage run allowlist: four synthetic qualification stages, six target
 # search launches, then independent training verification, held-out scoring and aggregation.
 def rd(rid,phase,stage,bindings,cpu,wall):return {'run_id':rid,'phase_id':phase,'stage_id':stage,'slot_bindings':bindings,'stdin_artifact':None,'max_cpu_seconds':cpu,'max_wall_seconds':wall,'max_supervisor_cpu_seconds':3}
 runs=[]
 runs.append(rd('preflight-runner','preflight','runner',{'run_manifest':{'kind':'controller_file','path':'inputs/preflight-runner.json'}},117,117))
 runs.append(rd('preflight-verifier','preflight','verifier',{'run_manifest':{'kind':'controller_file','path':'inputs/preflight-verifier.json'},'candidate_outputs':{'kind':'run_output','run_id':'preflight-runner','slot':'candidate_outputs'}},20,30))
 runs.append(rd('preflight-scorer','preflight','scorer',{'run_manifest':{'kind':'controller_file','path':'inputs/preflight-scorer.json'},'candidate_outputs':{'kind':'run_output','run_id':'preflight-runner','slot':'candidate_outputs'},'verified_receipts':{'kind':'run_output','run_id':'preflight-verifier','slot':'verified_receipts'},'assessment_bundle':{'kind':'controller_file','path':'inputs/preflight-assessment.json'}},20,30))
 runs.append(rd('preflight-aggregator','preflight','aggregator',{'run_manifest':{'kind':'controller_file','path':'inputs/preflight-aggregator.json'},'scores_input':{'kind':'run_output','run_id':'preflight-scorer','slot':'scores_output'}},20,30))
 for r in target_runs:
  runs.append(rd(r['run_id'],'campaign','runner',{'run_manifest':{'kind':'artifact','artifact_id':f'config-{r["run_id"]}'}},117,117))
 all_targets=[{'kind':'run_output','run_id':r['run_id'],'slot':'candidate_outputs'} for r in target_runs]
 runs.append(rd('campaign-verifier','verification','verifier',{'run_manifest':{'kind':'artifact','artifact_id':'manifest-verify'},'candidate_outputs':all_targets},60,90))
 runs.append(rd('campaign-scorer-all','scoring','scorer',{'run_manifest':{'kind':'artifact','artifact_id':'manifest-score-all'},'candidate_outputs':all_targets,'verified_receipts':{'kind':'run_output','run_id':'campaign-verifier','slot':'verified_receipts'},'assessment_bundle':{'kind':'artifact','artifact_id':'assessment-bundle'}},117,180))
 runs.append(rd('campaign-aggregator','aggregation','aggregator',{'run_manifest':{'kind':'artifact','artifact_id':'manifest-aggregate'},'scores_input':{'kind':'run_output','run_id':'campaign-scorer-all','slot':'scores_output'}},20,30))
 phases=[]
 for phase in ('preflight','campaign','verification','scoring','aggregation','recovery'):
  phases.append({'phase_id':phase,'run_ids':[r['run_id'] for r in runs if r['phase_id']==phase]})

 spec_path=STUDY/'plan/synthetic-pipeline-preflight.json'
 protocol={'schema':1,'kind':'bounded_program','protocol_id':'missed-law-search-diagnosis-20261206-v1','source_commit':BASE,
  'program_budget':{'program_id':'missed-law-search-diagnosis-20261206-v1',
   'ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers/missed-law-search-diagnosis-20261206-v1').resolve()),
   'max_lifetime_invocations':len(runs),'max_lifetime_cpu_seconds':1800,'max_lifetime_wall_seconds':1800},
  'limits':{'max_invocations':len(runs),'max_address_space_bytes':536870912,'max_stdin_bytes':65536,
    'max_output_bytes':16777216,'max_file_bytes':1073741824,'max_cpu_seconds':117,'max_wall_seconds':180,
    'max_total_cpu_seconds':sum(r['max_cpu_seconds']+r['max_supervisor_cpu_seconds'] for r in runs),
    'max_total_wall_seconds':sum(r['max_wall_seconds']+3 for r in runs)},
  'pipeline_descriptor':descriptor,'pipeline_identity':pipeline_identity,'artifacts':artifacts,
  'runs':runs,'phase_plan':phases,'controls':controls,'run_matrix':run_matrix,
  'preflight_qualification':{'stage_run_ids':{'runner':'preflight-runner','verifier':'preflight-verifier','scorer':'preflight-scorer','aggregator':'preflight-aggregator'},
    'expected_score_run_ids':[x['run_id'] for x in run_matrix],'expected_control_count':2,
    'expected_score_bindings':[{k:x[k] for k in ('run_id','control_id','method','seed')} for x in run_matrix],
    'spec_artifact_id':'synthetic-preflight-spec'},
  'study_plan':studyplan}
 # The spec and receipt roles are omitted by the canonical protocol binding,
 # avoiding a circular digest. The receipt is inserted after successful preflight.
 spec={'schema':1,'preflight_id':'missed-law-diagnostic-synthetic-v1','protocol_binding_sha256':None,
  'controls':spec_controls,'runs':run_matrix,'expected_run_count':len(run_matrix),
  'pipeline_descriptor_sha256':descriptor['sha256'],'limits':{'wall_seconds':150,'cpu_seconds':150,
    'address_space_bytes':536870912,'output_bytes':16777216}}
 # Add the spec artifact before computing its protocol-bound identity.
 spec_art={'id':'synthetic-preflight-spec','path':str(spec_path.resolve()),'role':'preflight-spec','sha256':'0'*64}
 artifacts.append(spec_art);by[spec_art['id']]=spec_art
 spec['protocol_binding_sha256']=sha_bytes=hashlib.sha256(canonical(protocol)).hexdigest()
 # pipeline preflight excludes admission_preflight and two special artifact roles only;
 # remove this spec role before calculating the binding.
 projected=dict(protocol);projected['artifacts']=[a for a in artifacts if a.get('role') not in ('admission_preflight_spec','admission_preflight_receipt')]
 spec['protocol_binding_sha256']=hashlib.sha256(canonical(projected)).hexdigest()
 spec_path.write_text(json.dumps(spec,sort_keys=True,indent=2)+'\n')
 spec_art['sha256']=sha(spec_path)
 protocol['artifacts']=artifacts
 dump(STUDY/'plan/bounded-program-protocol.json',protocol)
 freeze={'base_sha':BASE,'plan_sha256':sha(STUDY/'plan/PRETARGET_FREEZE.json'),
   'protocol_sha256':sha(STUDY/'plan/bounded-program-protocol.json'),'preflight_spec_sha256':sha(spec_path),
   'training_sha256':{t:sha(STUDY/'inputs'/f'{t}-training.csv') for t in TASKS},
   'heldout_sha256':{t:sha(STUDY/'inputs'/f'{t}-heldout.csv') for t in TASKS},
   'target_runs':run_matrix,'freeze_record_created_before_target_execution':True,
   'target_slots':6,'target_max_worker_seconds':6*117,'target_supervisor_reserve_seconds':6*3}
 dump(STUDY/'plan/freeze-record.json',freeze)
 print(json.dumps({'base_sha':BASE,'cpu':CPU,'runs':len(runs),'target_runs':len(target_runs),
   'protocol':str(STUDY/'plan/bounded-program-protocol.json'),'preflight_spec':str(spec_path),
   'descriptor_sha256':descriptor['sha256'],'preflight_bindings':len(run_matrix)},sort_keys=True))
if __name__=='__main__':main()
