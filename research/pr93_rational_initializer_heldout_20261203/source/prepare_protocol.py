#!/usr/bin/env python3
"""Build immutable bounded-program specs for qualification and target runs."""
import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

BASE = "819977365d3144e45dfba835247efb87f8e88d73"
BASELINE = "ef0fe80e51330104c2ddcf710e66340f152bd2fa"
CANDIDATE = "819977365d3144e45dfba835247efb87f8e88d73"
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]
LEDGER_ROOT = Path.home() / ".local/state/genetik/research-process-ledgers"
LIMITS = {"max_address_space_bytes": 536870912, "max_cpu_seconds": 30,
          "max_file_bytes": 16777216, "max_invocations": 0,
          "max_output_bytes": 8388608, "max_stdin_bytes": 1048576,
          "max_total_cpu_seconds": 0, "max_total_wall_seconds": 0,
          "max_wall_seconds": 60}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def artifact(artifact_id, path, role):
    return {"id": artifact_id, "path": str(Path(path).resolve()), "role": role, "sha256": sha(path)}


def command_identity():
    dispatch = ROOT / "source/bounded_dispatch.py"
    assessor = ROOT / "source/assessor.py"
    binaries = [ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-baseline",
                ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-candidate"]
    return {"executable": sys.executable, "sha256": sha(sys.executable),
            "version": f"CPython {platform.python_version()}",
            "args": [str(dispatch.resolve())],
            "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                            "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1",
                            "PYTHONHASHSEED": "0"},
            "runtime_files": [{"path": str(path.resolve()), "sha256": sha(path)}
                              for path in [dispatch, assessor, *binaries]]}


def common(source_commit):
    return {"schema": 1, "kind": "bounded_program", "source_commit": source_commit,
            "limits": dict(LIMITS), "command": command_identity(), "artifacts": [],
            "phase_plan": [], "runs": []}


def finish_protocol(protocol, program_id, run_count, cpu, wall):
    protocol["limits"].update({"max_invocations": run_count,
                               "max_total_cpu_seconds": cpu,
                               "max_total_wall_seconds": wall})
    protocol["program_budget"] = {
        "program_id": program_id,
        "ledger_dir": str((LEDGER_ROOT / program_id).resolve()),
        "max_lifetime_invocations": run_count,
        "max_lifetime_cpu_seconds": cpu + 10,
        "max_lifetime_wall_seconds": wall + 30}


def make_qualification():
    out = ROOT / "rehearsal/qualification-v2"
    out.mkdir(parents=True, exist_ok=True)
    train = ROOT / "rehearsal/synthetic-training.csv"
    heldout = ROOT / "rehearsal/synthetic-heldout.csv"
    baseline_bin = ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-baseline"
    candidate_bin = ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-candidate"
    cfg_path = out / "preflight-config.json"
    write_json(cfg_path, {"baseline_binary": str(baseline_bin.resolve()),
                          "candidate_binary": str(candidate_bin.resolve()), "seed": 91501,
                          "training_csv": str(train.resolve()), "initializer_work": 300,
                          "max_evaluations": 120, "max_loss_attempts": 3000})
    score_cfg = {"package": str((out / "frozen").resolve()),
                 "preflight_run_id": "qualification-search",
                 "training_csv": str(train.resolve()), "heldout_csv": str(heldout.resolve())}
    protocol = common(BASE)
    protocol.update({"protocol_id": "pr93-initializer-qualification-v2",
                     "artifacts": [artifact("qual-search-config", cfg_path, "preflight-input"),
                                   artifact("synthetic-training", train, "preflight-input"),
                                   artifact("synthetic-heldout", heldout, "preflight-input"),
                                   artifact("source-adapter", ROOT / "source/search_adapter.cpp", "source"),
                                   artifact("source-dispatch", ROOT / "source/bounded_dispatch.py", "source"),
                                   artifact("source-assessor", ROOT / "source/assessor.py", "assessor")]})
    protocol["runs"] = [
        {"run_id": "qualification-search", "phase_id": "preflight",
         "stdin_artifact": "qual-search-config", "args": ["preflight"],
         "max_cpu_seconds": 30, "max_wall_seconds": 60},
        {"run_id": "qualification-scorer", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["preflight_score", json.dumps(score_cfg, sort_keys=True, separators=(",", ":"))],
         "max_cpu_seconds": 30, "max_wall_seconds": 60},
    ]
    protocol["phase_plan"] = [{"phase_id": phase, "run_ids": ids} for phase, ids in (
        ("preflight", ["qualification-search", "qualification-scorer"]), ("campaign", []),
        ("verification", []), ("scoring", []), ("aggregation", []), ("recovery", []))]
    finish_protocol(protocol, "pr93-initializer-qualification-20261203-v2", 2, 66, 126)
    write_json(out / "bounded-program.json", protocol)


