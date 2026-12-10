#!/usr/bin/env python3
"""Create the immutable bounded-program plan; does not execute target searches."""
from __future__ import annotations
import base64, hashlib, json, os, pathlib, shutil, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
RESULTS=HERE.parents[2]
PILOT=pathlib.Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/worktrees/expression-crossover-pilot-20261209')
SOURCE_STUDY=PILOT/'research/expression_crossover_pilot_20261209'
SOURCE_SHA='9f4aab239ede5d9f84f9128a46045bb48785a164'
SEARCH=PILOT/'build/review/genetik_regression_search';EVALUATOR=PILOT/'build/review/genetik_regression_evaluate'
PYTHON=pathlib.Path('/usr/bin/python3.12')
PROGRAM_ID='expression-crossover-pilot-20261209-v2'
PROGRAM_ID_DIR=pathlib.Path('/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209')
PROGRAM_DIR=PROGRAM_ID_DIR/'program-r02';INPUTS=PROGRAM_ID_DIR/'inputs-r02'
SEEDS=list(range(202612101,202612107));TASKS=[f't{i:02d}' for i in range(1,7)]
STAGE=HERE/'pipeline_stage.py'

def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p):return sha_bytes(pathlib.Path(p).read_bytes())
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def write_json(path,x):
 p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(canonical(x)+b'\n')
def add_artifact(artifacts,aid,path,role):
 p=pathlib.Path(path).resolve();artifacts.append({'id':aid,'path':str(p),'sha256':sha(p),'role':role})
def ldd_paths(exe):
 text=subprocess.run(['ldd',str(exe)],check=True,text=True,capture_output=True).stdout
 found=[]
 for line in text.splitlines():
  if '=>' in line:
   rhs=line.split('=>',1)[1].strip().split()[0]
   if rhs.startswith('/') and pathlib.Path(rhs).is_file():found.append(pathlib.Path(rhs).resolve())
  elif line.lstrip().startswith('/'):
   path=pathlib.Path(line.strip().split()[0])
   if path.is_file():found.append(path.resolve())
 return found

