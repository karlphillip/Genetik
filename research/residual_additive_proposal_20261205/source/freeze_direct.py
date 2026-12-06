#!/usr/bin/env python3
"""Create the write-once direct bounded search and offline-assessment plan."""
import hashlib,json,os,pathlib,subprocess,sys
HERE=pathlib.Path(__file__).resolve().parent; STUDY=HERE.parent
ROOT=STUDY.parents[1]
OUT=pathlib.Path(os.environ['GENETIK_DIRECT_OUT']).resolve(); INPUTS=pathlib.Path(os.environ['GENETIK_DIRECT_INPUTS']).resolve(); MODE=os.environ['GENETIK_DIRECT_MODE']
ADAPTER=pathlib.Path(os.environ['GENETIK_RESIDUAL_ADAPTER']).resolve(); DISPATCH=HERE/'bounded_dispatch.py'
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def dump(p,x):p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(canon(x)+'\n')
def build():
    rehearsal=MODE=='rehearsal'; tasks=('synthetic_A','synthetic_B') if rehearsal else ('A','B')
    seeds=(202612051,) if rehearsal else (73020261,73020273,73020287,73020299)
    modes=('ordinary','residual'); internal=1.5 if rehearsal else 20.0; outer=5.0 if rehearsal else 30.0
    rows=[]; artifacts=[]
    for t in tasks:
        for role in ('training','heldout'):
            p=INPUTS/f'task-{t}-{role}.csv'; artifacts.append({'id':f'{t}-{role}','path':str(p.resolve()),'sha256':sha(p),'role':'training' if role=='training' else 'assessment','task_id':t,'row_role':role})
    matrix=[]
    for si,seed in enumerate(seeds):
        for ti,t in enumerate(tasks):
            arms=modes if (si+ti)%2==0 else tuple(reversed(modes))
            for arm in arms:
                rid=f'{t}-{seed}-{arm}'; train=INPUTS/f'task-{t}-training.csv'; held=INPUTS/f'task-{t}-heldout.csv'; snap=OUT/'snapshots'/f'{rid}.json'
                matrix.append({'run_id':rid,'task':t,'method':arm,'seed':seed,'training_path':str(train.resolve()),'training_sha256':sha(train),'heldout_path':str(held.resolve()),'heldout_sha256':sha(held),'internal_stop_seconds':internal,'outer_seconds':outer,'snapshot_path':str(snap.resolve())})
    manifest=OUT/'run-matrix.json'; dump(manifest,{'study_id':f'residual-additive-{MODE}-v1','runs':matrix}); artifacts.append({'id':'run-matrix','path':str(manifest.resolve()),'sha256':sha(manifest),'role':'study-protocol'})
    py=pathlib.Path(sys.executable).resolve(); env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','PYTHONHASHSEED':'0','PYTHONDONTWRITEBYTECODE':'1','GENETIK_RESIDUAL_ADAPTER':str(ADAPTER),'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    command={'executable':str(py),'args':[str(DISPATCH.resolve())],'environment':env,'version':sys.version.split()[0],'sha256':sha(py),'runtime_files':[{'path':str(DISPATCH.resolve()),'sha256':sha(DISPATCH)},{'path':str(ADAPTER),'sha256':sha(ADAPTER)}]}
    for ident,p,role in [('python',py,'pipeline-executable'),('dispatcher',DISPATCH,'pipeline-dependency'),('search-adapter',ADAPTER,'pipeline-dependency'),('input-generator',HERE/'generate_inputs.py','data-generator'),('independent-assessor',HERE/'assess_models.py','independent-assessor')]: artifacts.append({'id':ident,'path':str(pathlib.Path(p).resolve()),'sha256':sha(p),'role':role})
    runs=[]
    for r in matrix:
        runs.append({'run_id':r['run_id'],'phase_id':'campaign','stdin_artifact':None,'args':['search',str(r['seed']),r['method'],r['training_path'],str(internal),str(outer),r['snapshot_path']],'max_cpu_seconds':35 if not rehearsal else 10,'max_wall_seconds':outer+5})
    program=OUT/'frozen-program'
    # Post-search verification uses the immutable stdout winners in this directory.
    runs += [
      {'run_id':'campaign-verifier','phase_id':'verification','stdin_artifact':None,'args':['verify',str(program.resolve())],'max_cpu_seconds':15,'max_wall_seconds':30},
      {'run_id':'campaign-scorer','phase_id':'scoring','stdin_artifact':None,'args':['score',str(program.resolve()),str((program/'runs/campaign-verifier/stdout.bin').resolve())],'max_cpu_seconds':20,'max_wall_seconds':40},
      {'run_id':'campaign-aggregator','phase_id':'aggregation','stdin_artifact':None,'args':['aggregate',str((program/'runs/campaign-scorer/stdout.bin').resolve())],'max_cpu_seconds':10,'max_wall_seconds':20},
      {'run_id':'campaign-reverify','phase_id':'recovery','stdin_artifact':None,'args':['verify',str(program.resolve())],'max_cpu_seconds':15,'max_wall_seconds':30},]
    phases=['preflight','campaign','verification','scoring','aggregation','recovery']
    phase_plan=[{'phase_id':p,'run_ids':[r['run_id'] for r in runs if r['phase_id']==p]} for p in phases]
    invocations=len(runs); cpu=sum(r['max_cpu_seconds']+3 for r in runs); wall=sum(r['max_wall_seconds']+3 for r in runs)
    pid=f'residual-additive-{MODE}-{OUT.name}'
    protocol={'schema':1,'kind':'bounded_program','protocol_id':pid,'source_commit':subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),'program_budget':{'program_id':pid,'ledger_dir':str((pathlib.Path.home()/'.local/state/genetik/research-process-ledgers'/pid).resolve()),'max_lifetime_invocations':invocations,'max_lifetime_cpu_seconds':cpu+30,'max_lifetime_wall_seconds':wall+30},'limits':{'max_invocations':invocations,'max_total_cpu_seconds':cpu+30,'max_total_wall_seconds':wall+30,'max_cpu_seconds':max(r['max_cpu_seconds'] for r in runs),'max_wall_seconds':max(r['max_wall_seconds'] for r in runs),'max_address_space_bytes':512*1024*1024,'max_stdin_bytes':1024*1024,'max_output_bytes':8*1024*1024,'max_file_bytes':16*1024*1024},'command':command,'artifacts':artifacts,'frozen_artifacts':artifacts,'runs':runs,'phase_plan':phase_plan}
    dump(OUT/'protocol-source.json',protocol)
    freeze={'study':pid,'mode':MODE,'base_sha':protocol['source_commit'],'task_ids':tasks,'seeds':seeds,'balanced_order':[{'run_id':r['run_id'],'task':r['task'],'arm':r['method'],'seed':r['seed']} for r in matrix],'input_hashes':{a['id']:a['sha256'] for a in artifacts if a.get('role') in ('training','assessment')},'settings':{'grammar':['+','-','*','/','sin','powi(x0,2)'],'ordinary_initialization':True,'one_core':True,'internal_stop_seconds':internal,'outer_seconds':outer,'candidate_budget':10000000,'training_loss_budget':10000000,'expression_limits':{'nodes':63,'depth':8,'mathematical_operations':16384},'constant_bounds':[-8,8],'proposal_probability':0.2,'proposal_fitting':'ordinary LM for the single c literal, bounds [-8,8], 48 TrainingObjective loss attempts per proposal; LM caps 64 iterations, 64 objectives, 64 Jacobians, 1,000,000 mathematical operations; loss threshold 1e-20; rank-aware selection/fallback disabled','normalized_rmse':'held-out RMSE / max(1, training-target RMS)','recovery_threshold':1e-6,'paired_tie_tolerance':1e-12,'structural_rule':'exact symbolic identity after mapping finite decimal literals to exact rationals; preserve source division restrictions. Family-recognizable but unproven forms are separate; uncertain when parser or symbolic proof cannot decide. For A require a nonconstant rational component plus an affine-argument sine component; for B require an x0*x1 interaction plus both sin(x0) and x1^2 additive components. Exact structural identity is counted separately from numerical recovery.','target_definitions_sealed_in_assessor':not rehearsal}}
    dump(OUT/'freeze-record.json',freeze)
    sys.path.insert(0,str(ROOT/'scripts')); import research_execution; research_execution._validate_bounded_program(protocol)
    print(canon({'status':'prepared','protocol':str(OUT/'protocol-source.json'),'runs':len(matrix),'invocations':invocations,'charged_cpu_ceiling':cpu,'charged_wall_ceiling':wall,'target_mode':not rehearsal}))
if __name__=='__main__':build()
