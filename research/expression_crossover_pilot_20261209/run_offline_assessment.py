#!/usr/bin/env python3
"""Score only the sealed, saved campaign exports after the bounded verifier refusal."""
import hashlib
import json
import pathlib
import resource
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PIPELINE = HERE / "pipeline_stage.py"
PROGRAM = pathlib.Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/program-r02")
INPUTS = pathlib.Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/inputs-r02")
OUTPUT = pathlib.Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/offline-assessment-r02-timed")
EVALUATOR = pathlib.Path("/home/karlphillip/workspaces/primeResearcher/Genetik/out/worktrees/expression-crossover-pilot-20261209/build/review/genetik_regression_evaluate")
ADDENDUM_SHA = "a55ec21adf6bc4c9e7c5029e1cac16ad550b69c17935d70a21c7cd4ca8028ac3"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if OUTPUT.exists():
        raise SystemExit(f"refusing to overwrite offline assessment: {OUTPUT}")
    sys.path.insert(0, str(HERE))
    import pipeline_stage
    if pathlib.Path(pipeline_stage.__file__).resolve() != PIPELINE.resolve():
        raise SystemExit("unexpected assessment implementation")
    OUTPUT.mkdir(parents=True)
    manifest = INPUTS / "manifests/final-verifier.json"
    scorer_manifest = INPUTS / "manifests/final-scorer.json"
    aggregator_manifest = INPUTS / "manifests/final-aggregator.json"
    verified = OUTPUT / "verified-exports.json"
    scores = OUTPUT / "heldout-scores.json"
    aggregate = OUTPUT / "aggregate.json"
    wall_started = time.monotonic()
    process_cpu_before = time.process_time()
    child_cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    pipeline_stage.verifier(manifest, [], verified, EVALUATOR)
    pipeline_stage.scorer(scorer_manifest, [], [verified], INPUTS / "assessment/sealed-assessment-bundle.json", scores, EVALUATOR)
    pipeline_stage.aggregator(aggregator_manifest, scores, aggregate, ADDENDUM_SHA)
    child_cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    wall_elapsed = time.monotonic() - wall_started
    rows = json.loads(scores.read_text())
    verification_rows = json.loads(verified.read_text())
    report = json.loads(aggregate.read_text())
    summary = {
        "status": "offline_assessment_complete",
        "bounded_campaign_verifier": "failed_nonzero_exit; preserved receipt; not retried",
        "bounded_campaign_scorer": "not_run; verified receipt output absent",
        "bounded_campaign_aggregator": "not_run; scorer output absent",
        "assessment_method": "direct invocation of the pinned verifier, scorer, and aggregator functions over frozen run manifests and saved exports; public API evaluator for train and held-out MSE",
        "measurement": {"offline_process_wall_seconds": wall_elapsed,
                        "offline_process_cpu_seconds": time.process_time() - process_cpu_before,
                        "evaluator_child_cpu_seconds": child_cpu_after - child_cpu_before,
                        "gate_charge_included": False},
        "addendum_sha256": ADDENDUM_SHA,
        "verified_export_records": len(verification_rows),
        "verified_exports": sum(x.get("status") == "verified" for x in verification_rows),
        "scores": len(rows),
        "scored": sum(x.get("status") == "scored" for x in rows),
        "files": {p.name: sha(p) for p in (verified, scores, aggregate)},
        "aggregate": report,
    }
    (OUTPUT / "offline-assessment-receipt.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ("status", "verified_export_records", "verified_exports", "scores", "scored", "files")}, sort_keys=True))


if __name__ == "__main__":
    main()
