#!/usr/bin/env python3
"""Add receipt-level costs to the verified synthetic qualification results."""
import hashlib,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
STUDY=ROOT/'research/three_framework_qualification_20261204_v3'

def main():
    package=STUDY/'frozen-program';runroot=package/'runs'
    receipts=[]
    for d in sorted(runroot.iterdir()):
        p=d/'receipt.json'
        if not p.exists():continue
        r=json.loads(p.read_text())
        receipts.append({'run_id':r['run_id'],'status':r['status'],'target_wall_seconds':r.get('target_wall_seconds'),'process_tree_cpu_seconds':r.get('worker_process_tree_cpu_seconds'),'charged_cpu_seconds':r.get('charged_cpu_seconds'),'charged_wall_seconds':r.get('charged_wall_seconds'),'supervisor_cpu_seconds':r.get('supervisor_cpu_seconds'),'supervisor_cpu_allowance_seconds':r.get('max_supervisor_cpu_seconds')})
    charge={'program_sha256':(package/'PROGRAM.sha256').read_text().split()[0],'invocations':len(receipts),'cpu_seconds_charged':sum(r['charged_cpu_seconds'] or 0 for r in receipts),'wall_seconds_charged':sum(r['charged_wall_seconds'] or 0 for r in receipts),'runs':receipts}
    (STUDY/'results/receipt-charge-audit.json').write_text(json.dumps(charge,indent=2,sort_keys=True)+'\n')
    rows=[json.loads(s) for s in (STUDY/'outputs/assessment.jsonl').read_text().splitlines() if s]
    winners={r['run_id']:r for r in (json.loads(s) for s in (STUDY/'outputs/frozen-winners.jsonl').read_text().splitlines() if s)}
    scores={r['run_id']:r for r in rows}
    lines=['# Three-framework benchmark path: synthetic qualification','',f'Base SHA: `{json.loads((STUDY/"plan/qualification-protocol.json").read_text())["base_sha"]}`. This package uses disposable synthetic data only. It launches no benchmark targets or target controls. The metric is held-out RMSE divided by max(1, training-target RMS); recovery threshold is 1e-6.','', '## Qualification result','', 'The v3 bounded package completed all 10 slots. All three real framework adapters and the separate Genetik rational control returned equations. The freeze stage retained the exact selected equation and run identity; the independent scorer reproduced every public training prediction vector. The aggregate and final package verifier passed.','', 'PySR uses a two-iteration synthetic qualification stop while retaining the 100-second launch-clock graceful-stop ceiling and 120-second outer deadline. The adapter chooses the frozen scorecard winner from the hall-of-fame rows and requests predictions for that exact row index. Its selected row index and output equation are stored in the native output. This early-stop setting is qualification-only.','', '| Run | Framework | Process status | Equation available | Equation | Normalized held-out RMSE | Recovery ≤ 1e-6 | Domain | Startup s | Elapsed s | Process-tree CPU s | Charged CPU s | Charged wall s |','|---|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|']
    for run_id in ('qual-genetik','qual-pysr','qual-pyoperon','qual-rational-control'):
        w=winners[run_id];s=scores[run_id];native=w['native_result'];
        lines.append(f"| {run_id} | {w['framework']} | {w['process_status']} | {'yes' if w['equation_available'] else 'no'} | `{w['expression'] or 'MISSING'}` | {s.get('normalized_heldout_rmse')} | {'yes' if s.get('recovered') else 'no'} | {s.get('domain_validity')} | {s.get('startup_seconds')} | {s.get('total_elapsed_seconds')} | {s.get('process_tree_cpu_seconds')} | {w.get('bounded_charged_cpu_seconds')} | {w.get('bounded_charged_wall_seconds')} |")
    lines+=['','## Prediction and equation checks','','Public predictions are compared at rtol=2e-7 and atol=2e-7. The rational control exports its vector as `public_model_predictions`; the scorer accepts that field and the search adapters’ `public_training_predictions`. PySR used indexed prediction for the selected hall-of-fame row.','', '| Run | Prediction check | Rows | Mismatches | Maximum absolute difference |','|---|---|---:|---:|---:|']
    for run_id in ('qual-genetik','qual-pysr','qual-pyoperon','qual-rational-control'):
        p=scores[run_id]['native_prediction_check'];lines.append(f"| {run_id} | {p['status']} | {p['rows_compared']} | {p['mismatches']} | {p['maximum_absolute_difference']} |")
    lines+=['','## Expression/domain fixtures','','All prediction cases matched independently known values. Multivariate divisor validity uses a conservative coefficient interval lower bound; a retained source-domain hole is rejected even though the reduced quotient equals one away from the hole.','', '| Case | Expression | Domain result | Domain evidence |','|---|---|---|---|']
    semantic=json.loads((runroot/'qual-semantic-cases/stdout.bin').read_text())
    for case in semantic['cases']:
        evidence='; '.join(f"{v['status']}: {v.get('minimum_abs',v.get('minimum_abs_lower_bound',v.get('sampled_minimum_abs','n/a')))}" for v in case['source_divisors']) or 'no source divisor'
        lines.append(f"| {case['case']} | `{case['expression']}` | {case['domain_status']} | {evidence} |")
    boundary=json.loads((runroot/'qual-capture-boundaries/stdout.bin').read_text())
    lines+=['','Capture boundary cases: '+', '.join(f"{x['case']} → equation {'retained' if x['equation_available_before_freeze'] else 'missing'} (process status `{x['process_status']}`)" for x in boundary['cases'])+'. The late fixture supplied a first-save elapsed time of 120.01 seconds; it is excluded by the same freezer predicate. The missing fixture remained missing. The v2 PySR real invocation also timed out without a bounded model export; its HOF files were not promoted to winners.','', '## Accounting','','The v3 run ledger records the following 10 bounded invocations. Charges include each reserved supervisor allowance. See `receipt-charge-audit.json` for per-run totals and `frozen-program/runs/` for the receipts.']
    lines.append(f"v3 charged CPU: **{charge['cpu_seconds_charged']:.6f} s**. v3 charged wall: **{charge['wall_seconds_charged']:.6f} s**. The complete bounded package ran 6 qualification inputs plus freeze, score, aggregate, and final verification.")
    lines+=['','## Preserved qualification attempts','','- v1 consumed one charged slot and retained the `unexpected target column` failure caused by CRLF in its generated CSV. It is unchanged in `../three_framework_qualification_20261204/` and has its own ledger (8.078119 CPU s; 3.150689 wall s).','- v2 completed all 10 slots but PySR hit the outer timeout with no exported model. Its aggregate and final-stage verifier failed closed; its inputs, hall-of-fame/checkpoint, receipts, and ledger package are preserved in `../three_framework_qualification_20261204_v2/` (334.563328 CPU s; 359.832479 wall s).','- v3 uses LF CSV rows, identity checks, the corrected integer PyOperon timeout, PySR indexed predictions, and final verification that checks the semantic and boundary stage outputs. It passed. None of these qualification-only attempts used target data.','', f'Total bounded charges across preserved v1, v2, and passing v3 attempts: **{8.078119+334.563328+charge["cpu_seconds_charged"]:.6f} CPU s** and **{3.150689022964798+359.83247936714906+charge["wall_seconds_charged"]:.6f} wall s**.', 'The unbounded synthetic PySR early-stop rehearsal before v3 returned in 77.252 seconds and confirmed two iterations complete with export; it is not included in the v3 bounded ledger. No process-tree CPU measurement was captured for that rehearsal.']
    (STUDY/'results/QUALIFICATION-REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'status':'written','invocations':len(receipts),'cpu_charged':charge['cpu_seconds_charged'],'wall_charged':charge['wall_seconds_charged'],'report_sha256':hashlib.sha256((STUDY/'results/QUALIFICATION-REPORT.md').read_bytes()).hexdigest()},sort_keys=True))

if __name__=='__main__':main()
