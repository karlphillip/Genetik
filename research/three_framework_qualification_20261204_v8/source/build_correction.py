#!/usr/bin/env python3
"""Build a corrected synthetic qualification table from frozen rows and receipts."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];V8=ROOT/'research/three_framework_qualification_20261204_v8';V3=ROOT/'research/three_framework_qualification_20261204_v3';V5=ROOT/'research/three_framework_qualification_20261204_v5'
def load_jsonl(p):return [json.loads(x) for x in Path(p).read_text().splitlines() if x]
def main():
 scores={x['run_id']:x for x in load_jsonl(V8/'outputs/assessment.jsonl')}
 old={x['run_id']:x for x in load_jsonl(V3/'outputs/frozen-winners.jsonl')}
 receipt=json.loads((V5/'frozen-program/runs/qual-pysr-full-duration/receipt.json').read_text())
 rows=[]
 for rid in ('qual-genetik','qual-pysr-full-duration','qual-pyoperon','qual-rational-control'):
  s=scores[rid]
  if rid=='qual-pysr-full-duration':
   meta={'process_status':receipt['status'],'startup_seconds':None,'elapsed':receipt['target_wall_seconds'],'cpu':receipt.get('process_group_cpu_seconds'),'measured_target_cpu':receipt.get('cpu_seconds'),'charged_cpu':receipt['charged_cpu_seconds'],'charged_wall':receipt['charged_wall_seconds']}
  else:
   x=old[rid];meta={'process_status':x['process_status'],'startup_seconds':x['startup_seconds'],'elapsed':x['total_elapsed_seconds'],'cpu':x['process_tree_cpu_seconds'],'measured_target_cpu':None,'charged_cpu':x['bounded_charged_cpu_seconds'],'charged_wall':x['bounded_charged_wall_seconds']}
  rows.append({**s,**meta})
 lines=['# Corrected scorecard: full-duration synthetic PySR qualification','','The numerical scores are recomputed by the v8 independent assessor from the frozen equations and held-out CSVs. For Genetik, PyOperon, and the rational control, search timing and charges come from the original v3 frozen winner records and receipts; v8 replay-stage timings are not search timings. PySR timing and charges come from its v5 full-duration bounded receipt.','', '| Run | Process status | Equation | NRMSE | Recovery | Domain | Startup s | Search elapsed s | Process-group CPU s | Measured target CPU s | Charged CPU s | Charged wall s |','|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|']
 for r in rows:
  q=lambda x:'' if x is None else format(x,'.12g')
  lines.append(f"| {r['run_id']} | {r['process_status']} | `{r['expression']}` | {q(r['normalized_heldout_rmse'])} | {'yes' if r['recovered'] else 'no'} | {r['domain_validity']} | {q(r['startup_seconds'])} | {q(r['elapsed'])} | {q(r['cpu'])} | {q(r['measured_target_cpu'])} | {q(r['charged_cpu'])} | {q(r['charged_wall'])} |")
 lines+=['','For PySR the process-group CPU field is the bounded runner’s measured group aggregate; the receipt also reported 103.716645 s target CPU. The supervisor observed an orphaned process group after enforcing the 120 s deadline. Process status remains `timed_out` even though the equation was recovered from the on-time saved HOF artifact. PySR startup timing was unavailable because adapter startup output was not emitted.','']
 out=V8/'results/CORRECTED-SCORECARD.md';out.write_text('\n'.join(lines))
 print(json.dumps({'status':'written','rows':len(rows),'path':str(out)}))
if __name__=='__main__':main()
