"""Disposable integration replay for the exact retained synthetic preflight.

Set GENETIK_RETAINED_BENCHMARK_PROGRAM to the frozen-program directory to
run this integration test. CI without the private local evidence skips it.
"""
import concurrent.futures
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_execution as gate


@unittest.skipUnless(os.environ.get("GENETIK_RETAINED_BENCHMARK_PROGRAM"),
                     "requires retained local synthetic preflight evidence")
class CompletedSyntheticPreflightRecoveryReplay(unittest.TestCase):
    def test_disposable_recovery_production_stages_and_restart(self):
        predecessor_dir = Path(os.environ["GENETIK_RETAINED_BENCHMARK_PROGRAM"]).resolve()
        predecessor, predecessor_sha = gate._read_frozen_program_unchecked(predecessor_dir)
        canonical = Path(predecessor["program_budget"]["ledger_dir"]).resolve()
        names = ("process-events.jsonl", "process-budget.json", "process-budget.lock")
        original = {name: gate.sha256_file(canonical / name) for name in names}
        replacement_ids = {
            old: f"{old}-recovery-preflight-test" 
            for old in gate.SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS.values()
        }
        successor = gate._completed_synthetic_recovery_successor(predecessor, replacement_ids)
        successor_sha = gate.sha256_bytes(gate.canonical_json(successor))
        state = json.loads((canonical / "process-budget.json").read_bytes())
        events = gate._read_process_ledger_events(canonical)
        failure_sha = gate._verify_completed_synthetic_preflight_failure(
            predecessor_dir, predecessor, state, events, predecessor_sha)
        with tempfile.TemporaryDirectory(prefix="completed-synthetic-recovery-test-") as temp:
            root = Path(temp)
            ledger = root / "ledger"
            ledger.mkdir()
            for name in names:
                shutil.copy2(canonical / name, ledger / name)
            spec = {
                "schema": 1, "program_id": gate.SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM,
                "correction_id": "preflight-test",
                "predecessor_protocol_sha256": predecessor_sha,
                "predecessor_ledger_head": gate.SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD,
                "successor_protocol_sha256": successor_sha,
                "replacement_run_ids": replacement_ids,
                "failure_evidence_sha256": failure_sha,
                "preserved_science_sha256": gate.sha256_bytes(gate.canonical_json({
                    **copy.deepcopy(predecessor),
                    "program_budget": {**predecessor["program_budget"],
                                       "max_lifetime_invocations": 277}})),
            }
            source, spec_path = root / "successor.json", root / "spec.json"
            source.write_bytes(gate.canonical_json(successor))
            spec_path.write_bytes(gate.canonical_json(spec))
            authorization = {
                "schema": 1, "authorization_id": "completed-synthetic-preflight-recovery-r1",
                "authorized": True, "program_id": spec["program_id"],
                "predecessor_protocol_sha256": predecessor_sha,
                "predecessor_ledger_head": spec["predecessor_ledger_head"],
                "successor_protocol_sha256": successor_sha,
                "correction_spec_sha256": gate.sha256_file(spec_path),
                "prior_invocation_ceiling": 273, "new_invocation_ceiling": 277,
                "cpu_ceiling_seconds": 18000, "wall_ceiling_seconds": 25200,
                "max_recoveries": 1,
            }
            authorization_path = root / "authorization.json"
            authorization_path.write_bytes(gate.canonical_json(authorization))
            review_log = root / "review.log"
            review_log.write_text("Disposable integration fixture; not a production approval.\n")
            review_path = root / "review.json"
            review_path.write_bytes(gate.canonical_json({
                "decision": "ready", "inspected": True,
                "candidate_protocol_sha256": successor_sha,
                "correction_spec_sha256": gate.sha256_file(spec_path),
                "review_log_path": str(review_log),
                "review_log_sha256": gate.sha256_file(review_log),
                "commands": [{"command": "disposable replay", "exit_code": 0}],
            }))
            destination = root / "successor"

            # Concurrent identical attempts serialize and append only one event.
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                calls = [pool.submit(gate.recover_completed_synthetic_preflight,
                                     predecessor_dir, source, destination, spec_path,
                                     authorization_path, review_path, ledger) for _ in range(2)]
                self.assertEqual([call.result(timeout=30) for call in calls],
                                 [successor_sha, successor_sha])
            self.assertEqual(len(gate._read_process_ledger_events(ledger)), 10)

            original_validator = gate._validate_bounded_program
            def use_snapshot(protocol, **kwargs):
                config = original_validator(protocol, **kwargs)
                if config["program_id"] == gate.SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM:
                    config["ledger_dir"] = ledger
                return config
            with mock.patch.object(gate, "_validate_bounded_program", side_effect=use_snapshot):
                for stage in ("runner", "verifier", "scorer", "aggregator"):
                    run_id = replacement_ids[gate.SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS[stage]]
                    self.assertEqual(gate.run_program(destination, run_id)["status"], "completed")
                self.assertEqual(gate.qualify_program(destination)["status"], "qualified")
                report_id = replacement_ids["preflight-aggregator"]
                report = json.loads((destination / "runs" / report_id / "outputs" /
                                     "report_output.json").read_bytes())
                self.assertEqual((report["exact_run_count"], report["run_count"]), (255, 255))
                event_count = len(gate._read_process_ledger_events(ledger))
                self.assertEqual(gate.recover_completed_synthetic_preflight(
                    predecessor_dir, source, destination, spec_path,
                    authorization_path, review_path, ledger), successor_sha)
                self.assertEqual(len(gate._read_process_ledger_events(ledger)), event_count)

            # A damaged disposable snapshot and altered authorization are rejected.
            stale = root / "stale-ledger"
            stale.mkdir()
            for name in names:
                shutil.copy2(canonical / name, stale / name)
            stale_budget = json.loads((stale / "process-budget.json").read_bytes())
            stale_budget["ledger_head"] = "0" * 64
            (stale / "process-budget.json").write_bytes(gate.canonical_json(stale_budget))
            with self.assertRaises(gate.GateError):
                gate.recover_completed_synthetic_preflight(
                    predecessor_dir, source, root / "stale-successor", spec_path,
                    authorization_path, review_path, stale)
            review_path.write_bytes(gate.canonical_json({"decision": "ready"}))
            with self.assertRaises(gate.GateError):
                gate.recover_completed_synthetic_preflight(
                    predecessor_dir, source, destination, spec_path,
                    authorization_path, review_path, ledger)

        self.assertEqual(original, {name: gate.sha256_file(canonical / name) for name in names})


if __name__ == "__main__":
    unittest.main()
