#!/usr/bin/env python3
"""Freeze a synthetic-only two-arm timed-search qualification package."""
import hashlib,json,platform,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; REPO=ROOT.parents[1]
BINARY=(REPO/'out/rational-seeded-time-matched-20261204/search_adapter').resolve()
DEST=ROOT/'rehearsal/qualification-program-v5'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def art(i,p,r):return {'id':i,'path':str(Path(p).resolve()),'role':r,'sha256':sha(p)}
def write(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def main():
 gen=ROOT/'source/generate_inputs.py'
 import subprocess; subprocess.run([sys.executable,str(gen)],check=True)
 dispatcher=ROOT/'source/bounded_dispatch.py'; assessor=ROOT/'source/assessor.py'
 artifacts=[art('dispatcher',dispatcher,'source'),art('assessor',assessor,'assessor'),art('adapter',ROOT/'source/search_adapter.cpp','source'),art('binary',BINARY,'executable'),art('synthetic-training',ROOT/'rehearsal/synthetic-training.csv','training'),art('synthetic-heldout',ROOT/'rehearsal/synthetic-heldout.csv','assessment')]
 runs=[]
 for arm in ('ordinary','seeded'):
  rid='qualification-'+arm;cfg=ROOT/'rehearsal'/f'{arm}-config.json'
  write(cfg,{'binary':str(BINARY),'arm':arm,'seed':74012001,'training_csv':str((ROOT/'rehearsal/synthetic-training.csv').resolve()),'initializer_work':3800,'max_evaluations':10000000,'max_loss_attempts':1000000000})
  aid='config-'+rid;artifacts.append(art(aid,cfg,'run-config'))
  runs.append({'run_id':rid,'phase_id':'campaign','stdin_artifact':aid,'args':['search'],'max_cpu_seconds':117,'max_wall_seconds':117,'max_supervisor_cpu_seconds':8})
 old=json.loads(Path('research/rational_initializer_vs_ordinary_20261204/plan/bounded-program.json').read_text())
 p={k:old[k] for k in ('schema','kind')}
 base=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
 p.update({'source_commit':base,'protocol_id':'rational-seeded-time-matched-synthetic-qualification-20261204-v5','limits':{'max_address_space_bytes':536870912,'max_cpu_seconds':117,'max_file_bytes':16777216,'max_invocations':2,'max_output_bytes':8388608,'max_stdin_bytes':1048576,'max_total_cpu_seconds':260,'max_total_wall_seconds':260,'max_wall_seconds':117},'command':{'executable':sys.executable,'sha256':sha(sys.executable),'version':f'CPython {platform.python_version()}','args':[str(dispatcher.resolve())],'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0'},'runtime_files':[{'path':str(x.resolve()),'sha256':sha(x)} for x in [dispatcher,assessor,BINARY]]},'artifacts':artifacts,'runs':runs,'phase_plan':[{'phase_id':'preflight','run_ids':[]},{'phase_id':'campaign','run_ids':[x['run_id'] for x in runs]},{'phase_id':'verification','run_ids':[]},{'phase_id':'scoring','run_ids':[]},{'phase_id':'aggregation','run_ids':[]},{'phase_id':'recovery','run_ids':[]}],'program_budget':{'program_id':'rational-seeded-time-matched-synthetic-qualification-20261204-v5','ledger_dir':str((Path.home()/'.local/state/genetik/research-process-ledgers/rational-seeded-time-matched-synthetic-qualification-20261204-v5').resolve()),'max_lifetime_invocations':2,'max_lifetime_cpu_seconds':260,'max_lifetime_wall_seconds':260}})
 write(DEST/'program.json',p)
 print(json.dumps({'protocol':str(DEST/'program.json'),'synthetic_training_sha256':sha(ROOT/'rehearsal/synthetic-training.csv'),'binary_sha256':sha(BINARY)},indent=2))
if __name__=='__main__':main()
