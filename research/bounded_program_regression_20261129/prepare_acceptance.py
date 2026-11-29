#!/usr/bin/env python3
"""Build a disposable complete bounded-program regression using synthetic data only."""
from __future__ import annotations
import hashlib, json, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(os.environ.get("GENETIK_SYNTHETIC_PACKAGE_OUT", ROOT / "out/bounded-program-synthetic-qualification-v19")).resolve()
PACKAGE = OUT / "frozen"
LEDGER = OUT / "ledger"
METHODS = ("ordinary_lm", "ordinary_lm_rank_fallback")
CONTROLS = {"affine": lambda x: x, "quadratic": lambda x: x*x}
SEEDS = {"affine": 93091, "quadratic": 93092}


def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def dump(path, value):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n")
def canonical(v): return json.dumps(v, sort_keys=True, separators=(",", ":")).encode()
def read_json(path): return json.loads(pathlib.Path(path).read_text())


def validate_assessment_bindings(runs, assessment_bundle):
    controls = assessment_bundle.get("controls", {})
    if len({row.get("run_id") for row in runs}) != len(runs):
        raise ValueError("duplicate run IDs in scorer run matrix")
    for run in runs:
        control = controls.get(run.get("control_id"))
        if not isinstance(control, dict):
            raise ValueError("scorer bundle is missing a run control")
        if (run.get("assessment_artifact") != control.get("id")
                or run.get("assessment_sha256") != control.get("sha256")):
            raise ValueError("scorer run assessment binding differs from frozen bundle")
        if not isinstance(control.get("path"), str) or sha(control["path"]) != control["sha256"]:
            raise ValueError("scorer assessment bytes differ from the frozen bundle identity")
    return True


