#!/usr/bin/env python3
"""Prepare additive offline finalization from frozen campaign receipts only."""
import copy
import hashlib
import json
import argparse
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
OLD = STUDY / "frozen-program"
OUT = STUDY / "postrun-v2"
RUNS = OUT / "configs"
FINAL = STUDY / "outputs" / "final-v2"
RESULTS = STUDY / "results" / "final-v2"
PROGRAM_ID = "three-framework-symbolic-benchmark-20261204-postrun-v2"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=("v2", "v3", "v4", "v5", "v6", "v7"), default="v2")
    tag = parser.parse_args().version
    out = STUDY / f"postrun-{tag}"
    run_configs = out / "configs"
    final = STUDY / "outputs" / f"final-{tag}"
    results = STUDY / "results" / f"final-{tag}"
    prefix = f"postrun-{tag}"
    program_id = f"three-framework-symbolic-benchmark-20261204-{prefix}"
    if (out / "frozen-program").exists():
        raise SystemExit(f"preserving already frozen post-run package: {out / 'frozen-program'}")
    original = json.loads((OLD / "program.json").read_text())
    program = copy.deepcopy(original)
    post_assess = STUDY / "source" / "assess_postrun.py"
    post_dispatch = STUDY / "source" / "dispatch_postrun.py"
    program["protocol_id"] = program_id
    program["source_commit"] = original["source_commit"]
    program["program_budget"] = {
        "program_id": program_id,
        "ledger_dir": str(Path.home() / ".local/state/genetik/research-process-ledgers" / program_id),
        "max_lifetime_invocations": 4,
        "max_lifetime_cpu_seconds": 272,
        "max_lifetime_wall_seconds": 260,
    }
    program["limits"].update({
        "max_invocations": 4,
        "max_cpu_seconds": 60,
        "max_wall_seconds": 60,
        "max_total_cpu_seconds": 272,
        "max_total_wall_seconds": 260,
    })

    # Keep every original input/runtime pin, update only the corrected assessor,
    # and pin this regression and the four additive stage configurations.
    for artifact in program["artifacts"]:
        path = Path(artifact["path"])
        if artifact["id"] == "source-assess":
            artifact["path"] = str(post_assess.resolve())
            artifact["sha256"] = sha(post_assess)
        elif artifact["id"] == "source-dispatch":
            artifact["path"] = str(post_dispatch.resolve())
            artifact["sha256"] = sha(post_dispatch)
    test_path = STUDY / "source" / "test_postrun_assessor.py"
    program["artifacts"].append({
        "id": "source-postrun-assessor-regression",
        "path": str(test_path.resolve()),
        "role": "source",
        "sha256": sha(test_path),
    })
    builder_path = Path(__file__).resolve()
    program["artifacts"].append({
        "id": "source-postrun-package-builder",
        "path": str(builder_path),
        "role": "source",
        "sha256": sha(builder_path),
    })
    for item in program["command"]["runtime_files"]:
        path = Path(item["path"]).resolve()
        if path == (STUDY / "source" / "assess.py").resolve():
            item["path"] = str(post_assess.resolve())
            item["sha256"] = sha(post_assess)
        elif path == (STUDY / "source" / "dispatch.py").resolve():
            item["path"] = str(post_dispatch.resolve())
            item["sha256"] = sha(post_dispatch)
    program["command"]["args"] = [
        str(post_dispatch.resolve()) if arg == str((STUDY / "source" / "dispatch.py").resolve()) else arg
        for arg in program["command"]["args"]
    ]

    base = json.loads((STUDY / "plan" / "run-configs" / "freeze-training-winners.json").read_text())
    freeze = copy.deepcopy(base)
    freeze["output_path"] = str((final / "frozen-winners.jsonl").resolve())
    configs = {
        f"{prefix}-freeze-training-winners": freeze,
    }
    score = json.loads((STUDY / "plan" / "run-configs" / "independent-heldout-scorer.json").read_text())
    score["frozen_winners_path"] = str((final / "frozen-winners.jsonl").resolve())
    score["assessment_path"] = str((final / "assessment.jsonl").resolve())
    configs[f"{prefix}-independent-heldout-scorer"] = score
    aggregate = json.loads((STUDY / "plan" / "run-configs" / "scorecard-aggregator.json").read_text())
    aggregate["assessment_path"] = str((final / "assessment.jsonl").resolve())
    aggregate["aggregate_path"] = str((results / "aggregate.json").resolve())
    aggregate["scorecard_path"] = str((results / "SCORECARD.md").resolve())
    configs[f"{prefix}-scorecard-aggregator"] = aggregate
    verify = json.loads((STUDY / "plan" / "run-configs" / "final-offline-verifier.json").read_text())
    verify["frozen_winners_path"] = str((final / "frozen-winners.jsonl").resolve())
    verify["assessment_path"] = str((final / "assessment.jsonl").resolve())
    verify["aggregate_path"] = str((results / "aggregate.json").resolve())
    verify["scorecard_path"] = str((results / "SCORECARD.md").resolve())
    verify["checksum_path"] = str((results / "DERIVED-SHA256SUMS").resolve())
    configs[f"{prefix}-final-offline-verifier"] = verify

    ids = list(configs)
    for run_id, config in configs.items():
        config["protocol_root"] = str(OLD.resolve())
        config_path = run_configs / f"{run_id}.json"
        write(config_path, config)
        program["artifacts"].append({
            "id": f"config-{run_id}", "path": str(config_path.resolve()),
            "role": "run-config", "sha256": sha(config_path),
        })
    phases = [
        {"phase_id": "preflight", "run_ids": []},
        {"phase_id": "campaign", "run_ids": []},
        {"phase_id": "verification", "run_ids": [ids[0]]},
        {"phase_id": "scoring", "run_ids": [ids[1]]},
        {"phase_id": "aggregation", "run_ids": [ids[2]]},
        {"phase_id": "recovery", "run_ids": [ids[3]]},
    ]
    program["phase_plan"] = phases
    final_stages = ("verification", "scoring", "aggregation", "recovery")
    program["runs"] = [
        {"run_id": run_id, "phase_id": stage_id,
         "stdin_artifact": f"config-{run_id}",
         "max_cpu_seconds": 60, "max_wall_seconds": 60,
         "max_supervisor_cpu_seconds": 8}
        for stage_id, run_id in zip(final_stages, ids)
    ]
    program_path = out / "program-source.json"
    write(program_path, program)
    print(json.dumps({
        "program_source": str(program_path),
        "program_id": program_id,
        "postrun_invocations": 4,
        "preserved_campaign_run_ids": len(base["run_ids"]),
        "assessor_sha256": sha(STUDY / "source" / "assess.py"),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
