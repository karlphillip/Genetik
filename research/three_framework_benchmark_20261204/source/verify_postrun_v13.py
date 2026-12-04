#!/usr/bin/env python3
"""Read-only additive offline verification for the v13 evidence correction."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
import assess_postrun_v13 as assess

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def manifest(path):
 result={}
 for line in path.read_text().splitlines():
  if line.strip():
   digest,name=line.split('  ',1);result[name]=digest
 return result

def checked_manifest(root, path, failures, label):
 entries=manifest(path)
 for name,want in entries.items():
  if sha(root/name)!=want:failures.append(f'{label}_checksum:{name}')
 return entries

def relocated_config(cfg):
 """Rebase frozen absolute study paths without editing the frozen config bytes."""
 original=Path(cfg['study_root'])
 def relocate(value):
  if isinstance(value,str):
   p=Path(value)
   if p.is_absolute():
    try: relative=p.relative_to(original)
    except ValueError:return value
    return str(ROOT/relative)
   return value
  if isinstance(value,list):return [relocate(x) for x in value]
  if isinstance(value,dict):return {k:relocate(v) for k,v in value.items()}
  return value
 return relocate(cfg)

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--write-report',metavar='PATH',help='write the JSON verification result to this caller-selected path')
 args=parser.parse_args()
 failures=[]
 # Check committed manifests before reading or scoring any evidence records.
 old=checked_manifest(ROOT,ROOT/'results/final-v12/DERIVED-SHA256SUMS',failures,'historical_v12')
 new=checked_manifest(ROOT,ROOT/'results/final-v13/DERIVED-SHA256SUMS',failures,'v13_derived')
 additive=checked_manifest(ROOT,ROOT/'results/final-v13/ADDITIVE-SHA256SUMS',failures,'v13_additive')
 # Recompute every score from immutable v13 winners and frozen datasets.
 cfg=relocated_config(json.loads((ROOT/'postrun-v13/configs/postrun-v13-independent-heldout-scorer.json').read_text()))
 winners=[json.loads(line) for line in Path(cfg['frozen_winners_path']).read_text().splitlines() if line]
 recorded=[json.loads(line) for line in Path(cfg['assessment_path']).read_text().splitlines() if line]
 if len(winners)!=62 or len(recorded)!=62:failures.append(f'expected_62_rows:winners={len(winners)}:scores={len(recorded)}')
 bykey=lambda r:(r.get('task'),r.get('framework'),r.get('seed'),r.get('method'))
 recmap={bykey(r):r for r in recorded}
 for winner in winners:
  scored=assess.score_record(winner,cfg['training_paths'][winner['task']],cfg['heldout_paths'][winner['task']])
  saved=recmap.get(bykey(winner))
  if saved is None:failures.append('missing_assessment:'+str(bykey(winner)));continue
  for field in ('expression','heldout_rmse','normalized_heldout_rmse_rmse_over_max_1_training_target_rms','recovered','domain_validity','common_expression_nodes_signed_numeric_literal_is_one_terminal','training_public_prediction_check'):
   if saved.get(field)!=scored.get(field):failures.append(f'score_recompute:{bykey(winner)}:{field}')
 summary=json.loads((ROOT/'results/final-v13/aggregate.json').read_text())
 if summary.get('paired_outcomes')!=assess._paired([r for r in recorded if r['method']=='ordinary_search']):failures.append('paired_decisions_recomputed')
 # Every PySR slot is classified using saved capture evidence, not checkout time.
 reconciliation=json.loads((ROOT/'outputs/final-v13/pysr-capture-reconciliation.json').read_text())
 rows=reconciliation['rows']
 if len(rows)!=20:failures.append(f'pysr_slot_count:{len(rows)}')
 if sum(r['eligibility']=='eligible_saved_before_120s' for r in rows)!=16:failures.append('pysr_eligible_count')
 if sum(r['eligibility']=='ineligible_deadline_check_failed' for r in rows)!=4:failures.append('pysr_late_count')
 if sum(r.get('v10_numerical_evaluation_failure',False) for r in rows)!=10:failures.append('pysr_prior_sin_evaluation_failure_count')
 expected={r['run_id']:r for r in winners if r['framework']=='PySR'}
 for row in rows:
  winner=expected.get(row['run_id'])
  if winner is None:failures.append('pysr_unexpected_slot:'+row['run_id']);continue
  receipt=ROOT/'frozen-program/runs'/row['run_id']/'receipt.json'
  if sha(receipt)!=row['receipt_sha256']:failures.append('pysr_receipt_hash:'+row['run_id'])
  if row['eligibility']=='eligible_saved_before_120s':
   if winner.get('expression')!=row.get('selected_equation'):failures.append('pysr_winner_binding:'+row['run_id'])
   if row['capture_elapsed_seconds_original_record']>120:failures.append('pysr_late_marked_eligible:'+row['run_id'])
   hofs=list((ROOT/'outputs/raw'/row['run_id']/'pysr').rglob('hall_of_fame.csv'))
   if len(hofs)!=1:failures.append('pysr_hof_file_count:'+row['run_id']);continue
   raw=hofs[0].read_bytes()
   if sha(hofs[0])!=row.get('durable_hof_sha256'):failures.append('pysr_hof_hash:'+row['run_id'])
   parsed=list(csv.DictReader(raw.decode('utf-8').splitlines()))
   if parsed:
    selected=min(((float(x['Loss']),int(x['Complexity']),x['Equation'],i) for i,x in enumerate(parsed)),key=lambda z:(z[0],z[1],z[2]))
    if selected[2]!=winner.get('expression') or selected[3]!=row.get('selected_row_index'):failures.append('pysr_training_selection:'+row['run_id'])
   else:failures.append('pysr_empty_hof:'+row['run_id'])
  elif winner.get('expression') is not None:failures.append('pysr_deadline_model_included:'+row['run_id'])
 # Per-task PySR recovery and the explicitly requested PyOperon mismatches.
 pysr=[r for r in recorded if r['framework']=='PySR' and r['method']=='ordinary_search']
 if sum(bool(r['equation_available']) for r in pysr)!=16:failures.append('pysr_models_available')
 if sum(bool(r['recovered']) for r in pysr)!=10:failures.append('pysr_recovery_total')
 if sum(bool(r['recovered']) for r in pysr if r['task']=='sinusoidal')!=4:failures.append('pysr_sinusoidal_recovery')
 mismatches=[r for r in recorded if r['framework']=='PyOperon' and r['method']=='ordinary_search' and (r.get('training_public_prediction_check') or {}).get('status')=='mismatch']
 if len(mismatches)!=9:failures.append(f'pyoperon_mismatch_rows:{len(mismatches)}')
 if sum(bool(r['recovered']) for r in mismatches if r['task']=='interaction')!=2:failures.append('pyoperon_interaction_mismatch_recoveries')
 # Rendered rows, generated artifacts, and the additive checksum manifest.
 search=[r for r in recorded if r['method']=='ordinary_search']
 rendered=assess.verify_rendered_nodes(ROOT/'results/final-v13/SCORECARD.md',search)
 if rendered['status']!='passed':failures.extend('node_render:'+x for x in rendered['failures'])
 if not additive:failures.append('missing_additive_manifest')
 recovered=sum(bool(r['recovered']) for r in pysr)
 result={'status':'passed' if not failures else 'failed','historical_v12_checksums_checked':len(old),'v13_derived_checksums_checked':len(new),'v13_additive_checksums_checked':len(additive),'v13_scores_recomputed':len(recorded),'planned_rows':62,'pysr_slots':20,'pysr_eligible':16,'pysr_deadline_failures':4,'prior_numeric_evaluation_failures':10,'pysr_recoveries':recovered,'pysr_recovery_rate_planned':f'{recovered}/20','pysr_recovery_rate_when_equation_available':f'{recovered}/16','pysr_sinusoidal_recoveries':sum(bool(r['recovered']) for r in pysr if r['task']=='sinusoidal'),'pyoperon_native_vector_mismatches':len(mismatches),'pyoperon_interaction_recoveries_with_mismatch':2,'rendered_node_rows':rendered['rows'],'paired_outcomes':summary.get('paired_outcomes'),'failures':failures}
 rendered_result=json.dumps(result,indent=2,sort_keys=True)+'\n'
 if args.write_report:
  Path(args.write_report).expanduser().resolve().write_text(rendered_result)
 print(rendered_result,end='')
 return bool(failures)
if __name__=='__main__':raise SystemExit(main())
