#!/usr/bin/env python3
"""Rebuild the subtree-donor pilot scorecard from committed receipts and traces."""
import collections, hashlib, json, pathlib, tarfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
def read(p): return json.loads(p.read_text(encoding="utf-8"))
def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def runner_bytes():
    with tarfile.open(E/"runtime/campaign_runner.tar", "r") as archive:
        stream=archive.extractfile("campaign_runner")
        if stream is None: raise ValueError("campaign_runner missing from evidence archive")
        return stream.read()
program = read(E / "program/program.json")
assessment_plan = read(E / "runtime/assessment_plan.json")
trace_assessment = read(E / "assessment/supplemental-trace-exact-results.json")
trace_by_run = {r["run_id"]: r for r in trace_assessment["slots"]}
slots=[]
for slot in assessment_plan["slots"]:
    rid=slot["run_id"]
    receipt=read(E/"receipts"/rid/"receipt.json")
    trace=E/"captures"/rid/"lineage.jsonl"
    records=[]; malformed=0; raw=b""
    if trace.exists():
        raw=trace.read_bytes()
        for line in raw.splitlines():
            try: records.append(json.loads(line))
            except Exception: malformed+=1
    stage_counts=collections.Counter(r.get("stage") for r in records)
    proposals={str(r.get("candidate_id")) for r in records if r.get("stage")=="donor_child_proposed"}
    valid_scored={str(r.get("candidate_id")) for r in records if r.get("stage")=="scored" and r.get("fitness_state")=="valid"}
    invalid_scored={str(r.get("candidate_id")) for r in records if r.get("stage")=="scored" and r.get("fitness_state")!="valid"}
    committed={str(r.get("candidate_id")) for r in records if r.get("stage")=="committed"}
    archived=[r for r in records if r.get("stage")=="donor_archived"]
    gen0=sum(r.get("generation")==0 for r in archived)
    evictions=max(0,len(archived)-128) if gen0>=128 else None
    slots.append({
      **slot,
      "termination_status":receipt["status"],"returncode":receipt["returncode"],
      "export_available":(E/"captures"/rid/"candidate.json").exists(),
      "selected_equation":None,"expression_nodes":None,"training_mse":None,
      "heldout_nrmse":None,"numerical_recovery":None,"score_status":"missing_export",
      "whole_law_exact_discovery":trace_by_run[rid]["exact_discovery"],
      "trace_exact_assessment":{k:trace_by_run[rid].get(k) for k in ("pool_status","observations","unique_equations","inspected_unique_equations","proved","disproved","unresolved","uninspected_unique_equations","trace_tail")},
      "resources":{"target_cpu_seconds":receipt.get("target_cpu_seconds"),"supervisor_cpu_seconds_lower_bound":receipt.get("supervisor_cpu_seconds"),"actual_cpu_seconds":receipt.get("cpu_seconds"),"target_wall_seconds":receipt.get("target_wall_seconds"),"supervisor_wall_seconds":receipt.get("supervisor_wall_seconds"),"actual_elapsed_seconds":receipt.get("total_invocation_wall_seconds"),"gate_charged_cpu_seconds":receipt.get("charged_cpu_seconds"),"gate_charged_elapsed_seconds":receipt.get("charged_wall_seconds"),"cpu_limit_reached":receipt.get("cpu_limit_reached"),"timed_out":receipt.get("timed_out")},
      "lineage":{"events_durable":len(records),"bytes":len(raw),"sha256":sha_bytes(raw) if raw else None,"stage_counts":dict(sorted(stage_counts.items())),"malformed_lines":malformed,"final_event_sequence":records[-1].get("sequence") if records else None,"complete":False,"dropped_records":"unknown: runner was terminated before its final trace counters were exported"},
      "archive":{"enabled":slot["arm"]=="subtree-donor","capacity":128 if slot["arm"]=="subtree-donor" else 0,"insertions_observed":len(archived),"generation0_insertions_observed":gen0,"evictions_derived":evictions,"deduplicated_subtrees":"unknown: the process was terminated before final counters; duplicate events are not emitted","maintenance_node_visits":"unknown: final runner counters were not exported","full_at_cutoff":bool(slot["arm"]=="subtree-donor" and gen0>=128)},
      "donor":{"legal_donor_child_proposal_events":stage_counts["donor_child_proposed"],"legal_donor_child_candidate_ids":len(proposals),"total_donor_attempts":"unknown: final runner counters were not exported; rejected proposals have no lineage event","valid_scored_candidate_ids":len(proposals&valid_scored),"invalid_scored_candidate_ids":len(proposals&invalid_scored),"committed_candidate_ids":len(proposals&committed)},
      "work_observed":{"before_fit_events":stage_counts["before_fit"],"scored_events":stage_counts["scored"],"committed_population_events":stage_counts["committed"],"loss_attempts":"unavailable after forced termination","row_attempts":"unavailable after forced termination"}
    })
