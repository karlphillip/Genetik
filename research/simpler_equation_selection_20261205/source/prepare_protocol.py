#!/usr/bin/env python3
"""Build immutable bounded-program JSON for synthetic qualification or target study."""
import argparse,hashlib,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
LEDGER=Path.home()/".local/state/genetik/research-process-ledgers"

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,obj):Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
def art(items,aid,path,role):
    p=Path(path).resolve();items.append({"id":aid,"path":str(p),"role":role,"sha256":sha(p)})
def main():
    p=argparse.ArgumentParser();p.add_argument("kind",choices=("qualification","targets"));p.add_argument("--binary",required=True);a=p.parse_args()
    base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
    binary=Path(a.binary).resolve()
    source=[ROOT/"source/bounded_dispatch.py",ROOT/"source/assess_select.py",binary]
    arts=[];runs=[];phases=[]
    if a.kind=="qualification":
        runids=["qualification-search","qualification-score"]
        qsearch=ROOT/"rehearsal/search-config.json"
        qscore=ROOT/"rehearsal/score-config.json"
        write(qsearch,{"binary":str(binary),"seed":202699001,"training_csv":str((ROOT/"rehearsal/training.csv").resolve()),"stop_seconds":5})
        write(qscore,{"package":str((ROOT/"rehearsal/frozen").resolve()),"search_run_id":"qualification-search","training_csv":str((ROOT/"rehearsal/training.csv").resolve()),"heldout_csv":str((ROOT/"rehearsal/heldout.csv").resolve())})
        art(arts,"qual-search-config",qsearch,"run-config");art(arts,"qual-score-config",qscore,"run-config")
        art(arts,"qual-train",ROOT/"rehearsal/training.csv","training");art(arts,"qual-heldout",ROOT/"rehearsal/heldout.csv","assessment")
        run_defs=[("qualification-search","preflight", "qualification", "qual-search-config",30,30,3),
                  ("qualification-score","preflight","qualification_score","qual-score-config",15,15,3)]
        phases=[{"phase_id":"preflight","run_ids":runids},{"phase_id":"campaign","run_ids":[]},{"phase_id":"verification","run_ids":[]},{"phase_id":"scoring","run_ids":[]},{"phase_id":"aggregation","run_ids":[]},{"phase_id":"recovery","run_ids":[]}]
        program_id="simpler-equation-selection-qualification-20261205-v1";maxcpu=65;maxwall=65
    else:
        planpath=ROOT/"plan/study-plan.json"
        art(arts,"study-plan",planpath,"study-protocol")
        for src in (ROOT/"source/generate_inputs.py",ROOT/"source/prepare_protocol.py",ROOT/"source/structure_assessor.py"):
            art(arts,"study-source-"+src.stem.replace("_","-"),src,"source")
        for task in ("A","B"):
            art(arts,"training-"+task,ROOT/f"inputs/task-{task}-training.csv","training")
            art(arts,"heldout-"+task,ROOT/f"inputs/task-{task}-heldout.csv","assessment")
        runids=[];run_defs=[]
        order=json.loads(planpath.read_text())["balanced_run_order"]
        for record in order:
            rid=record["run_id"];cfg=ROOT/"plan/run-configs"/(rid+".json")
            write(cfg,{"binary":str(binary),"seed":record["seed"],"training_csv":str((ROOT/f"inputs/task-{record['task']}-training.csv").resolve()),"stop_seconds":100})
            aid="cfg-"+rid;art(arts,aid,cfg,"run-config");runids.append(rid)
            run_defs.append((rid,"campaign","search",aid,117,117,8))
        pre=ROOT/"plan/preflight-config.json";write(pre,{"base_sha":base,"expected_searches":8,"passed_synthetic_package":str((ROOT/"rehearsal/frozen").resolve())})
        art(arts,"target-preflight-config",pre,"run-config")
        run_defs.insert(0,("preflight-check","preflight","preflight","target-preflight-config",10,10,3))
        freeze=ROOT/"plan/freeze-config.json"
        freeze_runs=[{"run_id":r["run_id"],"task":r["task"],"seed":r["seed"],"training_csv":str((ROOT/f"inputs/task-{r['task']}-training.csv").resolve()),"search_output_sha256":"from-package-receipt"} for r in order]
        write(freeze,{"package":str((ROOT/"frozen").resolve()),"runs":freeze_runs})
        art(arts,"freeze-config",freeze,"run-config")
        run_defs.append(("freeze-selectors","verification","freeze_selectors","freeze-config",30,30,3))
        scorecfg=ROOT/"plan/score-config.json"
        write(scorecfg,{"package":str((ROOT/"frozen").resolve()),"freeze_run_id":"freeze-selectors",
                        "training_csvs":{t:str((ROOT/f"inputs/task-{t}-training.csv").resolve()) for t in ("A","B")},
                        "heldout_csvs":{t:str((ROOT/f"inputs/task-{t}-heldout.csv").resolve()) for t in ("A","B")}})
        art(arts,"score-config",scorecfg,"run-config")
        run_defs.append(("score-frozen","scoring","score_frozen","score-config",30,30,3))
        ag=ROOT/"plan/aggregate-config.json";write(ag,{"package":str((ROOT/"frozen").resolve()),"score_run_id":"score-frozen","seeds":{"A":[202612601,202612602,202612603,202612604],"B":[202612611,202612612,202612613,202612614]}})
        art(arts,"aggregate-config",ag,"run-config");run_defs.append(("aggregate","aggregation","aggregate","aggregate-config",20,20,3))
        vc=ROOT/"plan/verify-config.json";write(vc,{"package":str((ROOT/"frozen").resolve()),"run_ids":runids})
        art(arts,"verify-config",vc,"run-config");run_defs.append(("verify","recovery","verify","verify-config",20,20,3))
        phases=[{"phase_id":"preflight","run_ids":["preflight-check"]},{"phase_id":"campaign","run_ids":runids},
                {"phase_id":"verification","run_ids":["freeze-selectors"]},{"phase_id":"scoring","run_ids":["score-frozen"]},
                {"phase_id":"aggregation","run_ids":["aggregate"]},{"phase_id":"recovery","run_ids":["verify"]}]
        program_id="simpler-equation-selection-targets-20261205-v1";maxcpu=1180;maxwall=1200
    for path in source:art(arts,"runtime-"+path.stem.replace("_","-"),path,"runtime-source" if path!=binary else "runtime-binary")
    runs=[{"run_id":rid,"phase_id":phase,"stdin_artifact":aid,"args":[stage],"max_cpu_seconds":cpu,"max_wall_seconds":wall,"max_supervisor_cpu_seconds":sup} for rid,phase,stage,aid,cpu,wall,sup in run_defs]
    protocol={"schema":1,"kind":"bounded_program","source_commit":base,"protocol_id":program_id,"program_budget":{"program_id":program_id,"ledger_dir":str((LEDGER/program_id).resolve()),"max_lifetime_invocations":len(runs),"max_lifetime_cpu_seconds":maxcpu,"max_lifetime_wall_seconds":maxwall},
      "limits":{"max_invocations":len(runs),"max_cpu_seconds":117 if a.kind=="targets" else 30,"max_wall_seconds":117 if a.kind=="targets" else 30,
                "max_total_cpu_seconds":maxcpu,"max_total_wall_seconds":maxwall,"max_address_space_bytes":536870912,"max_stdin_bytes":1048576,"max_output_bytes":16777216,"max_file_bytes":16777216},
      "command":{"executable":"/usr/bin/python3","sha256":sha("/usr/bin/python3"),"version":sys.version.splitlines()[0],"args":[str((ROOT/"source/bounded_dispatch.py").resolve())],
                 "environment":{"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","PYTHONHASHSEED":"0","PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"},
                 "runtime_files":[{"path":str(Path(s).resolve()),"sha256":sha(s)} for s in source]},
      "artifacts":arts,"runs":runs,"phase_plan":phases}
    output=ROOT/"plan"/(a.kind+"-bounded-program.json");write(output,protocol);print(output)
if __name__=="__main__":main()
