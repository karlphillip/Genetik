#!/usr/bin/env python3
"""Recreate frozen export verification, public-API scores, and aggregation locally."""
import hashlib
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
EVIDENCE = HERE / "results-r02"
PIPELINE = HERE / "pipeline_stage.py"
EVALUATOR = pathlib.Path("/home/karlphillip/workspaces/primeResearcher/Genetik/out/worktrees/expression-crossover-pilot-20261209/build/review/genetik_regression_evaluate")
ADDENDUM_SHA = "a55ec21adf6bc4c9e7c5029e1cac16ad550b69c17935d70a21c7cd4ca8028ac3"


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def write(path, obj): path.write_text(json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")


def main():
    sys.path.insert(0, str(HERE))
    import pipeline_stage
    if pathlib.Path(pipeline_stage.__file__).resolve() != PIPELINE.resolve(): raise SystemExit("unexpected pinned analysis module")
    run_root = EVIDENCE / "program/runs"
    inputs = EVIDENCE / "program/inputs"
    original_events = [json.loads(line) for line in (EVIDENCE / "ledger/process-events.jsonl").read_text().splitlines()]
    completed = {e["run_id"]: e for e in original_events if e.get("event") == "completed"}
    original_manifest = read(inputs / "manifests/final-verifier.json")
    root = pathlib.Path(tempfile.mkdtemp(prefix="crossover-reproduce-"))
    normalized_runs = []
    for row in original_manifest["runs"]:
        rid = row["run_id"]
        event = completed.get(rid)
        if event is None: raise SystemExit(f"missing ledger completion event: {rid}")
        original_receipt = run_root / rid / "receipt.json"
        if sha(original_receipt) != event["receipt_sha256"]: raise SystemExit(f"receipt hash mismatch: {rid}")
        receipt = read(original_receipt)
        output = receipt.get("output_slots", {}).get("candidate_outputs")
        candidate = run_root / rid / "outputs/candidate_outputs.json"
        if not isinstance(output, dict) or sha(candidate) != output.get("sha256"):
            raise SystemExit(f"candidate output hash mismatch: {rid}")
        derived = dict(receipt)
        derived["output_slots"] = dict(receipt["output_slots"])
        derived["output_slots"]["candidate_outputs"] = dict(output, path=str(candidate.resolve()))
        local_receipt = root / "receipts" / f"{rid}.json"
        local_receipt.parent.mkdir(parents=True, exist_ok=True)
        write(local_receipt, derived)
        task = row["task_id"]
        normalized = dict(row)
        normalized["candidate_path"] = str(candidate.resolve())
        normalized["receipt_path"] = str(local_receipt.resolve())
        normalized["training_path"] = str((inputs / "training" / f"{task}.csv").resolve())
        normalized_runs.append(normalized)
    local_manifest = {"mode": "campaign", "runs": normalized_runs}
    manifest = root / "final-verifier.json"; write(manifest, local_manifest)
    verified = root / "verified-exports.json"
    pipeline_stage.verifier(manifest, [], verified, EVALUATOR)
    scores = root / "heldout-scores.json"
    bundle = inputs / "assessment/sealed-assessment-bundle.json"
    pipeline_stage.scorer(manifest, [], [verified], bundle, scores, EVALUATOR)
    aggregate = root / "aggregate.json"
    pipeline_stage.aggregator(manifest, scores, aggregate, ADDENDUM_SHA)
    expected = EVIDENCE / "offline-assessment"
    for generated, committed in ((verified, expected / "verified-exports.json"),
                                 (scores, expected / "heldout-scores.json"),
                                 (aggregate, expected / "aggregate.json")):
        if generated.read_bytes() != committed.read_bytes():
            raise SystemExit(f"byte reproduction mismatch: {committed.name}")
    print(json.dumps({"status": "byte-identical", "verified_exports_sha256": sha(verified),
        "heldout_scores_sha256": sha(scores), "aggregate_sha256": sha(aggregate),
        "ledger_receipts_checked": len(normalized_runs)}, sort_keys=True))


if __name__ == "__main__": main()
