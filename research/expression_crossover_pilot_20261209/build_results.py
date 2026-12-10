#!/usr/bin/env python3
"""Package the frozen run evidence and derived scorecards without rerunning search."""
import csv
import hashlib
import json
import pathlib
import shutil

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results-r02"
LIVE = pathlib.Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209")
LEDGER = pathlib.Path("/home/karlphillip/.local/state/genetik/research-process-ledgers/expression-crossover-pilot-20261209-v2")
ASSESS = LIVE / "offline-assessment-r02-timed"
PROGRAM = LIVE / "program-r02"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows, columns):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader(); w.writerows(rows)


def main():
    if RESULTS.exists(): raise SystemExit(f"refusing to overwrite {RESULTS}")
    RESULTS.mkdir(parents=True)
    (RESULTS / "program").mkdir()
    shutil.copy2(PROGRAM / "program.json", RESULTS / "program/program.json")
    shutil.copy2(PROGRAM / "PROGRAM.sha256", RESULTS / "program/PROGRAM.sha256")
    shutil.copytree(PROGRAM / "runs", RESULTS / "program/runs")
    shutil.copytree(LIVE / "inputs-r02", RESULTS / "program/inputs")
    shutil.copy2(LIVE / "preflight-r02/receipt.json", RESULTS / "program/preflight-receipt.json")
    (RESULTS / "ledger").mkdir()
    for name in ("process-budget.json", "process-events.jsonl"):
        shutil.copy2(LEDGER / name, RESULTS / "ledger" / name)
    (RESULTS / "controller").mkdir()
    shutil.copy2(LIVE / "controller-r02/search-launches.jsonl", RESULTS / "controller/search-launches.jsonl")
    (RESULTS / "offline-assessment").mkdir()
    for name in ("verified-exports.json", "heldout-scores.json", "aggregate.json", "offline-assessment-receipt.json"):
        shutil.copy2(ASSESS / name, RESULTS / "offline-assessment" / name)

    scores = json.loads((RESULTS / "offline-assessment/heldout-scores.json").read_text())
    aggregate = json.loads((RESULTS / "offline-assessment/aggregate.json").read_text())
    pairs = aggregate["outcomes"]["paired_rows"]
    write_csv(RESULTS / "HELDOUT-PAIRS.csv", pairs, ["task_id", "seed", "baseline_nrmse", "optin_nrmse", "paired_nrmse_change", "baseline_recovered", "optin_recovered", "recovery_change", "baseline_equation", "optin_equation", "baseline_nodes", "optin_nodes"])
    primary = aggregate["outcomes"]["primary_metric_paired_training_mse_at_matched_candidate_evaluations"]
    write_csv(RESULTS / "PRIMARY-METRIC.csv", primary, ["task_id", "seed", "status", "matched_candidate_evaluations", "baseline_training_mse", "optin_training_mse", "paired_training_mse_change", "baseline_discovery_generation", "optin_discovery_generation"])

    program = json.loads((RESULTS / "program/program.json").read_text())
    search_rows = []
    for run in program["runs"]:
        if run["phase_id"] != "campaign": continue
        rid = run["run_id"]
        root = RESULTS / "program/runs" / rid
        receipt = json.loads((root / "receipt.json").read_text())
        candidate = json.loads((root / "outputs/candidate_outputs.json").read_text())[0]
        attr = candidate.get("attribution") or {}
        search_rows.append({"run_id": rid, "task_id": candidate["task_id"], "seed": candidate["seed"], "arm": candidate["arm"],
            "gate_status": receipt["status"], "search_stop": candidate["stop"], "candidate_export": "present", "equation": candidate["equation"],
            "nodes": candidate["nodes"], "training_mse": candidate["training_mse"], "candidate_evaluations": candidate["candidate_evaluations"],
            "attempted_generations": candidate["attempted_generations"], "published_generations": candidate["published_generations"],
            "target_cpu_seconds": receipt["target_cpu_seconds"], "target_wall_seconds": receipt["target_wall_seconds"],
            "charged_cpu_seconds": receipt["charged_cpu_seconds"], "charged_wall_seconds": receipt["charged_wall_seconds"],
            "left_only_proposals": attr.get("left_only_proposals"), "right_only_proposals": attr.get("right_only_proposals"),
            "single_legal_retained": attr.get("single_legal_retained"), "single_legal_scored": attr.get("single_legal_scored"),
            "single_legal_beat_parent_best": attr.get("single_legal_beat_parent_best"),
            "left_mutation_changed": attr.get("left_mutation_changed"), "right_mutation_changed": attr.get("right_mutation_changed")})
    write_csv(RESULTS / "SEARCH-SLOTS.csv", search_rows, list(search_rows[0]))
    score_rows = {r["run_id"]: r for r in scores}
    if len(score_rows) != 72 or len(pairs) != 36: raise SystemExit("expected 72 scores and 36 paired rows")

    r01 = pathlib.Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/program-r01")
    shutil.copytree(r01, RESULTS / "abandoned-program-r01", ignore=shutil.ignore_patterns("runs", "preflight-inputs"))
    r01_ledger = pathlib.Path("/home/karlphillip/.local/state/genetik/research-process-ledgers/expression-crossover-pilot-20261209-v1")
    shutil.copy2(r01_ledger / "process-budget.json", RESULTS / "abandoned-program-r01/process-budget.json")
    shutil.copy2(r01_ledger / "process-events.jsonl", RESULTS / "abandoned-program-r01/process-events.jsonl")

    manifest_path = RESULTS / "EVIDENCE.SHA256"
    entries = []
    for path in sorted(p for p in RESULTS.rglob("*") if p.is_file() and p != manifest_path):
        entries.append(f"{sha(path)}  {path.relative_to(RESULTS).as_posix()}")
    manifest_path.write_text("\n".join(entries) + "\n")
    print(json.dumps({"evidence_dir": str(RESULTS), "files": len(entries), "heldout_pairs": len(pairs), "search_slots": len(search_rows),
        "manifest_sha256": sha(manifest_path), "aggregate_sha256": sha(RESULTS / "offline-assessment/aggregate.json")}, sort_keys=True))


if __name__ == "__main__": main()
