import concurrent.futures
import hashlib
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import research_execution as gate


REPO = Path(__file__).resolve().parents[1]
STUDY = REPO / "research/missed_law_successor_experiment_20261208"
PREDECESSOR_FILE = STUDY / "inputs/predecessor-continuation-program.json"
LEDGER_ARCHIVE = REPO / "research/missed_law_search_diagnosis_20261206/outputs/qualification/failed-admission/ledger"
RECEIPTS = REPO / "research/missed_law_search_diagnosis_20261206/revision_03/outputs/receipts"
PREDECESSOR_SHA = "818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517"


class SuccessorAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="successor-admission-")
        self.root = Path(self.tmp.name)
        self.ledger = self.root / "ledger"
        self.ledger.mkdir()
        self.predecessor = self.root / "predecessor"
        self.predecessor.mkdir()
        shutil.copy2(PREDECESSOR_FILE, self.predecessor / "program.json")
        (self.predecessor / "PROGRAM.sha256").write_text(f"{PREDECESSOR_SHA}  program.json\n")
        shutil.copy2(LEDGER_ARCHIVE / "process-events.jsonl", self.ledger / "process-events.jsonl")
        (self.ledger / "process-budget.lock").write_bytes(b"")
        shutil.copy2(STUDY / "inputs/predecessor-admission-record.json",
                     self.ledger / "protocol-successor.json")
        self.receipt_dir = self.root / "receipts"
        self.receipt_dir.mkdir()
        previous = gate._read_process_ledger_events(self.ledger)[-1]["event_sha256"]
        run_receipts = []
        for path in sorted(RECEIPTS.glob("feynman_*.json")):
            run_receipts.append(path)
        run_receipts.append(RECEIPTS / "preflight-runner-receipt.json")
        for index, archive in enumerate(run_receipts, start=1):
            raw = archive.read_bytes()
            receipt = json.loads(raw)
            saved = self.receipt_dir / archive.name
            saved.write_bytes(raw)
            if receipt["run_id"] == "preflight-runner":
                continue  # Its reservation/completion are already the archived prefix.
            reservation = {"event": "reserved", "protocol_sha256": PREDECESSOR_SHA,
                           "invocation_id": receipt["invocation_id"], "run_id": receipt["run_id"],
                           "stage_id": receipt["stage_id"]}
            previous = gate._append_event(self.ledger / "process-events.jsonl", reservation, previous)
            completed = {"event": "completed", "protocol_sha256": PREDECESSOR_SHA,
                         "invocation_id": receipt["invocation_id"], "run_id": receipt["run_id"],
                         "stage_id": receipt["stage_id"], "status": receipt["status"],
                         "receipt_path": str(saved), "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                         "charged_cpu_seconds": receipt["charged_cpu_seconds"],
                         "charged_wall_seconds": receipt["charged_wall_seconds"]}
            previous = gate._append_event(self.ledger / "process-events.jsonl", completed, previous)
        # The historical preflight event intentionally retains its original
        # receipt path. On the host that path is the durable evidence mount;
        # CI does not have the original developer's filesystem. Model that
        # mount by redirecting only that exact path to the byte-identical
        # receipt copied into this disposable fixture.
        preflight_event = next(event for event in gate._read_process_ledger_events(self.ledger)
                               if event.get("event") == "completed"
                               and event.get("run_id") == "preflight-runner")
        self.archived_preflight_path = Path(preflight_event["receipt_path"])
        self.local_preflight_path = self.receipt_dir / "preflight-runner-receipt.json"
        original_is_file = Path.is_file
        original_open = Path.open

        def fixture_is_file(path, *args, **kwargs):
            return original_is_file(self.local_preflight_path if path == self.archived_preflight_path else path,
                                    *args, **kwargs)

        def fixture_open(path, *args, **kwargs):
            return original_open(self.local_preflight_path if path == self.archived_preflight_path else path,
                                 *args, **kwargs)

        self.receipt_mount_patches = [
            mock.patch.object(Path, "is_file", new=fixture_is_file),
            mock.patch.object(Path, "open", new=fixture_open),
        ]
        for patcher in self.receipt_mount_patches:
            patcher.start()
        events = gate._read_process_ledger_events(self.ledger)
        archived = json.loads((LEDGER_ARCHIVE / "process-budget.json").read_bytes())
        archived.update(frozen_protocol_sha256=PREDECESSOR_SHA, qualification_status="saved_evidence_accepted",
                        invocations_reserved=7, pending=None, cpu_seconds_charged=723.270748,
                        wall_seconds_charged=723.4578214000212, ledger_head=events[-1]["event_sha256"],
                        event_count=len(events), max_lifetime_invocations=13)
        (self.ledger / "process-budget.json").write_bytes(gate.canonical_json(archived))
        self.destination = self.root / "successor-r01"
        self.proposal_sha = gate.SUCCESSOR_PROPOSAL_SHA256
        self.policy = gate._successor_policy()
        self.config_patcher = mock.patch.object(gate, "_validate_bounded_program", side_effect=self.fake_validate)
        self.verify_patcher = None
        self.config_patcher.start()

    def tearDown(self):
        self.config_patcher.stop()
        for patcher in self.receipt_mount_patches:
            patcher.stop()
        self.tmp.cleanup()

    def fake_validate(self, protocol, **kwargs):
        budget = protocol["program_budget"]
        return {"protocol": protocol, "program_id": budget["program_id"],
                "ledger_dir": self.ledger, "limits": protocol["limits"],
                "runs": protocol["runs"], "run_by_id": {r["run_id"]: r for r in protocol["runs"]},
                "phase_plan": protocol["phase_plan"], "continuation_plan": None}

    def admit(self, destination=None):
        return gate.successor_campaign_protocol(self.predecessor, destination or self.destination,
                                                self.proposal_sha)

    def cli_admit(self):
        output = StringIO()
        with redirect_stdout(output):
            code = gate.main(["admit-successor-campaign", "--predecessor-dir", str(self.predecessor),
                              "--destination", str(self.destination),
                              "--reviewed-proposal-sha256", self.proposal_sha])
        return code, output.getvalue().strip()

    def state(self):
        return json.loads((self.ledger / "process-budget.json").read_bytes())

    def events(self):
        return gate._read_process_ledger_events(self.ledger)

    def test_admission_binds_seven_receipts_and_allocates_exact_nine_slots(self):
        code, digest = self.cli_admit()
        self.assertEqual(code, 0)
        state = self.state()
        events = self.events()
        amendment = events[-1]
        protocol, marker_digest = gate._read_frozen_program_unchecked(self.destination)
        self.assertEqual(digest, marker_digest)
        self.assertEqual(amendment["event"], "successor_campaign_admitted")
        self.assertEqual(amendment["predecessor_event_chain_head"], events[-2]["event_sha256"])
        self.assertEqual(len(amendment["receipt_bindings"]), 7)
        self.assertEqual(state["max_lifetime_invocations"], 16)
        self.assertEqual(state["invocations_reserved"], 7)
        self.assertEqual(protocol["limits"]["max_invocations"], 9)
        self.assertEqual(protocol["limits"]["max_total_cpu_seconds"], 971)
        self.assertEqual(protocol["limits"]["max_total_wall_seconds"], 1029)
        self.assertTrue(all(run["max_supervisor_cpu_seconds"] == 8 for run in protocol["runs"]))
        self.assertEqual([run["run_id"] for run in protocol["runs"]], self.policy["successor_run_order"])
        self.assertNotEqual(self.destination, self.predecessor)
        self.assertEqual(self.state()["cpu_seconds_charged"], 723.270748)
        self.assertEqual(self.state()["wall_seconds_charged"], 723.4578214000212)

    def test_interrupted_cache_update_recovers_from_appended_event(self):
        with mock.patch.object(gate, "_replace_process_budget", side_effect=OSError("simulated interruption")):
            with self.assertRaises(OSError):
                self.admit()
        before = self.events()
        self.assertEqual(before[-1]["event"], "successor_campaign_admitted")
        digest = self.admit()
        self.assertEqual(self.state()["frozen_protocol_sha256"], digest)
        self.assertEqual(len([e for e in self.events() if e["event"] == "successor_campaign_admitted"]), 1)

    def test_concurrent_retries_append_once_and_charge_nothing(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.admit(), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(len([e for e in self.events() if e["event"] == "successor_campaign_admitted"]), 1)
        self.assertEqual(self.state()["invocations_reserved"], 7)

    def test_successful_verifier_receipt_cannot_substitute_for_runner(self):
        verifier = STUDY / "outputs/synthetic-case-01/bounded-result-verifier.json"
        self.assertEqual(json.loads(verifier.read_bytes())["status"], "completed")
        target = self.receipt_dir / "feynman_I_12_11-202612061.json"
        target.write_bytes(verifier.read_bytes())
        with self.assertRaisesRegex(gate.GateError, "receipt bytes missing or changed|receipt/stage/charge mismatch"):
            self.admit()
        self.assertFalse((self.ledger / "successor-campaign.json").exists())
        self.assertFalse(any(e["event"] == "successor_campaign_admitted" for e in self.events()))

    def test_budget_exhaustion_refuses_before_append(self):
        policy = dict(self.policy)
        policy["successor_cpu_reservation_seconds"] = 1200
        with mock.patch.object(gate, "_successor_policy", return_value=policy):
            with self.assertRaisesRegex(gate.GateError, "lifetime resource cap"):
                self.admit()
        self.assertFalse(any(e["event"] == "successor_campaign_admitted" for e in self.events()))
        self.assertEqual(self.state()["invocations_reserved"], 7)

    def test_unreviewed_proposal_digest_refuses_without_ledger_write(self):
        before_events = (self.ledger / "process-events.jsonl").read_bytes()
        before_state = (self.ledger / "process-budget.json").read_bytes()
        with self.assertRaisesRegex(gate.GateError, "reviewed SHA256"):
            gate.successor_campaign_protocol(self.predecessor, self.destination, "0" * 64)
        self.assertEqual((self.ledger / "process-events.jsonl").read_bytes(), before_events)
        self.assertEqual((self.ledger / "process-budget.json").read_bytes(), before_state)

    def test_run_program_authorizer_refuses_duplicate_launch_before_reservation(self):
        digest = self.admit()
        protocol, _ = gate._read_frozen_program_unchecked(self.destination)
        config = self.fake_validate(protocol)
        run_id = self.policy["successor_run_order"][0]
        state = self.state()
        previous = state["ledger_head"]
        invocation_id = "successor-fixture-invocation-08"
        previous = gate._append_event(self.ledger / "process-events.jsonl",
                                      {"event": "reserved", "protocol_sha256": digest,
                                       "run_id": run_id, "stage_id": "runner",
                                       "invocation_id": invocation_id}, previous)
        previous = gate._append_event(self.ledger / "process-events.jsonl",
                                      {"event": "completed", "protocol_sha256": digest,
                                       "run_id": run_id, "stage_id": "runner",
                                       "invocation_id": invocation_id, "status": "completed",
                                       "charged_cpu_seconds": 1.0, "charged_wall_seconds": 1.0,
                                       "receipt_sha256": "0" * 64, "receipt_path": str(self.root / "receipt.json")}, previous)
        state.update(invocations_reserved=8, cpu_seconds_charged=724.270748,
                     wall_seconds_charged=724.4578214000212,
                     ledger_head=previous, event_count=len(self.events()))
        (self.ledger / "process-budget.json").write_bytes(gate.canonical_json(state))
        before = (self.ledger / "process-events.jsonl").read_bytes()
        with self.assertRaisesRegex(gate.GateError, "out of frozen phase-plan order|already consumed"):
            gate._authorize_program_run(self.destination, config, digest, run_id)
        self.assertEqual((self.ledger / "process-events.jsonl").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
