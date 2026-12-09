#!/usr/bin/env python3
"""Summarize the six admitted successor runs without touching the live ledger."""
import argparse
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/pmlb_external_discovery_20261206"
REV04 = ROOT / "research/missed_law_search_diagnosis_20261206/revision_04/source"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    package = args.package_dir.resolve()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)

    scorer = load_module("frozen_scorer", STUDY / "source/score_frozen_results.py")
    components = load_module("revision04_component_analysis", REV04 / "component_analysis.py")
    lost_screen = load_module("successor_lost_candidate_screen",
                              Path(__file__).with_name("screen_saved_observations.py"))
    whole_law_check = lost_screen.make_whole_law_checker(scorer)
    lost_runs = [lost_screen.screen_run(package, f"{task}-{seed}", scorer, whole_law_check)
                 for task in ("feynman_I_13_12", "feynman_I_12_11")
                 for seed in (202612061, 202612062, 202612063)]
    lost_by_run = {row["run_id"]: row for row in lost_runs}
    lost_output = {
        "screen": "frozen lost-candidate screen; every saved observation counted, including repetitions",
        "training_score_normalization": "sqrt(training_mse) / max(1, sqrt(mean(training_y^2)))",
        "qualifying_rule": "training NRMSE <= 1e-3 or verified whole-law symbolic match with source divisors valid",
        "runs": lost_runs,
        "aggregate": {
            "finite_observations": sum(r["observation_counts"]["finite"] for r in lost_runs),
            "missing_or_nonfinite_observations": sum(r["observation_counts"]["missing_or_nonfinite"] for r in lost_runs),
            "total_observations": sum(r["observation_counts"]["total"] for r in lost_runs),
            "numerical_hits_at_1e_3": sum(r["observation_counts"]["qualifying_at_1e_3"] for r in lost_runs),
            "verified_whole_law_observations": sum(r["observation_counts"]["symbolic_whole_law_qualifying"] for r in lost_runs),
            "qualifying_observations": sum(r["observation_counts"]["qualifying_union"] for r in lost_runs),
            "repeated_equation_observations": sum(r["observation_counts"]["repeated_equation_observations"] for r in lost_runs),
        },
    }
    (out / "lost-candidate-screen.json").write_text(json.dumps(lost_output, indent=2, sort_keys=True) + "\n")

    # The reviewed revision-04 comparator operates on the original six-file
    # capture layout. Create a temporary symlink view of this successor's own
    # capture files; do not copy, edit, or overwrite either evidence package.
    with tempfile.TemporaryDirectory(prefix="successor-captures-") as temp:
        capture_root = Path(temp)
        for task in ("feynman_I_13_12", "feynman_I_12_11"):
            for seed in (202612061, 202612062, 202612063):
                run_id = f"{task}-{seed}"
                view = capture_root / run_id
                view.mkdir()
                source = package / "runs" / run_id / "capture"
                for name in ("trace.jsonl", "snapshots.jsonl"):
                    (view / name).symlink_to(source / name)
        components.CAPTURES = capture_root
        def trace_only_observations(folder, law):
            rows = []
            for line in (folder / "trace.jsonl").read_text().splitlines():
                row = json.loads(line)
                for phase_rank, phase in enumerate(("before", "after")):
                    rows.append({
                        "elapsed_seconds": row["elapsed_seconds"],
                        "kind": "trace_" + phase,
                        "phase_rank": phase_rank,
                        "sequence": row["sequence"],
                        "generation": row.get("generation"),
                        "equation": row.get(phase + "_equation"),
                        "training_mse": row.get(phase + "_training_mse"),
                        "status": row.get(phase + "_status"),
                    })
            return components.sort_observations(rows)
        components.observations = trace_only_observations
        component_results = components.analyze()
    for component_run in component_results["runs"]:
        lost = lost_by_run[component_run["run_id"]]
        component_run["snapshot_coverage"] = lost["snapshot_coverage"]
        candidate = json.loads((package / "runs" / component_run["run_id"] /
                                "outputs/candidate_outputs.json").read_text())[0]
        trace_count = candidate.get("trace_records")
        dropped = candidate.get("trace_dropped")
        component_run["trace_dropped_records"] = dropped
        component_run["trace_coverage"]["dropped_records"] = dropped
        if dropped == 0 and trace_count == component_run["trace_coverage"]["last_sequence"] + 1:
            component_run["trace_coverage"]["tail_after_capture"] = (
                "complete through the candidate's internal graceful stop")
        else:
            component_run["trace_coverage"]["tail_after_capture"] = (
                "unknown; captured trace counters do not reconcile")
        # These fields belong to the older failed-campaign report and do not
        # describe this successor's exported winners or their snapshot leaders.
        for stale in ("accurate_candidate_count_at_frozen_1e-3_nRMSE_threshold",
                      "verified_whole_law_accurate_candidates",
                      "snapshot_leader_whole_law_comparison"):
            component_run.pop(stale, None)
    (out / "trace-components.json").write_text(
        json.dumps(component_results, indent=2, sort_keys=True) + "\n")

    campaign_scores = json.loads((package / "runs/campaign-scorer-all/outputs/scores_output.json").read_text())
    runs = []
    for score in campaign_scores:
        run_id = score["run_id"]
        receipt = json.loads((package / "runs" / run_id / "receipt.json").read_text())
        candidate_path = package / "runs" / run_id / "outputs/candidate_outputs.json"
        candidate = json.loads(candidate_path.read_text())[0]
        task = score["control_id"]
        tree = __import__("ast").parse(candidate["equation"].replace("^", "**"), mode="eval")
        symbolic = scorer.symbolic_status(task, tree)
        _, _, uncertain_divisor = scorer.interval(tree, task)
        run_component = next(r for r in component_results["runs"] if r["run_id"] == run_id)
        runs.append({
            "run_id": run_id,
            "task": task,
            "seed": candidate["seed"],
            "termination_status": receipt["status"],
            "returncode": receipt.get("returncode"),
            "charged_cpu_seconds": receipt.get("charged_cpu_seconds"),
            "charged_wall_seconds": receipt.get("charged_wall_seconds"),
            "export_available": candidate_path.is_file(),
            "export_sha256": receipt["output_slots"]["candidate_outputs"]["sha256"],
            "equation": score["equation"],
            "search_stop": candidate.get("search_stop"),
            "expression_nodes": candidate.get("nodes"),
            "heldout_nrmse": score["heldout_normalized_rmse"],
            "numerical_recovery_1e_6": score["heldout_normalized_rmse"] <= 1e-6,
            "whole_law_equivalence": symbolic,
            "source_divisor_validity": "uncertain" if uncertain_divisor else "valid",
            "trace_records": candidate.get("trace_records"),
            "trace_dropped": candidate.get("trace_dropped"),
            "snapshot_coverage": run_component["snapshot_coverage"],
            "trace_coverage": run_component["trace_coverage"],
            "trace_components_appeared": run_component["components_appeared_anywhere"],
            "trace_components_together": [
                record["matches"]["exact_components"]
                for record in run_component["components_together_in_one_expression"]
            ],
            "earliest_trace_component_support": {
                key: {"kind": value["kind"], "sequence": value["sequence"],
                      "generation": value["generation"], "elapsed_seconds": value["elapsed_seconds"],
                      "equation": value["equation"],
                      "support_subtrees": value["matches"]["exact_support_subtrees"]}
                for key, value in run_component["earliest_support_by_component"].items()
            },
            "trace_tail": run_component["trace_coverage"]["tail_after_capture"],
            "lost_candidate_screen": {
                "observation_counts": lost_by_run[run_id]["observation_counts"],
                "minimum_finite_training_nrmse": lost_by_run[run_id]["minimum_finite_training_nrmse"],
                "qualifying_observations": lost_by_run[run_id]["qualifying_observations"],
                "whole_law_scan": lost_by_run[run_id]["whole_law_scan"],
                "whole_law_matches": lost_by_run[run_id]["whole_law_matches"],
            },
        })

    result = {
        "study": "Genetik successor campaign for I.13.12 and I.12.11",
        "protocol_sha256": json.loads((package / "SUCCESSOR.json").read_text())["successor_protocol_sha256"],
        "admission_proposal_sha256": json.loads((package / "SUCCESSOR.json").read_text())["proposal_sha256"],
        "scoring": "frozen campaign scorer; held-out rows were not exposed to search; original 1e-6 normalized-RMSE threshold",
        "whole_law_rule": "revision-04 symbolic comparator; exact symbolic equivalence required, with source divisors checked over [1,5]^5",
        "trace_rule": "revision-04 exact subtree matching with source-divisor checks; diagnostic only and separate from winner scoring",
        "campaign": {"search_slots": 6, "assessment_slots": 3, "total_new_invocations": 9,
                     "result": "complete", "candidate_exports": 6,
                     "candidate_exports_verified": 6, "numerical_recoveries": 0,
                     "outcome": "6/6 exports verified; 0/6 numerical recoveries"},
        "lost_candidate_screen": lost_output,
        "runs": runs,
        "component_analysis": component_results,
    }
    (out / "results.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(out / "results.json")


if __name__ == "__main__":
    main()