# Paired held-out comparison: missing exports stay unavailable, never counted as ties.
paired=[]
by={(s["task"],s["seed"],s["arm"]):s for s in slots}
for task in ("feynman_I_13_12","feynman_I_12_11"):
 for seed in (202612061,202612062,202612063):
  b=by[(task,seed,"baseline")];v=by[(task,seed,"subtree-donor")]
  paired.append({"task":task,"seed":seed,"baseline_run_id":b["run_id"],"opt_in_run_id":v["run_id"],"baseline_heldout_nrmse":None,"opt_in_heldout_nrmse":None,"delta_opt_in_minus_baseline":None,"baseline_numerical_recovery":None,"opt_in_numerical_recovery":None,"outcome":"unavailable_missing_exports"})
ledger=read(E/"ledger/process-budget.json")
receipts=[read(p) for p in sorted((E/"receipts").glob("*/receipt.json"))]
invocations=[{"run_id":r["run_id"],"phase_id":r.get("phase_id"),"status":r["status"],"target_cpu_seconds":r.get("target_cpu_seconds"),"supervisor_cpu_seconds_lower_bound":r.get("supervisor_cpu_seconds"),"actual_cpu_seconds":r.get("cpu_seconds"),"target_wall_seconds":r.get("target_wall_seconds"),"supervisor_wall_seconds":r.get("supervisor_wall_seconds"),"actual_elapsed_seconds":r.get("total_invocation_wall_seconds"),"charged_cpu_seconds":r.get("charged_cpu_seconds"),"charged_elapsed_seconds":r.get("charged_wall_seconds"),"returncode":r.get("returncode"),"cpu_limit_reached":r.get("cpu_limit_reached"),"timed_out":r.get("timed_out")} for r in receipts]
actual={k:round(sum(float(r.get(k,0) or 0) for r in receipts),9) for k in ("target_cpu_seconds","supervisor_cpu_seconds","cpu_seconds","target_wall_seconds","supervisor_wall_seconds","total_invocation_wall_seconds","charged_cpu_seconds","charged_wall_seconds")}
checkpoint=E/"assessment/supplemental-trace-exact-checkpoint.jsonl"
unique_check=collections.Counter()
if checkpoint.exists():
 for line in checkpoint.read_text().splitlines():
  try:
   r=json.loads(line);unique_check[(r.get("source_divisor_status"),r.get("symbolic_status"),r.get("exact_status"))]+=1
  except Exception:pass
