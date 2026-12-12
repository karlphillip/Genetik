#!/usr/bin/env python3
"""Rebuild the successor scorecard from a frozen execution package."""
import argparse, collections, hashlib, json, pathlib

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args(); root=a.package.resolve()
 study=read(root/'study.json'); plan=read(root/'assessment_plan.json'); inv=read(root/'assessment/export-freeze.json'); score=read(root/'assessment/selected-equation-scores.json'); score_by={r['run_id']:r for r in score['slots']}; inv_by={r['run_id']:r for r in inv['slots']}
 rows=[]; byrun={}
 for slot in plan['slots']:
  rid=slot['run_id']; s=read(root/'captures'/rid/'selection.json'); ix=inv_by[rid]; sc=score_by[rid]; trace=root/'captures'/rid/'lineage.jsonl'; records=[]; malformed=0
  if trace.exists():
   for line in trace.read_text().splitlines():
    try: records.append(json.loads(line))
    except json.JSONDecodeError: malformed+=1
  stage=collections.Counter(r.get('stage') for r in records)
  proposed=[r for r in records if r.get('stage')=='donor_child_proposed']; pids={str(r.get('candidate_id')) for r in proposed}
  scored={str(r.get('candidate_id')) for r in records if r.get('stage')=='scored' and r.get('fitness_state')=='valid'}
  committed={str(r.get('candidate_id')) for r in records if r.get('stage')=='committed'}
  archived={str(r.get('donor_id')) for r in records if r.get('stage')=='donor_archived'}
  # Follow only explicit parent links; a missing parent or donor record remains a gap.
  chain=[]; byid=collections.defaultdict(list); donors={}
  for r in records:
   if r.get('candidate_id') is not None: byid[str(r['candidate_id'])].append(r)
   if r.get('stage')=='donor_archived': donors[str(r.get('donor_id'))]=r
  cur=str(s.get('candidate_id')); seen=set(); gap=False; ancestry_donors=[]
  while cur not in ('None','0') and cur not in seen and cur in byid and len(chain)<100:
   seen.add(cur); evs=byid[cur]; q=next((x for x in reversed(evs) if x.get('stage') in {'committed','scored','before_fit','donor_child_proposed'}),evs[-1]); step={k:q.get(k) for k in ('candidate_id','stage','sequence','generation','parent_id','donor_id','expression','training_mse')};
   did=str(q.get('donor_id',0))
   if did not in ('0','None'):
    archived_event=donors.get(did); step['donor_archive_source']={k:archived_event.get(k) for k in ('source_parent_id','source_parent_expression','training_mse','generation','expression')} if archived_event else 'unresolved_donor_id'
    ancestry_donors.append(did)
   chain.append(step); parent=str(q.get('parent_id',0));
   if parent not in ('0','None') and parent not in byid: gap=True; break
   cur=parent
  row={**slot,'termination_status':s.get('termination_status'),'gate_status':read(root/'frozen-r04/runs'/rid/'receipt.json').get('status'),'runner_returned_winner_available':bool(s.get('returned_winner_available')),'export_available':bool(ix.get('export_status')=='verified'),'export_type':ix.get('export_type'),'candidate_id':s.get('candidate_id'),'equation':s.get('equation'),'expression_nodes':s.get('node_count'),'training_mse':s.get('training_mse'),'heldout_mse':sc.get('heldout_mse'),'heldout_nrmse':sc.get('heldout_nrmse'),'score_status':sc.get('score_status'),'numerical_recovery':sc.get('numerical_recovery'),'trace_coverage':s.get('trace_coverage'),'trace_complete_lines':s.get('trace_complete_lines'),'trace_partial_bytes':s.get('trace_partial_bytes'),'trace_dropped_records':s.get('runner_lineage_dropped'),'trace_dropped_records_status':'unknown' if s.get('runner_lineage_dropped') is None else 'reported','cutoff_evidence':s.get('cutoff_evidence'),'trace_sha256':s.get('trace_sha256'),'candidate_sha256':s.get('candidate_sha256'),'trace_events':dict(stage),'malformed_trace_lines':malformed,'donor_proposal_events':len(proposed),'distinct_proposed_children':len(pids),'proposed_children_scored':len(pids&scored),'proposed_children_committed':len(pids&committed),'distinct_archived_donors_observed':len(archived),'selected_lineage':chain,'selected_lineage_gap':gap,'selected_lineage_donor_ids':ancestry_donors}
  rows.append(row);byrun[rid]=row
 pairs=[]
 for task in ('feynman_I_13_12','feynman_I_12_11'):
  for seed in (202612061,202612062,202612063):
   b=byrun[f'successor-20261212-{task}-{seed}-baseline'];d=byrun[f'successor-20261212-{task}-{seed}-subtree-donor']
   delta=d['heldout_nrmse']-b['heldout_nrmse'] if b['score_status']==d['score_status']=='finite' else None
   pairs.append({'task':task,'seed':seed,'baseline_export_type':b['export_type'],'opt_in_export_type':d['export_type'],'baseline_candidate_id':b['candidate_id'],'opt_in_candidate_id':d['candidate_id'],'baseline_equation':b['equation'],'opt_in_equation':d['equation'],'baseline_training_mse':b['training_mse'],'opt_in_training_mse':d['training_mse'],'baseline_heldout_nrmse':b['heldout_nrmse'],'opt_in_heldout_nrmse':d['heldout_nrmse'],'delta_opt_in_minus_baseline_nrmse':delta,'outcome':'lower_opt_in_error' if delta is not None and delta<0 else 'higher_opt_in_error' if delta is not None and delta>0 else 'equal' if delta==0 else 'unavailable','baseline_recovery':b['numerical_recovery'],'opt_in_recovery':d['numerical_recovery'],'recovery_count_outcome':'gain' if d['numerical_recovery'] and not b['numerical_recovery'] else 'loss' if b['numerical_recovery'] and not d['numerical_recovery'] else 'no_change' if b['numerical_recovery'] is not None and d['numerical_recovery'] is not None else 'unavailable'})
 means={}
 for task in ('feynman_I_13_12','feynman_I_12_11'):
  ds=[q['delta_opt_in_minus_baseline_nrmse'] for q in pairs if q['task']==task and q['delta_opt_in_minus_baseline_nrmse'] is not None]; means[task]=sum(ds)/len(ds) if ds else None
 chk=root/'assessment/exact-checkpoint.jsonl'; checks=[json.loads(line) for line in chk.read_text().splitlines()] if chk.exists() else []
 classified=collections.Counter((x.get('exact_status'),x.get('assessment_status')) for x in checks)
 ledger=read(pathlib.Path('/home/karlphillip/.local/state/genetik/research-process-ledgers/subtree-donor-successor-20261212-r04/process-budget.json'))
 result={'schema':'subtree-donor-successor-results/1','study_label':'development pilot on previously inspected tasks','selection_rule':inv['selection_rule'],'slots':rows,'paired_outcomes':pairs,'paired_continuous_error_task_means':means,'numerical_recoveries':{'baseline':sum(r['numerical_recovery'] is True for r in rows if r['arm']=='baseline'),'subtree_donor':sum(r['numerical_recovery'] is True for r in rows if r['arm']=='subtree-donor')},'exact_discovery':{'definition':'captured pre-fit or post-fit expression proves full target law and original source divisors are valid on [1,5]^5','proved_slots':0,'unresolved_slots':12,'checkpoint_records':len(checks),'checkpoint_classification':{f'{k[0]}|{k[1]}':v for k,v in classified.items()},'checkpoint_scope':'first I.13.12 baseline prefix only; checker stopped on worker CPU cap before per-slot result file; no positive witness, all uninspected tails unknown'},'formal_stage_outcomes':{'input_audit':'completed','target_slots':12,'bounded_campaign_verifier':'nonzero_exit_ack_run_id_vs_run_id; offline reconciliation verified 12 exports without heldout reads','bounded_numerical_scorer':'completed; 12 finite scores persisted','bounded_symbolic_assessor':'supervisor_cpu_limit; checkpoint preserved','bounded_aggregator':'nonzero_exit_prefix-export-missing-archive-counter'},'criteria':{'exact_2_of_3_each_law':'not_met_or_unresolved; no proved witness and incomplete inspection','numerical_2_of_3_each_law':'failed; 0/3 opt-in recoveries on each law','paired_net_recovery_gain_at_least_2_and_no_decrease_per_law':'failed; zero gains, zero losses, net zero recoveries'},'ledger':{k:ledger.get(k) for k in ('program_id','invocations_reserved','cpu_seconds_charged','wall_seconds_charged','pending','ledger_head')},'historical_r01_ledger_preserved':True,'recommendation':'Keep production all-or-nothing. The pilot did not meet any numerical benefit threshold; exact-discovery outcome is unresolved because the bounded symbolic stage stopped before complete coverage.'}
 a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({'status':'aggregated_from_archived_results','rows':len(rows),'pairs':len(pairs),'recoveries':result['numerical_recoveries'],'checkpoint_records':len(checks),'paired_task_means':means,'sha256':digest(a.out)},sort_keys=True))
if __name__=='__main__':main()
