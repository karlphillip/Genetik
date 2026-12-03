#!/usr/bin/env python3
"""Freeze this prospective study's target protocol and bounded package."""
import datetime
import hashlib
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
BASE = "50abb468c340b9ee8873f94ddfb3ef548281ace0"
BIN = REPO / "out/rational-initializer-selected-model-20261203/genetik-study"
LEDGER_ROOT = Path.home() / ".local/state/genetik/research-process-ledgers"
WORK, EVALUATIONS, LOSS_ATTEMPTS = 3800, 120, 3000
CPU, WALL, SUPERVISOR_CPU, SUPERVISOR_WALL = 30, 60, 3, 3
SEEDS = {"A": [202612131, 202612132, 202612133, 202612134],
         "B": [202612141, 202612142, 202612143, 202612144]}
FORMULAS = {
    "A": "(0.71 - 0.23*x + 0.17*x^2) / (1.65 + 0.28*x - 0.11*x^2)",
    "B": "(0.42 + 0.13*x - 0.07*x^2) / (1.8 + 0.18*x + 0.12*x^2) + 0.29*sin(1.35*x + 0.2)",
}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")
def artifact(artifact_id, path, role):
    return {"id": artifact_id, "path": str(Path(path).resolve()), "role": role, "sha256": sha(path)}
def source_hashes():
    return {path.name: sha(path) for path in sorted((ROOT / "source").glob("*.py"))}


