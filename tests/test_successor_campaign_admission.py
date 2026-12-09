import concurrent.futures
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock
import stat
import sys

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import research_execution as gate


REPO = Path(__file__).resolve().parents[1]
STUDY = REPO / "research/missed_law_successor_experiment_20261208"
PREDECESSOR_FILE = STUDY / "inputs/predecessor-continuation-program.json"
LEDGER_ARCHIVE = REPO / "research/missed_law_search_diagnosis_20261206/outputs/qualification/failed-admission/ledger"
RECEIPTS = REPO / "research/missed_law_search_diagnosis_20261206/revision_03/outputs/receipts"
PREDECESSOR_SHA = "818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517"
HISTORICAL_EXECUTION_GATE_SHA = "368998029516f13939cd92d648699b4465c477ad03b4da2fa8e22c1114592c50"


class PredecessorExecutionGateArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="predecessor-gate-artifact-")
        self.root = Path(self.tmp.name)
        self.ledger_root = self.root / "process-ledgers"
        self.ledger = self.ledger_root / "predecessor-validation-fixture"
        self.ledger.mkdir(parents=True)
        self.state_path = self.ledger / "process-budget.json"
        self.events_path = self.ledger / "process-events.jsonl"
        self.state_path.write_bytes(b"disposable ledger cache\n")
        self.events_path.write_bytes(b"disposable event history\n")
        self.ledger_before = (self.state_path.read_bytes(), self.events_path.read_bytes())
        self.process_ledger_patch = mock.patch.object(gate, "PROCESS_LEDGER_ROOT", self.ledger_root)
        self.process_ledger_patch.start()

        frozen_predecessor = json.loads(PREDECESSOR_FILE.read_bytes())
        frozen_gate = next(item for item in frozen_predecessor["artifacts"]
                           if item["id"] == "execution-gate")
        execution_gate_path = Path(frozen_gate["path"])
        self.assertEqual(frozen_gate["sha256"], HISTORICAL_EXECUTION_GATE_SHA)
        self.other_path = self.root / "other-required-artifact.json"
        self.other_path.write_bytes(b"pinned required artifact")
        self.training_path = self.root / "training.bin"
        self.training_path.write_bytes(b"input")
        python = Path(sys.executable).resolve()
        python_sha = hashlib.sha256(python.read_bytes()).hexdigest()
        self.protocol = {
            "schema": 1,
            "kind": "bounded_program",
            "protocol_id": "predecessor-gate-validation-fixture",
            "source_commit": "a" * 40,
            "program_budget": {
                "program_id": "predecessor-validation-fixture",
                "ledger_dir": str(self.ledger),
                "max_lifetime_invocations": 1,
                "max_lifetime_cpu_seconds": 4,
                "max_lifetime_wall_seconds": 4,
            },
            "command": {
                "executable": str(python),
                "sha256": python_sha,
                "version": sys.version.split()[0],
                "args": [],
                "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                "runtime_files": [],
            },
            "artifacts": [
                {"id": "execution-gate", "path": str(execution_gate_path),
                 "sha256": HISTORICAL_EXECUTION_GATE_SHA, "role": "execution-gate"},
                {"id": "other-required", "path": str(self.other_path),
                 "sha256": hashlib.sha256(self.other_path.read_bytes()).hexdigest(), "role": "input"},
                {"id": "training", "path": str(self.training_path),
                 "sha256": hashlib.sha256(self.training_path.read_bytes()).hexdigest(), "role": "training"},
            ],
            "limits": {
                "max_invocations": 1,
                "max_total_cpu_seconds": 4,
                "max_total_wall_seconds": 4,
                "max_cpu_seconds": 1,
                "max_wall_seconds": 1,
                "max_address_space_bytes": 512 * 1024 * 1024,
                "max_stdin_bytes": 1024,
                "max_output_bytes": 1024,
                "max_file_bytes": 1024,
            },
            "runs": [{"run_id": "preflight-fixture", "phase_id": "preflight",
                       "stdin_artifact": "training"}],
            "phase_plan": [
                {"phase_id": phase, "run_ids": ["preflight-fixture"] if phase == "preflight" else []}
                for phase in ("preflight", "campaign", "verification", "scoring", "aggregation", "recovery")
            ],
        }
        self.protocol_sha = hashlib.sha256(gate.canonical_json(self.protocol)).hexdigest()
        self.protocol_pin_patch = mock.patch.object(
            gate, "SUCCESSOR_PREDECESSOR_PROTOCOL_SHA256", self.protocol_sha)
        self.protocol_pin_patch.start()

    def tearDown(self):
        self.protocol_pin_patch.stop()
        self.process_ledger_patch.stop()
        self.tmp.cleanup()

    def validate(self):
        return gate._validate_bounded_program(
            self.protocol,
            authenticated_predecessor_protocol_sha256=self.protocol_sha,
        )

    def assert_ledger_unchanged(self):
        self.assertEqual((self.state_path.read_bytes(), self.events_path.read_bytes()), self.ledger_before)

    def test_exact_archived_bytes_authorize_only_the_historical_gate_mismatch(self):
        predecessor_bytes = PREDECESSOR_FILE.read_bytes()
        self.assertEqual(hashlib.sha256(predecessor_bytes).hexdigest(), PREDECESSOR_SHA)
        historical_bytes = gate._reviewed_predecessor_execution_gate_bytes()
        self.assertEqual(hashlib.sha256(historical_bytes).hexdigest(), HISTORICAL_EXECUTION_GATE_SHA)
        worktree_path = Path(self.protocol["artifacts"][0]["path"])
        observed_worktree_sha = (hashlib.sha256(worktree_path.read_bytes()).hexdigest()
                                 if worktree_path.is_file() else None)
        self.assertNotEqual(observed_worktree_sha, HISTORICAL_EXECUTION_GATE_SHA)
        config = self.validate()
        self.assertEqual(config["artifacts"]["execution-gate"]["sha256"], HISTORICAL_EXECUTION_GATE_SHA)
        self.assert_ledger_unchanged()

    def test_corrupted_archived_bytes_are_rejected_without_state_changes(self):
        original_run = subprocess.run

        def corrupted_git_object(command, *args, **kwargs):
            result = original_run(command, *args, **kwargs)
            if command[:2] == ["git", "cat-file"]:
                return subprocess.CompletedProcess(command, 0, b"corrupted archived bytes", b"")
            return result

        with mock.patch.object(gate.subprocess, "run", side_effect=corrupted_git_object):
            with self.assertRaisesRegex(gate.GateError, "historical predecessor execution-gate provenance mismatch"):
                self.validate()
        self.assert_ledger_unchanged()

    def test_other_required_artifact_mismatch_is_not_covered_by_the_exception(self):
        self.other_path.write_bytes(b"changed required artifact")
        with self.assertRaisesRegex(gate.GateError, "artifact identity is missing or hash-mismatched: other-required"):
            self.validate()
        self.assert_ledger_unchanged()


class SuccessorAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="successor-admission-")
        self.root = Path(self.tmp.name)
        program_id = json.loads(PREDECESSOR_FILE.read_bytes())["program_budget"]["program_id"]
        self.ledger = self.root / program_id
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
        self.fixture_head = events[-1]["event_sha256"]
        self.destination = self.root / "successor-r01"
        self.proposal_sha = gate.SUCCESSOR_PROPOSAL_SHA256
        self.policy = dict(gate._successor_policy(), predecessor_event_chain_head=self.fixture_head)
        self.policy_patcher = mock.patch.object(gate, "_successor_policy", return_value=self.policy)
        self.head_patcher = mock.patch.object(gate, "SUCCESSOR_PREDECESSOR_EVENT_CHAIN_HEAD", self.fixture_head)
        self.policy_patcher.start()
        self.head_patcher.start()
        self.config_patcher = mock.patch.object(gate, "_validate_bounded_program", side_effect=self.fake_validate)
        self.verify_patcher = None
        self.config_patcher.start()

    def tearDown(self):
        self.config_patcher.stop()
        self.policy_patcher.stop()
        self.head_patcher.stop()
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
        execution_gate = next(item for item in protocol["artifacts"] if item["id"] == "execution-gate")
        self.assertEqual(Path(execution_gate["path"]).resolve(), Path(gate.__file__).resolve())
        self.assertEqual(execution_gate["sha256"], hashlib.sha256(Path(gate.__file__).read_bytes()).hexdigest())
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
        capture_paths = protocol["successor_campaign_admission"]["capture_paths"]
        self.assertEqual(set(capture_paths), set(self.policy["successor_run_order"][:6]))
        artifact_map = {item["id"]: item for item in protocol["artifacts"]}
        for run_id in self.policy["successor_run_order"][:6]:
            run = next(item for item in protocol["runs"] if item["run_id"] == run_id)
            config_artifact = artifact_map[run["slot_bindings"]["run_manifest"]["artifact_id"]]
            config_path = Path(config_artifact["path"])
            saved_config = json.loads(config_path.read_bytes())
            capture = saved_config["runs"][0]["capture"]
            self.assertEqual(capture["trace_path"], capture_paths[run_id]["trace"])
            self.assertEqual(capture["snapshot_path"], capture_paths[run_id]["snapshots"])
            for path in capture_paths[run_id].values():
                self.assertTrue(Path(path).resolve().is_relative_to((self.destination / "runs").resolve()))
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

    def test_refused_retry_preserves_cache_and_event_bytes(self):
        with mock.patch.object(gate, "_replace_process_budget", side_effect=OSError("interrupted cache")):
            with self.assertRaises(OSError):
                self.admit()
        marker = self.destination / "PROGRAM.sha256"
        marker.chmod(0o644)
        marker.write_text("0" * 64 + "  program.json\n")
        state_before = (self.ledger / "process-budget.json").read_bytes()
        events_before = (self.ledger / "process-events.jsonl").read_bytes()
        with self.assertRaises(gate.GateError):
            self.admit()
        self.assertEqual((self.ledger / "process-budget.json").read_bytes(), state_before)
        self.assertEqual((self.ledger / "process-events.jsonl").read_bytes(), events_before)

    def test_wrong_predecessor_head_refuses_without_writing(self):
        state_before = (self.ledger / "process-budget.json").read_bytes()
        events_before = (self.ledger / "process-events.jsonl").read_bytes()
        with mock.patch.object(gate, "_successor_policy",
                               return_value=dict(self.policy, predecessor_event_chain_head="0" * 64)):
            with self.assertRaisesRegex(gate.GateError, "head differs"):
                self.admit()
        self.assertEqual((self.ledger / "process-budget.json").read_bytes(), state_before)
        self.assertEqual((self.ledger / "process-events.jsonl").read_bytes(), events_before)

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

    def test_normal_cli_runs_all_nine_slots_with_real_pipeline_validator(self):
        """Use the production CLI and bounded-program validator with inert stages."""
        archived = REPO / "research/missed_law_search_diagnosis_20261206/revision_03/outputs/target-captures"
        predecessor_captures_before = self._hash_tree(archived)
        self.config_patcher.stop()
        original_validator = gate._validate_bounded_program
        original_make = gate._make_successor_campaign_protocol
        ledger_root_patcher = mock.patch.object(gate, "PROCESS_LEDGER_ROOT", self.root)
        ledger_root_patcher.start()

        stage_script = self.root / "inert_stage.py"
        stage_script.write_text(
            "import json, pathlib, sys\n"
            "args=sys.argv[1:]; stage=args[0]\n"
            "def value(flag): return args[args.index(flag)+1]\n"
            "out=pathlib.Path(value('--output')); out.parent.mkdir(parents=True,exist_ok=True)\n"
            "if stage=='runner':\n"
            " m=json.loads(pathlib.Path(value('--manifest')).read_text()); r=m['runs'][0]; c=r['capture']; d=pathlib.Path(c['snapshot_path']).parent; d.mkdir(parents=True,exist_ok=True)\n"
            " row={'run_id':r['run_id'],'control_id':r['control_id'],'seed':r['seed'],'method':r['method'],'equation':'0','training_mse':0.0}\n"
            " pathlib.Path(c['trace_path']).write_text(json.dumps({'run_id':r['run_id'],'sequence':1})+'\\n')\n"
            " snap={'type':'generation','run_id':r['run_id'],'generation':1,'elapsed_seconds':0.01}\n"
            " pathlib.Path(c['snapshot_path']).write_text(json.dumps(snap)+'\\n'); pathlib.Path(c['snapshot_path']).with_name('latest.json').write_text(json.dumps(snap))\n"
            " pathlib.Path(c['snapshot_path']).with_name('snapshot-commits.jsonl').write_text(json.dumps({'run_id':r['run_id'],'generation':1})+'\\n')\n"
            " out.write_text(json.dumps([row]))\n"
            "else: out.write_text('[]\\n')\n"
        )
        training_path = self.root / "training.csv"
        training_path.write_text("x0,x1,x2,x3,x4,y\\n0,0,0,0,0,0\\n")
        from research_pipeline import descriptor_digest

        def make_fixture_protocol(predecessor, policy, ledger_head, receipt_bindings, destination):
            protocol, generated = original_make(predecessor, policy, ledger_head, receipt_bindings, destination)
            protocol["program_budget"]["ledger_dir"] = str(self.ledger)
            artifacts = {item["id"]: item for item in protocol["artifacts"]}
            # Give every pinned artifact its own disposable file so the real
            # validator checks the complete artifact table without host paths.
            for artifact in protocol["artifacts"]:
                if artifact["id"] in generated:
                    raw = json.loads(generated[artifact["id"]])
                    run_entry = raw["runs"][0]
                    train_artifact = artifacts[run_entry["training_artifact"]]
                    train_file = self.root / f"{train_artifact['id']}.csv"
                    train_file.write_bytes(training_path.read_bytes())
                    train_artifact.update(path=str(train_file), sha256=hashlib.sha256(train_file.read_bytes()).hexdigest())
                    run_entry.update(training_path=str(train_file),
                                     training_sha256=train_artifact["sha256"])
                    generated[artifact["id"]] = gate.canonical_json(raw)
                    artifact.update(sha256=hashlib.sha256(generated[artifact["id"]]).hexdigest())
                    continue
                if artifact["role"] in {"pipeline-executable", "pipeline-dependency"}:
                    if artifact["role"] == "pipeline-executable":
                        target = self.root / f"exec-{artifact['id']}"
                        shutil.copy2(sys.executable, target)
                        target.chmod(target.stat().st_mode | stat.S_IXUSR)
                    elif artifact["id"] == "bounded-stage":
                        target = self.root / "bounded-stage-fixture.py"
                        shutil.copy2(stage_script, target)
                    else:
                        target = self.root / f"dep-{artifact['id']}"
                        target.write_text(artifact["id"])
                else:
                    target = self.root / f"artifact-{artifact['id']}"
                    target.write_text("{}\\n")
                artifact.update(path=str(target.resolve()),
                                sha256=hashlib.sha256(target.read_bytes()).hexdigest())
            executable = artifacts["taskset"]["path"]
            entrypoint = artifacts["bounded-stage"]["path"]
            stages = protocol["pipeline_descriptor"]["stages"]
            stage_slots = {
                "runner": ["--manifest", "{run_manifest}", "--output", "{candidate_outputs}"],
                "verifier": ["--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--output", "{verified_receipts}"],
                "scorer": ["--manifest", "{run_manifest}", "--candidate-output", "{candidate_outputs}", "--verified-receipts", "{verified_receipts}", "--assessment-bundle", "{assessment_bundle}", "--output", "{scores_output}"],
                "aggregator": ["--manifest", "{run_manifest}", "--scores-input", "{scores_input}", "--output", "{report_output}"],
            }
            for name, stage in stages.items():
                stage["executable_artifact"] = "taskset"
                stage["entrypoint_artifact"] = "bounded-stage"
                stage["argv"] = [executable, entrypoint, name, *stage_slots[name]]
                stage["dependencies"] = []
                stage["environment"] = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}
            protocol["pipeline_descriptor"]["sha256"] = descriptor_digest(protocol["pipeline_descriptor"])
            return protocol, generated

        def validator(protocol, **kwargs):
            if hashlib.sha256(gate.canonical_json(protocol)).hexdigest() == PREDECESSOR_SHA:
                return self.fake_validate(protocol)
            return original_validator(protocol, **kwargs)

        make_patcher = mock.patch.object(gate, "_make_successor_campaign_protocol", side_effect=make_fixture_protocol)
        validator_patcher = mock.patch.object(gate, "_validate_bounded_program", side_effect=validator)
        make_patcher.start(); validator_patcher.start()
        try:
            output = StringIO()
            with redirect_stdout(output):
                self.assertEqual(gate.main(["admit-successor-campaign", "--predecessor-dir", str(self.predecessor),
                                            "--destination", str(self.destination),
                                            "--reviewed-proposal-sha256", self.proposal_sha]), 0)
                for run_id in self.policy["successor_run_order"]:
                    self.assertEqual(gate.main(["run-program", "--protocol-dir", str(self.destination),
                                                "--run-id", run_id]), 0, run_id)
                verify_stdout = StringIO()
                with redirect_stdout(verify_stdout):
                    self.assertEqual(gate.main(["verify-program", "--protocol-dir", str(self.destination)]), 0)
                result = json.loads(verify_stdout.getvalue())
            self.assertEqual(result["status"], "valid")
            self.assertEqual(result["invocations_reserved"], 16)
            self.assertLessEqual(result["cpu_seconds_charged"], 1800)
            self.assertLessEqual(result["wall_seconds_charged"], 1800)
            self.assertEqual([event["run_id"] for event in self.events() if event.get("event") == "reserved"][-9:],
                             self.policy["successor_run_order"])
            protocol, _ = gate._read_frozen_program_unchecked(self.destination)
            paths = protocol["successor_campaign_admission"]["capture_paths"]
            for run_id, records in paths.items():
                for key in ("trace", "snapshots", "snapshot_commits", "latest", "candidate_export"):
                    path = Path(records[key])
                    self.assertTrue(path.is_file(), f"missing {run_id}:{key}")
                    self.assertTrue(path.resolve().is_relative_to((self.destination / "runs").resolve()))
            self.assertEqual(self._hash_tree(archived), predecessor_captures_before)
        finally:
            validator_patcher.stop(); make_patcher.stop(); ledger_root_patcher.stop()

    @staticmethod
    def _hash_tree(directory):
        return {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted(directory.rglob("*")) if path.is_file()}


if __name__ == "__main__":
    unittest.main()
