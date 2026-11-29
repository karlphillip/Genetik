#!/usr/bin/env python3
"""Write the immutable D7 sine fallback protocol artifacts and manifests."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = "62de223c5366c9070454f774e31ba8b60020cd66"
STUDY = HERE / "package-inputs"
STUDY.mkdir(parents=True, exist_ok=True)

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")
def csv_rows(path, formula):
    with Path(path).open("w", encoding="utf-8") as out:
        out.write("x0,y\n")
        for x in (-2, -1, 0, 1, 2): out.write(f"{x},{formula(x)}\n")

# Disposable bounded-package qualification fixtures, distinct from target data.
train_a, train_b = STUDY / "synthetic-train-a.csv", STUDY / "synthetic-train-b.csv"
assessment = STUDY / "synthetic-assessment.csv"
csv_rows(train_a, lambda x: x + 0.25)
csv_rows(train_b, lambda x: x + 0.25)
with assessment.open("w", encoding="utf-8") as out:
    out.write("x0,y\n")
    for x in (-1.5, -0.5, 0.5, 1.5): out.write(f"{x},{x+0.25}\n")

training_path = (ROOT / "docs/d7/data/trig_sine-train-clean.csv").resolve()
assessment_path = (ROOT / "docs/d7/data/trig_sine-test.csv").resolve()
train_sha, assessment_sha = sha(training_path), sha(assessment_path)
manifest = json.loads((ROOT / "docs/d7/data/manifest.json").read_text())
manifest_sha = sha(ROOT / "docs/d7/data/manifest.json")

methods = ("ordinary_lm", "ordinary_lm_rank_fallback")
seeds = list(range(93001, 93007))
order = []
for index, seed in enumerate(seeds):
    pair_methods = methods if index % 2 == 0 else tuple(reversed(methods))
    for method in pair_methods:
        order.append({"run_id": f"trig_sine-{seed}-{method}", "control_id": "trig_sine",
                      "method": method, "seed": seed,
                      "training_artifact": "d7-trig-sine-clean-training",
                      "training_sha256": train_sha,
                      "training_data_path": str(training_path),
                      "internal_wall_seconds": 114.0})

runs = []
artifacts = []
def add_artifact(id_, path, role, control_id=None):
    rec = {"id": id_, "path": str(Path(path).resolve()), "role": role, "sha256": sha(path)}
    if control_id: rec["control_id"] = control_id
    artifacts.append(rec)
    return rec

# Executables and pipeline source identities.
add_artifact("taskset", "/usr/bin/taskset", "pipeline-executable")
add_artifact("python", "/usr/bin/python3.12", "pipeline-dependency")
add_artifact("bounded-stage", HERE / "bounded_stage.py", "pipeline-dependency")
add_artifact("pipeline-stage", HERE / "pipeline_stage.py", "pipeline-dependency")
add_artifact("search-executable", ROOT / "out/build/d7-fallback/run_genetik_fallback", "pipeline-dependency")
add_artifact("d7-assessor", ROOT / "docs/d7/assess_results.py", "pipeline-dependency")
add_artifact("preflight-tool", ROOT / "scripts/scientific_pipeline_preflight.py", "admission-tool")
add_artifact("execution-gate", ROOT / "scripts/research_execution.py", "execution-gate")
add_artifact("execution-pipeline-module", ROOT / "scripts/research_pipeline.py", "pipeline-dependency")
add_artifact("bounded-supervisor-module", ROOT / "scripts/bounded_process.py", "pipeline-dependency")

add_artifact("d7-trig-sine-clean-training", training_path, "training", "trig_sine")
add_artifact("d7-trig-sine-clean-heldout", assessment_path, "assessment", "trig_sine")
# Synthetic preflight inputs are frozen separately from D7 target data.
add_artifact("synthetic-train-a", train_a, "preflight-input")
add_artifact("synthetic-train-b", train_b, "preflight-input")
add_artifact("synthetic-assessment", assessment, "preflight-input")

# Target runner manifests contain only one seed/method binding and training identity.
for run in order:
    path = STUDY / "manifests" / f"{run['run_id']}.json"
    write(path, {"schema": 1, "runs": [run]})
    add_artifact(f"manifest-{run['run_id']}", path, "run-manifest")

# Campaign verification and scoring manifests bind all saved candidate rows.
verifier_rows = [{key: run[key] for key in (
    "run_id", "control_id", "method", "seed", "training_artifact", "training_sha256", "training_data_path")}
    for run in order]
verifier_manifest = STUDY / "manifests/campaign-verifier.json"
write(verifier_manifest, {"schema": 1, "runs": verifier_rows})
add_artifact("campaign-verifier-manifest", verifier_manifest, "run-manifest")
scorer_rows = [{**{key: run[key] for key in (
    "run_id", "control_id", "method", "seed", "training_artifact", "training_sha256", "training_data_path")},
    "assessment_artifact": "d7-trig-sine-clean-heldout", "assessment_sha256": assessment_sha}
    for run in order]
scorer_manifest = STUDY / "manifests/campaign-scorer.json"
write(scorer_manifest, {"schema": 1, "runs": scorer_rows})
add_artifact("campaign-scorer-manifest", scorer_manifest, "run-manifest")
aggregate_manifest = STUDY / "manifests/campaign-aggregate.json"
write(aggregate_manifest, {"schema": 1, "runs": [{key: run[key] for key in ("run_id", "control_id", "method", "seed")} for run in order]})
add_artifact("campaign-aggregate-manifest", aggregate_manifest, "run-manifest")

# Four-run bounded pipeline preflight with two independent synthetic control IDs.
pf_runs = []
for cid, train, seed in (("affine", train_a, 93091), ("quadratic", train_b, 93092)):
    for method in methods:
        pf_runs.append({"run_id": f"synthetic-{cid}-{method}", "control_id": cid,
                        "method": method, "seed": seed,
                        "training_artifact": f"synthetic-train-{cid}",
                        "training_sha256": sha(train), "training_data_path": str(train.resolve()),
                        "internal_wall_seconds": 0.4})
pf_controls = [{"id": "affine", "training": {"id": "synthetic-train-affine", "path": str(train_a.resolve()), "sha256": sha(train_a)},
                "assessment": {"id": "synthetic-assessment-affine", "path": str(assessment.resolve()), "sha256": sha(assessment)}},
               {"id": "quadratic", "training": {"id": "synthetic-train-quadratic", "path": str(train_b.resolve()), "sha256": sha(train_b)},
                "assessment": {"id": "synthetic-assessment-quadratic", "path": str(assessment.resolve()), "sha256": sha(assessment)}}]
pf_manifest = STUDY / "manifests/preflight-runner.json"
write(pf_manifest, {"schema": 1, "preflight_id": "bounded-d7-sine-fallback-v1", "controls": pf_controls, "runs": pf_runs})
add_artifact("preflight-runner-manifest", pf_manifest, "run-manifest")
pf_verify = STUDY / "manifests/preflight-verifier.json"
write(pf_verify, {"schema": 1, "preflight_id": "bounded-d7-sine-fallback-v1", "controls": pf_controls, "runs": pf_runs})
add_artifact("preflight-verifier-manifest", pf_verify, "run-manifest")
pf_scorer = STUDY / "manifests/preflight-scorer.json"
write(pf_scorer, {"schema": 1, "preflight_id": "bounded-d7-sine-fallback-v1", "controls": pf_controls, "runs": pf_runs})
add_artifact("preflight-scorer-manifest", pf_scorer, "run-manifest")
pf_agg = STUDY / "manifests/preflight-aggregate.json"
write(pf_agg, {"schema": 1, "preflight_id": "bounded-d7-sine-fallback-v1", "runs": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")} for row in pf_runs]})
add_artifact("preflight-aggregate-manifest", pf_agg, "run-manifest")

# Scientific pipeline admission evidence generated before freezing this package.
add_artifact("scientific-preflight-spec", HERE / "preflight/spec.json", "preflight-spec")
add_artifact("scientific-preflight-receipt", HERE / "preflight/receipt-v7.json", "preflight-receipt")

# Stage descriptor: taskset pins every runner process to CPU 0. Python is an explicit dependency.
py = "/usr/bin/python3.12"
taskset = "/usr/bin/taskset"
stage_env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONHASHSEED": "0",
             "PYTHONPYCACHEPREFIX": "/tmp/genetik-pycache",
             "GENETIK_RANK_FALLBACK_BENCHMARK": str((ROOT / "out/build/d7-fallback/run_genetik_fallback").resolve()),
             "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
deps = ["python", "bounded-stage", "pipeline-stage", "search-executable", "d7-assessor", "execution-pipeline-module", "bounded-supervisor-module"]
stages = {
 "runner": {"argv": [taskset, "-c", "0", py, str((HERE/"bounded_stage.py").resolve()), "runner", "--manifest", "{run_manifest}", "--output", "{candidate_outputs}"],
            "input_roles": ["run_manifest"], "output_roles": ["candidate_outputs"]},
 "verifier": {"argv": [taskset, "-c", "0", py, str((HERE/"bounded_stage.py").resolve()), "verifier", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--output", "{verified_receipts}"],
              "input_roles": ["run_manifest", "candidate_outputs"], "output_roles": ["verified_receipts"]},
 "scorer": {"argv": [taskset, "-c", "0", py, str((HERE/"bounded_stage.py").resolve()), "scorer", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--verified-output", "{verified_receipts}", "--assessment-data", "{assessment_bundle}", "--output", "{scores_output}"],
            "input_roles": ["run_manifest", "candidate_outputs", "verified_receipts", "assessment_bundle"], "output_roles": ["scores_output"]},
 "aggregator": {"argv": [taskset, "-c", "0", py, str((HERE/"bounded_stage.py").resolve()), "aggregator", "--manifest", "{run_manifest}", "--scores-input", "{scores_input}", "--output", "{report_output}"],
                "input_roles": ["run_manifest", "scores_input"], "output_roles": ["report_output"]},
}
for name, stage in stages.items():
    stage.update({"executable_artifact": "taskset", "entrypoint_artifact": "bounded-stage", "environment": stage_env,
                  "version": "v1", "runtime_identity": "CPython 3.12.3; GCC 13.3 D7 adapter; Jetson AGX Orin Linux/aarch64",
                  "dependencies": deps})

def run_desc(run_id, phase, stage, bindings, cpu, wall):
    return {"run_id":run_id,"phase_id":phase,"stage_id":stage,"slot_bindings":bindings,"stdin_artifact":None,
            "max_cpu_seconds":cpu,"max_wall_seconds":wall}
preflight_runs = [
 run_desc("preflight-runner","preflight","runner",{"run_manifest":{"artifact_id":"preflight-runner-manifest","kind":"artifact"}},20,20),
 run_desc("preflight-verifier","preflight","verifier",{"run_manifest":{"artifact_id":"preflight-verifier-manifest","kind":"artifact"},"candidate_outputs":{"kind":"run_output","run_id":"preflight-runner","slot":"candidate_outputs"}},20,20),
 run_desc("preflight-scorer","preflight","scorer",{"run_manifest":{"artifact_id":"preflight-scorer-manifest","kind":"artifact"},"candidate_outputs":{"kind":"run_output","run_id":"preflight-runner","slot":"candidate_outputs"},"verified_receipts":{"kind":"run_output","run_id":"preflight-verifier","slot":"verified_receipts"},"assessment_bundle":{"artifact_id":"synthetic-assessment","kind":"artifact"}},20,20),
 run_desc("preflight-aggregator","preflight","aggregator",{"run_manifest":{"artifact_id":"preflight-aggregate-manifest","kind":"artifact"},"scores_input":{"kind":"run_output","run_id":"preflight-scorer","slot":"scores_output"}},20,20),
]
campaign_runs=[]
for run in order:
    campaign_runs.append(run_desc(run["run_id"],"campaign","runner",{"run_manifest":{"artifact_id":f"manifest-{run['run_id']}","kind":"artifact"}},120,120))
outputs=[{"kind":"run_output","run_id":r["run_id"],"slot":"candidate_outputs"} for r in campaign_runs]
final_runs = [
 run_desc("campaign-verifier","verification","verifier",{"run_manifest":{"artifact_id":"campaign-verifier-manifest","kind":"artifact"},"candidate_outputs":outputs},60,60),
 run_desc("campaign-scorer","scoring","scorer",{"run_manifest":{"artifact_id":"campaign-scorer-manifest","kind":"artifact"},"candidate_outputs":outputs,"verified_receipts":{"kind":"run_output","run_id":"campaign-verifier","slot":"verified_receipts"},"assessment_bundle":{"artifact_id":"d7-trig-sine-clean-heldout","kind":"artifact"}},60,60),
 run_desc("campaign-aggregator","aggregation","aggregator",{"run_manifest":{"artifact_id":"campaign-aggregate-manifest","kind":"artifact"},"scores_input":{"kind":"run_output","run_id":"campaign-scorer","slot":"scores_output"}},30,30),
 run_desc("final-reverify","recovery","verifier",{"run_manifest":{"artifact_id":"campaign-verifier-manifest","kind":"artifact"},"candidate_outputs":outputs},60,60),
]
all_runs=preflight_runs+campaign_runs+final_runs
phase_plan=[{"phase_id":phase,"run_ids":[r["run_id"] for r in all_runs if r["phase_id"]==phase]} for phase in ("preflight","campaign","verification","scoring","aggregation","recovery")]
qual={"stage_run_ids":{"runner":"preflight-runner","verifier":"preflight-verifier","scorer":"preflight-scorer","aggregator":"preflight-aggregator"},
      "expected_score_run_ids":[r["run_id"] for r in pf_runs],"expected_control_count":2,
      "expected_score_bindings":[{k:r[k] for k in ("run_id","control_id","method","seed")} for r in pf_runs],
      "spec_artifact_id":"scientific-preflight-spec"}
protocol={"schema":1,"kind":"bounded_program","protocol_id":"d7-sine-rank-fallback-20261129-v1","source_commit":BASE,
 "program_budget":{"program_id":"d7-sine-rank-fallback-20261129","ledger_dir":"/home/karlphillip/.local/state/genetik/research-process-ledgers/d7-sine-rank-fallback-20261129","max_lifetime_invocations":20,"max_lifetime_cpu_seconds":1800,"max_lifetime_wall_seconds":1800},
 "limits":{"max_invocations":20,"max_address_space_bytes":512*1024**2,"max_stdin_bytes":0,"max_output_bytes":8*1024**2,"max_file_bytes":64*1024**2,"max_cpu_seconds":120,"max_wall_seconds":120,"max_total_cpu_seconds":1800,"max_total_wall_seconds":1800},
 "pipeline_descriptor":{"schema":1,"stages":stages},"artifacts":artifacts,"runs":all_runs,"phase_plan":phase_plan,"preflight_qualification":qual,
 "study_plan":{"base_sha":BASE,"task":"D7 trig_sine clean","data_manifest_sha256":manifest_sha,"training_sha256":train_sha,"assessment_sha256":assessment_sha,
  "target_searches":12,"seeds":seeds,"methods":list(methods),"order":order,"numerical_recovery":"D7 clean RMSE <= 1e-6 * max(1, noiseless training target RMS)",
  "outer_wall_seconds":120,"inner_capture_wall_seconds":114,"address_space_bytes":512*1024**2,"cpu_affinity":[0],"threads":1}}
# Descriptor digest excludes the self-hash field.
from research_pipeline import descriptor_digest
protocol['pipeline_descriptor']['sha256']=descriptor_digest(protocol['pipeline_descriptor'])
write(HERE/'bounded-program-protocol.json', protocol)
write(HERE/'frozen-order.json', {"base_sha":BASE,"seeds":seeds,"methods":list(methods),"order":order,"outer_wall_seconds":120,"inner_capture_wall_seconds":114,"address_space_bytes":512*1024**2})
print(HERE/'bounded-program-protocol.json')
print('artifacts',len(artifacts),'runs',len(all_runs),'planned_s',sum(float(r.get('max_cpu_seconds',120))+3 for r in all_runs))
