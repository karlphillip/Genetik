#!/usr/bin/env python3
"""Freeze and execute the prospective rational discovery study."""
from __future__ import annotations
import csv, hashlib, json, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(os.environ.get("GENETIK_RATIONAL_DISCOVERY_OUT", ROOT / "out/rational-discovery-prospective-20261130")).resolve()
PACKAGE = OUT / "frozen"
LEDGER = pathlib.Path(os.environ.get("GENETIK_RESEARCH_PROCESS_LEDGER_ROOT", pathlib.Path.home() / ".local/state/genetik/research-process-ledgers")).resolve()
METHODS = ("ordinary_lm",)
if os.environ.get("GENETIK_REHEARSAL_ONLY") == "1":
    CONTROLS = {"task_A": lambda x: x, "task_B": lambda x: x*x}
else:
    CONTROLS = {"task_A": lambda x: (3.0 - 2.0*x)/(4.0+x),
                "task_B": lambda x: (3.0 - 2.0*x)/(4.0+x*x)}
SEEDS = (96101, 96102, 96103, 96104)


def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def dump(path, value):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n")
def canonical(v): return json.dumps(v, sort_keys=True, separators=(",", ":")).encode()
def read_json(path): return json.loads(pathlib.Path(path).read_text())
def read_x(path):
    with pathlib.Path(path).open(newline="") as stream:
        return [float(row["x"]) for row in csv.DictReader(stream)]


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
    rehearsal = os.environ.get("GENETIK_REHEARSAL_ONLY") == "1"
    # One canonical ordered matrix feeds package runs, manifests, the synthetic
    # preflight specification, frozen scorer bindings, and the campaign plan.
    matrix = []
    for i, seed in enumerate(SEEDS):
      for control in CONTROLS:
        order = METHODS if (i + list(CONTROLS).index(control)) % 2 == 0 else tuple(reversed(METHODS))
        for method in order:
            matrix.append({"run_id": f"{control}-{seed}-{method}",
                           "control_id": control, "method": method, "seed": seed,
                           "training_artifact": f"{control}-training-v1",
                           "assessment_artifact": f"{control}-assessment-v1"})
    search_matrix = list(matrix)
    for control in CONTROLS:
        matrix.append({"run_id": f"{control}-rational-control", "control_id": control,
                       "method": "rational_control", "seed": 0,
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
            for i in range(15):
                x = -1.0 + (i + 0.25) * (2.0 / 15)
                f.write(f"{x:.17g},{fn(x):.17g}\n")
        xs = tuple(-1.0 + (i + 0.75) * (2.0 / 16) for i in range(16))
        with assess.open("w") as f:
            f.write("x,y\n")
            for x in xs: f.write(f"{x:.17g},{fn(x):.17g}\n")
        training_paths[control], assessment_paths[control] = train.resolve(), assess.resolve()
        training_hashes[control], assessment_hashes[control] = sha(train), sha(assess)
        artifacts.extend([
            {"id":f"{control}-training-v1", "path":str(train.resolve()), "sha256":sha(train), "role":"training", "control_id":control},
            {"id":f"{control}-assessment-v1", "path":str(assess.resolve()), "sha256":sha(assess), "role":"assessment", "control_id":control},
        ])

    # Canonical matrix is also written as the standalone package/preflight input.
    run_specs = [{**row, "training_sha256": training_hashes[row["control_id"]],
                  "assessment_sha256": assessment_hashes[row["control_id"]],
                  "training_data_path": str(training_paths[row["control_id"]]),
                  "internal_wall_seconds": 2.0 if os.environ.get("GENETIK_REHEARSAL_ONLY") == "1" else 114.0,
                  "external_wall_timeout_seconds": 12.0 if os.environ.get("GENETIK_REHEARSAL_ONLY") == "1" else 117.0,
                  "population": 12,
                  "max_evaluations": 48 if row["method"] == "ordinary_lm" else None,
                  "trace_capture_limit_bytes": 8388608,
                  "assessment_data_path": str(assessment_paths[row["control_id"]].resolve())}
                 for row in matrix]
    manifests = OUT / "manifests"
    runner_specs = [{k: row[k] for k in ("run_id", "control_id", "method", "seed", "training_artifact", "training_sha256", "training_data_path", "internal_wall_seconds", "population", "max_evaluations", "trace_capture_limit_bytes")} for row in run_specs]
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
    PREFLIGHT = {"task_A": lambda x: x, "task_B": lambda x: x*x}
    for control in CONTROLS:
        fn = PREFLIGHT[control]
        xs = (-2,-1,1,2)
        assess_xs = (-2,0,2) if control == "task_A" else (-3,-1,2)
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

    preflight_matrix = [{"run_id": f"preflight-{control}", "control_id": control,
                        "method": "preflight_stub", "seed": 1} for control in CONTROLS]
    spec = {"schema":1,"preflight_id":"rational-discovery-rehearsal-v1" if os.environ.get("GENETIK_REHEARSAL_ONLY") == "1" else "rational-discovery-preflight-v1",
            "expected_run_count":len(preflight_matrix),"controls":pf_controls,
            "runs":preflight_matrix,"limits":{"wall_seconds":10,"cpu_seconds":10,
                "address_space_bytes":512*1024*1024,"output_bytes":8*1024*1024}}
    runner_manifest={"preflight_id":spec["preflight_id"],"controls":runner_controls,
                     "runs":[{k:r[k] for k in ("run_id","control_id","method","seed")} |
                             {"training_artifact":next(c["training"]["id"] for c in pf_controls if c["id"]==r["control_id"])}
                             for r in preflight_matrix]}
    preflight_scorer_runs = []
    for row in preflight_matrix:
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
    aggregator_manifest={"preflight_id":spec["preflight_id"],"runs":preflight_matrix}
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
    binary=(OUT/"genetik-rational-search").resolve()
    code_artifacts=[
        {"id":"python","path":str(py),"sha256":sha(py),"role":"pipeline-executable"},
        {"id":"bounded-stage","path":str(stage_path),"sha256":sha(stage_path),"role":"pipeline-dependency"},
        {"id":"pipeline-helper","path":str(helper_path),"sha256":sha(helper_path),"role":"pipeline-dependency"},
        {"id":"genetik-executable","path":str(binary),"sha256":sha(binary),"role":"pipeline-dependency"},
        {"id":"data-generator","path":str(HERE/"prepare.py"),"sha256":sha(HERE/"prepare.py"),"role":"data-generator"},
        {"id":"independent-assessor","path":str(HERE/"assess_targets.py"),"sha256":sha(HERE/"assess_targets.py"),"role":"independent-assessor"},
        {"id":"search-adapter-source","path":str(HERE/"run_genetik_search.cpp"),"sha256":sha(HERE/"run_genetik_search.cpp"),"role":"search-adapter-source"},
    ]
    artifacts.extend(code_artifacts)
    env={"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","PYTHONHASHSEED":"0",
         "PYTHONDONTWRITEBYTECODE":"1","GENETIK_RATIONAL_BENCHMARK":str(binary), "GENETIK_TRACE_SEARCH":"1",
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
                      "version":sys.version.split()[0],"runtime_identity":f"CPython {sys.version.split()[0]}; prospective rational discovery",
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
    stage_run(pre_ids["runner"],"preflight","runner",{"run_manifest":{"kind":"artifact","artifact_id":"preflight-runner-manifest"}},80,90)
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
        short = os.environ.get("GENETIK_REHEARSAL_ONLY") == "1"
        stage_run(rid,"campaign","runner",{"run_manifest":{"kind":"artifact","artifact_id":f"manifest-{run['run_id']}"}},3 if short else 117,8 if short else 117,None if short else 8)
    stage_run("campaign-verifier","verification","verifier",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-verifier-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs]},3,8)
    stage_run("campaign-scorer","scoring","scorer",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-scorer-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs],
      "verified_receipts":{"kind":"run_output","run_id":"campaign-verifier","slot":"verified_receipts"},
      "assessment_bundle":{"kind":"artifact","artifact_id":"campaign-assessment-bundle"}},3,8)
    stage_run("campaign-aggregator","aggregation","aggregator",{
        "run_manifest":{"kind":"artifact","artifact_id":"campaign-aggregator-manifest"},
        "scores_input":{"kind":"run_output","run_id":"campaign-scorer","slot":"scores_output"}},3,8)
    stage_run("campaign-reverify","recovery","verifier",{
      "run_manifest":{"kind":"artifact","artifact_id":"campaign-verifier-manifest"},
      "candidate_outputs":[{"kind":"run_output","run_id":"campaign-"+r["run_id"],"slot":"candidate_outputs"} for r in run_specs]},3,8)

    phase_order=("preflight","campaign","verification","scoring","aggregation","recovery")
    phase_plan=[{"phase_id":p,"run_ids":[row["run_id"] for row in phase_runs if row["phase_id"]==p]} for p in phase_order]
    expected=[{k:r[k] for k in ("run_id","control_id","method","seed")} for r in preflight_matrix]
    qualification={"stage_run_ids":pre_ids,"expected_score_run_ids":[r["run_id"] for r in preflight_matrix],
                  "expected_control_count":len(CONTROLS),"expected_score_bindings":expected,
                  "spec_artifact_id":"synthetic-preflight-spec"}
    controls=[]
    for control in CONTROLS:
        controls.append({"id":control,"training_artifact":f"{control}-training-v1","training_sha256":training_hashes[control],
            "assessment_artifact":f"{control}-assessment-v1","assessment_sha256":assessment_hashes[control]})
    protocol={"schema":1,"kind":"bounded_program","protocol_id":"rational-discovery-rehearsal-v1" if rehearsal else "rational-discovery-prospective-v1",
      "source_commit":os.popen("git -C '"+str(ROOT)+"' rev-parse HEAD").read().strip(),
      "execution_program_dir":str(PACKAGE.resolve()),
      "program_budget":{"program_id":"rational-discovery-rehearsal-v1-20261130" if rehearsal else "rational-discovery-prospective-20261130","ledger_dir":str((LEDGER/("rational-discovery-rehearsal-v1-20261130" if rehearsal else "rational-discovery-prospective-20261130")).resolve()),
            "max_lifetime_invocations":len(phase_runs),"max_lifetime_cpu_seconds":2200,"max_lifetime_wall_seconds":2100},
      "limits":{"max_invocations":len(phase_runs),"max_total_cpu_seconds":2200,"max_total_wall_seconds":2100,
          "max_cpu_seconds":117,"max_wall_seconds":117,"max_address_space_bytes":512*1024*1024,
          "max_stdin_bytes":1024*1024,"max_output_bytes":8*1024*1024,"max_file_bytes":16*1024*1024},
      "artifacts":artifacts,"pipeline_descriptor":descriptor,"preflight_qualification":qualification,
      "controls":controls,"run_matrix":matrix,"runs":phase_runs,"phase_plan":phase_plan,
      "frozen_artifacts":artifacts}
    source=OUT/"protocol-source.json"; dump(source,protocol)
    if not rehearsal:
        train_x = read_x(training_paths["task_A"])
        heldout_x = read_x(assessment_paths["task_A"])
        freeze_record = {
            "study_id": "rational-discovery-prospective-20261130-v1",
            "base_sha": protocol["source_commit"],
            "targets": ["A", "B"],
            "generator_mode": "target" if os.environ.get("GENETIK_REHEARSAL_ONLY") != "1" else "synthetic_rehearsal",
            "data_rule": {
                "domain": [-1.0, 1.0],
                "training_count": 15,
                "training_x_rule": "-1 + (i + 0.25) * (2/15), i=0..14",
                "heldout_count": 16,
                "heldout_x_rule": "-1 + (i + 0.75) * (2/16), i=0..15",
                "same_x_inputs_for_both_tasks": True,
                "disjoint_splits": set(train_x).isdisjoint(heldout_x),
                "noiseless": True,
                "equations_sealed_in_generator_and_assessor": True,
            },
            "input_sha256": {c: {"training": training_hashes[c], "assessment": assessment_hashes[c]}
                             for c in CONTROLS},
            "search": {
                "method_control": ["ordinary_lm"],
                "seeds": list(SEEDS),
                "diagnostic_rational_control": {"per_task": 1, "maximum_numerator_degree": 2, "maximum_denominator_degree": 2, "excluded_from_population": True},
                "run_order": [{k:r[k] for k in ("run_id", "control_id", "method", "seed")} for r in matrix],
                "population": 12,
                "max_candidate_evaluations": 48,
                "cpu_per_search": 1,
                "internal_wall_seconds": 114,
                "outer_child_cpu_and_wall_seconds": 117,
                "supervisor_overhead_cpu_seconds": 8,
                "supervisor_overhead_wall_seconds": 3,
                "max_address_space_bytes": 536870912,
                "grammar": {"operators": ["+", "-", "*", "/"],
                            "continuous_probability": 1.0, "constant_bounds": [-8.0, 8.0],
                            "initial_max_depth": 8, "mutation_max_depth": 8,
                            "expression_limits": {"nodes": 25, "depth": 8, "constant_magnitude": 8.0}},
                "fitting": {"method": "Levenberg-Marquardt", "rank_tolerance": 1e-10,
                            "lower": -8.0, "upper": 8.0,
                            "initial_step": 1.0, "minimum_step": 1e-6, "max_loss_attempts": 64,
                            "max_sweeps": 32, "max_proposals": 2048, "max_iterations": 64,
                            "max_objective_evaluations": 64, "max_jacobian_evaluations": 64,
                            "max_mathematical_operations": 1000000, "loss_tolerance": 1e-24},
            },
            "offline_diagnostics": {
                "trace_records": ["initialization trees", "mutation and crossover outputs",
                                  "pre-fit and post-fit trees", "generation/origin", "fit stop and loss work",
                                  "fitted candidate population membership", "population survivors"],
                "trace_target_blind": True,
                "trace_capture_limit_bytes": 8388608,
                "capable_tree_rule": "assign every existing constant occurrence independently within [-8,8]; require exact symbolic rational identity to the target and preserve every division restriction by requiring each original divisor be nonzero and defined over closed [-1,1]",
                "witness_decision": "only an explicit bounded coefficient witness is positive; solver timeout, unsupported tree, trace truncation, or no returned witness is uncertain/not established, never evidence that no capable tree appeared",
                "exact_equivalence_rule": "exact symbolic rational identity plus all original division restrictions valid over closed [-1,1]",
                "whole_domain_rule": "report whether every original divisor is defined and nonzero over closed [-1,1]",
                "candidate_trace_coverage": "report observed initialization, variation, fit, and survivor records; retain trace completeness and byte count per process",
            },
            "rational_control": {
                "fitter": "fitRationalFunction, deterministic bounded rational fitter",
                "runs": 2,
                "per_task": 1,
                "maximum_numerator_degree": 2,
                "maximum_denominator_degree": 2,
                "refine_with_lm": True,
                "training_inputs_only": True,
                "excluded_from_genetic_population": True,
            },
            "recovery": {"normalized_rmse": "heldout RMSE / max(1, training-target RMS)",
                         "threshold": 1e-6},
        }
        dump(OUT/"study-protocol.json", freeze_record)
    # All deterministic relationships knowable before freeze are checked now:
    # exact canonical order/bindings, training-only runner surface, descriptor,
    # role/hash identities and complete bounded phase plan. This bounded-program
    # mode obtains its verified receipt after the admitted preflight stages; a
    # pre-existing receipt is intentionally optional for this supported mode.
    binding_keys=("run_id","control_id","method","seed")
    assert [{k:r[k] for k in binding_keys} for r in spec["runs"]]==[
      {k:r[k] for k in binding_keys} for r in preflight_matrix]
    for row in runner_specs:
        encoded = json.dumps(row, sort_keys=True).lower()
        assert "assessment" not in encoded, "runner-visible manifest leaked assessment metadata"
    assert runner_manifest["runs"]==[
      {**{k:r[k] for k in ("run_id","control_id","method","seed")},
       "training_artifact":next(c["training"]["id"] for c in pf_controls if c["id"]==r["control_id"])} for r in preflight_matrix]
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
