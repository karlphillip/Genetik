#!/usr/bin/env python3
"""Generate the fixed prospective study inputs and bounded-program protocol."""
import hashlib, json, math, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
STUDY = pathlib.Path(__file__).resolve().parent
ADAPTER = STUDY / "adapter"
BIN = ROOT / "out/prospective-rank-fallback/genetik-rank-fallback"
PYTHON = pathlib.Path(sys.executable).resolve()
PROGRAM_ID = "rank-aware-lm-fallback-prospective-20261128"
PACKAGE = ROOT / "out/frozen/rank-aware-lm-fallback-prospective-20261128"
PROGRAM_LEDGER = pathlib.Path.home() / ".local/state/genetik/research-process-ledgers" / PROGRAM_ID
SEEDS = list(range(92001, 92008))
METHODS = ("ordinary_lm", "ordinary_lm_rank_fallback")

def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def dump(path, value):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
def fnum(x): return format(x, ".17g")

def main():
    data = STUDY / "inputs"
    data.mkdir(exist_ok=True)
    tasks = {
        "affine": lambda x: 1.5*x - 0.75,
        "quadratic": lambda x: 0.5*x*x + 1.25*x - 0.75,
    }
    controls, artifacts, manifest_runs, run_matrix, run_order = [], [], [], [], []
    for control, fn in tasks.items():
        train = data / f"{control}-training.csv"
        hold = data / f"{control}-heldout.csv"
        with train.open("w") as out:
            out.write("x,y\n")
            for x in (-2, -1, 0, 1, 2): out.write(f"{x},{fnum(fn(x))}\n")
        with hold.open("w") as out:
            out.write("x,y\n")
            for k in range(-15, 16, 2):
                x = k / 8
                out.write(f"{fnum(x)},{fnum(fn(x))}\n")
        train_id, hold_id = f"{control}-training-v1", f"{control}-heldout-v1"
        th, hh = sha(train), sha(hold)
        controls.append({"id": control, "training_artifact": train_id, "training_sha256": th,
                         "assessment_artifact": hold_id, "assessment_sha256": hh})
        artifacts.extend([
            {"id": train_id, "path": str(train.resolve()), "sha256": th, "role": "training", "control_id": control},
            {"id": hold_id, "path": str(hold.resolve()), "sha256": hh, "role": "assessment", "control_id": control},
        ])
        for seed in SEEDS:
            method_order = METHODS if (seed - SEEDS[0]) % 2 == 0 else tuple(reversed(METHODS))
            for method in method_order:
                run_id = f"{control}-{seed}-{method}"
                manifest_path = STUDY / "manifests" / f"{run_id}.json"
                run = {"run_id": run_id, "control_id": control, "method": method, "seed": seed,
                       "training_artifact": train_id, "training_data_path": str(train.resolve()),
                       "training_data_sha256": th}
                dump(manifest_path, {"controls": [], "runs": [run]})
                mh = sha(manifest_path)
                artifacts.append({"id": f"manifest-{run_id}", "path": str(manifest_path.resolve()),
                                  "sha256": mh, "role": "run-manifest"})
                manifest_runs.append({"run": run, "manifest_artifact": f"manifest-{run_id}"})
                run_matrix.append({"run_id": run_id, "control_id": control, "method": method,
                                   "seed": seed, "training_artifact": train_id,
                                   "assessment_artifact": hold_id})
                run_order.append({"run_id": run_id, "control_id": control, "seed": seed,
                                  "method": method, "pair_order": 1 if method == method_order[0] else 2})

    verifier_manifest = STUDY / "manifests" / "verifier.json"
    dump(verifier_manifest, {"controls": [], "runs": [item["run"] for item in manifest_runs]})
    scorer_manifest = STUDY / "manifests" / "scorer.json"
    dump(scorer_manifest, {"controls": [{"id": c["id"], "assessment": {
        "id": c["assessment_artifact"], "sha256": c["assessment_sha256"],
        "path": str((data / f"{c['id']}-heldout.csv").resolve())}} for c in controls],
        "runs": [item["run"] for item in manifest_runs]})
    aggregator_manifest = STUDY / "manifests" / "aggregator.json"
    dump(aggregator_manifest, {"runs": [item["run"] for item in manifest_runs]})
    for name, path in (("verifier-manifest", verifier_manifest), ("scorer-manifest", scorer_manifest),
                       ("aggregator-manifest", aggregator_manifest)):
        artifacts.append({"id": name, "path": str(path.resolve()), "sha256": sha(path), "role": "run-manifest"})

    # Two independent disposable synthetic controls for the exact 28-run matrix.
    synthetic_controls = []
    for control, fn, assessment_xs in (("affine", lambda x: x, (-2, 0, 2)),
                                       ("quadratic", lambda x: x*x, (-3, -1, 2))):
        synthetic_controls.append({"id": control,
            "training": {"id": f"synthetic-{control}-training",
                         "synthetic_rows": [{"x": x, "expected": fn(x)} for x in (-2, -1, 0, 1, 2)]},
            "assessment": {"id": f"synthetic-{control}-assessment",
                           "synthetic_rows": [{"x": x, "expected": fn(x)} for x in assessment_xs]}})
    preflight_id = "rank-fallback-prospective-synthetic-20261128"
    spec = {"schema": 1, "preflight_id": preflight_id,
            "expected_run_count": len(run_matrix),
            "controls": [{"id": c["id"],
                "protocol_training_artifact": c["training_artifact"],
                "protocol_training_sha256": c["training_sha256"],
                "protocol_assessment_artifact": c["assessment_artifact"],
                "protocol_assessment_sha256": c["assessment_sha256"],
                **{role: entry for role, entry in zip(("training", "assessment"),
                    [next(x["training"] for x in synthetic_controls if x["id"] == c["id"]),
                     next(x["assessment"] for x in synthetic_controls if x["id"] == c["id"])])}}
                for c in controls],
            "runs": run_matrix,
            "pipeline_descriptor_sha256": None,
            "limits": {"wall_seconds": 120, "cpu_seconds": 120,
                       "address_space_bytes": 536870912, "output_bytes": 8388608}}
    spec_path = STUDY / "preflight" / "spec.json"
    dump(spec_path, spec)
    artifacts.append({"id": "synthetic-preflight-spec", "path": str(spec_path.resolve()),
                      "sha256": sha(spec_path), "role": "preflight-spec"})

    # Pin the resolved Python runtime, both stage modules, and the exact benchmark.
    ldd = os.popen(f"ldd '{PYTHON}'").read()
    runtime_files = []
    for line in ldd.splitlines():
        import re
        m = re.search(r"=> (/(?:[^ ]+))", line)
        if m and pathlib.Path(m.group(1)).is_file(): runtime_files.append(pathlib.Path(m.group(1)).resolve())
        elif line.strip().startswith("/"):
            p = pathlib.Path(line.strip().split()[0])
            if p.is_file(): runtime_files.append(p.resolve())
    runtime_files = list(dict.fromkeys(runtime_files))
    code = {"python-runtime": (PYTHON, "pipeline-executable"),
            "bounded-stage": (ADAPTER / "bounded_stage.py", "pipeline-dependency"),
            "pipeline-helper": (ADAPTER / "pipeline_stage.py", "pipeline-dependency"),
            "benchmark-executable": (BIN, "pipeline-dependency")}
    for i, path in enumerate(runtime_files): code[f"runtime-{i}"] = (path, "pipeline-dependency")
    for aid, (path, role) in code.items():
        artifacts.append({"id": aid, "path": str(path.resolve()), "sha256": sha(path), "role": role})

    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "TZ": "UTC",
           "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1",
           "GENETIK_RANK_FALLBACK_BENCHMARK": str(BIN.resolve())}
    stage_dep_ids = ["bounded-stage", "pipeline-helper", "benchmark-executable"]
    stages = {
        "runner": {"executable_artifact": "python-runtime", "entrypoint_artifact": "bounded-stage",
                   "argv": [str(PYTHON), str((ADAPTER/"bounded_stage.py").resolve()), "runner", "--manifest", "{run_manifest}", "--output", "{candidate_outputs}"],
                   "environment": env, "version": "3.12.3", "runtime_identity": "CPython 3.12.3; Genetik rank-fallback prospective adapter v1",
                   "dependencies": stage_dep_ids, "input_roles": ["run_manifest"], "output_roles": ["candidate_outputs"]},
        "verifier": {"executable_artifact": "python-runtime", "entrypoint_artifact": "bounded-stage",
                   "argv": [str(PYTHON), str((ADAPTER/"bounded_stage.py").resolve()), "verifier", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--output", "{verified_receipts}"],
                   "environment": env, "version": "3.12.3", "runtime_identity": "CPython 3.12.3; Genetik rank-fallback prospective adapter v1",
                   "dependencies": ["bounded-stage", "pipeline-helper"], "input_roles": ["run_manifest", "candidate_outputs"], "output_roles": ["verified_receipts"]},
        "scorer": {"executable_artifact": "python-runtime", "entrypoint_artifact": "bounded-stage",
                   "argv": [str(PYTHON), str((ADAPTER/"bounded_stage.py").resolve()), "scorer", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--verified-output", "{verified_receipts}", "--output", "{scores_output}"],
                   "environment": env, "version": "3.12.3", "runtime_identity": "CPython 3.12.3; Genetik rank-fallback prospective adapter v1",
                   "dependencies": ["bounded-stage", "pipeline-helper"], "input_roles": ["run_manifest", "candidate_outputs", "verified_receipts"], "output_roles": ["scores_output"]},
        "aggregator": {"executable_artifact": "python-runtime", "entrypoint_artifact": "bounded-stage",
                   "argv": [str(PYTHON), str((ADAPTER/"bounded_stage.py").resolve()), "aggregator", "--manifest", "{run_manifest}", "--scores-input", "{scores_input}", "--output", "{report_output}"],
                   "environment": env, "version": "3.12.3", "runtime_identity": "CPython 3.12.3; Genetik rank-fallback prospective adapter v1",
                   "dependencies": ["bounded-stage", "pipeline-helper"], "input_roles": ["run_manifest", "scores_input"], "output_roles": ["report_output"]},
    }
    # Correct the synthetic spec with the exact pinned descriptor digest once known.
    sys.path.insert(0, str(ROOT))
    from scripts.research_pipeline import descriptor_digest
    descriptor = {"schema": 1, "stages": stages}
    descriptor["sha256"] = descriptor_digest(descriptor)
    spec["pipeline_descriptor_sha256"] = descriptor["sha256"]
    dump(spec_path, spec)
    for item in artifacts:
        if item["id"] == "synthetic-preflight-spec": item["sha256"] = sha(spec_path)

    # Campaign sequence: task/seed order, alternating first arm within each task.
    all_ids = [row["run"]["run_id"] for row in manifest_runs]
    pre = ["preflight-runner", "preflight-verifier", "preflight-scorer", "preflight-aggregator"]
    runs = []
    def add(run_id, phase_id, stage, bindings, cpu=120, wall=120):
        runs.append({"run_id": run_id, "phase_id": phase_id, "stage_id": stage,
                     "stdin_artifact": None, "slot_bindings": bindings,
                     "max_cpu_seconds": cpu, "max_wall_seconds": wall})
    add(pre[0], "preflight", "runner", {"run_manifest": {"kind":"controller_file","path":"preflight/runner.json"}})
    add(pre[1], "preflight", "verifier", {"run_manifest": {"kind":"controller_file","path":"preflight/runner.json"},
        "candidate_outputs": {"kind":"run_output","run_id":pre[0],"slot":"candidate_outputs"}}, 20, 30)
    add(pre[2], "preflight", "scorer", {"run_manifest": {"kind":"controller_file","path":"preflight/scorer.json"},
        "candidate_outputs": {"kind":"run_output","run_id":pre[0],"slot":"candidate_outputs"},
        "verified_receipts": {"kind":"run_output","run_id":pre[1],"slot":"verified_receipts"}}, 20, 30)
    add(pre[3], "preflight", "aggregator", {"run_manifest": {"kind":"controller_file","path":"preflight/aggregator.json"},
        "scores_input": {"kind":"run_output","run_id":pre[2],"slot":"scores_output"}}, 20, 30)
    campaign_ids=[]
    for item in manifest_runs:
        run=item["run"]; run_id=run["run_id"]; campaign_id="campaign-"+run_id; campaign_ids.append(campaign_id)
        add(campaign_id,"campaign","runner",{"run_manifest":{"kind":"artifact","artifact_id":item["manifest_artifact"]}})
    add("final-verifier","verification","verifier",{"run_manifest":{"kind":"artifact","artifact_id":"verifier-manifest"},
        "candidate_outputs":[{"kind":"run_output","run_id":rid,"slot":"candidate_outputs"} for rid in campaign_ids]}, 120, 120)
    add("final-scorer","scoring","scorer",{"run_manifest":{"kind":"artifact","artifact_id":"scorer-manifest"},
        "candidate_outputs":[{"kind":"run_output","run_id":rid,"slot":"candidate_outputs"} for rid in campaign_ids],
        "verified_receipts":{"kind":"run_output","run_id":"final-verifier","slot":"verified_receipts"}},120,120)
    add("final-aggregator","aggregation","aggregator",{"run_manifest":{"kind":"artifact","artifact_id":"aggregator-manifest"},
        "scores_input":{"kind":"run_output","run_id":"final-scorer","slot":"scores_output"}},20,30)
    phase_plan=[{"phase_id":"preflight","run_ids":pre},
        {"phase_id":"campaign","run_ids":campaign_ids},
        {"phase_id":"verification","run_ids":["final-verifier"]},
        {"phase_id":"scoring","run_ids":["final-scorer"]},
        {"phase_id":"aggregation","run_ids":["final-aggregator"]},
        {"phase_id":"recovery","run_ids":[]}]
    spec_artifact=next(a for a in artifacts if a["id"]=="synthetic-preflight-spec")
    expected_bindings=[{k:r[k] for k in ("run_id","control_id","method","seed")} for r in run_matrix]
    qualification={"stage_run_ids":{"runner":pre[0],"verifier":pre[1],"scorer":pre[2],"aggregator":pre[3]},
        "expected_score_run_ids":[r["run_id"] for r in run_matrix],"expected_control_count":2,
        "expected_score_bindings":expected_bindings,"spec_artifact_id":"synthetic-preflight-spec"}
    total=35
    protocol={"schema":1,"kind":"bounded_program","protocol_id":"rank-aware-lm-fallback-prospective-v1",
        "source_commit":os.popen("git rev-parse HEAD").read().strip(),"execution_program_dir":str(PACKAGE.resolve()),
        "program_budget":{"program_id":PROGRAM_ID,"ledger_dir":str(PROGRAM_LEDGER.resolve()),
            "max_lifetime_invocations":total,"max_lifetime_cpu_seconds":4500,"max_lifetime_wall_seconds":4500},
        "limits":{"max_invocations":total,"max_cpu_seconds":120,"max_wall_seconds":120,
            "max_total_cpu_seconds":4305,"max_total_wall_seconds":4305,"max_address_space_bytes":536870912,
            "max_stdin_bytes":1048576,"max_output_bytes":8388608,"max_file_bytes":16777216},
        "artifacts":artifacts,"pipeline_descriptor":descriptor,"preflight_qualification":qualification,
        "runs":runs,"phase_plan":phase_plan,
        "controls":controls,"run_matrix":run_matrix,
        "frozen_artifacts":artifacts,
        "study_plan":{"target_searches":28,"historical_pre_admission_searches":1,
            "historical_record":"research/rank_aware_lm_fallback_20261128/admission-v3/target-run-status.json",
            "alternating_arm_order":run_order,"recovery_threshold_heldout_mse":1e-12}}
    dump(STUDY/"protocol-source.json",protocol)
    dump(STUDY/"predeclared-order.json",{"base_sha":os.popen("git rev-parse HEAD").read().strip(),
        "source_commit":protocol["source_commit"],"tasks":{"affine":"1.5*x - 0.75","quadratic":"0.5*x^2 + 1.25*x - 0.75"},
        "training_x":[-2,-1,0,1,2],"heldout_x":[k/8 for k in range(-15,16,2)],
        "seeds":SEEDS,"order":run_order,"grammar":{"operators":["Add","Multiply"],"initial_depth":2,"mutation_depth":2},
        "candidate_limit":50,"fit":{"method":"LM","bounds":[-8,8],"max_loss_attempts":512,
            "max_iterations":64,"max_objective_evaluations":128,"max_jacobian_evaluations":128,
            "max_mathematical_operations":1000000,"rank_tolerance":1e-10},
        "process":{"per_run_cpu_seconds":120,"per_run_wall_seconds":120,"address_space_bytes":536870912,
            "planned_invocations":35,"planned_cpu_and_wall_seconds_including_supervisor":4305},
        "recovery_threshold_heldout_mse":1e-12})
    print(json.dumps({"protocol":str(STUDY/"protocol-source.json"),"run_count":len(runs),
        "campaign_runs":len(campaign_ids),"planned_seconds":4305,"artifact_count":len(artifacts),
        "descriptor_sha256":descriptor["sha256"],"binary_sha256":sha(BIN)},sort_keys=True))
if __name__=="__main__": main()