def main():
    pins = json.loads((ROOT / "plan/pre-target-pin-record.json").read_text())
    if pins["base_sha"] != BASE or not pins["pinned_before_target_data"]:
        raise SystemExit("pre-target launcher/lock pins do not match this base")
    if pins["target_data_staged"] is not False:
        raise SystemExit("synthetic pins were not recorded before target data staging")
    launcher = ROOT / "closure/future_workflow/tuning_launcher.py"
    budget_lock = ROOT / "closure/future_workflow/budget-lock.json"
    fixture = ROOT / "rehearsal/qualification-training.csv"
    if sha(launcher) != pins["artifacts"]["synthetic_only_launcher"]["sha256"]:
        raise SystemExit("qualified synthetic launcher bytes changed")
    if sha(budget_lock) != pins["artifacts"]["write_once_3800_budget_lock"]["sha256"]:
        raise SystemExit("write-once budget lock bytes changed")
    if sha(fixture) != pins["artifacts"]["approved_qualification_fixture"]["sha256"]:
        raise SystemExit("approved qualification fixture bytes changed")
    if not BIN.is_file(): raise SystemExit("study binary is missing")
    qualification = json.loads((ROOT / "rehearsal/launcher-run.json").read_text())
    if not (qualification.get("status") == "synthetic_qualified"
            and qualification.get("initializer_status") == "resource_limit"
            and qualification.get("admitted") is True
            and qualification.get("reduced_denominator_depends_on_x") is True
            and qualification.get("initializer_work_units") == 3689):
        raise SystemExit("synthetic qualification record is incomplete")

    order = []
    for task in ("A", "B"):
        for index, seed in enumerate(SEEDS[task]):
            arms = ["mean", "selected"] if index % 2 == 0 else ["selected", "mean"]
            for arm in arms:
                order.append({"task": task, "seed": seed, "arm": arm,
                              "run_id": f"task-{task}-{seed}-{arm}"})
    if len(order) != 16 or len({e["run_id"] for e in order}) != 16:
        raise SystemExit("target launch list is not exactly 16 unique calls")

    data_hashes = {p.name: sha(p) for p in sorted((ROOT / "inputs").glob("*.csv"))}
    expected_names = {f"task-{t}-{split}.csv" for t in ("A", "B")
                      for split in ("training", "heldout")}
    if set(data_hashes) != expected_names:
        raise SystemExit("unexpected or missing target data files")
    plan = {
        "study": "Prospective paired comparison of training-mean and production rational initializers",
        "base_sha": BASE,
        "fetched_origin_main_sha": BASE,
        "target_launch_authorization": 16,
        "protocol_frozen_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "target_execution_started_before_freeze": False,
        "earlier_invalidated_study": {
            "path": "/home/karlphillip/workspaces/Genetik-rational-offered-initializer-20261203/research/rational_initializer_selected_model_20261203",
            "closure_note_sha256": "5298be7bfbaf32e360580dd8526f2827b0f8e40d03f0ed3bbb1573fd00755bb9",
            "evidence_manifest_sha256": "cf808514cb97047263ff1749c892a0babc4475ba0f7f8f6218ec9a959ae6d435",
            "ledger_dir": str(LEDGER_ROOT / "rational-selected-initializer-heldout-20261203-v1"),
            "ledger_process_budget_sha256": sha(LEDGER_ROOT / "rational-selected-initializer-heldout-20261203-v1/process-budget.json"),
            "ledger_events_sha256": sha(LEDGER_ROOT / "rational-selected-initializer-heldout-20261203-v1/process-events.jsonl"),
            "status": "closed; preserved; excluded from this study's outcomes"
        },
        "synthetic_budget_qualification": {
            "launcher_sha256": sha(launcher), "budget_lock_sha256": sha(budget_lock),
            "qualification_fixture_sha256": sha(fixture),
            "qualification_output_sha256": sha(ROOT / "rehearsal/launcher-run.json"),
            "initializer_work_cap": WORK, "observed_initializer_status": qualification["initializer_status"],
            "observed_initializer_detail": qualification["initializer_detail"],
            "observed_initializer_work_units": qualification["initializer_work_units"],
            "selected_model_admitted": qualification["admitted"],
            "reduced_denominator_depends_on_x": qualification["reduced_denominator_depends_on_x"],
            "source_divisor_min_abs": qualification["source_divisor_min_abs_on_minus1_1"]
        },
        "tasks": {
            "A": {"reference_formula": FORMULAS["A"], "domain": "closed [-1,1]",
                  "denominator": "1.65 + 0.28*x - 0.11*x^2", "denominator_minimum": 1.26,
                  "type": "pole-free rational"},
            "B": {"reference_formula": FORMULAS["B"], "domain": "closed [-1,1]",
                  "denominator": "1.8 + 0.18*x + 0.12*x^2", "denominator_minimum": 1.7325,
                  "type": "pole-free rational plus sinusoidal term"}},
        "inputs": {
            "generation_rule": "binary64 deterministic formula evaluation; CSV values formatted .17g",
            "training_grid": "x_i=-1+2*i/30 for i=0..30 (31 rows)",
            "heldout_grid": "x_j=-1+2*(j+0.5)/32 for j=0..31 (32 rows), disjoint from training",
            "sha256": data_hashes, "generator_sha256": sha(ROOT / "source/generate_inputs.py")},
        "arms": {
            "mean": "call rationalInitialExpressionProvider once; preserve fitter output for audit; offer training-target mean divided by 1",
            "selected": "call the same rationalInitialExpressionProvider once and offer its selected model",
            "reserved_population_slots": 1,
            "same_binary_and_configuration": True,
            "production_defaults_changed": False,
            "capture": ["fitter_selected_equation", "initializer_equation", "admitted", "seeded_training_mse", "final_equation"]},
        "fitter": {"public_api": "rationalInitialExpressionProvider", "numerator_degree_ceiling": 2,
                   "denominator_degree_ceiling": 2, "maximum_parameters": 7,
                   "coefficient_bounds": [-8, 8], "refine_with_lm": False,
                   "maximum_arithmetic_operations": WORK, "maximum_linear_algebra_operations": WORK,
                   "maximum_work_units": WORK},
        "search": {"population": 24, "elites": 2, "generation_attempts": 20,
                   "candidate_evaluations": EVALUATIONS, "training_loss_attempts": LOSS_ATTEMPTS,
                   "grammar": ["+", "-", "*", "/", "sin", "powi"],
                   "continuous_literal_bounds": [-8, 8], "initial_depth": 5, "mutation_depth": 8,
                   "ordinary_LM": {"coefficient_bounds": [-8, 8], "initial_step": 1,
                       "minimum_step": 1e-6, "max_loss_attempts": 64, "max_sweeps": 16,
                       "max_proposals": 1024, "max_iterations": 64,
                       "max_objective_evaluations": 64, "max_jacobian_evaluations": 64,
                       "max_mathematical_operations": 1000000, "loss_tolerance": 1e-24}},
        "per_invocation_allowance": {"cpu_seconds": CPU, "wall_seconds": WALL,
             "supervisor_cpu_seconds": SUPERVISOR_CPU, "supervisor_wall_seconds": SUPERVISOR_WALL,
             "cores": 1},
        "run_order": order,
        "scoring": {"metric": "held-out RMSE / max(1, training-target RMS)",
                    "recovery": "normalized held-out RMSE <= 1e-6",
                    "paired_tie": "absolute normalized-RMSE difference <= 1e-12",
                    "domain": "all original source divisors checked on closed [-1,1]; separately from finite held-out score",
                    "no_refit": True},
        "failure_handling": {"attempt_each_frozen_run_id_once_in_order": True,
             "all_target_launches_count_including_failures": True, "retry_failed_searches": False,
             "preserve_timeouts_and_missing_models": True, "missing_score_pair_label": "incomplete",
             "do_not_drop_rejected_or_nonrational_initializer": True},
        "source_hashes": {name: sha(ROOT / "source" / name) for name in
                          ("search_adapter.cpp", "bounded_dispatch.py", "assessor.py", "generate_inputs.py")},
        "binary_sha256": sha(BIN), "build_flags": "-std=c++20 -O0 -pthread",
        "compiler": "g++ 13.3.0", "python": f"CPython {platform.python_version()}"
    }
    plan_path = ROOT / "plan/frozen-study-plan.json"
    write_json(plan_path, plan)

    # The bounded program has exactly 16 search entries plus five non-target
    # verification/scoring/aggregation entries. Search entries are the only
    # commands that call the target fitter or symbolic search.
    count = 21
    cpu_total, wall_total = (CPU + SUPERVISOR_CPU) * count, (WALL + SUPERVISOR_WALL) * count
    program = {"schema": 1, "kind": "bounded_program", "source_commit": BASE,
       "protocol_id": "rational-initializer-prospective-20261203-v1",
       "limits": {"max_address_space_bytes": 536870912, "max_cpu_seconds": CPU,
          "max_file_bytes": 16777216, "max_invocations": count, "max_output_bytes": 8388608,
          "max_stdin_bytes": 1048576, "max_total_cpu_seconds": cpu_total,
          "max_total_wall_seconds": wall_total, "max_wall_seconds": WALL},
       "program_budget": {"program_id": "rational-initializer-prospective-20261203-v1",
          "ledger_dir": str((LEDGER_ROOT / "rational-initializer-prospective-20261203-v1").resolve()),
          "max_lifetime_invocations": count, "max_lifetime_cpu_seconds": cpu_total + 10,
          "max_lifetime_wall_seconds": wall_total + 30},
       "command": {"executable": sys.executable, "sha256": sha(sys.executable),
          "version": f"CPython {platform.python_version()}",
          "args": [str((ROOT / "source/bounded_dispatch.py").resolve())],
          "environment": {"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C",
             "OMP_NUM_THREADS":"1", "OPENBLAS_NUM_THREADS":"1", "MKL_NUM_THREADS":"1",
             "PYTHONDONTWRITEBYTECODE":"1", "PYTHONHASHSEED":"0"},
          "runtime_files": [{"path":str(p.resolve()),"sha256":sha(p)} for p in
              (ROOT / "source/bounded_dispatch.py", ROOT / "source/assessor.py", BIN)]},
       "artifacts": [], "phase_plan": [], "runs": []}
    artifacts = [artifact("frozen-study-plan", plan_path, "study-protocol"),
        artifact("pre-target-pin-record", ROOT / "plan/pre-target-pin-record.json", "source"),
        artifact("synthetic-launcher", launcher, "source"), artifact("synthetic-budget-lock", budget_lock, "source"),
        artifact("synthetic-qualification", fixture, "preflight-input"),
        artifact("synthetic-qualification-output", ROOT / "rehearsal/launcher-run.json", "preflight-output"),
        artifact("source-adapter", ROOT / "source/search_adapter.cpp", "source"),
        artifact("source-dispatch", ROOT / "source/bounded_dispatch.py", "source"),
        artifact("source-assessor", ROOT / "source/assessor.py", "assessor"),
        artifact("source-generator", ROOT / "source/generate_inputs.py", "source"),
        artifact("protocol-builder", ROOT / "source/freeze_protocol.py", "source")]
    for task in ("A", "B"):
        for split in ("training", "heldout"):
            artifact_id = f"training-{task}" if split == "training" else f"assessment-{task}"
            artifacts.append(artifact(artifact_id, ROOT / f"inputs/task-{task}-{split}.csv",
                                      "training" if split == "training" else "assessment"))
    runs, campaign = [], []
    for entry in order:
        task, seed, arm, run_id = entry["task"], entry["seed"], entry["arm"], entry["run_id"]
        cfg_path = ROOT / "plan/run-configs" / f"{run_id}.json"
        write_json(cfg_path, {"binary": str(BIN.resolve()), "arm": arm, "seed": seed,
            "training_csv": str((ROOT / f"inputs/task-{task}-training.csv").resolve()),
            "initializer_work": WORK, "max_evaluations": EVALUATIONS,
            "max_loss_attempts": LOSS_ATTEMPTS})
        aid = f"config-{task}-{seed}-{arm}"
        artifacts.append(artifact(aid, cfg_path, "run-config"))
        runs.append({"run_id":run_id,"phase_id":"campaign","stdin_artifact":aid,"args":["search"],
                     "max_cpu_seconds":CPU,"max_wall_seconds":WALL})
        campaign.append(run_id)
    verify_cfg = ROOT / "plan/verify-config.json"
    write_json(verify_cfg,{"package":str((ROOT/"frozen").resolve()),"run_ids":campaign})
    artifacts.append(artifact("verify-config",verify_cfg,"run-config"))
    runs.append({"run_id":"verification","phase_id":"verification","stdin_artifact":"verify-config",
                 "args":["verify"],"max_cpu_seconds":CPU,"max_wall_seconds":WALL})
    for task in ("A", "B"):
        ids = [e["run_id"] for e in order if e["task"] == task]
        cfg = {"package":str((ROOT / "frozen").resolve()),
               "training_csv":str((ROOT / f"inputs/task-{task}-training.csv").resolve()),"run_ids":ids}
        runs.append({"run_id":f"score-task-{task}","phase_id":"scoring",
          "stdin_artifact":f"assessment-{task}","args":["score",task,json.dumps(cfg,sort_keys=True,separators=(",",":"))],
          "max_cpu_seconds":CPU,"max_wall_seconds":WALL})
    agg_cfg=ROOT/"plan/aggregate-config.json"
    write_json(agg_cfg,{"package":str((ROOT/"frozen").resolve()),"score_a_run_id":"score-task-A",
                        "score_b_run_id":"score-task-B","seeds":SEEDS})
    artifacts.append(artifact("aggregate-config",agg_cfg,"run-config"))
    runs.append({"run_id":"aggregation","phase_id":"aggregation","stdin_artifact":"aggregate-config",
                 "args":["aggregate"],"max_cpu_seconds":CPU,"max_wall_seconds":WALL})
    recovery_cfg=ROOT/"plan/recovery-config.json"
    write_json(recovery_cfg,{"package":str((ROOT/"frozen").resolve()),"aggregate_run_id":"aggregation"})
    artifacts.append(artifact("recovery-config",recovery_cfg,"run-config"))
    runs.append({"run_id":"recovery","phase_id":"recovery","stdin_artifact":"recovery-config",
                 "args":["recovery"],"max_cpu_seconds":CPU,"max_wall_seconds":WALL})
    program["artifacts"]=artifacts
    program["runs"]=runs
    program["phase_plan"]=[{"phase_id":phase,"run_ids":ids} for phase,ids in (
        ("preflight",[]),("campaign",campaign),("verification",["verification"]),
        ("scoring",["score-task-A","score-task-B"]),("aggregation",["aggregation"]),
        ("recovery",["recovery"]))]
    write_json(ROOT/"plan/bounded-program.json",program)
    freeze_record={"frozen_at_utc":plan["protocol_frozen_at_utc"],"base_sha":BASE,
       "target_launches_authorized":16,"target_execution_started":False,
       "plan_sha256":sha(plan_path),"bounded_program_sha256":sha(ROOT/"plan/bounded-program.json"),
       "target_data_hashes":data_hashes,"run_order_count":len(order),"all_settings_frozen":True}
    write_json(ROOT/"plan/freeze-record.json",freeze_record)
    print(json.dumps({"status":"protocol_prepared","plan_sha256":freeze_record["plan_sha256"],
       "bounded_program_sha256":freeze_record["bounded_program_sha256"],"target_search_launches":len(campaign),
       "run_order":order,"data_hashes":data_hashes},sort_keys=True,indent=2))

if __name__ == "__main__": main()
