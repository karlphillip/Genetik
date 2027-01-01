"""Authenticated fail-fast checks for sequential pipeline runner admissions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from research_execution import GateError, _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class PipelineFailFastTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.protocol_sha = "a" * 64
        self.config = {
            "pipeline_descriptor": {"stages": {"runner": {}}},
            "phase_plan": [{"phase_id":"campaign", "run_ids":["runner-1", "runner-2"]},
                           {"phase_id":"verification", "run_ids":["verify-1"]},
                           {"phase_id":"scoring", "run_ids":["score-1"]},
                           {"phase_id":"aggregation", "run_ids":["aggregate-1"]}],
            "run_by_id": {
                "runner-1": {"run_id":"runner-1", "stage_id":"runner", "phase_id":"campaign",
                             "slot_bindings":{"training_bundle":{}}},
                "runner-2": {"run_id":"runner-2", "stage_id":"runner", "phase_id":"campaign",
                             "slot_bindings":{"training_bundle":{}}},
                "verify-1": {"run_id":"verify-1", "stage_id":"verifier", "phase_id":"verification",
                             "slot_bindings":{}},
                "score-1": {"run_id":"score-1", "stage_id":"scorer", "phase_id":"scoring",
                            "slot_bindings":{}},
                "aggregate-1": {"run_id":"aggregate-1", "stage_id":"aggregator", "phase_id":"aggregation",
                                "slot_bindings":{}},
            },
        }
        self.current = self.config["run_by_id"]["runner-2"]

    def tearDown(self):
        self.temp.cleanup()

    def add_prior(self, run_id="runner-1", *, status="harness_error", returncode=None, input_complete=False,
                  parse_error="missing_output", binding="not_parseable", launch_status=None):
        run_dir = self.root / "runs" / run_id
        output_dir = run_dir / "outputs"
        output_dir.mkdir(parents=True)
        output = [{"run_id":run_id, "runner_disposition":{
            "status":status,"returncode":returncode,
            "stdin_delivery_complete":input_complete,
            "target_launch_status": (launch_status if launch_status is not None else
                "confirmed_launched" if status in {"completed", "timed_out", "cpu_limit", "memory_limit", "output_limit"} else "unknown")},
            "export_parse_error":parse_error, "binding_status":binding,
            "candidate_returned": False}]
        output_raw = (json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n").encode()
        output_path = output_dir / "candidate_outputs.json"
        output_path.write_bytes(output_raw)
        receipt = {"protocol_sha256":self.protocol_sha, "run_id":run_id,
                   "invocation_id":f"000010-{run_id}", "status":"completed",
                   "output_slots":{"candidate_outputs":{"path":str(output_path),
                       "sha256":digest(output_raw)}}}
        receipt_path = run_dir / "receipt.json"
        receipt_raw = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
        receipt_path.write_bytes(receipt_raw)
        event = {"event":"completed", "protocol_sha256":self.protocol_sha,
                 "run_id":run_id, "invocation_id":f"000010-{run_id}", "status":"completed",
                 "receipt_path":str(receipt_path), "receipt_sha256":digest(receipt_raw)}
        return [event]

    def test_harness_failure_blocks_next_runner_admission(self):
        events = self.add_prior()
        with self.assertRaisesRegex(GateError, r"failed infrastructure \(harness_error"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events, self.current)

    def test_middle_target_failure_blocks_the_next_target(self):
        self.config["phase_plan"][0]["run_ids"] = ["runner-1", "runner-2", "runner-3"]
        self.config["run_by_id"]["runner-3"] = {
            "run_id":"runner-3", "stage_id":"runner", "phase_id":"campaign",
            "slot_bindings":{"training_bundle":{}}}
        events = self.add_prior("runner-1", status="completed", returncode=0,
                                input_complete=True, parse_error=None, binding="verified")
        events += self.add_prior("runner-2")
        with self.assertRaisesRegex(GateError, "runner-2 failed infrastructure"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events,
                self.config["run_by_id"]["runner-3"])

    def test_last_target_failure_blocks_verification_scoring_and_aggregation(self):
        events = self.add_prior("runner-1", status="completed", returncode=0,
                                input_complete=True, parse_error=None, binding="verified")
        events += self.add_prior("runner-2")
        for run_id in ("verify-1", "score-1", "aggregate-1"):
            with self.subTest(stage=run_id), self.assertRaisesRegex(GateError, "runner-2 failed infrastructure"):
                _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                    self.root, self.config, self.protocol_sha, events,
                    self.config["run_by_id"][run_id])

    def test_single_target_failure_blocks_all_downstream_scientific_stages(self):
        self.config["phase_plan"][0]["run_ids"] = ["runner-1"]
        events = self.add_prior("runner-1")
        for run_id in ("verify-1", "score-1", "aggregate-1"):
            with self.subTest(stage=run_id), self.assertRaisesRegex(GateError, "runner-1 failed infrastructure"):
                _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                    self.root, self.config, self.protocol_sha, events,
                    self.config["run_by_id"][run_id])

    def test_valid_native_refusal_does_not_block_next_runner(self):
        events = self.add_prior(status="completed", returncode=0,
                                input_complete=True, parse_error=None, binding="verified")
        _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
            self.root, self.config, self.protocol_sha, events, self.current)

    def test_target_time_limit_is_preserved_as_a_result_not_mislabeled_infrastructure(self):
        events = self.add_prior(status="timed_out", returncode=-15,
                                input_complete=True, parse_error="missing_output", binding="not_parseable")
        _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
            self.root, self.config, self.protocol_sha, events, self.current)

    def test_missing_or_malformed_prior_output_blocks_next_admission(self):
        events = self.add_prior(status="completed", returncode=0,
                                input_complete=True, parse_error="missing_output", binding="not_parseable")
        with self.assertRaisesRegex(GateError, "missing/malformed/unbound adapter output"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events, self.current)

    def test_unknown_adapter_launch_status_blocks_downstream_admission(self):
        events = self.add_prior("runner-1", status="timed_out", returncode=-15,
                                input_complete=True, parse_error="missing_output", binding="not_parseable",
                                launch_status="unknown")
        with self.assertRaisesRegex(GateError, "lacks confirmed target launch or integer exit evidence"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events, self.current)

    def test_legitimate_last_target_resource_outcome_does_not_block_assessment(self):
        events = self.add_prior("runner-1", status="completed", returncode=0,
                                input_complete=True, parse_error=None, binding="verified")
        events += self.add_prior("runner-2", status="timed_out", returncode=-15,
                                 input_complete=True, parse_error="missing_output", binding="not_parseable")
        for run_id in ("verify-1", "score-1", "aggregate-1"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events,
                self.config["run_by_id"][run_id])

    def test_missing_authenticated_receipt_blocks_next_admission(self):
        with self.assertRaisesRegex(GateError, "lacks a unique completed receipt"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, [], self.current)

    def test_preflight_and_non_runner_stages_are_not_treated_as_campaign_targets(self):
        events = self.add_prior()
        preflight = dict(self.current, phase_id="preflight")
        _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
            self.root, self.config, self.protocol_sha, events, preflight)
        # A scorer is a downstream scientific stage, so the fatal campaign
        # runner must block it just like verification and aggregation.
        scorer = self.config["run_by_id"]["score-1"]
        with self.assertRaisesRegex(GateError, "runner-1 failed infrastructure"):
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                self.root, self.config, self.protocol_sha, events, scorer)

    def test_unrelated_current_runner_schema_does_not_inherit_phase3a_fail_fast(self):
        events = self.add_prior()
        unrelated = dict(self.current, slot_bindings={"run_manifest":{}})
        _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
            self.root, self.config, self.protocol_sha, events, unrelated)

    def test_run_program_blocks_next_reservation_after_authenticated_fatal_runner(self):
        """Exercise the production admission boundary, not just its helper."""
        import research_execution

        ledger = self.root / "ledger"
        ledger.mkdir()
        ledger_state = ledger / "process-budget.json"
        state = {"invocations_reserved": 1, "pending": None}
        ledger_state.write_text(json.dumps(state))
        lock_path = ledger / "process-budget.lock"
        lock_path.touch()

        run_dir = self.root / "runs/runner-1"
        output_dir = run_dir / "outputs"
        output_dir.mkdir(parents=True)
        output = [{"run_id":"runner-1", "runner_disposition":{
            "status":"harness_error", "returncode":None,
            "stdin_delivery_complete":False},
            "export_parse_error":"missing_output", "binding_status":"not_parseable"}]
        output_raw = (json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n").encode()
        output_path = output_dir / "candidate_outputs.json"
        output_path.write_bytes(output_raw)
        receipt = {"protocol_sha256":self.protocol_sha, "run_id":"runner-1",
                   "invocation_id":"000010-test", "status":"completed",
                   "output_slots":{"candidate_outputs":{"path":str(output_path),
                       "sha256":digest(output_raw)}}}
        receipt_path = run_dir / "receipt.json"
        receipt_raw = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
        receipt_path.write_bytes(receipt_raw)
        event = {"event":"completed", "protocol_sha256":self.protocol_sha,
                 "run_id":"runner-1", "invocation_id":"000010-test", "status":"completed",
                 "receipt_path":str(receipt_path), "receipt_sha256":digest(receipt_raw)}

        config = {
            "protocol": {}, "protocol_sha256": self.protocol_sha,
            "ledger_dir": ledger, "limits":{"max_address_space_bytes":512 * 1024 * 1024,
                                               "max_stdin_bytes":1024},
            "pipeline_descriptor":{"stages":{"runner":{}}},
            "commands_by_stage":{"runner":{}},
            "phase_plan":[{"phase_id":"campaign", "run_ids":["runner-1", "runner-2"]}],
            "run_by_id":{
                "runner-1":{"run_id":"runner-1", "stage_id":"runner", "phase_id":"campaign",
                            "slot_bindings":{"training_bundle":{}}},
                "runner-2":{"run_id":"runner-2", "stage_id":"runner", "phase_id":"campaign",
                            "slot_bindings":{"training_bundle":{}}}},
            "runs":[{"run_id":"runner-2", "stage_id":"runner", "phase_id":"campaign",
                     "stdin_artifact":None,
                     "slot_bindings":{"training_bundle":{}}}],
        }
        with (mock.patch.object(research_execution, "read_frozen_program",
                                return_value=({}, config, self.protocol_sha)),
              mock.patch.object(research_execution, "_authorize_program_run", return_value=None),
              mock.patch.object(research_execution, "_verify_program_runtime"),
              mock.patch.object(research_execution, "_verify_process_ledger", return_value=[event]),
              mock.patch.object(research_execution, "_protocol_has_authenticated_qualification",
                                return_value=True)):
            with self.assertRaisesRegex(GateError, r"failed infrastructure \(harness_error"):
                research_execution.run_program(self.root, "runner-2")

        # The predecessor record is authenticated and read, but the next
        # invocation never reached the reservation append/charge path.
        self.assertEqual(json.loads(ledger_state.read_text()), state)


if __name__ == "__main__":
    unittest.main()
