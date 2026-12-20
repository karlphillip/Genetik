#!/usr/bin/env python3
"""Freeze a descriptor-bound competitive benchmark and complete budgets."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import shutil
from pathlib import Path
from runtime_contract import configured_path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
STUDY = ROOT / "research/competitive_benchmark_post_pr133_20261219"
PROGRAM = "three-framework-after-pr133-20261219-v1"


def required_runtime_path(name: str, env_name: str) -> Path:
    raw = os.environ.get(env_name)
    if not raw:
        raise RuntimeError(f"set {env_name} to the pinned {name} path")
    # Preserve virtual-environment interpreter symlinks. Resolving
    # venv/bin/python to /usr/bin/python drops the environment's site-packages.
    try:
        return configured_path(raw, env_name)
    except ValueError as error:
        raise RuntimeError(str(error)) from error


PY = Path(sys.executable).resolve(strict=True)
TASKSET = Path(shutil.which("taskset") or "").resolve(strict=True)
PYSR_PY = required_runtime_path("PySR Python", "GENETIK_PYSR_PYTHON")
OPERON_PY = required_runtime_path("PyOperon Python", "GENETIK_PYOPERON_PYTHON")
JULIA = required_runtime_path("Julia", "GENETIK_JULIA")
JPROJ = required_runtime_path("Julia project", "GENETIK_JULIA_PROJECT")
JDEPOT = required_runtime_path("Julia depot", "GENETIK_JULIA_DEPOT")
GENETIK = required_runtime_path("Genetik benchmark executable", "GENETIK_BENCHMARK_EXECUTABLE")
OPERON_EXTENSION = required_runtime_path("PyOperon extension", "GENETIK_PYOPERON_EXTENSION")


def runtime_manifest() -> dict:
    return {"genetik_executable": str(GENETIK), "pysr_python": str(PYSR_PY),
            "operon_python": str(OPERON_PY), "julia_executable": str(JULIA),
            "julia_project": str(JPROJ), "julia_depot": str(JDEPOT)}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write(path, value):
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def add(artifacts, seen, ident, path, role, **extra):
    path = Path(path).resolve()
    if ident in seen:
        return seen[ident]
    existing = next((item for item in artifacts if Path(item["path"]).resolve() == path), None)
    if existing is not None:
        seen[ident] = existing
        return existing
    row = {"id": ident, "path": str(path), "sha256": sha(path), "role": role, **extra}
    artifacts.append(row); seen[ident] = row
    return row


def make_runtime_lock():
    pysr = subprocess.run([str(PYSR_PY), "-m", "pip", "freeze", "--all"], check=True,
        stdout=subprocess.PIPE, text=True, env={"PATH": "/usr/bin:/bin"}).stdout.splitlines()
    operon = subprocess.run([str(OPERON_PY), "-m", "pip", "freeze", "--all"], check=True,
        stdout=subprocess.PIPE, text=True, env={"PATH": "/usr/bin:/bin"}).stdout.splitlines()
    return {"system_python": sys.version, "python_executable_sha256": sha(PY),
        "pysr_python": str(PYSR_PY), "pysr_python_sha256": sha(PYSR_PY),
        "pysr_packages": pysr, "pyoperon_python": str(OPERON_PY),
        "pyoperon_python_sha256": sha(OPERON_PY), "pyoperon_packages": operon,
        "julia": str(JULIA), "julia_sha256": sha(JULIA),
        "julia_project": str(JPROJ), "julia_depot_precedence": "study-local overlay, then explicit runtime depot"}


def main():
    matrix = json.loads((STUDY / "plan/matrix.json").read_text(encoding="utf-8"))
    out = STUDY / "plan"; configs = out / "run-configs"
    configs.mkdir(parents=True, exist_ok=True)
    (STUDY / "outputs/raw").mkdir(parents=True, exist_ok=True)
    (STUDY / "runtime-home").mkdir(parents=True, exist_ok=True)
    (STUDY / "julia-depot").mkdir(parents=True, exist_ok=True)
    artifacts, seen, runs = [], {}, []
    phases = {x: [] for x in ("preflight", "campaign", "verification", "scoring", "aggregation", "recovery")}

    source_names = ("dispatch.py", "pipeline_stage.py", "run_genetik.cpp", "run_pysr.py", "run_operon.py",
        "independent_eval.py", "capture_pysr_hof.py", "assess.py", "generate_data.py",
        "prepare_matrix.py", "prepare_program.py", "prepare_admission.py",
        "test_export_contracts.py")
    for name in source_names:
        add(artifacts, seen, "source-" + Path(name).stem, STUDY / "source" / name, "pipeline-dependency")
    for item in matrix["artifacts"]:
        add(artifacts, seen, item["id"], item["path"], item["role"], **({"control_id": item["control_id"]} if item.get("control_id") else {}))

    lock_path = out / "environment-lock.json"; write(lock_path, make_runtime_lock())
    add(artifacts, seen, "environment-lock", lock_path, "pipeline-dependency")
    compile_record = out / "compiler-build.json"
    write(compile_record, {"compiler": subprocess.run(["g++", "--version"], check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()[0],
        "cmake": subprocess.run(["cmake", "--version"], check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()[0],
        "flags": "-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread",
        "command": "g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -I genetik source/run_genetik.cpp",
        "binary_sha256": sha(GENETIK), "host": platform.platform(), "machine": platform.machine()})
    add(artifacts, seen, "compiler-build-record", compile_record, "pipeline-dependency")

    runtime_paths = [PY, TASKSET, PYSR_PY, OPERON_PY, JULIA, JPROJ / "Project.toml", JPROJ / "Manifest.toml", GENETIK,
        OPERON_EXTENSION]
    for i, path in enumerate(runtime_paths):
        role = "pipeline-executable" if Path(path).resolve() == TASKSET.resolve() else "pipeline-dependency"
        add(artifacts, seen, f"runtime-{i:02d}", path, role)
    for ident, path in (("execution-gate", ROOT / "scripts/research_execution.py"),
                         ("admission-tool", ROOT / "scripts/scientific_pipeline_preflight.py"),
                         ("pipeline-module", ROOT / "scripts/research_pipeline.py")):
        add(artifacts, seen, ident, path, "pipeline-dependency" if ident == "pipeline-module" else ident)

    allowed = sorted(os.sched_getaffinity(0)); cpu = allowed[0]
    stage_env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "TZ": "UTC",
        "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
        "PYTHONNOUSERSITE": "1", "HOME": str((STUDY / "runtime-home").resolve()),
        "JULIA_DEPOT_PATH": f"{STUDY}/julia-depot:{JDEPOT}"}
    pycmd = [str(TASKSET.resolve()), "-c", str(cpu), str(PY.resolve()), str((STUDY / "source/pipeline_stage.py").resolve())]
    dependencies = [a["id"] for a in artifacts if a["role"] == "pipeline-dependency"]
    stages = {
      "runner": {"argv": pycmd + ["runner", "--manifest", "{run_manifest}", "--output", "{candidate_outputs}"],
        "input_roles": ["run_manifest"], "output_roles": ["candidate_outputs"]},
      "verifier": {"argv": pycmd + ["verifier", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--output", "{verified_receipts}"],
        "input_roles": ["run_manifest", "candidate_outputs"], "output_roles": ["verified_receipts"]},
      "scorer": {"argv": pycmd + ["scorer", "--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--verified-receipts", "{verified_receipts}", "--assessment-bundle", "{assessment_bundle}", "--execution-receipts", "{execution_receipts}", "--output", "{scores_output}"],
        "input_roles": ["run_manifest", "candidate_outputs", "verified_receipts", "assessment_bundle", "execution_receipts"], "output_roles": ["scores_output"]},
      "aggregator": {"argv": pycmd + ["aggregator", "--manifest", "{run_manifest}", "--scores-input", "{scores_input}", "--output", "{report_output}"],
        "input_roles": ["run_manifest", "scores_input"], "output_roles": ["report_output"]}}
    for name, stage in stages.items():
        stage.update({"executable_artifact": "runtime-01", "entrypoint_artifact": "source-pipeline_stage",
            "environment": stage_env, "version": "competitive-pipeline-v1",
            "runtime_identity": f"CPython 3.12.3, descriptor-bound stages, single CPU {cpu}",
            "dependencies": [x for x in dependencies if x not in ("runtime-01", "source-pipeline_stage")]})
    from research_pipeline import descriptor_digest, pipeline_identity
    descriptor = {"schema": 1, "stages": stages}; descriptor["sha256"] = descriptor_digest(descriptor)
    identity = pipeline_identity(descriptor)

    controls, run_matrix = [], []
    by_task = {w["id"]: w for w in matrix["workloads"]}
    for task, w in by_task.items():
        train = next(a for a in matrix["artifacts"] if a["id"] == f"{task}-training")
        test = next(a for a in matrix["artifacts"] if a["id"] == f"{task}-assessment")
        controls.append({"id": task, "training_artifact": train["id"], "training_sha256": train["sha256"],
            "assessment_artifact": test["id"], "assessment_sha256": test["sha256"]})
    for item in matrix["runs"]:
        run_matrix.append({"run_id": item["run_id"], "control_id": item["task"],
            "method": item["configuration"], "seed": item["seed"],
            "training_artifact": item["training_artifact"], "assessment_artifact": item["assessment_artifact"]})

    def run(run_id, phase, stage, binds, cpu_cap, wall_cap, supervisor_cpu=3,
            address_space_bytes=512*1024**2):
        record = {"run_id": run_id, "phase_id": phase, "stage_id": stage, "slot_bindings": binds,
            "stdin_artifact": None, "max_cpu_seconds": cpu_cap, "max_wall_seconds": wall_cap,
            "max_supervisor_cpu_seconds": supervisor_cpu,
            "max_address_space_bytes": address_space_bytes}
        runs.append(record); phases[phase].append(run_id); return record

    # Four descriptor-bound stages are exercised by the synthetic admission gate.
    preflight_inputs = {"runner": "inputs/preflight-runner.json", "verifier": "inputs/preflight-verifier.json",
        "scorer": "inputs/preflight-scorer.json", "aggregator": "inputs/preflight-aggregator.json"}
    run("preflight-runner", "preflight", "runner", {"run_manifest": {"kind": "controller_file", "path": preflight_inputs["runner"]}}, 117, 117)
    run("preflight-verifier", "preflight", "verifier", {"run_manifest": {"kind": "controller_file", "path": preflight_inputs["verifier"]},
        "candidate_outputs": {"kind": "run_output", "run_id": "preflight-runner", "slot": "candidate_outputs"}}, 20, 30)
    run("preflight-scorer", "preflight", "scorer", {"run_manifest": {"kind": "controller_file", "path": preflight_inputs["scorer"]},
        "candidate_outputs": {"kind": "run_output", "run_id": "preflight-runner", "slot": "candidate_outputs"},
        "verified_receipts": {"kind": "run_output", "run_id": "preflight-verifier", "slot": "verified_receipts"},
        "assessment_bundle": {"kind": "controller_file", "path": "inputs/preflight-assessment.json"},
        "execution_receipts": []}, 20, 30)
    run("preflight-aggregator", "preflight", "aggregator", {"run_manifest": {"kind": "controller_file", "path": preflight_inputs["aggregator"]},
        "scores_input": {"kind": "run_output", "run_id": "preflight-scorer", "slot": "scores_output"}}, 20, 30)

    qual_dir = STUDY / "inputs/qualification"; qual_dir.mkdir(parents=True, exist_ok=True)
    for family, dims in (("historical", 1), ("recent", 2)):
        train = qual_dir / f"{family}-training.csv"
        if not train.exists():
            with train.open("w", encoding="utf-8") as f:
                f.write(",".join([*(f"x{i}" for i in range(dims)), "y"]) + "\n")
                for i in range(32):
                    x = -1 + 2*i/31; xs = [x] + ([((i*17)%31)/15-1] if dims > 1 else [])
                    f.write(",".join([*(format(v, ".17g") for v in xs), format(.25+.5*x, ".17g")]) + "\n")
        add(artifacts, seen, f"qualification-{family}", train, "preflight-input")
        syms = "add,sub,mul,div,sin" if family == "historical" else "add,sub,mul,div,sin,cos,exp,log,sqrt"
        for config in ("A", "B", "C", "PySR", "PyOperon"):
            rid = f"qual-{family}-{config.lower()}"; fw = "Genetik" if config in ("A", "B", "C") else config
            profile = {"Genetik": (30, 40, 36, 3), "PySR": (135, 205, 198, 8),
                       "PyOperon": (65, 90, 83, 8)}[fw]
            cfg = {"kind": "search", "run_id": rid, "task": f"qualification_{family}", "framework": fw,
                "config": config, "configuration": config,
                "training_artifact": f"qualification-{family}",
                "seed": 202612190900 + max(0, len(phases["preflight"]) - 4),
                "training_path": str(train.resolve()), "training_sha256": sha(train),
                "grammar_family": family, "operon_symbols": syms, "search_seconds": 52,
                "process_seconds": profile[2], "output_directory": str((STUDY / "outputs/qualification" / rid).resolve()),
                "runtime": runtime_manifest()}
            cp = configs / f"{rid}.json"; write(cp, cfg); add(artifacts, seen, f"manifest-{rid}", cp, "run-manifest")
            run(rid, "preflight", "runner", {"run_manifest": {"kind": "artifact", "artifact_id": f"manifest-{rid}"}},
                profile[0], profile[1], profile[3], 4*1024**3 if fw == "PySR" else 512*1024**2)
    qual_manifest = out / "manifests/qualification.json"
    qual_runs = []
    for ordinal, (fam, c) in enumerate((fam,c) for fam in ("historical", "recent") for c in ("A", "B", "C", "PySR", "PyOperon")):
        train = qual_dir / f"{fam}-training.csv"
        qual_runs.append({"run_id": f"qual-{fam}-{c.lower()}", "task": f"qualification_{fam}",
            "task_family": fam, "framework": "Genetik" if c in {"A", "B", "C"} else c,
            "configuration": c, "seed": 202612190900+ordinal,
            "training_path": str(train.resolve()), "training_artifact": f"qualification-{fam}",
            "training_sha256": sha(train)})
    write(qual_manifest, {"qualification": True, "runs": qual_runs})
    add(artifacts, seen, "manifest-qualification-check", qual_manifest, "run-manifest")
    qual_refs = [{"kind": "run_output", "run_id": r["run_id"], "slot": "candidate_outputs"} for r in qual_runs]
    run("qualify-adapters", "preflight", "verifier", {"run_manifest": {"kind": "artifact", "artifact_id": "manifest-qualification-check"},
        "candidate_outputs": qual_refs}, 60, 90)

    for item in matrix["runs"]:
        rid, config = item["run_id"], item["configuration"]
        fw = "Genetik" if config in ("A", "B", "C") else config
        if fw == "Genetik":
            outer_cpu, outer_wall, process_wall, supervisor_cpu = 30, 40, 36, 3
        elif fw == "PySR":
            outer_cpu, outer_wall, process_wall, supervisor_cpu = 135, 205, 198, 8
        else:
            outer_cpu, outer_wall, process_wall, supervisor_cpu = 65, 90, 83, 8
        cfg = {"kind": "search", "run_id": rid, "task": item["task"], "framework": fw,
            "config": config, "configuration": config, "seed": item["seed"],
            "training_artifact": item["training_artifact"],
            "training_path": item["training_path"],
            "training_sha256": item["training_sha256"], "task_family": item["task_family"],
            "grammar_family": item["grammar_family"], "operon_symbols": item["operon_symbols"],
            "search_seconds": 52, "process_seconds": process_wall,
            "output_directory": str((STUDY / "outputs/raw" / rid).resolve()),
            "runtime": runtime_manifest()}
        cp = configs / f"{rid}.json"; write(cp, cfg); add(artifacts, seen, f"manifest-{rid}", cp, "run-manifest")
        run(rid, "campaign", "runner", {"run_manifest": {"kind": "artifact", "artifact_id": f"manifest-{rid}"}},
            outer_cpu, outer_wall, supervisor_cpu,
            4*1024**3 if fw == "PySR" else 512*1024**2)

    verify_manifest = out / "manifests/verify.json"
    write(verify_manifest, {"runs": [{k: r[k] for k in ("run_id", "task", "task_family", "configuration", "seed", "training_path", "training_sha256", "training_artifact")} for r in matrix["runs"]]})
    add(artifacts, seen, "manifest-verify", verify_manifest, "run-manifest")
    all_refs = [{"kind": "run_output", "run_id": r["run_id"], "slot": "candidate_outputs"} for r in matrix["runs"]]
    run("verify-candidates", "verification", "verifier", {"run_manifest": {"kind": "artifact", "artifact_id": "manifest-verify"},
        "candidate_outputs": all_refs}, 180, 240)

    assessment_index = out / "assessment-bundle.json"
    datasets = {}
    for task in matrix["workloads"]:
        name = task["id"]
        item = next(a for a in matrix["artifacts"] if a["id"] == f"{name}-assessment")
        datasets[name] = {"id": item["id"], "path": item["path"], "sha256": item["sha256"]}
    write(assessment_index, {"datasets": datasets})
    add(artifacts, seen, "assessment-bundle-index", assessment_index, "assessment", control_id="all-assessments")
    score_manifest = out / "manifests/score-all.json"
    scoring_runs = [{**{k: r[k] for k in ("run_id", "task", "task_family", "configuration", "seed", "training_path", "training_sha256")},
        "assessment_artifact": r["assessment_artifact"], "assessment_sha256": r["assessment_sha256"]}
        for r in matrix["runs"]]
    write(score_manifest, {"runs": scoring_runs})
    add(artifacts, seen, "manifest-score-all", score_manifest, "run-manifest")
    run("score-heldout", "scoring", "scorer", {"run_manifest": {"kind": "artifact", "artifact_id": "manifest-score-all"},
        "candidate_outputs": all_refs,
        "verified_receipts": {"kind": "run_output", "run_id": "verify-candidates", "slot": "verified_receipts"},
        "assessment_bundle": {"kind": "artifact", "artifact_id": "assessment-bundle-index"},
        "execution_receipts": [{"kind": "run_receipt", "run_id": row["run_id"]}
                                for row in matrix["runs"]]}, 300, 360)

    agg_manifest = out / "manifests/aggregate.json"
    write(agg_manifest, {"tasks": [w["id"] for w in matrix["workloads"]], "configurations": ["A","B","C","PySR","PyOperon"]})
    add(artifacts, seen, "manifest-aggregate", agg_manifest, "run-manifest")
    run("aggregate-results", "aggregation", "aggregator", {"run_manifest": {"kind": "artifact", "artifact_id": "manifest-aggregate"},
        "scores_input": {"kind": "run_output", "run_id": "score-heldout", "slot": "scores_output"}}, 120, 180)

    stage_deps = [a["id"] for a in artifacts if a["role"] == "pipeline-dependency"]
    for stage in stages.values(): stage["dependencies"] = stage_deps
    descriptor["sha256"] = descriptor_digest(descriptor)
    identity = pipeline_identity(descriptor)
    source_artifacts = [dict(x) for x in artifacts]
    spec_path = out / "synthetic-pipeline-preflight.json"
    spec = {"schema": 1, "preflight_id": "three-framework-post-pr133-synthetic-v1",
        "protocol_binding_sha256": "0" * 64, "pipeline_descriptor_sha256": descriptor["sha256"],
        "controls": [], "runs": run_matrix, "expected_run_count": len(run_matrix),
        "limits": {"wall_seconds": 180, "cpu_seconds": 180, "address_space_bytes": 512*1024**2,
                   "output_bytes": 16*1024**2}}
    for index, control in enumerate(controls):
        dims = next(r["dimensions"] for r in matrix["runs"] if r["task"] == control["id"])
        tr = [{"inputs": [float(i+j) for j in range(dims)], "expected": 0} for i in range(4)]
        te = [{"inputs": [float(i+j+0.5) for j in range(dims)], "expected": 0} for i in range(3)]
        spec["controls"].append({"id": control["id"],
            "protocol_training_artifact": control["training_artifact"], "protocol_training_sha256": control["training_sha256"],
            "protocol_assessment_artifact": control["assessment_artifact"], "protocol_assessment_sha256": control["assessment_sha256"],
            "training": {"id": f"synthetic-{control['id']}-training", "synthetic_rows": tr},
            "assessment": {"id": f"synthetic-{control['id']}-assessment", "synthetic_rows": te}})
    # Write a provisional synthetic spec before pinning it; prepare_admission.py
    # replaces only its protocol-binding digest before the immutable freeze.
    write(spec_path, spec)
    add(artifacts, seen, "synthetic-preflight-spec", spec_path, "preflight-spec")

    # The stage execution environment is fully pinned and does not inherit user state.
    env = {**stage_env, "PYTHONPATH": str((STUDY / "source").resolve()),
        "PYTHON_JULIAPKG_EXE": str(JULIA.resolve()), "PYTHON_JULIAPKG_PROJECT": str(JPROJ.resolve()),
        "PYTHON_JULIACALL_THREADS": "1", "JULIA_NUM_THREADS": "1", "JULIA_CPU_THREADS": "1"}
    total_cpu = sum(r["max_cpu_seconds"] + r["max_supervisor_cpu_seconds"] for r in runs)
    total_wall = sum(r["max_wall_seconds"] + 3 for r in runs)
    program = {"schema": 1, "kind": "bounded_program", "protocol_id": PROGRAM,
        "source_commit": "cd0818bc04604df6aa29d09409dfd3d02efd9178", "artifacts": artifacts,
        "pipeline_descriptor": descriptor, "pipeline_identity": identity,
        "limits": {"max_invocations": len(runs), "max_address_space_bytes": 512*1024**2,
            "max_run_address_space_bytes": 4*1024**3,
            "max_cpu_seconds": 360, "max_wall_seconds": 360, "max_total_cpu_seconds": 18_000,
            "max_total_wall_seconds": 25_200, "max_stdin_bytes": 65536,
            "max_output_bytes": 16*1024**2, "max_file_bytes": 1024**3},
        "program_budget": {"program_id": PROGRAM,
            "ledger_dir": str((Path.home()/".local/state/genetik/research-process-ledgers"/PROGRAM).resolve()),
            # Nine prior reservations remain charged in the canonical ledger;
            # keep the new 273-slot frozen matrix intact and authorize its full
            # lifetime total without resetting historical accounting.
            "max_lifetime_invocations": 282, "max_lifetime_cpu_seconds": 18_000,
            "max_lifetime_wall_seconds": 25_200},
        "phase_plan": [{"phase_id": phase, "run_ids": ids} for phase, ids in phases.items()],
        "preflight_qualification": {"stage_run_ids": {"runner":"preflight-runner","verifier":"preflight-verifier","scorer":"preflight-scorer","aggregator":"preflight-aggregator"},
            "expected_control_count": len(controls), "expected_score_run_ids": [x["run_id"] for x in run_matrix],
            "expected_score_bindings": [{k:x[k] for k in ("run_id","control_id","method","seed")} for x in run_matrix],
            "spec_artifact_id": "synthetic-preflight-spec"},
        "runs": runs}

    # Preflight input controller files are written only after this protocol is frozen.
    descriptor_record = {"schema": 1, "descriptor": descriptor, "pipeline_identity": identity}
    write(out / "pipeline-descriptor.json", descriptor_record)
    write(out / "bounded-program.json", program)
    write(out / "resource-plan.json", {"runs": len(runs), "phase_counts": {k: len(v) for k,v in phases.items()},
        "charged_cpu_seconds": total_cpu, "charged_wall_seconds": total_wall,
        "cpu_contingency_seconds": 18_000-total_cpu, "wall_contingency_seconds": 25_200-total_wall,
        "assessment_rows_opened": False, "source_commit": program["source_commit"]})
    write(out / "admission-identity.json", {"protocol_id": PROGRAM, "controls": controls,
        "run_matrix": run_matrix, "descriptor_sha256": descriptor["sha256"], "source_commit": program["source_commit"]})
    print(json.dumps({"runs":len(runs),"phase_counts":{k:len(v) for k,v in phases.items()},
        "charged_cpu_seconds":total_cpu,"charged_wall_seconds":total_wall,
        "cpu_contingency_seconds":18_000-total_cpu,"wall_contingency_seconds":25_200-total_wall,
        "assessment_rows_opened":False,"descriptor_sha256":descriptor["sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
