#!/usr/bin/env python3
"""Freeze captured search outputs before any held-out scoring is run."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/'plan/frozen-study-plan.json').read_text())
OUT=ROOT/'results/frozen-winners'
OUT.mkdir(parents=True,exist_ok=True)
manifest={'study_plan_sha256':hashlib.sha256((ROOT/'plan/frozen-study-plan.json').read_bytes()).hexdigest(),
          'bounded_program_sha256':(ROOT/'frozen/PROGRAM.sha256').read_text().split()[0],
          'target_launches_authorized':16,'target_launches_frozen':len(PLAN['run_order']),
          'heldout_scoring_started':False,'runs':[]}
if len(PLAN['run_order']) != 16: raise SystemExit('unexpected run order length')
for entry in PLAN['run_order']:
    rid=entry['run_id']; run=ROOT/'frozen/runs'/rid
    receipt_path=run/'receipt.json'; stdout_path=run/'stdout.bin'; stderr_path=run/'stderr.bin'
    receipt=json.loads(receipt_path.read_text()) if receipt_path.is_file() else None
    try: output=json.loads(stdout_path.read_bytes()) if stdout_path.is_file() else None
    except (OSError,json.JSONDecodeError): output=None
    record={'run_id':rid,'task':entry['task'],'seed':entry['seed'],'arm':entry['arm'],
       'receipt_present':receipt is not None,
       'receipt_sha256':hashlib.sha256(receipt_path.read_bytes()).hexdigest() if receipt_path.is_file() else None,
       'process_status':receipt.get('status') if receipt else 'missing_receipt',
       'timed_out':receipt.get('timed_out') if receipt else None,
       'stdout_sha256':hashlib.sha256(stdout_path.read_bytes()).hexdigest() if stdout_path.is_file() else None,
       'stderr_sha256':hashlib.sha256(stderr_path.read_bytes()).hexdigest() if stderr_path.is_file() else None,
       'output_captured':output is not None,
       'adapter_exit_code':output.get('adapter_exit_code') if output else None,
       'fitter_selected_equation':output.get('fitter_selected_equation') if output else None,
       'initializer_equation':output.get('initializer_equation') if output else None,
       'initializer_offered':output.get('initializer_offered') if output else None,
       'admitted':output.get('admitted') if output else None,
       'seeded_training_mse':output.get('seeded_training_mse') if output else None,
       'equation':output.get('equation') if output else None,
       'training_mse':output.get('training_mse') if output else None,
       'candidate_evaluations':output.get('candidate_evaluations') if output else None,
       'initializer_work_units':output.get('initializer_work_units') if output else None,
       'initializer_cpu_seconds':output.get('initializer_cpu_seconds') if output else None,
       'search_cpu_seconds':output.get('search_cpu_seconds') if output else None,
       'total_cpu_seconds':output.get('total_cpu_seconds') if output else None,
       'loss_attempts':output.get('loss_attempts') if output else None,
       'fitting_loss_attempts':output.get('fitting_loss_attempts') if output else None,
       'lm_objective_evaluations':output.get('lm_objective_evaluations') if output else None,
       'lm_jacobian_evaluations':output.get('lm_jacobian_evaluations') if output else None,
       'lm_math_operations':output.get('lm_math_operations') if output else None,
       'stop':output.get('stop') if output else None}
    target=OUT/f'{rid}.json'
    with target.open('x') as stream: json.dump(record,stream,sort_keys=True,indent=2); stream.write('\n')
    manifest['runs'].append(record)
if len({r['run_id'] for r in manifest['runs']}) != 16: raise SystemExit('duplicate run ids')
manifest_path=OUT/'freeze-manifest.json'
with manifest_path.open('x') as stream: json.dump(manifest,stream,sort_keys=True,indent=2); stream.write('\n')
print(json.dumps({'status':'winners_frozen','search_launches':16,
  'receipts_present':sum(r['receipt_present'] for r in manifest['runs']),
  'captured_outputs':sum(r['output_captured'] for r in manifest['runs']),
  'missing_equations':sum(r['output_captured'] and not r['equation'] for r in manifest['runs']),
  'timeouts':sum(r['timed_out'] is True for r in manifest['runs']),
  'manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest()},sort_keys=True))
