#!/usr/bin/env python3
"""Frozen ordered driver. Failed target invocations consume their one slot and are never retried."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
EXEC=ROOT/'scripts/research_execution.py'
def read(path):return json.loads(Path(path).read_text())
def invoke(protocol_dir,run_id):
 p=subprocess.run([sys.executable,str(EXEC),'run-program','--protocol-dir',str(protocol_dir),'--run-id',run_id],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,check=False)
 print(json.dumps({'run_id':run_id,'runner_exit_code':p.returncode,'runner_stdout':p.stdout.strip(),'runner_stderr':p.stderr.strip()},sort_keys=True),flush=True)
 return p.returncode

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--protocol-dir',type=Path,required=True);ap.add_argument('--phase',choices=('preflight','target','final'),required=True);a=ap.parse_args();d=a.protocol_dir.resolve();proto=read(d/'program.json')
 phases={x['phase_id']:x['run_ids'] for x in proto['phase_plan']}
 if a.phase=='preflight':ids=phases['preflight']
 elif a.phase=='target':
  gates=('preflight-export-scorer','preflight-score-two-input','preflight-capture-boundaries')
  for name in gates:
   preflight=d/'runs'/name
   if not (preflight/'receipt.json').is_file() or read(preflight/'receipt.json').get('status')!='completed':raise SystemExit(f'preflight stage {name} receipt missing or failed; no target launch')
   try:ok=json.loads((preflight/'stdout.bin').read_text()).get('status')=='passed'
   except Exception:ok=False
   if not ok:raise SystemExit(f'synthetic qualification failed at {name}; no target launch')
  ids=phases['campaign']
 else:
  # Final stages are authorized only after all frozen target/control slots are consumed.
  for run_id in phases['campaign']:
   if not (d/'runs'/run_id/'receipt.json').is_file():raise SystemExit(f'campaign incomplete at {run_id}; preserve partial package and stop')
  ids=phases['verification']+phases['scoring']+phases['aggregation']+phases['recovery']
 failed=[]
 for rid in ids:
  if (d/'runs'/rid/'reservation.json').exists():
   failed.append({'run_id':rid,'status':'already_reserved_no_retry'});print(json.dumps(failed[-1]),flush=True);continue
  code=invoke(d,rid)
  if code!=0:failed.append({'run_id':rid,'runner_exit_code':code})
 print(json.dumps({'phase':a.phase,'invocations_attempted':len(ids),'runner_failures':failed},sort_keys=True),flush=True)
 return 0
if __name__=='__main__':sys.exit(main())
