#!/usr/bin/env python3
"""Freeze exact program inputs and run ordering before target execution."""
import datetime,hashlib,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
PLAN=ROOT/"plan"

def sha(path):return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def artifact(name,path,role):
 p=pathlib.Path(path).resolve();return {"id":name,"path":str(p),"role":role,"sha256":sha(p)}
def main():
 study_path=PLAN/"study-protocol.json"
 study=json.loads(study_path.read_text(encoding="utf-8"))
 source_commit=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
 study["source_commit"]=source_commit
 study["build"]={"compiler":"g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0","flags":["-std=c++20","-O2","-fno-fast-math","-ffp-contract=off"],
   "base_binary_sha256":sha(REPO/"build/mutation/genetik-search-base-v2"),"proposal_binary_sha256":sha(REPO/"build/mutation/genetik-search-proposal-v2"),
   "python_version":sys.version.split()[0]}
 study_path.write_text(json.dumps(study,sort_keys=True,indent=2)+"\n",encoding="utf-8")
 seed_list=study["paired_seeds"];runs=[];run_ids=[]
 rehearsal_calls=[]
 for method,train,seed in (("ordinary_lm","synthetic-search.csv",77001),("proposal_lm","synthetic-search.csv",77001),("rational_control","synthetic-control.csv",77001)):
  rehearsal_calls.append({"method":method,"seed":seed,"training_csv":str((ROOT/"rehearsal"/train).resolve()),"proposal_probability":study["search"]["proposal_probability"],"internal_wall_seconds":10,"population":12,"max_evaluations":48,"max_training_losses":3072,"external_wall_seconds":20})
 rehearsal_id="synthetic-adapter-rehearsal"
 runs.append({"run_id":rehearsal_id,"phase_id":"preflight","stdin_artifact":None,"args":[json.dumps({"stage":"rehearsal","calls":rehearsal_calls},separators=(",",":"))],"max_cpu_seconds":114,"max_supervisor_cpu_seconds":3,"max_wall_seconds":360});run_ids.append(rehearsal_id)
 for si,seed in enumerate(seed_list):
  for ti,task in enumerate(("task_A","task_B")):
   first="ordinary_lm" if (si+ti)%2==0 else "proposal_lm"
   arms=(first,"proposal_lm" if first=="ordinary_lm" else "ordinary_lm")
   for arm in arms:
    run_id=f"{task}-{seed}-{arm}";out=ROOT/"outputs"/"raw"/(run_id+".json")
    cfg={"stage":"target","method":arm,"seed":seed,"training_csv":str((ROOT/"inputs"/f"{task}-training.csv").resolve()),"output_path":str(out.resolve()),
       "proposal_probability":study["search"]["proposal_probability"],"internal_wall_seconds":114,"population":12,"max_evaluations":48,"max_training_losses":3072,"external_wall_seconds":117}
    runs.append({"run_id":run_id,"phase_id":"campaign","stdin_artifact":None,"args":[json.dumps(cfg,separators=(",",":"))],"max_cpu_seconds":30,"max_supervisor_cpu_seconds":3,"max_wall_seconds":117});run_ids.append(run_id)
 for task in ("task_A","task_B"):
  run_id=f"{task}-rational_control";out=ROOT/"outputs"/"raw"/(run_id+".json")
  cfg={"stage":"target","method":"rational_control","seed":0,"training_csv":str((ROOT/"inputs"/f"{task}-training.csv").resolve()),"output_path":str(out.resolve()),
    "proposal_probability":study["search"]["proposal_probability"],"internal_wall_seconds":114,"population":12,"max_evaluations":48,"max_training_losses":3072,"external_wall_seconds":117}
  runs.append({"run_id":run_id,"phase_id":"campaign","stdin_artifact":None,"args":[json.dumps(cfg,separators=(",",":"))],"max_cpu_seconds":30,"max_supervisor_cpu_seconds":3,"max_wall_seconds":117});run_ids.append(run_id)
 stage_limits={"verification":(10,30),"scoring":(10,30),"aggregation":(5,15),"recovery":(5,15)}
 for stage,(cpu,wall) in stage_limits.items():
  run_id=stage;runs.append({"run_id":run_id,"phase_id":stage,"stdin_artifact":None,"args":[json.dumps({"stage":stage},separators=(",",":"))],"max_cpu_seconds":cpu,"max_supervisor_cpu_seconds":3,"max_wall_seconds":wall});run_ids.append(run_id)
 art=[]
 for name,rel,role in (
  ("study-protocol","plan/study-protocol.json","study-protocol"),
  ("source-search","source/run_search.cpp","source"),
  ("source-driver","source/bounded_driver.py","source"),
  ("source-generator","source/make_targets.py","source"),
  ("source-assessor","source/assess_frozen.py","assessor"),
  ("source-verifier","source/freeze_and_verify_corrected.py","source"),
  ("source-freezer","source/freeze_winners.py","source"),
  ("source-aggregator","source/aggregate.py","source"),
  ("source-recovery","source/verify_final.py","source"),
  ("source-rehearsal-generator","source/make_rehearsal.py","source"),
  ("source-protocol-builder","source/prepare_frozen_program.py","source"),
  ("build-recipe","BUILD-RECIPE.md","source"),
  ("historical-program-ledger","plan/no-prior-program-ledger.json","source"),
  ("rehearsal-search","rehearsal/synthetic-search.csv","preflight-input"),
  ("rehearsal-control","rehearsal/synthetic-control.csv","preflight-input"),
  ("task-a-training","inputs/task_A-training.csv","training"),
  ("task-a-assessment","inputs/task_A-assessment.csv","assessment"),
  ("task-b-training","inputs/task_B-training.csv","training"),
  ("task-b-assessment","inputs/task_B-assessment.csv","assessment")):
  art.append(artifact(name,ROOT/rel,role))
 base_bin=REPO/"build/mutation/genetik-search-base-v2";proposal_bin=REPO/"build/mutation/genetik-search-proposal-v2"
 runtime=[]
 for p in (ROOT/"source"/"bounded_driver.py",ROOT/"source"/"freeze_and_verify_corrected.py",ROOT/"source"/"freeze_winners.py",ROOT/"source"/"assess_frozen.py",ROOT/"source"/"aggregate.py",ROOT/"source"/"verify_final.py",base_bin,proposal_bin):
  runtime.append({"path":str(p.resolve()),"sha256":sha(p)})
 historical=ROOT/"plan"/"no-prior-program-ledger.json"
 pid="rational-denominator-mutation-corrected-v1-20261201"
 home=pathlib.Path.home()
 ledger=home/".local/state/genetik/research-process-ledgers"/pid
 program={"schema":1,"kind":"bounded_program","protocol_id":"rational-denominator-mutation-corrected-v1",
  "source_commit":source_commit,
  "program_budget":{"ledger_dir":str(ledger),"program_id":pid,"historical_invocations":0,"historical_limit":0,"historical_overrun":0,
    "max_lifetime_invocations":23,"max_new_cpu_seconds":760,"max_new_wall_seconds":2700,"max_query_cpu_seconds":114,"max_query_wall_seconds":360,
    "max_lifetime_cpu_seconds":760,"max_lifetime_wall_seconds":2700,"max_address_space_bytes":536870912,"max_query_bytes":1048576,"max_output_bytes":8388608,
    "historical_evidence":{"path":str(historical.resolve()),"sha256":sha(historical)}},
  "limits":{"max_invocations":23,"max_cpu_seconds":114,"max_wall_seconds":360,"max_total_cpu_seconds":760,"max_total_wall_seconds":2700,
    "max_address_space_bytes":536870912,"max_stdin_bytes":1048576,"max_output_bytes":8388608,"max_file_bytes":16777216},
  "command":{"executable":sys.executable,"sha256":sha(sys.executable),"version":sys.version.split()[0],"args":[str((ROOT/"source"/"bounded_driver.py").resolve())],
    "environment":{"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"},"runtime_files":runtime},
  "artifacts":art,"runs":runs,
  "phase_plan":[{"phase_id":"preflight","run_ids":["synthetic-adapter-rehearsal"]},
    {"phase_id":"campaign","run_ids":[r["run_id"] for r in runs if r["phase_id"]=="campaign"]},
    {"phase_id":"verification","run_ids":["verification"]},{"phase_id":"scoring","run_ids":["scoring"]},
    {"phase_id":"aggregation","run_ids":["aggregation"]},{"phase_id":"recovery","run_ids":["recovery"]}],
  "study_plan":{"base_sha":study["base_sha"],"source_commit":source_commit,"assessor_sha256":study["assessor_sha256"],"target_execution_count":16,
    "rational_control_count":2,"proposal_probability":study["search"]["proposal_probability"],"paired_seeds":seed_list,
    "candidate_ceiling":48,"fitting_loss_ceiling":3072,"cpu_ceiling_per_target_run":30,"wall_ceiling_per_target_run":117,
    "internal_wall_seconds":114,"training_only_search":True,"heldout_scoring_after_frozen_winners":True}}
 plan_path=PLAN/"bounded-program.json";plan_path.write_text(json.dumps(program,sort_keys=True,indent=2)+"\n",encoding="utf-8")
 freeze={"study_id":study["study_id"],"source_commit":source_commit,"base_sha":study["base_sha"],
   "frozen_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"assessor_sha256":study["assessor_sha256"],
   "generator_sha256":study["generator_sha256"],"input_sha256":study["input_sha256"],"program_protocol_sha256":sha(plan_path),
   "base_binary_sha256":study["build"]["base_binary_sha256"],"proposal_binary_sha256":study["build"]["proposal_binary_sha256"],
   "paired_seeds":seed_list,"proposal_probability":study["search"]["proposal_probability"],"run_order":study["run_order"],
   "recover_metric":study["recovery"],"resources":study["search"]}
 (PLAN/"freeze-record.json").write_text(json.dumps(freeze,sort_keys=True,indent=2)+"\n",encoding="utf-8")
 print(json.dumps({"source_commit":source_commit,"protocol":str(plan_path),"protocol_sha256":sha(plan_path),"assessor_sha256":study["assessor_sha256"],"run_count":len(runs)},sort_keys=True))
if __name__=="__main__":main()