setup={"classification":"conservative upper bound for package preparation and compiler preflight; not a gate receipt","compiler_attempts_measured_cpu_seconds":112.12,"one_unmeasured_compile_failure_cpu_upper_seconds":7.0,"compiler_attempts_cpu_upper_seconds":119.12,"compiler_attempts_measured_elapsed_seconds":140.84,"one_unmeasured_compile_failure_elapsed_upper_seconds":7.0,"compiler_attempts_elapsed_upper_seconds":147.84,"additional_package_copy_generation_hashing_and_read_only_validation_allowance_cpu_seconds":10.0,"additional_package_copy_generation_hashing_and_read_only_validation_allowance_elapsed_seconds":20.0,"total_setup_cpu_upper_seconds":129.12,"total_setup_elapsed_upper_seconds":167.84,"authorized_setup_envelope_cpu_seconds":132,"authorized_setup_envelope_elapsed_seconds":170}
supp=trace_assessment
actualsupp={"cpu_seconds":supp["cpu_seconds"],"elapsed_seconds":supp["elapsed_seconds"],"new_expression_checks":supp["new_symbolic_checks"],"assessment":"supplemental offline read-only trace analysis; no target or ledger write","within_unused_symbolic_stage_worker_caps":supp["cpu_seconds"]+3.832686<=160 and supp["elapsed_seconds"]+3.9310904019512236<=200}
exact_summary={"proved_unique_task_expression_checks":unique_check[("valid","proved","proved")],"disproved_unique_task_expression_checks":unique_check[("valid","disproved","disproved")],"source_divisor_uncertain_unique_task_expression_checks":unique_check[("uncertain","not_proved","unresolved")],"symbolic_error_unique_task_expression_checks":unique_check[("unresolved","error","unresolved")],"per_expression_deadline_unique_task_expression_checks":unique_check[("unresolved","per_expression_cpu_deadline","unresolved")],"run_slots_with_a_proved_witness":sum(s["whole_law_exact_discovery"]=="proved" for s in slots),"slots_with_unresolved_or_missing_pool":sum(s["whole_law_exact_discovery"]!="proved" for s in slots),"assessment_budget_exhausted":supp["assessment_budget_exhausted"],"uninspected_equations_are_unknown":True}
results={"schema":"subtree-donor-archive-pilot-results/2","label":"development pilot on previously inspected tasks","source_revision":"fa0de4bb396bbf113dd1f160a91293baca554997","implementation_pr":"https://github.com/karlphillip/Genetik/pull/119","execution_package":{"program_id":program["program_budget"]["program_id"],"protocol_sha256":(E/"program/PROGRAM.sha256").read_text().split()[0],"program_digest":(E/"program/PROGRAM.sha256").read_text().split()[0],"campaign_runner_sha256":hashlib.sha256(runner_bytes()).hexdigest(),"package_manifest_sha256":hashlib.sha256((E/"program/PACKAGE.SHA256").read_bytes()).hexdigest(),"qualification_csv_sha256":hashlib.sha256((E/"qualification/qualification.csv").read_bytes()).hexdigest()},"configuration":{"tasks":["feynman_I_13_12","feynman_I_12_11"],"seeds":[202612061,202612062,202612063],"arms":["baseline","subtree-donor"],"search_run_order":"I.13.12 then I.12.11; each seed ascending; baseline then opt-in","search_worker_cpu_cap_seconds":104,"search_startup_inclusive_outer_elapsed_cap_seconds":120,"supervisor_cpu_allowance_seconds_per_search":8,"fixed_supervisor_wall_allowance_seconds_per_invocation":3,"selection":"training-only runner best-seen; export freeze precedes held-out assessment","numeric_selection_slots":12},"outcome":{"scheduled_target_searches":12,"cpu_limit_stops":sum(s["termination_status"]=="cpu_limit" for s in slots),"candidate_exports_verified":sum(s["export_available"] for s in slots),"numerical_scores_finite":sum(s["heldout_nrmse"] is not None for s in slots),"numerical_recoveries_proved":sum(s["numerical_recovery"] is True for s in slots),"headline":"12/12 target searches reached the worker CPU limit; 0/12 exports; held-out recovery unavailable"},"slots":slots,"invocations":invocations,"paired_outcomes":paired,"exact_assessment":exact_summary,"frozen_criteria":{"exact_requirement":{"required":"at least 2/3 proved opt-in exact discoveries on each law","status":"not met: 0 proved; trace pools are incomplete, with unresolved and uninspected equations"},"numerical_requirement":{"required":"at least 2/3 opt-in numerical recoveries on each law","status":"not evaluable: all three opt-in exports per law are missing; no finite held-out scores"},"paired_benefit":{"required":"at least two net recovery gains across six pairs and no per-law recovery decrease","status":"not evaluable: all six pairs lack both scores; unavailable pairs are not ties"}},"assessment_stages":{"verifier":"completed; 12 slots enumerated, 0 candidate exports","numeric_scorer":"completed; wrote 12 missing-export rows before symbolic work","bounded_symbolic_assessor":"completed with zero equations inspected because its input rule required a completed candidate export; original output preserved","supplemental_trace_assessment":"bounded read-only analysis of trace prefixes; 4,318 unique task-expression checks attempted, none proved or disproved; others unresolved or uninspected","aggregator":"completed; original output preserved; corrected paired interpretation is in this results file"},"resources":{"gate_actual_sum":actual,"ledger":{"invocations_reserved":ledger["invocations_reserved"],"pending":ledger["pending"],"ledger_head":ledger["ledger_head"],"cpu_seconds_charged":ledger["cpu_seconds_charged"],"wall_seconds_charged":ledger["wall_seconds_charged"],"lifetime_caps":{"invocations":ledger["max_lifetime_invocations"],"cpu_seconds":ledger["max_lifetime_cpu_seconds"],"elapsed_seconds":ledger["max_lifetime_wall_seconds"]}},"setup_upper_bound":setup,"supplemental_assessment":actualsupp,"orchestration_allowance":{"cpu_seconds":8,"elapsed_seconds":8,"counted_once":True},"combined_conservative_charge_upper":{"cpu_seconds":round(ledger["cpu_seconds_charged"]+actualsupp["cpu_seconds"]+setup["total_setup_cpu_upper_seconds"]+8,6),"elapsed_seconds":round(ledger["wall_seconds_charged"]+actualsupp["elapsed_seconds"]+setup["total_setup_elapsed_upper_seconds"]+8,6),"authorized_cpu_cap":1791,"authorized_elapsed_cap":2010}},"recommendation":"Do not change the default all-or-nothing policy. The frozen outcome requirements were not demonstrated: all target searches were CPU-limited before exporting winners, so paired held-out benefit is unavailable; exact law checks on the saved prefixes are unresolved. This campaign diagnoses a binding worker CPU limit and a trace-only assessment gap, not whether subtree donors improve recovery."}
destination=pathlib.Path(__import__("sys").argv[1]) if len(__import__("sys").argv)>1 else ROOT/"RESULTS.json"
destination.parent.mkdir(parents=True,exist_ok=True)
destination.write_text(json.dumps(results,sort_keys=True,indent=2)+"\n")
print(json.dumps({"slots":len(slots),"pairs":len(paired),"actual_gate":actual,"exact":exact_summary,"cumulative_upper":results['resources']['combined_conservative_charge_upper']},indent=2))