def build():
    # One canonical ordered matrix feeds package runs, manifests, the synthetic
    # preflight specification, frozen scorer bindings, and the campaign plan.
    matrix = []
    for control in CONTROLS:
        for method in METHODS:
            matrix.append({"run_id": f"{control}-{SEEDS[control]}-{method}",
                           "control_id": control, "method": method, "seed": SEEDS[control],
                           "training_artifact": f"{control}-training-v1",
                           "assessment_artifact": f"{control}-assessment-v1"})
    inputs = OUT / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    manifests = OUT / "manifests"
    manifests.mkdir(parents=True, exist_ok=True)
    training_paths, assessment_paths = {}, {}
    training_hashes, assessment_hashes = {}, {}
    artifacts = []
    for control, fn in CONTROLS.items():
        train = inputs / f"{control}-training.csv"
        assess = inputs / f"{control}-assessment.csv"
        with train.open("w") as f:
            f.write("x,y\n")
            for x in (-2, -1, 0, 1, 2): f.write(f"{x},{fn(x)}\n")
        xs = (-1.5, -0.5, 0.5, 1.5) if control == "affine" else (-2.5, -0.5, 0.5, 2.5)
        with assess.open("w") as f:
            f.write("x,y\n")
            for x in xs: f.write(f"{x},{fn(x)}\n")
        training_paths[control], assessment_paths[control] = train.resolve(), assess.resolve()
        training_hashes[control], assessment_hashes[control] = sha(train), sha(assess)
        artifacts.extend([
            {"id":f"{control}-training-v1", "path":str(train.resolve()), "sha256":sha(train), "role":"training", "control_id":control},
            {"id":f"{control}-assessment-v1", "path":str(assess.resolve()), "sha256":sha(assess), "role":"assessment", "control_id":control},
        ])

    # A bounded deadline probe uses independently varying irregular synthetic data.
    deadline_train = inputs / "deadline-training.csv"
    deadline_assess = inputs / "deadline-assessment.csv"
    with deadline_train.open("w") as f:
        f.write("x,y\n")
        for x, y in ((-2, 1), (-1, 4), (0, -3), (1, 2), (2, 5)):
            f.write(f"{x},{y}\n")
    with deadline_assess.open("w") as f:
        f.write("x,y\n")
        for x, y in ((-1.5, -2), (-0.5, 3), (0.5, -1), (1.5, 4)):
            f.write(f"{x},{y}\n")
    deadline_id = "deadline-capture-93093-ordinary_lm"
    deadline_run = {"run_id": deadline_id, "control_id": "deadline", "method": "ordinary_lm",
        "seed": 93093, "training_artifact": "deadline-training-v1",
        "assessment_artifact": "deadline-assessment-v1",
        "training_sha256": sha(deadline_train), "assessment_sha256": sha(deadline_assess),
        "training_data_path": str(deadline_train.resolve()),
        "assessment_data_path": str(deadline_assess.resolve()), "internal_wall_seconds": 114.0,
        "external_wall_timeout_seconds": 117.0, "population": 128}
    artifacts.extend([
        {"id":"deadline-training-v1", "path":str(deadline_train.resolve()), "sha256":sha(deadline_train), "role":"training", "control_id":"deadline"},
        {"id":"deadline-assessment-v1", "path":str(deadline_assess.resolve()), "sha256":sha(deadline_assess), "role":"assessment", "control_id":"deadline"},
    ])
    deadline_manifest = manifests / "deadline-capture.json"
    deadline_runner_run = {k: deadline_run[k] for k in ("run_id", "control_id", "method", "seed", "training_artifact", "training_sha256", "training_data_path", "internal_wall_seconds", "external_wall_timeout_seconds", "population")}
    dump(deadline_manifest, {"runs":[deadline_runner_run]})
    artifacts.append({"id":"manifest-deadline-capture", "path":str(deadline_manifest.resolve()),
                      "sha256":sha(deadline_manifest), "role":"run-manifest"})
    deadline_verifier = manifests / "deadline-verifier.json"
    dump(deadline_verifier, {"runs":[deadline_runner_run]})
    artifacts.append({"id":"deadline-verifier-manifest", "path":str(deadline_verifier.resolve()),
                      "sha256":sha(deadline_verifier), "role":"run-manifest"})
    deadline_scorer = manifests / "deadline-scorer.json"
    dump(deadline_scorer, {"runs":[deadline_run]})
    artifacts.append({"id":"deadline-scorer-manifest", "path":str(deadline_scorer.resolve()),
                      "sha256":sha(deadline_scorer), "role":"run-manifest"})
    deadline_assessment_bundle = OUT / "deadline-assessment-bundle.json"
    dump(deadline_assessment_bundle, {"controls":{"deadline":
        {"id":"deadline-assessment-v1", "path":str(deadline_assess.resolve()), "sha256":sha(deadline_assess)}}})
    artifacts.append({"id":"deadline-assessment-bundle", "path":str(deadline_assessment_bundle.resolve()),
                      "sha256":sha(deadline_assessment_bundle), "role":"preflight-input"})

    # Canonical matrix is also written as the standalone package/preflight input.
    run_specs = [{**row, "training_sha256": training_hashes[row["control_id"]],
                  "assessment_sha256": assessment_hashes[row["control_id"]],
                  "training_data_path": str(training_paths[row["control_id"]]),
                  "internal_wall_seconds": 0.5,
                  "assessment_data_path": str(assessment_paths[row["control_id"]].resolve())}
                 for row in matrix]
    manifests = OUT / "manifests"
    runner_specs = [{k: row[k] for k in ("run_id", "control_id", "method", "seed", "training_artifact", "training_sha256", "training_data_path", "internal_wall_seconds")} for row in run_specs]
    scorer_specs = run_specs
    for row in runner_specs:
        manifest_path = manifests / f"{row['run_id']}.json"
        dump(manifest_path, {"runs":[row]})
        artifacts.append({"id":f"manifest-{row['run_id']}", "path":str(manifest_path.resolve()),
                          "sha256":sha(manifest_path), "role":"run-manifest"})

    # Preflight controls have separate synthetic observations. Runner-visible
    # controls deliberately carry training only; assessment appears only in
    # the scorer manifest and the scoring slot.
    preflight_dir = OUT / "preflight"
    preflight_dir.mkdir(parents=True, exist_ok=True)
    pf_controls, runner_controls, scorer_controls = [], [], []
    for control, fn in CONTROLS.items():
        xs = (-2,-1,0,1,2)
        assess_xs = (-2,0,2) if control == "affine" else (-3,-1,2)
        train_rows = [{"x":x,"expected":fn(x)} for x in xs]
        assess_rows = [{"x":x,"expected":fn(x)} for x in assess_xs]
        train_id, assess_id = f"synthetic-{control}-training", f"synthetic-{control}-assessment"
        train_file, assess_file = preflight_dir/f"{control}-training.json", preflight_dir/f"{control}-assessment.json"
        train_file.write_bytes(canonical({"control_id":control,"role":"training","rows":train_rows})+b"\n")
        assess_file.write_bytes(canonical({"control_id":control,"role":"assessment","rows":assess_rows})+b"\n")
        pf_controls.append({"id":control,
            "protocol_training_artifact":f"{control}-training-v1", "protocol_training_sha256":training_hashes[control],
            "protocol_assessment_artifact":f"{control}-assessment-v1", "protocol_assessment_sha256":assessment_hashes[control],
            "training":{"id":train_id,"synthetic_rows":train_rows},
            "assessment":{"id":assess_id,"synthetic_rows":assess_rows}})
        runner_controls.append({"id":control,"training":{"id":train_id,"path":str(train_file.resolve()),"sha256":sha(train_file)}})
        scorer_controls.append({"id":control,
            "training":{"id":train_id,"path":str(train_file.resolve()),"sha256":sha(train_file)},
            "assessment":{"id":assess_id,"path":str(assess_file.resolve()),"sha256":sha(assess_file)}})
        artifacts.extend([
            {"id":train_id,"path":str(train_file.resolve()),"sha256":sha(train_file),"role":"preflight-input"},
            {"id":assess_id,"path":str(assess_file.resolve()),"sha256":sha(assess_file),"role":"preflight-input"},
        ])

    spec = {"schema":1,"preflight_id":"bounded-synthetic-qualification-20261129-v19",
            "expected_run_count":len(matrix),"controls":pf_controls,
            "runs":matrix,"limits":{"wall_seconds":10,"cpu_seconds":10,
                "address_space_bytes":512*1024*1024,"output_bytes":8*1024*1024}}
    runner_manifest={"preflight_id":spec["preflight_id"],"controls":runner_controls,
                     "runs":[{k:r[k] for k in ("run_id","control_id","method","seed")} |
                             {"training_artifact":next(c["training"]["id"] for c in pf_controls if c["id"]==r["control_id"])}
                             for r in matrix]}
    preflight_scorer_runs = []
    for row in matrix:
        control = next(item for item in scorer_controls if item["id"] == row["control_id"])
        preflight_scorer_runs.append({**row,
            "training_artifact": control["training"]["id"],
            "assessment_artifact": control["assessment"]["id"],
            "assessment_sha256": control["assessment"]["sha256"]})
    spec["runs"] = preflight_scorer_runs
    spec_path=preflight_dir/"spec.json"; dump(spec_path,spec)
    artifacts.append({"id":"synthetic-preflight-spec","path":str(spec_path.resolve()),"sha256":sha(spec_path),"role":"preflight-spec"})
    scorer_manifest={"preflight_id":spec["preflight_id"],"controls":scorer_controls,
                     "runs":preflight_scorer_runs}
    verifier_manifest=runner_manifest
    aggregator_manifest={"preflight_id":spec["preflight_id"],"runs":matrix}
    for name,obj in (("runner",runner_manifest),("verifier",verifier_manifest),
                     ("scorer",scorer_manifest),("aggregator",aggregator_manifest)):
        path=preflight_dir/f"{name}.json"; dump(path,obj)
        artifacts.append({"id":f"preflight-{name}-manifest","path":str(path.resolve()),"sha256":sha(path),"role":"run-manifest"})
    bundle=preflight_dir/"assessment-bundle.json"
    dump(bundle,{"controls":{r["id"]:r["assessment"] for r in scorer_controls}})
    artifacts.append({"id":"preflight-assessment-bundle","path":str(bundle.resolve()),"sha256":sha(bundle),"role":"preflight-input"})

    # Campaign manifests use the builder's emitted shape: scorer has runs but
    # no top-level controls. A scorer-only combined assessment index maps the
    # two already frozen assessment artifacts without exposing them to runners.
    campaign_verifier=manifests/"campaign-verifier.json"
    dump(campaign_verifier,{"runs":runner_specs})
    artifacts.append({"id":"campaign-verifier-manifest","path":str(campaign_verifier.resolve()),"sha256":sha(campaign_verifier),"role":"run-manifest"})
    campaign_scorer=manifests/"campaign-scorer.json"
    dump(campaign_scorer,{"runs":scorer_specs})
    artifacts.append({"id":"campaign-scorer-manifest","path":str(campaign_scorer.resolve()),"sha256":sha(campaign_scorer),"role":"run-manifest"})
    campaign_aggregator=manifests/"campaign-aggregator.json"
    dump(campaign_aggregator,{"runs":[{k:r[k] for k in ("run_id","control_id","method","seed")} for r in run_specs]})
    artifacts.append({"id":"campaign-aggregator-manifest","path":str(campaign_aggregator.resolve()),"sha256":sha(campaign_aggregator),"role":"run-manifest"})
    campaign_assessment_bundle=OUT/"campaign-assessment-bundle.json"
    dump(campaign_assessment_bundle,{"controls":{
      c:{"id":f"{c}-assessment-v1","path":str(assessment_paths[c]),"sha256":assessment_hashes[c]}
      for c in CONTROLS}})
    artifacts.append({"id":"campaign-assessment-bundle","path":str(campaign_assessment_bundle.resolve()),
                      "sha256":sha(campaign_assessment_bundle),"role":"preflight-input"})
    validate_assessment_bindings(scorer_specs, read_json(campaign_assessment_bundle))
    validate_assessment_bindings(preflight_scorer_runs,
        {"controls": {row["id"]: row["assessment"] for row in scorer_controls}})

    py=pathlib.Path(sys.executable).resolve()
    stage_path=(HERE/"bounded_stage.py").resolve()
    helper_path=(HERE/"pipeline_stage.py").resolve()
    binary=(ROOT/"out/rank-aware-fallback-admission/genetik-rank-fallback").resolve()
    code_artifacts=[
        {"id":"python","path":str(py),"sha256":sha(py),"role":"pipeline-executable"},
        {"id":"bounded-stage","path":str(stage_path),"sha256":sha(stage_path),"role":"pipeline-dependency"},
        {"id":"pipeline-helper","path":str(helper_path),"sha256":sha(helper_path),"role":"pipeline-dependency"},
        {"id":"genetik-executable","path":str(binary),"sha256":sha(binary),"role":"pipeline-dependency"},
    ]
    artifacts.extend(code_artifacts)
    env={"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","PYTHONHASHSEED":"0",
         "PYTHONDONTWRITEBYTECODE":"1","GENETIK_RANK_FALLBACK_BENCHMARK":str(binary),
         "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
    dep_ids=["bounded-stage","pipeline-helper","genetik-executable"]
    stages={
      "runner":{"argv":[str(py),str(stage_path),"runner","--manifest","{run_manifest}","--output","{candidate_outputs}"],
        "input_roles":["run_manifest"],"output_roles":["candidate_outputs"]},
      "verifier":{"argv":[str(py),str(stage_path),"verifier","--manifest","{run_manifest}","--candidate-output","{candidate_outputs}","--output","{verified_receipts}"],
        "input_roles":["run_manifest","candidate_outputs"],"output_roles":["verified_receipts"]},
      "scorer":{"argv":[str(py),str(stage_path),"scorer","--manifest","{run_manifest}","--candidate-output","{candidate_outputs}","--verified-output","{verified_receipts}","--assessment-bundle","{assessment_bundle}","--output","{scores_output}"],
        "input_roles":["run_manifest","candidate_outputs","verified_receipts","assessment_bundle"],"output_roles":["scores_output"]},
      "aggregator":{"argv":[str(py),str(stage_path),"aggregator","--manifest","{run_manifest}","--scores-input","{scores_input}","--output","{report_output}"],
        "input_roles":["run_manifest","scores_input"],"output_roles":["report_output"]},
    }
    for name,stage in stages.items():
        stage.update({"executable_artifact":"python","entrypoint_artifact":"bounded-stage","environment":env,
                      "version":sys.version.split()[0],"runtime_identity":f"CPython {sys.version.split()[0]}; synthetic regression",
                      "dependencies":dep_ids})
    descriptor={"schema":1,"stages":stages}
    sys.path.insert(0,str(ROOT/"scripts"))
    from research_pipeline import descriptor_digest, validate_descriptor
    descriptor["sha256"]=descriptor_digest(descriptor)
    validate_descriptor(descriptor,artifacts)

    # Runtime manifests are immutable artifacts. Controller files are within
    # the package and are written before freeze; frozen rows use one matrix.
    phase_runs=[]
    def stage_run(run_id,phase,stage,bindings,cpu=3,wall=8,supervisor_cpu=None):
        run={"run_id":run_id,"phase_id":phase,"stage_id":stage,
          "stdin_artifact":None,"slot_bindings":bindings,"max_cpu_seconds":cpu,"max_wall_seconds":wall}
        if supervisor_cpu is not None:
            run["max_supervisor_cpu_seconds"]=supervisor_cpu
        phase_runs.append(run)
    pre_ids={s:f"preflight-{s}" for s in ("runner","verifier","scorer","aggregator")}
    stage_run(pre_ids["runner"],"preflight","runner",{"run_manifest":{"kind":"artifact","artifact_id":"preflight-runner-manifest"}},3,8)
    stage_run(pre_ids["verifier"],"preflight","verifier",{"run_manifest":{"kind":"artifact","artifact_id":"preflight-verifier-manifest"},
      "candidate_outputs":{"kind":"run_output","run_id":pre_ids["runner"],"slot":"candidate_outputs"}},3,8)
    stage_run(pre_ids["scorer"],"preflight","scorer",{"run_manifest":{"kind":"artifact","artifact_id":"preflight-scorer-manifest"},
      "candidate_outputs":{"kind":"run_output","run_id":pre_ids["runner"],"slot":"candidate_outputs"},
      "verified_receipts":{"kind":"run_output","run_id":pre_ids["verifier"],"slot":"verified_receipts"},
      "assessment_bundle":{"kind":"artifact","artifact_id":"preflight-assessment-bundle"}},3,8)
    stage_run(pre_ids["aggregator"],"preflight","aggregator",{"run_manifest":{"kind":"artifact","artifact_id":"preflight-aggregator-manifest"},
      "scores_input":{"kind":"run_output","run_id":pre_ids["scorer"],"slot":"scores_output"}},3,8)

    campaign_ids=[]
    for run in run_specs:
        rid="campaign-"+run["run_id"]; campaign_ids.append(rid)
        stage_run(rid,"campaign","runner",{"run_manifest":{"kind":"artifact","artifact_id":f"manifest-{run['run_id']}"}},3,8)
    stage_run("campaign-deadline-capture","campaign","runner",
      {"run_manifest":{"kind":"artifact","artifact_id":"manifest-deadline-capture"}},117,117,8)
    stage_run("campaign-verifier","verification","verifier",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-verifier-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs]},3,8)
    stage_run("deadline-verifier","verification","verifier",{
      "run_manifest":{"kind":"artifact","artifact_id":"deadline-verifier-manifest"},
      "candidate_outputs":{"kind":"run_output","run_id":"campaign-deadline-capture","slot":"candidate_outputs"}},3,8)
    stage_run("campaign-scorer","scoring","scorer",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-scorer-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs],
      "verified_receipts":{"kind":"run_output","run_id":"campaign-verifier","slot":"verified_receipts"},
      "assessment_bundle":{"kind":"artifact","artifact_id":"campaign-assessment-bundle"}},3,8)
    stage_run("deadline-scorer","scoring","scorer",{
      "run_manifest":{"kind":"artifact","artifact_id":"deadline-scorer-manifest"},
      "candidate_outputs":{"kind":"run_output","run_id":"campaign-deadline-capture","slot":"candidate_outputs"},
      "verified_receipts":{"kind":"run_output","run_id":"deadline-verifier","slot":"verified_receipts"},
      "assessment_bundle":{"kind":"artifact","artifact_id":"deadline-assessment-bundle"}},3,8)
    stage_run("campaign-aggregator","aggregation","aggregator",{
        "run_manifest":{"kind":"artifact","artifact_id":"campaign-aggregator-manifest"},
        "scores_input":{"kind":"run_output","run_id":"campaign-scorer","slot":"scores_output"}},3,8)
    stage_run("campaign-reverify","recovery","verifier",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-verifier-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs]},3,8)

    phase_order=("preflight","campaign","verification","scoring","aggregation","recovery")
    phase_plan=[{"phase_id":p,"run_ids":[row["run_id"] for row in phase_runs if row["phase_id"]==p]} for p in phase_order]
    expected=[{k:r[k] for k in ("run_id","control_id","method","seed")} for r in matrix]
    qualification={"stage_run_ids":pre_ids,"expected_score_run_ids":[r["run_id"] for r in matrix],
                  "expected_control_count":len(CONTROLS),"expected_score_bindings":expected,
                  "spec_artifact_id":"synthetic-preflight-spec"}
    controls=[]
    for control in CONTROLS:
        controls.append({"id":control,"training_artifact":f"{control}-training-v1","training_sha256":training_hashes[control],
            "assessment_artifact":f"{control}-assessment-v1","assessment_sha256":assessment_hashes[control]})
    protocol={"schema":1,"kind":"bounded_program","protocol_id":"synthetic-bounded-regression-v19",
      "source_commit":os.popen("git -C '"+str(ROOT)+"' rev-parse HEAD").read().strip(),
      "execution_program_dir":str(PACKAGE.resolve()),
      "program_budget":{"program_id":"bounded-synthetic-qualification-20261129-v19","ledger_dir":str((LEDGER/"bounded-synthetic-qualification-20261129-v19").resolve()),
          "max_lifetime_invocations":len(phase_runs),"max_lifetime_cpu_seconds":300,"max_lifetime_wall_seconds":300},
      "limits":{"max_invocations":len(phase_runs),"max_total_cpu_seconds":300,"max_total_wall_seconds":300,
          "max_cpu_seconds":117,"max_wall_seconds":117,"max_address_space_bytes":512*1024*1024,
          "max_stdin_bytes":1024*1024,"max_output_bytes":8*1024*1024,"max_file_bytes":16*1024*1024},
      "artifacts":artifacts,"pipeline_descriptor":descriptor,"preflight_qualification":qualification,
      "controls":controls,"run_matrix":matrix,"runs":phase_runs,"phase_plan":phase_plan,
      "frozen_artifacts":artifacts}
    source=OUT/"protocol-source.json"; dump(source,protocol)
    # All deterministic relationships knowable before freeze are checked now:
    # exact canonical order/bindings, training-only runner surface, descriptor,
    # role/hash identities and complete bounded phase plan. This bounded-program
    # mode obtains its verified receipt after the admitted preflight stages; a
    # pre-existing receipt is intentionally optional for this supported mode.
    binding_keys=("run_id","control_id","method","seed")
    assert [{k:r[k] for k in binding_keys} for r in spec["runs"]]==[
      {k:r[k] for k in binding_keys} for r in matrix]
    for row in runner_specs + [deadline_runner_run]:
        encoded = json.dumps(row, sort_keys=True).lower()
        assert "assessment" not in encoded, "runner-visible manifest leaked assessment metadata"
    assert runner_manifest["runs"]==[
      {**{k:r[k] for k in ("run_id","control_id","method","seed")},
       "training_artifact":next(c["training"]["id"] for c in pf_controls if c["id"]==r["control_id"])} for r in matrix]
    assert all("assessment" not in key.lower() for key in json.dumps(runner_manifest).lower().split('"'))
    import research_execution
    checked=research_execution._validate_bounded_program(protocol)
    assert checked["preflight_qualification"]["expected_score_bindings"]==expected
    print(json.dumps({"status":"prepared","protocol":str(source),"matrix_bindings":expected,
      "runner_controls_have_training_only":True,"invocation_count":len(phase_runs),
      "planned_charged_cpu_seconds":sum(float(r["max_cpu_seconds"])+float(r.get("max_supervisor_cpu_seconds",research_execution.BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS)) for r in phase_runs),
      "planned_charged_wall_seconds":sum(float(r["max_wall_seconds"])+research_execution.BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS for r in phase_runs),
      "preexisting_receipt_required":False},sort_keys=True))

if __name__=="__main__": build()