def make_study():
    qdir = ROOT / "rehearsal/qualification-v2/frozen"
    qscore_path = qdir / "runs/qualification-scorer/stdout.bin"
    qsearch_path = qdir / "runs/qualification-search/stdout.bin"
    qverify_path = ROOT / "rehearsal/qualification-v2/verification.json"
    if not qscore_path.is_file() or not qsearch_path.is_file():
        raise SystemExit("qualification receipts are incomplete; target protocol not prepared")
    if not qverify_path.is_file() or json.loads(qverify_path.read_text()).get("status") != "valid":
        raise SystemExit("qualification package verification is missing or invalid; target protocol not prepared")
    qscore = json.loads(qscore_path.read_bytes())
    qsearch = json.loads(qsearch_path.read_bytes())
    if qsearch.get("status") != "passed" or qscore.get("status") != "passed":
        raise SystemExit("synthetic bounded qualification did not pass; target protocol not prepared")

    seeds = {"A": [202612031, 202612032, 202612033, 202612034],
             "B": [202612041, 202612042, 202612043, 202612044]}
    order = []
    for task in ("A", "B"):
        for index, seed in enumerate(seeds[task]):
            arms = ["baseline", "candidate"] if index % 2 == 0 else ["candidate", "baseline"]
            for arm in arms:
                order.append({"task": task, "seed": seed, "arm": arm,
                              "run_id": f"task-{task}-{seed}-{arm}"})
    source_hashes = {name: sha(ROOT / "source" / name) for name in (
        "generate_inputs.py", "assessor.py", "bounded_dispatch.py", "search_adapter.cpp")}
    data_hashes = {path.name: sha(path) for path in sorted((ROOT / "inputs").glob("*.csv"))}
    study = {
        "study": "Prospective fixed-budget held-out assessment of PR #93 rational ResourceLimit initialization",
        "fresh_origin_main_sha": BASE, "baseline_sha": BASELINE, "candidate_sha": CANDIDATE,
        "comparison": "same public symbolicRegression entry point, same rationalInitialExpressionProvider, one reserved initializer slot in both arms",
        "qualification": {"status": "passed", "protocol_sha256": sha(qdir / "program.json"),
                          "search_output_sha256": sha(qsearch_path), "scorer_output_sha256": sha(qscore_path),
                          "search_receipt_sha256": sha(qdir / "runs/qualification-search/receipt.json"),
                          "scorer_receipt_sha256": sha(qdir / "runs/qualification-scorer/receipt.json"),
                          "verification_sha256": sha(qverify_path),
                          "baseline_initializer": qsearch["runs"]["baseline"]["initializer_status"],
                          "candidate_initializer": qsearch["runs"]["candidate"]["initializer_status"],
                          "initializer_work_units": qsearch["runs"]["baseline"]["initializer_work_units"],
                          "candidate_offered_and_admitted": qsearch["runs"]["candidate"]["admitted"],
                          "synthetic_score_check": qscore["scores"]},
        "tasks": {"A": "noiseless pole-free rational function, nonconstant denominator, x in [-1,1]",
                  "B": "noiseless sum of a rational function and a sinusoidal term, x in [-1,1]"},
        "inputs": {"training_rows_per_task": 31, "heldout_rows_per_task": 32,
                   "training_grid": "x_i=-1+2*i/30 for i=0..30",
                   "heldout_grid": "x_j=-1+2*(j+0.5)/32 for j=0..31; disjoint from training",
                   "generation": "deterministic binary64 formula evaluation; csv fields formatted with .17g",
                   "sha256": data_hashes, "generator_sha256": source_hashes["generate_inputs.py"]},
        "seeds": seeds, "run_order": order,
        "grammar": {"operators": ["+", "-", "*", "/", "sin"], "continuous_literals": [-8, 8],
                    "expression_limits": {"nodes": 31, "depth": 8, "absolute_constant": 8, "other_limit": 1024},
                    "ordinary_initialization": "enabled as the default non-reserved population slots"},
        "initializer": {"provider": "rationalInitialExpressionProvider", "reserved_slots": 1,
                        "maximum_work_units": 300, "numerator_degree_ceiling": 1,
                        "denominator_degree_ceiling": 1, "maximum_parameters": 5,
                        "maximum_absolute_coefficient": 8, "refine_with_lm": False,
                        "arithmetic_and_linear_algebra_allowances": 300},
        "search": {"population": 24, "elites": 2, "maximum_candidate_evaluations": 120,
                   "maximum_training_loss_attempts": 3000, "maximum_generation_attempts": 20,
                   "same_ordinary_LM_fitting_settings": {"coefficient_bounds": [-8, 8],
                       "initial_step": 1, "minimum_step": 1e-6, "max_loss_attempts": 64,
                       "max_sweeps": 16, "max_proposals": 1024,
                       "LM_iterations": 64, "LM_objective_evaluations": 64,
                       "LM_jacobians": 64, "LM_mathematical_operations": 1000000,
                       "loss_tolerance": 1e-24}},
        "resource_allowance_per_invocation": {"cpu_seconds": 30, "wall_seconds": 60,
                                               "supervisor_cpu_seconds": 3,
                                               "environment": "one CPU; OMP/BLAS/MKL threads fixed at one"},
        "scoring": {"metric": "held-out RMSE divided by max(1, training-target RMS)",
                    "recovery_threshold": "normalized held-out RMSE <= 1e-6",
                    "paired_tie_tolerance": "absolute normalized-RMSE difference <= 1e-12",
                    "whole_domain": "check original source divisors on closed [-1,1]; certify via conservative interval bounds where possible and otherwise report sampled invalidity or uncertainty",
                    "no_refit": True},
        "source_hashes": {**source_hashes,
                           "prepare_protocol.py": sha(ROOT / "source/prepare_protocol.py"),
                           "BUILD-RECIPE.md": sha(ROOT / "BUILD-RECIPE.md")},
        "binary_sha256": {"baseline": sha(ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-baseline"),
                          "candidate": sha(ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203/genetik-candidate")},
        "build": {"compiler": "g++ 13.3.0", "flags": "-std=c++20 -O0 -pthread",
                  "baseline_header_revision": BASELINE, "candidate_header_revision": CANDIDATE}
    }
    study_path = ROOT / "plan/frozen-study-plan.json"
    write_json(study_path, study)

    protocol = common(BASE)
    artifacts = [artifact("frozen-study-plan", study_path, "study-protocol"),
                 artifact("source-adapter", ROOT / "source/search_adapter.cpp", "source"),
                 artifact("source-dispatch", ROOT / "source/bounded_dispatch.py", "source"),
                 artifact("source-assessor", ROOT / "source/assessor.py", "assessor"),
                 artifact("source-generator", ROOT / "source/generate_inputs.py", "source"),
                 artifact("source-protocol-builder", ROOT / "source/prepare_protocol.py", "source"),
                 artifact("build-recipe", ROOT / "BUILD-RECIPE.md", "source")]
    def add_artifact(aid, path, role):
        artifacts.append(artifact(aid, path, role))
    run_specs = []
    campaign_ids = []
    for entry in order:
        task, seed, arm, run_id = entry["task"], entry["seed"], entry["arm"], entry["run_id"]
        binary = ROOT.parents[1] / "out/pr93-rational-initializer-benchmark-20261203" / f"genetik-{arm}"
        training = ROOT / f"inputs/task-{task}-training.csv"
        aid = f"config-{task}-{seed}-{arm}"
        cfg_path = ROOT / "plan/run-configs" / f"{run_id}.json"
        write_json(cfg_path, {"binary": str(binary.resolve()), "arm": arm, "seed": seed,
                              "training_csv": str(training.resolve()), "initializer_work": 300,
                              "max_evaluations": 120, "max_loss_attempts": 3000})
        add_artifact(aid, cfg_path, "run-config")
        run_specs.append({"run_id": run_id, "phase_id": "campaign", "stdin_artifact": aid,
                          "args": ["search"], "max_cpu_seconds": 30, "max_wall_seconds": 60})
        campaign_ids.append(run_id)
    for task in ("A", "B"):
        add_artifact(f"training-{task}", ROOT / f"inputs/task-{task}-training.csv", "training")
        add_artifact(f"assessment-{task}", ROOT / f"inputs/task-{task}-heldout.csv", "assessment")
    verify_config = ROOT / "plan/verify-config.json"
    write_json(verify_config, {"package": str((ROOT / "frozen").resolve()), "run_ids": campaign_ids})
    add_artifact("verify-config", verify_config, "run-config")
    run_specs.append({"run_id": "verification", "phase_id": "verification",
                      "stdin_artifact": "verify-config", "args": ["verify"],
                      "max_cpu_seconds": 30, "max_wall_seconds": 60})
    score_ids = {}
    for task in ("A", "B"):
        score_id = f"score-task-{task}"
        score_ids[task] = score_id
        train = ROOT / f"inputs/task-{task}-training.csv"
        ids = [row["run_id"] for row in order if row["task"] == task]
        cfg = {"package": str((ROOT / "frozen").resolve()), "training_csv": str(train.resolve()),
               "run_ids": ids}
        run_specs.append({"run_id": score_id, "phase_id": "scoring",
                          "stdin_artifact": f"assessment-{task}",
                          "args": ["score", task, json.dumps(cfg, sort_keys=True, separators=(",", ":"))],
                          "max_cpu_seconds": 30, "max_wall_seconds": 60})
    aggregate_config = ROOT / "plan/aggregate-config.json"
    write_json(aggregate_config, {"package": str((ROOT / "frozen").resolve()),
                                  "score_a_run_id": score_ids["A"], "score_b_run_id": score_ids["B"],
                                  "seeds": seeds})
    add_artifact("aggregate-config", aggregate_config, "run-config")
    run_specs.append({"run_id": "aggregation", "phase_id": "aggregation",
                      "stdin_artifact": "aggregate-config", "args": ["aggregate"],
                      "max_cpu_seconds": 30, "max_wall_seconds": 60})
    recovery_config = ROOT / "plan/recovery-config.json"
    write_json(recovery_config, {"package": str((ROOT / "frozen").resolve()), "aggregate_run_id": "aggregation"})
    add_artifact("recovery-config", recovery_config, "run-config")
    run_specs.append({"run_id": "recovery", "phase_id": "recovery",
                      "stdin_artifact": "recovery-config", "args": ["recovery"],
                      "max_cpu_seconds": 30, "max_wall_seconds": 60})
    protocol.update({"protocol_id": "pr93-rational-initializer-heldout-v1",
                     "artifacts": artifacts, "runs": run_specs,
                     "phase_plan": [{"phase_id": phase, "run_ids": ids} for phase, ids in (
                         ("preflight", []), ("campaign", campaign_ids),
                         ("verification", ["verification"]),
                         ("scoring", [score_ids["A"], score_ids["B"]]),
                         ("aggregation", ["aggregation"]), ("recovery", ["recovery"]))]})
    n = len(run_specs)
    planned_cpu, planned_wall = 33 * n, 63 * n
    finish_protocol(protocol, "pr93-rational-initializer-heldout-20261203-v1", n,
                    planned_cpu, planned_wall)
    write_json(ROOT / "plan/bounded-program.json", protocol)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["qualification", "study"])
    args = parser.parse_args()
    if args.mode == "qualification": make_qualification()
    else: make_study()


if __name__ == "__main__": main()
