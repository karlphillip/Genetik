#!/usr/bin/env python3
"""Read-only checks for the separately bounded synthetic export repair."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
E = ROOT / "evidence"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fail(message):
    raise SystemExit("FAIL: " + message)


def check_chain(snapshot):
    state = load(snapshot / "process-budget.json")
    rows = []
    previous = "0" * 64
    for line in (snapshot / "process-events.jsonl").read_text().splitlines():
        row = json.loads(line)
        payload = {key: value for key, value in row.items() if key != "event_sha256"}
        observed = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if row.get("previous_hash") != previous or row.get("event_sha256") != observed:
            fail(f"event chain invalid in {snapshot}")
        previous = observed
        rows.append(row)
    if previous != state.get("ledger_head") or len(rows) != state.get("event_count") or state.get("pending") is not None:
        fail(f"ledger head/pending mismatch in {snapshot}")
    return state, rows


def main():
    repair = load(E / "qualification/export-repair-r05/RESULTS.json")
    preserved = load(E / "qualification/export-repair-r05/PRESERVATION.json")
    preservation_paths = {
        "historical_r04_results_sha256": E / "qualification/export-handoff-r04/RESULTS.json",
        "historical_r04_training_csv_sha256": E / "qualification/export-handoff-r04/synthetic-training.csv",
        "original_symbolic_checkpoint_sha256": E / "assessment/supplemental-trace-exact-checkpoint.jsonl",
    }
    for key, path in preservation_paths.items():
        if sha(path) != preserved[key]:
            fail(f"preserved artifact changed: {path}")
    if any(preserved.get(key) is not False for key in (
            "target_search_receipts_modified", "target_captures_modified", "original_qualification_receipts_modified")):
        fail("preservation manifest claims archived outcomes were changed")

    # r04 remains a failed, charged attempt; its subsequent verifier refusal is retained.
    old_pkg = E / "qualification/export-handoff-r04/package"
    old_program = load(old_pkg / "program.json")
    old_digest = (old_pkg / "PROGRAM.sha256").read_text().split()[0]
    if sha(old_pkg / "program.json") != old_digest or old_program["program_budget"]["program_id"] != "subtree-export-handoff-gate-20261211-r04":
        fail("failed r04 frozen package mismatch")
    old_state, old_events = check_chain(E / "qualification/export-repair-r04-failed/ledger-snapshot")
    old_receipt = load(old_pkg / "runs/synthetic-baseline/receipt.json")
    if (old_state["invocations_reserved"] != 1 or old_receipt["status"] != "nonzero_exit"
            or old_state["cpu_seconds_charged"] != old_receipt["charged_cpu_seconds"]
            or old_state["wall_seconds_charged"] != old_receipt["charged_wall_seconds"]):
        fail("failed r04 receipt/charge mismatch")
    if "runtime file is duplicate, missing or hash-mismatched" not in (
            E / "qualification/export-repair-r04-failed/VERIFY-REFUSED.txt").read_text():
        fail("r04 verifier refusal not preserved")

    # r05 pins resolve in this checkout, all receipts pass the saved gate verification,
    # and both normal returns and budget-stop prefixes have independently bound exports.
    pkg = E / "qualification/export-handoff-r05/package"
    program = load(pkg / "program.json")
    program_digest = (pkg / "PROGRAM.sha256").read_text().split()[0]
    if sha(pkg / "program.json") != program_digest or program_digest != repair["successful_r05"]["protocol_sha256"]:
        fail("r05 package digest mismatch")
    if program["program_budget"]["program_id"] != "subtree-export-handoff-gate-20261211-r05":
        fail("r05 program identity mismatch")
    source_paths = {
        "qualification-worker": ROOT / "analysis/bounded_export_qualification.py",
        "export-helper": ROOT / "analysis/export_handoff.py",
        "campaign-runner": E / "runtime/campaign_runner.tar",
    }
    for artifact in program["artifacts"]:
        if artifact["id"] in source_paths and sha(source_paths[artifact["id"]]) != artifact["sha256"]:
            fail(f"r05 source pin mismatch: {artifact['id']}")
    state, events = check_chain(E / "qualification/export-repair-r05/ledger-snapshot")
    if (state["invocations_reserved"] != 2 or state["program_id"] != program["program_budget"]["program_id"]
            or state["cpu_seconds_charged"] != repair["successful_r05"]["cpu_seconds_charged"]
            or state["wall_seconds_charged"] != repair["successful_r05"]["elapsed_seconds_charged"]):
        fail("r05 ledger accounting mismatch")
    verified = load(E / "qualification/export-repair-r05/VERIFY.json")
    if verified.get("status") != "valid" or verified.get("invocations_reserved") != 2 or len(verified.get("receipts", [])) != 2:
        fail("saved r05 verify-program result is not valid")

    for armrow in repair["successful_r05"]["arms"]:
        arm = armrow["arm"]
        normal = armrow["normal_completion"]
        exported = normal["wrapper_export"]
        candidate_path, ack_path = ROOT / exported["candidate_path"], ROOT / exported["ack_path"]
        candidate, ack = load(candidate_path), load(ack_path)
        if sha(candidate_path) != exported["candidate_sha256"] or sha(ack_path) != exported["ack_sha256"]:
            fail(f"{arm} normal candidate/ack hash mismatch")
        runner = normal["runner_return"]
        keys = ("candidate_id", "expression", "nodes", "training_mse")
        if any(candidate.get(key) != runner[key] or exported[key] != runner[key] for key in keys):
            fail(f"{arm} wrapper candidate differs from the runner return")
        if (ack.get("run_id") != exported["run_id"] or ack.get("candidate_sha256") != exported["candidate_sha256"]
                or ack.get("clock") != exported["clock"]
                or not exported["candidate_durable_monotonic_ns"] <= exported["acknowledgement_complete_monotonic_ns"] <= exported["cutoff_monotonic_ns"]
                or not exported["eligible_by_cutoff"] or not normal["wrapper_matches_return_exactly"]
                or not normal["trace_complete"] or normal["minimum_score_tie_count"] < 2):
            fail(f"{arm} normal return/ack cutoff binding invalid")

        hard = armrow["budget_exhaustion"]
        prefix = hard["durable_prefix_export"]
        candidate_path, ack_path = ROOT / prefix["candidate_path"], ROOT / prefix["ack_path"]
        candidate, ack = load(candidate_path), load(ack_path)
        if sha(candidate_path) != prefix["candidate_sha256"] or sha(ack_path) != prefix["ack_sha256"]:
            fail(f"{arm} prefix candidate/ack hash mismatch")
        if (candidate.get("status") != "best_observed_committed_prefix"
                or candidate.get("candidate_id") != prefix["candidate_id"]
                or ack.get("run_id") != prefix["run_id"] or ack.get("candidate_sha256") != prefix["candidate_sha256"]
                or not prefix["candidate_durable_monotonic_ns"] <= prefix["acknowledgement_complete_monotonic_ns"] <= prefix["cutoff_monotonic_ns"]
                or not prefix["eligible_by_cutoff"] or float(prefix["training_mse"]) <= 1e-24
                or hard["trace_coverage"] != "captured committed prefix; all saved records parse, but runner did not return"):
            fail(f"{arm} incomplete trace prefix was mislabeled or not eligible")

    race = repair["qualification_regressions"]
    if not race["late_write_started_monotonic_ns"] < race["cutoff_monotonic_ns"] < race["late_ack_monotonic_ns"]:
        fail("late-write regression timestamps do not straddle cutoff")
    if (race["preserved_candidate_id"] != 11
            or race["late_candidate_sha256"] == race["preserved_eligible_candidate_sha256"]):
        fail("late candidate invalidated the earlier eligible candidate")
    if repair["target_runs"] != 0 or repair["target_outcomes_changed"] is not False:
        fail("target outcome changed in synthetic export repair")
    print(json.dumps({"status": "verified", "r04_failed_charge_cpu_seconds": old_state["cpu_seconds_charged"],
                      "r05_status": verified["status"], "r05_receipts": len(verified["receipts"]),
                      "r05_ledger_head": state["ledger_head"], "target_runs": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