def main():
 if subprocess.run(['git','-C',str(PILOT),'rev-parse','HEAD'],check=True,text=True,capture_output=True).stdout.strip()!=SOURCE_SHA:raise SystemExit('reviewed source HEAD mismatch')
 if subprocess.run(['git','-C',str(PILOT),'status','--porcelain'],check=True,text=True,capture_output=True).stdout.strip():raise SystemExit('reviewed source worktree is dirty')
 if PROGRAM_DIR.exists():raise SystemExit(f'bounded package destination already exists: {PROGRAM_DIR}')
 if (pathlib.Path('/home/karlphillip/.local/state/genetik/research-process-ledgers')/PROGRAM_ID).exists():raise SystemExit('campaign ledger already exists; refusing a second admission')
 if sha(SEARCH)=='' or not SEARCH.is_file() or not EVALUATOR.is_file():raise SystemExit('reviewed CLI binaries are missing')
 # Preserve the frozen original source tree and its unmodified qualification evidence.
 frozen=HERE/'source-frozen'
 if not frozen.exists():shutil.copytree(SOURCE_STUDY,frozen)
 elif sha(frozen/'PROTOCOL.md')!=sha(SOURCE_STUDY/'PROTOCOL.md'):raise SystemExit('existing source-frozen copy differs')
 fixture_dir=HERE/'fixtures';fixture_dir.mkdir(exist_ok=True)
 for task in TASKS:
  for split in ('train','heldout'):
   src=SOURCE_STUDY/'fixtures'/f'{task}-{split}.csv';dest=fixture_dir/src.name
   if not dest.exists():shutil.copyfile(src,dest)
   if sha(dest)!=sha(src):raise SystemExit(f'fixture copy mismatch: {src.name}')
 (fixture_dir/'FIXTURES.SHA256').write_bytes((SOURCE_STUDY/'FIXTURES.SHA256').read_bytes())
 (fixture_dir/'FIXTURES.SHA256').write_text((fixture_dir/'FIXTURES.SHA256').read_text().replace('fixtures/',''))
 (INPUTS/'training').mkdir(parents=True,exist_ok=True);(INPUTS/'assessment').mkdir(parents=True,exist_ok=True)
 for task in TASKS:
  shutil.copyfile(fixture_dir/f'{task}-train.csv',INPUTS/'training'/f'{task}.csv')
  shutil.copyfile(fixture_dir/f'{task}-heldout.csv',INPUTS/'assessment'/f'{task}.csv')
 # Stage artifact set includes executable/runtime closure, adapter, and the complete
 # imported NumPy package used for the frozen task-cluster bootstrap.
 artifacts=[]
 add_artifact(artifacts,'python312',PYTHON,'pipeline-executable')
 add_artifact(artifacts,'pipeline-stage',STAGE,'pipeline-dependency')
 add_artifact(artifacts,'genetik-search',SEARCH,'pipeline-dependency')
 add_artifact(artifacts,'genetik-evaluator',EVALUATOR,'pipeline-dependency')
 add_artifact(artifacts,'research-execution',PILOT/'scripts/research_execution.py','pipeline-dependency')
 add_artifact(artifacts,'research-pipeline',PILOT/'scripts/research_pipeline.py','pipeline-dependency')
 add_artifact(artifacts,'scientific-pipeline-preflight',PILOT/'scripts/scientific_pipeline_preflight.py','pipeline-dependency')
 add_artifact(artifacts,'coordinator-supervisor',PILOT/'scripts/coordinator_supervisor.py','pipeline-dependency')
 add_artifact(artifacts,'analysis-addendum',HERE/'ANALYSIS-ADDENDUM-2026-12-10.md','pipeline-dependency')
 import numpy as np
 if np.__version__!='1.26.4':raise SystemExit(f'NumPy version changed: {np.__version__}')
 numpy_root=pathlib.Path(np.__file__).resolve().parent
 numpy_files=sorted(p for p in numpy_root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix in {'.py','.so','.json','.dat'})
 for i,path in enumerate(numpy_files):add_artifact(artifacts,f'numpy-file-{i:03d}',path,'pipeline-dependency')
 library_paths=set()
 for exe in (PYTHON,SEARCH,EVALUATOR):library_paths.update(ldd_paths(exe))
 for i,path in enumerate(sorted(library_paths)):add_artifact(artifacts,f'runtime-library-{i:02d}',path,'pipeline-dependency')
 data_artifacts=[];controls=[]
 for task in TASKS:
  train=INPUTS/'training'/f'{task}.csv';held=INPUTS/'assessment'/f'{task}.csv'
  train_id=f'training-{task}';held_id=f'assessment-{task}'
  data_artifacts.extend([{'id':train_id,'path':str(train.resolve()),'sha256':sha(train),'role':'input'},
                         {'id':held_id,'path':str(held.resolve()),'sha256':sha(held),'role':'assessment'}])
  controls.append({'id':task,'training_artifact':train_id,'training_sha256':sha(train),
                   'assessment_artifact':held_id,'assessment_sha256':sha(held)})
 artifacts.extend(data_artifacts)
 # Content-addressed training bundles and one sealed assessment bundle.
 train_bundles={}
 for task in TASKS:
  train=INPUTS/'training'/f'{task}.csv';aid=f'training-{task}'
  bundle=INPUTS/'training'/f'{task}-bundle.json'
  write_json(bundle,{'schema':'crossover-training-bundle-v1','artifacts':[{'id':aid,'sha256':sha(train),'content_base64':base64.b64encode(train.read_bytes()).decode()}]})
  train_bundles[task]=bundle
  add_artifact(artifacts,f'training-bundle-{task}',bundle,'input')
 assessment_bundle=INPUTS/'assessment'/'sealed-assessment-bundle.json'
 write_json(assessment_bundle,{'schema':'crossover-assessment-bundle-v1','artifacts':[
  {'id':f'assessment-{task}','sha256':sha(INPUTS/'assessment'/f'{task}.csv'),
   'content_base64':base64.b64encode((INPUTS/'assessment'/f'{task}.csv').read_bytes()).decode()} for task in TASKS]})
 add_artifact(artifacts,'sealed-assessment-bundle',assessment_bundle,'assessment')
 # Stage argv are immutable and shared by synthetic qualification and campaign.
 environment={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC','PYTHONHASHSEED':'0',
              'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
 depids=[x['id'] for x in artifacts if x['role']=='pipeline-dependency']
 descriptor={'schema':1,'stages':{
 'runner':{'executable_artifact':'python312','entrypoint_artifact':'pipeline-stage','argv':[str(PYTHON),'-B',str(STAGE),'runner','--manifest','{run_manifest}','--training-bundle','{training_bundle}','--output','{candidate_outputs}','--binary',str(SEARCH)],'environment':environment,'version':'3.12.3','runtime_identity':'CPython 3.12.3; NumPy not imported by search runner','dependencies':['pipeline-stage','genetik-search',*[x for x in depids if x.startswith('runtime-library-')]],'input_roles':['run_manifest','training_bundle'],'output_roles':['candidate_outputs']},
 'verifier':{'executable_artifact':'python312','entrypoint_artifact':'pipeline-stage','argv':[str(PYTHON),'-B',str(STAGE),'verifier','--manifest','{run_manifest}','--candidate-outputs','{candidate_outputs}','--output','{verified_receipts}','--evaluator',str(EVALUATOR)],'environment':environment,'version':'3.12.3','runtime_identity':'CPython 3.12.3; Genetik public expression evaluator','dependencies':['pipeline-stage','genetik-evaluator',*[x for x in depids if x.startswith('runtime-library-')]],'input_roles':['run_manifest','candidate_outputs'],'output_roles':['verified_receipts']},
 'scorer':{'executable_artifact':'python312','entrypoint_artifact':'pipeline-stage','argv':[str(PYTHON),'-B',str(STAGE),'scorer','--manifest','{run_manifest}','--candidate-outputs','{candidate_outputs}','--verified-receipts','{verified_receipts}','--assessment-bundle','{assessment_bundle}','--output','{scores_output}','--evaluator',str(EVALUATOR)],'environment':environment,'version':'3.12.3','runtime_identity':'CPython 3.12.3; Genetik public expression evaluator','dependencies':['pipeline-stage','genetik-evaluator',*[x for x in depids if x.startswith('runtime-library-')]],'input_roles':['run_manifest','candidate_outputs','verified_receipts','assessment_bundle'],'output_roles':['scores_output']},
 'aggregator':{'executable_artifact':'python312','entrypoint_artifact':'pipeline-stage','argv':[str(PYTHON),'-B',str(STAGE),'aggregator','--manifest','{run_manifest}','--scores-input','{scores_input}','--output','{report_output}','--addendum-sha',sha(HERE/'ANALYSIS-ADDENDUM-2026-12-10.md')],'environment':environment,'version':'3.12.3','runtime_identity':'CPython 3.12.3 with NumPy 1.26.4 PCG64 bootstrap','dependencies':['pipeline-stage',*[x for x in depids if x.startswith('numpy-file-') or x.startswith('runtime-library-')]],'input_roles':['run_manifest','scores_input'],'output_roles':['report_output']}}}
 sys.path.insert(0,str(PILOT/'scripts'))
 from research_pipeline import descriptor_digest,pipeline_identity
 # Import from the reviewed gate source only after registering its module path.
 import research_execution as re
 descriptor['sha256']=descriptor_digest(descriptor)
 identity=pipeline_identity(descriptor)
 # frozen artifacts exposed to the scientific preflight bind all paths independently
 frozen_artifacts=[dict(x) for x in artifacts]
 # Include the research and scientific source tree pin and frozen analysis inputs.
 for aid,path,role in [('frozen-search-protocol',frozen/'PROTOCOL.md','protocol'),('frozen-fixture-generator',frozen/'generate_fixtures.py','protocol'),('frozen-fixture-manifest',frozen/'FIXTURES.SHA256','protocol'),('frozen-qualification',frozen/'QUALIFICATION.md','protocol'),('frozen-analysis-addendum',HERE/'ANALYSIS-ADDENDUM-2026-12-10.md','protocol')]:
  frozen_artifacts.append({'id':aid,'path':str(path.resolve()),'sha256':sha(path),'role':role})
 for task in TASKS:
  for split in ('train','heldout'):
   path=fixture_dir/f'{task}-{split}.csv';frozen_artifacts.append({'id':f'committed-{task}-{split}','path':str(path.resolve()),'sha256':sha(path),'role':'training' if split=='train' else 'assessment'})
 # Each task/seed/arm search gets a training-only manifest and unique result directory.
 program_artifacts=list(artifacts)
 run_inputs=[];target_runs=[];target_matrix=[];final_runs=[]
 for task in TASKS:
  for seed in SEEDS:
   for arm in ('baseline','optin'):
    rid=f'{task}-s{seed}-{arm}'
    dims={'t01':2,'t02':3,'t03':3,'t04':4,'t05':4,'t06':4}[task]
    run={'run_id':rid,'control_id':task,'method':arm,'seed':seed,'task_id':task,'arm':arm,'dimensions':dims,
      'training_artifact':f'training-{task}','training_sha256':sha(INPUTS/'training'/f'{task}.csv')}
    manifest=INPUTS/'manifests'/f'runner-{rid}.json';write_json(manifest,{'mode':'campaign','runs':[run]})
    add_artifact(program_artifacts,f'manifest-{rid}',manifest,'run_manifest')
    target_matrix.append({**run,'training_bundle_artifact':f'training-bundle-{task}',
      'training_path':str((INPUTS/'training'/f'{task}.csv').resolve()),
      'candidate_path':str((PROGRAM_DIR/'runs'/rid/'outputs'/'candidate_outputs.json').resolve()),
      'receipt_path':str((PROGRAM_DIR/'runs'/rid/'receipt.json').resolve()),
      'assessment_artifact':f'assessment-{task}','assessment_sha256':sha(INPUTS/'assessment'/f'{task}.csv'),
      'assessment_path':str((INPUTS/'assessment'/f'{task}.csv').resolve()),
      'training_target_rms':None})
    target_runs.append({'run_id':rid,'phase_id':'campaign','stage_id':'runner','stdin_artifact':None,
      'max_cpu_seconds':45,'max_wall_seconds':45,'slot_bindings':{
        'run_manifest':{'kind':'artifact','artifact_id':f'manifest-{rid}'},
        'training_bundle':{'kind':'artifact','artifact_id':f'training-bundle-{task}'}}})
 # Training RMS computed from train only, before campaign; the final manifest has no targets or held-out labels.
 for row in target_matrix:
  ys=[float(line.split(',')[-1]) for line in pathlib.Path(row['training_path']).read_text().splitlines()[1:]]
  row['training_target_rms']=math.sqrt(sum(y*y for y in ys)/len(ys))
 final_verifier=INPUTS/'manifests'/'final-verifier.json'
 write_json(final_verifier,{'mode':'campaign','package_dir':str(PROGRAM_DIR.resolve()),'runs':target_matrix})
 add_artifact(program_artifacts,'manifest-final-verifier',final_verifier,'run_manifest')
 final_scorer=INPUTS/'manifests'/'final-scorer.json'
 write_json(final_scorer,{'mode':'campaign','package_dir':str(PROGRAM_DIR.resolve()),'runs':target_matrix})
 add_artifact(program_artifacts,'manifest-final-scorer',final_scorer,'run_manifest')
 final_agg=INPUTS/'manifests'/'final-aggregator.json'
 write_json(final_agg,{'mode':'campaign','package_dir':str(PROGRAM_DIR.resolve()),'runs':target_matrix})
 add_artifact(program_artifacts,'manifest-final-aggregator',final_agg,'run_manifest')
 # Six-control synthetic external-preflight matrix. No target rows enter this spec.
 synthetic_runs=[];synthetic_controls=[]
 for i,task in enumerate(TASKS):
  control=next(x for x in controls if x['id']==task)
  synthetic_controls.append({'id':task,
   'protocol_training_artifact':control['training_artifact'],'protocol_training_sha256':control['training_sha256'],
   'protocol_assessment_artifact':control['assessment_artifact'],'protocol_assessment_sha256':control['assessment_sha256'],
   'training':{'id':f'synthetic-{task}-training','synthetic_rows':[{'x':0,'expected':1},{'x':1,'expected':3}]},
   'assessment':{'id':f'synthetic-{task}-assessment','synthetic_rows':[{'x':3,'expected':7},{'x':4,'expected':9}]}})
 for task in TASKS:
  control=next(x for x in controls if x['id']==task)
  for seed in SEEDS:
   for arm in ('baseline','optin'):
    synthetic_runs.append({'run_id':f'preflight-{task}-s{seed}-{arm}','control_id':task,'method':arm,'seed':seed,
      'training_artifact':control['training_artifact'],'assessment_artifact':control['assessment_artifact']})
 preflight_spec={'schema':1,'preflight_id':'expression-crossover-preflight-20261210-v2',
  'protocol_binding_sha256':None,'pipeline_descriptor_sha256':descriptor['sha256'],
  'controls':synthetic_controls,'runs':synthetic_runs,'expected_run_count':len(synthetic_runs),
  'limits':{'wall_seconds':60,'cpu_seconds':40,'address_space_bytes':536870912,'output_bytes':16777216}}
 preflight_spec_path=HERE/'preflight-spec-v2.json';write_json(preflight_spec_path,preflight_spec)
 add_artifact(program_artifacts,'preflight-spec',preflight_spec_path,'preflight-spec')
 # Frozen program's qualification map is tied to the exact synthetic run bindings.
 stage_ids={'runner':'preflight-runner','verifier':'preflight-verifier','scorer':'preflight-scorer','aggregator':'preflight-aggregator'}
 synthetic_bindings=[{k:r[k] for k in ('run_id','control_id','method','seed')} for r in synthetic_runs]
 qualification={'stage_run_ids':stage_ids,'expected_score_run_ids':[r['run_id'] for r in synthetic_bindings],
   'expected_control_count':6,'expected_score_bindings':synthetic_bindings,'spec_artifact_id':'preflight-spec'}
 # Preflight stage records and phase outputs.
 pre_runs=[
  {'run_id':'preflight-runner','phase_id':'preflight','stage_id':'runner','stdin_artifact':None,
   'slot_bindings':{'run_manifest':{'kind':'controller_file','path':'preflight-inputs/runner-manifest.json'},
                    'training_bundle':{'kind':'controller_file','path':'preflight-inputs/training-bundle.json'}}},
  {'run_id':'preflight-verifier','phase_id':'preflight','stage_id':'verifier','stdin_artifact':None,
   'slot_bindings':{'run_manifest':{'kind':'controller_file','path':'preflight-inputs/runner-manifest.json'},
                    'candidate_outputs':{'kind':'run_output','run_id':'preflight-runner','slot':'candidate_outputs'}}},
  {'run_id':'preflight-scorer','phase_id':'preflight','stage_id':'scorer','stdin_artifact':None,
   'slot_bindings':{'run_manifest':{'kind':'controller_file','path':'preflight-inputs/scorer-manifest.json'},
                    'candidate_outputs':{'kind':'run_output','run_id':'preflight-runner','slot':'candidate_outputs'},
                    'verified_receipts':{'kind':'run_output','run_id':'preflight-verifier','slot':'verified_receipts'},
                    'assessment_bundle':{'kind':'controller_file','path':'preflight-inputs/assessment-bundle.json'}}},
  {'run_id':'preflight-aggregator','phase_id':'preflight','stage_id':'aggregator','stdin_artifact':None,
   'slot_bindings':{'run_manifest':{'kind':'controller_file','path':'preflight-inputs/aggregate-manifest.json'},
                    'scores_input':{'kind':'run_output','run_id':'preflight-scorer','slot':'scores_output'}}},]
 for r in pre_runs:r.update({'max_cpu_seconds':10,'max_wall_seconds':15})
 # Final verifier reads immutable runner receipts and hashes all available exports; it tolerates recorded missing exports.
 campaign_candidate_refs=[{'kind':'run_output','run_id':r['run_id'],'slot':'candidate_outputs'} for r in target_runs]
 final_verify_run={'run_id':'campaign-verifier','phase_id':'verification','stage_id':'verifier','stdin_artifact':None,
  'slot_bindings':{'run_manifest':{'kind':'artifact','artifact_id':'manifest-final-verifier'},
   'candidate_outputs':campaign_candidate_refs},
  'max_cpu_seconds':30,'max_wall_seconds':60}
 final_score_run={'run_id':'campaign-scorer','phase_id':'scoring','stage_id':'scorer','stdin_artifact':None,
  'slot_bindings':{'run_manifest':{'kind':'artifact','artifact_id':'manifest-final-scorer'},
   'candidate_outputs':campaign_candidate_refs,
   'verified_receipts':{'kind':'run_output','run_id':'campaign-verifier','slot':'verified_receipts'},
   'assessment_bundle':{'kind':'artifact','artifact_id':'sealed-assessment-bundle'}},
  'max_cpu_seconds':180,'max_wall_seconds':180}
 final_aggregate_run={'run_id':'campaign-aggregator','phase_id':'aggregation','stage_id':'aggregator','stdin_artifact':None,
  'slot_bindings':{'run_manifest':{'kind':'artifact','artifact_id':'manifest-final-aggregator'},
   'scores_input':{'kind':'run_output','run_id':'campaign-scorer','slot':'scores_output'}},
  'max_cpu_seconds':30,'max_wall_seconds':45}
 runs=pre_runs+target_runs+[final_verify_run,final_score_run,final_aggregate_run]
 phase_plan=[{'phase_id':'preflight','run_ids':[r['run_id'] for r in pre_runs]},
  {'phase_id':'campaign','run_ids':[r['run_id'] for r in target_runs]},
  {'phase_id':'verification','run_ids':['campaign-verifier']},{'phase_id':'scoring','run_ids':['campaign-scorer']},
  {'phase_id':'aggregation','run_ids':['campaign-aggregator']},{'phase_id':'recovery','run_ids':[]}]
 cpu_total=72*48+4*13+33+183+33
 wall_total=72*48+4*18+63+183+48
 limits={'max_invocations':79,'max_total_cpu_seconds':cpu_total,'max_total_wall_seconds':wall_total,
  'max_cpu_seconds':180,'max_wall_seconds':180,'max_address_space_bytes':536870912,
  'max_stdin_bytes':65536,'max_output_bytes':16777216,'max_file_bytes':134217728}
 ledger_dir=re.PROCESS_LEDGER_ROOT/PROGRAM_ID
 bounded={'schema':1,'kind':'bounded_program','protocol_id':'expression-crossover-pilot-20261209-v2',
  'source_commit':SOURCE_SHA,'program_budget':{'program_id':PROGRAM_ID,'ledger_dir':str(ledger_dir.resolve()),
   'max_lifetime_invocations':79,'max_lifetime_cpu_seconds':cpu_total,'max_lifetime_wall_seconds':wall_total},
  'pipeline_descriptor':descriptor,'artifacts':program_artifacts,'preflight_qualification':qualification,
  'runs':runs,'phase_plan':phase_plan,'limits':limits}
 bounded_path=HERE/'bounded-program-protocol-v2.json';write_json(bounded_path,bounded)
 # External synthetic-preflight protocol binds the same descriptor/data IDs without exposing targets to its runners.
 campaign_protocol={'schema':1,'protocol_id':'expression-crossover-pilot-campaign-20261209-v2','source_commit':SOURCE_SHA,
  'scope':'six-task paired expression-crossover retention pilot','hypothesis':'Retaining a legal crossover child when its sibling fails structural limits improves search outcomes.',
  'pipeline_descriptor':descriptor,'pipeline_identity':identity,'execution_program_dir':str(PROGRAM_DIR.resolve()),
  'controls':controls,'run_matrix':synthetic_runs,'frozen_artifacts':frozen_artifacts+[
   {'id':'analysis-addendum-protocol','path':str((HERE/'ANALYSIS-ADDENDUM-2026-12-10.md').resolve()),'sha256':sha(HERE/'ANALYSIS-ADDENDUM-2026-12-10.md'),'role':'protocol'},
   {'id':'preflight-spec-external','path':str(preflight_spec_path.resolve()),'sha256':sha(preflight_spec_path),'role':'admission_preflight_spec'}]}
 # The external protocol's controls and synthetic spec are write-once once the binding is added.
 sys.path.insert(0,str(PILOT/'scripts'))
 import scientific_pipeline_preflight as sp
 preflight_spec['protocol_binding_sha256']=sp.protocol_binding(campaign_protocol)
 write_json(preflight_spec_path,preflight_spec)
 # Update artifact checksums after final spec serialization.
 for art in program_artifacts:
  if art['id']=='preflight-spec':art['sha256']=sha(preflight_spec_path)
 write_json(bounded_path,bounded)
 for item in campaign_protocol['frozen_artifacts']:
  if item['role']=='admission_preflight_spec':item['sha256']=sha(preflight_spec_path)
 campaign_protocol_path=HERE/'campaign-protocol-v2.json'
 write_json(campaign_protocol_path,campaign_protocol)
 print(json.dumps({'program_protocol':str(bounded_path),'program_protocol_sha256':sha(bounded_path),
  'campaign_protocol':str(campaign_protocol_path),'campaign_protocol_binding_sha256':sp.protocol_binding(campaign_protocol),
  'descriptor_sha256':descriptor['sha256'],'program_destination':str(PROGRAM_DIR),'ledger_dir':str(ledger_dir),
  'invocations':len(runs),'cpu_budget_seconds':cpu_total,'wall_budget_seconds':wall_total,
  'search_reservation_seconds_including_supervisor':3456,'search_target_cpu_or_wall_ceiling_seconds':3240,
  'qualification_and_assessment_cpu_reservations_seconds':cpu_total-3456,
  'qualification_and_assessment_wall_reservations_seconds':wall_total-3456,
  'numpy_version':np.__version__,'numpy_pinned_files':len(numpy_files),'artifact_count':len(program_artifacts)},sort_keys=True))
if __name__=='__main__':
 import math
 main()
