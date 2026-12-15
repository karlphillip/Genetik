"""Engineering contract tests for the separate pinned-program execution path."""
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "scripts" / "research_execution.py"
sys.path.insert(0, str(ROOT / "scripts"))
from research_execution import (GateError, continuation_next_action,
                                canonical_json, sha256_bytes,
                                _resolve_authenticated_run_output,
                                _require_receipt_measurements,
                                _validate_controller_file_phase,
                                validate_continuation_events,
                                validate_continuation_history,
                                validate_continuation_phase_plan,
                                validate_run_output_list_binding)
from research_pipeline import PipelineDescriptorError, expand_argv


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class BoundedProgramExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = self.root / "process-ledgers"
        self.solver_ledger = self.root / "solver-ledgers"
        self.input_file = self.root / "input.bin"
        self.input_file.write_bytes(b"payload-\x00-with-bytes")
        self.script = self.root / "program.py"
        self.python = Path(sys.executable).resolve()
        self._write_program("import sys\ndata=sys.stdin.buffer.read()\nsys.stdout.buffer.write(b'OUT:'+data)\nsys.stderr.buffer.write(b'ERR')\n")

    def tearDown(self):
        self.temp.cleanup()

    def _write_program(self, body):
        self.script.write_text("#!/usr/bin/env python3\n" + body)
        self.script.chmod(0o755)

    def protocol(self, *, max_output=4096, max_wall=2.0, max_cpu=2.0, max_total_wall=None, max_total_cpu=None):
        max_total_wall = max_wall + 3.0 if max_total_wall is None else max_total_wall
        max_total_cpu = max_cpu + 3.0 if max_total_cpu is None else max_total_cpu
        budget_dir = self.ledger / "sample-program"
        return {
            "schema": 1, "kind": "bounded_program", "protocol_id": "program-test",
            "source_commit": "a" * 40,
            "program_budget": {"program_id": "sample-program", "ledger_dir": str(budget_dir),
                "max_lifetime_invocations": 1, "max_lifetime_cpu_seconds": max_total_cpu,
                "max_lifetime_wall_seconds": max_total_wall},
            "command": {"executable": str(self.python), "sha256": sha(self.python),
                "version": sys.version.split()[0], "args": [str(self.script)],
                "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONHASHSEED": "0"},
                "runtime_files": [{"path": str(self.script), "sha256": sha(self.script)}]},
            "artifacts": [{"id": "training", "path": str(self.input_file), "sha256": sha(self.input_file), "role": "input"}],
            "limits": {"max_invocations": 1, "max_total_cpu_seconds": max_total_cpu,
                "max_total_wall_seconds": max_total_wall, "max_cpu_seconds": max_cpu,
                "max_wall_seconds": max_wall, "max_address_space_bytes": 512 * 1024 * 1024,
                "max_stdin_bytes": 4096, "max_output_bytes": max_output, "max_file_bytes": 1024 * 1024},
            "runs": [{"run_id": "preflight-unit", "phase_id": "preflight", "stdin_artifact": "training"}],
            "phase_plan": [
                {"phase_id": phase, "run_ids": ["preflight-unit"] if phase == "preflight" else []}
                for phase in ("preflight", "campaign", "verification", "scoring", "aggregation", "recovery")
            ],
        }

    def command(self, *args, cwd=None):
        env = os.environ.copy()
        env["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(self.ledger)
        env["GENETIK_RESEARCH_LEDGER_ROOT"] = str(self.solver_ledger)
        return subprocess.run([sys.executable, str(HARNESS), *map(str, args)],
            cwd=cwd, env=env, text=True, capture_output=True, timeout=10)

    def freeze(self, protocol=None, destination=None):
        protocol = protocol or self.protocol()
        source = self.root / "source-protocol.json"
        source.write_text(json.dumps(protocol, sort_keys=True))
        dest = destination or self.root / "frozen"
        result = self.command("freeze-program", "--protocol", source, "--destination", dest)
        self.assertEqual(result.returncode, 0, result.stderr)
        return dest

    def test_freeze_program_checks_optional_receipt_and_ordered_run_matrix_before_writes(self):
        import copy

        base, _, _ = self._descriptor_pr56_fixture(
            "-freeze-matrix", address_space=512 * 1024 * 1024,
            ledger_root=self.ledger, freeze_fixture=False)

        def make_protocol(suffix, *, wrong_seed=False, stale_receipt=False):
            protocol = copy.deepcopy(base)
            program_id = "freeze-matrix-" + suffix
            protocol["protocol_id"] = "freeze-matrix-" + suffix
            protocol["program_budget"]["program_id"] = program_id
            protocol["program_budget"]["ledger_dir"] = str((self.ledger / program_id).resolve())
            protocol["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
            spec_record = next(row for row in protocol["artifacts"] if row["id"] == "preflight-spec")
            spec = json.loads(Path(spec_record["path"]).read_text())
            spec["runs"] = copy.deepcopy(protocol["preflight_qualification"]["expected_score_bindings"])
            if wrong_seed:
                spec["runs"][0]["seed"] += 1
            spec_path = self.root / f"{suffix}-spec.json"
            spec_path.write_text(json.dumps(spec, sort_keys=True))
            spec_record["path"] = str(spec_path)
            spec_record["sha256"] = sha(spec_path)
            if stale_receipt:
                receipt_path = self.root / f"{suffix}-receipt.json"
                receipt_path.write_text(json.dumps({
                    "status": "passed", "preflight_id": "synthetic-freeze-preflight",
                    "spec_sha256": "0" * 64,
                }, sort_keys=True))
                protocol["artifacts"].append({"id": "pinned-preflight-receipt",
                    "path": str(receipt_path), "sha256": sha(receipt_path),
                    "role": "admission_preflight_receipt"})
                protocol["admission_preflight"] = {
                    "preflight_id": "synthetic-freeze-preflight",
                    "spec_path": str(spec_path), "spec_sha256": sha(spec_path),
                    "receipt_path": str(receipt_path), "receipt_sha256": sha(receipt_path),
                }
            return protocol

        # Existing bounded protocols may perform qualification after freeze and
        # therefore omit a pre-existing admission receipt.
        passing = make_protocol("no-receipt")
        passing_source = self._write_source(passing)
        passing_destination = self.root / "freeze-no-receipt"
        result = self.command("freeze-program", "--protocol", passing_source,
                              "--destination", passing_destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(passing_destination.is_dir())
        self.assertTrue((self.ledger / "freeze-matrix-no-receipt").is_dir())

        for suffix, kwargs, diagnostic in (
            ("wrong-seed", {"wrong_seed": True}, "ordered qualification bindings"),
            ("stale-receipt", {"stale_receipt": True}, "exact pinned spec hash"),
        ):
            protocol = make_protocol(suffix, **kwargs)
            source = self._write_source(protocol)
            destination = self.root / f"freeze-{suffix}"
            ledger = self.ledger / f"freeze-matrix-{suffix}"
            result = self.command("freeze-program", "--protocol", source,
                                  "--destination", destination)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(diagnostic, result.stderr)
            self.assertFalse(destination.exists())
            self.assertFalse(ledger.exists())

    def test_freeze_program_validates_historical_role_only_preflight_receipt(self):
        import copy

        base, _, _ = self._descriptor_pr56_fixture(
            "-historical-role-receipt", address_space=512 * 1024 * 1024,
            ledger_root=self.ledger, freeze_fixture=False)
        historical = Path(__file__).resolve().parents[1] / "research" / "rank_aware_fallback_d7_sine_20261129" / "preflight"
        preserved_spec = historical / "spec.json"
        preserved_receipt = historical / "receipt-v7.json"
        self.assertTrue(preserved_spec.is_file())
        self.assertTrue(preserved_receipt.is_file())

        def protocol_with_role_receipt(name, *, historical_receipt):
            protocol = copy.deepcopy(base)
            program_id = "historical-role-receipt-" + name
            protocol["protocol_id"] = program_id
            protocol["program_budget"]["program_id"] = program_id
            protocol["program_budget"]["ledger_dir"] = str((self.ledger / program_id).resolve())
            protocol["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
            spec_path = self.root / f"{name}-preserved-spec.json"
            spec_path.write_bytes(preserved_spec.read_bytes())
            spec = json.loads(spec_path.read_bytes())
            spec_record = next(row for row in protocol["artifacts"] if row["id"] == "preflight-spec")
            spec_record["path"] = str(spec_path)
            spec_record["sha256"] = sha(spec_path)
            bindings = [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                        for row in spec["runs"]]
            qualification = protocol["preflight_qualification"]
            qualification["expected_score_bindings"] = bindings
            qualification["expected_score_run_ids"] = [row["run_id"] for row in bindings]
            qualification["expected_control_count"] = len({row["control_id"] for row in bindings})

            receipt_path = self.root / f"{name}-role-only-receipt.json"
            if historical_receipt:
                receipt_path.write_bytes(preserved_receipt.read_bytes())
            else:
                receipt_path.write_text(json.dumps({
                    "schema": 1, "status": "passed",
                    "preflight_id": spec["preflight_id"],
                    "spec_sha256": sha(spec_path),
                }, sort_keys=True))
            protocol["artifacts"].append({
                "id": "historical-preflight-receipt", "path": str(receipt_path),
                "sha256": sha(receipt_path), "role": "preflight-receipt",
            })
            protocol.pop("admission_preflight", None)
            return protocol

        stale = protocol_with_role_receipt("stale", historical_receipt=True)
        stale_source = self._write_source(stale)
        stale_destination = self.root / "freeze-role-only-stale"
        stale_ledger = self.ledger / "historical-role-receipt-stale"
        result = self.command("freeze-program", "--protocol", stale_source,
                              "--destination", stale_destination)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("exact pinned spec hash", result.stderr)
        self.assertFalse(stale_destination.exists())
        self.assertFalse(stale_ledger.exists())

        valid = protocol_with_role_receipt("valid", historical_receipt=False)
        valid_source = self._write_source(valid)
        valid_destination = self.root / "freeze-role-only-valid"
        result = self.command("freeze-program", "--protocol", valid_source,
                              "--destination", valid_destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(valid_destination.is_dir())
        self.assertTrue((self.ledger / "historical-role-receipt-valid").is_dir())

        both_same = copy.deepcopy(valid)
        receipt_record = next(row for row in both_same["artifacts"]
                              if row.get("role") == "preflight-receipt")
        both_same["admission_preflight"] = {
            "preflight_id": json.loads(Path(receipt_record["path"]).read_bytes())["preflight_id"],
            "spec_path": next(row["path"] for row in both_same["artifacts"]
                              if row["role"] == "preflight-spec"),
            "spec_sha256": next(row["sha256"] for row in both_same["artifacts"]
                                 if row["role"] == "preflight-spec"),
            "receipt_path": receipt_record["path"],
            "receipt_sha256": receipt_record["sha256"],
        }
        both_same["protocol_id"] = "historical-role-receipt-both-same"
        both_same["program_budget"]["program_id"] = "historical-role-receipt-both-same"
        both_same["program_budget"]["ledger_dir"] = str((self.ledger / "historical-role-receipt-both-same").resolve())
        same_source = self._write_source(both_same)
        same_destination = self.root / "freeze-role-only-and-explicit-same"
        result = self.command("freeze-program", "--protocol", same_source,
                              "--destination", same_destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(same_destination.is_dir())

        both_different = copy.deepcopy(both_same)
        conflicting_receipt = self.root / "conflicting-explicit-receipt.json"
        conflicting_receipt.write_text(json.dumps({
            "schema": 1, "status": "passed",
            "preflight_id": both_same["admission_preflight"]["preflight_id"],
            "spec_sha256": both_same["admission_preflight"]["spec_sha256"],
            "extra": "different pinned artifact",
        }, sort_keys=True))
        both_different["artifacts"].append({
            "id": "conflicting-explicit-receipt", "path": str(conflicting_receipt),
            "sha256": sha(conflicting_receipt), "role": "admission_preflight_receipt",
        })
        both_different["admission_preflight"]["receipt_path"] = str(conflicting_receipt)
        both_different["admission_preflight"]["receipt_sha256"] = sha(conflicting_receipt)
        both_different["protocol_id"] = "historical-role-receipt-both-different"
        both_different["program_budget"]["program_id"] = "historical-role-receipt-both-different"
        both_different["program_budget"]["ledger_dir"] = str((self.ledger / "historical-role-receipt-both-different").resolve())
        different_source = self._write_source(both_different)
        different_destination = self.root / "freeze-role-only-and-explicit-different"
        result = self.command("freeze-program", "--protocol", different_source,
                              "--destination", different_destination)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("different pinned artifacts", result.stderr)
        self.assertFalse(different_destination.exists())
        self.assertFalse((self.ledger / "historical-role-receipt-both-different").exists())

        receipt_free = copy.deepcopy(valid)
        receipt_free["protocol_id"] = "historical-role-receipt-free"
        receipt_free["program_budget"]["program_id"] = "historical-role-receipt-free"
        receipt_free["program_budget"]["ledger_dir"] = str((self.ledger / "historical-role-receipt-free").resolve())
        receipt_free["artifacts"] = [row for row in receipt_free["artifacts"]
                                      if row.get("role") != "preflight-receipt"]
        free_source = self._write_source(receipt_free)
        free_destination = self.root / "freeze-role-only-absent"
        result = self.command("freeze-program", "--protocol", free_source,
                              "--destination", free_destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(free_destination.is_dir())
        self.assertTrue((self.ledger / "historical-role-receipt-free").is_dir())

    def test_unused_ledger_accepts_one_hash_chained_software_successor(self):
        import research_execution
        from research_execution import read_frozen_program, resolve_active_successor_program

        predecessor = self.freeze(destination=self.root / "predecessor")
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            self.assertEqual(resolve_active_successor_program(predecessor), predecessor.resolve())
        ledger_dir = self.ledger / "sample-program"
        original_event_bytes = (ledger_dir / "process-events.jsonl").read_bytes()
        original_events = [json.loads(line) for line in original_event_bytes.splitlines()]
        previous_sha = (predecessor / "PROGRAM.sha256").read_text().split()[0]
        successor_protocol = self.protocol()
        successor_protocol["protocol_id"] = "program-test-v2"
        successor_protocol["source_commit"] = "b" * 40
        source = self._write_source(successor_protocol)
        destination = self.root / "successor"
        result = self.command("successor-program", "--predecessor-dir", predecessor,
                              "--protocol", source, "--destination", destination)
        self.assertEqual(result.returncode, 0, result.stderr)

        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            _, _, active_sha = read_frozen_program(destination)
            self.assertEqual(resolve_active_successor_program(predecessor), destination.resolve())
        self.assertEqual(active_sha, (destination / "PROGRAM.sha256").read_text().split()[0])
        self.assertEqual((ledger_dir / "process-events.jsonl").read_bytes(), original_event_bytes)
        successor_event = json.loads((ledger_dir / "protocol-successor.json").read_text())
        self.assertEqual(successor_event["event"], "protocol_successor_authorized")
        self.assertEqual(successor_event["predecessor_protocol_sha256"], previous_sha)
        self.assertEqual(successor_event["successor_protocol_sha256"], active_sha)
        self.assertEqual(successor_event["event_index"], 1)
        self.assertEqual([event["event_sha256"] for event in original_events],
                         [json.loads(line)["event_sha256"] for line in
                          (ledger_dir / "process-events.jsonl").read_text().splitlines()])
        state = json.loads((ledger_dir / "process-budget.json").read_text())
        self.assertEqual(state["frozen_protocol_sha256"], active_sha)
        self.assertEqual(state["event_count"], 2)
        self.assertEqual(state["invocations_reserved"], 0)
        self.assertEqual(state["cpu_seconds_charged"], 0)
        self.assertEqual(state["wall_seconds_charged"], 0)

        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            with self.assertRaisesRegex(GateError, "active|different|superseded"):
                read_frozen_program(predecessor)
            import shutil
            copied_anchor = self.root / "copied-predecessor"
            shutil.copytree(predecessor, copied_anchor)
            with self.assertRaisesRegex(GateError, "anchor|predecessor"):
                resolve_active_successor_program(copied_anchor)
        executed = self.command("run-program", "--protocol-dir", destination, "--run-id", "preflight-unit")
        self.assertEqual(executed.returncode, 0, executed.stderr)
        verified = self.command("verify-program", "--protocol-dir", destination)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["status"], "valid")
        another = json.loads(json.dumps(successor_protocol))
        another["source_commit"] = "c" * 40
        another["protocol_id"] = "program-test-v3"
        repeated = self.command("successor-program", "--predecessor-dir", predecessor,
                                "--protocol", self._write_source(another),
                                "--destination", self.root / "successor-2")
        self.assertNotEqual(repeated.returncode, 0)
        self.assertFalse((self.root / "successor-2").exists())

    def test_successor_resolver_rejects_altered_activation_binding(self):
        import research_execution
        from research_execution import resolve_active_successor_program

        predecessor = self.freeze(destination=self.root / "predecessor")
        protocol = self.protocol()
        protocol["protocol_id"] = "program-test-tampered-successor"
        protocol["source_commit"] = "b" * 40
        destination = self.root / "successor"
        result = self.command(
            "successor-program", "--predecessor-dir", predecessor,
            "--protocol", self._write_source(protocol), "--destination", destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        package_path = destination / "SUCCESSOR.json"
        package = json.loads(package_path.read_text())
        package["compatibility_sha256"] = "0" * 64
        package_path.chmod(0o644)
        package_path.write_text(json.dumps(package, sort_keys=True))
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            with self.assertRaisesRegex(GateError, "successor|activation|compatibility"):
                resolve_active_successor_program(predecessor)

    def test_successor_state_recovers_after_atomic_record_before_budget_replace(self):
        import research_execution
        from research_execution import read_frozen_program

        predecessor = self.freeze(destination=self.root / "predecessor")
        protocol = self.protocol()
        protocol["protocol_id"] = "program-test-after-crash"
        protocol["source_commit"] = "d" * 40
        source = self._write_source(protocol)
        destination = self.root / "successor-after-crash"
        with (mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()),
              mock.patch.object(research_execution, "_replace_process_budget",
                                side_effect=OSError("simulated interruption after successor record"))):
            with self.assertRaisesRegex(OSError, "simulated interruption"):
                research_execution.successor_program_protocol(predecessor, source, destination)

        ledger_dir = self.ledger / "sample-program"
        interrupted_state = json.loads((ledger_dir / "process-budget.json").read_text())
        self.assertEqual(interrupted_state["frozen_protocol_sha256"],
                         (predecessor / "PROGRAM.sha256").read_text().split()[0])
        self.assertEqual(interrupted_state["event_count"], 1)
        self.assertTrue((ledger_dir / "protocol-successor.json").is_file())

        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            _, _, active_sha = read_frozen_program(destination)
        recovered_state = json.loads((ledger_dir / "process-budget.json").read_text())
        self.assertEqual(recovered_state["frozen_protocol_sha256"], active_sha)
        self.assertEqual(recovered_state["event_count"], 2)
        self.assertEqual(recovered_state["invocations_reserved"], 0)

    def test_orphaned_successor_package_is_inert_and_retryable(self):
        import research_execution
        from research_execution import read_frozen_program

        predecessor = self.freeze(destination=self.root / "predecessor")
        protocol = self.protocol()
        protocol["protocol_id"] = "program-test-unpublished"
        protocol["source_commit"] = "e" * 40
        source = self._write_source(protocol)
        destination = self.root / "unpublished-successor"
        with (mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()),
              mock.patch.object(research_execution, "_atomic_write_successor_record",
                                side_effect=OSError("simulated interruption before activation"))):
            with self.assertRaisesRegex(OSError, "simulated interruption"):
                research_execution.successor_program_protocol(predecessor, source, destination)

        ledger_dir = self.ledger / "sample-program"
        original_state = json.loads((ledger_dir / "process-budget.json").read_text())
        self.assertEqual(original_state["event_count"], 1)
        self.assertFalse((ledger_dir / "protocol-successor.json").exists())
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            with self.assertRaises(GateError):
                read_frozen_program(destination)

        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            repeated = research_execution.successor_program_protocol(predecessor, source, destination)
        self.assertEqual(repeated, (destination / "PROGRAM.sha256").read_text().split()[0])
        self.assertEqual(json.loads((ledger_dir / "process-budget.json").read_text())["event_count"], 2)

    def test_successor_rejects_science_budget_and_allowance_changes(self):
        import research_execution
        from research_execution import _validate_protocol_successor

        predecessor = self.protocol()
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            predecessor_config = research_execution._validate_bounded_program(predecessor)
        for field, mutate in (
            ("runs", lambda value: value[0].update({"stdin_artifact": None})),
            ("limits", lambda value: value.update({"max_address_space_bytes": value["max_address_space_bytes"] - 1024})),
        ):
            successor = json.loads(json.dumps(predecessor))
            successor["source_commit"] = "f" * 40
            successor["protocol_id"] = "program-test-v2"
            mutate(successor[field])
            with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
                successor_config = research_execution._validate_bounded_program(successor)
                with self.assertRaisesRegex(GateError, "changes frozen science"):
                    _validate_protocol_successor(predecessor, successor, predecessor_config, successor_config)

    def _pr56_refusal_fixture(self, suffix=""):
        protocol = self.protocol(max_wall=2.0, max_cpu=2.0)
        protocol["protocol_id"] = "constant-folding-screen-20261119"
        protocol["program_budget"]["program_id"] = "constant-folding-screen-pr56"
        protocol["program_budget"]["ledger_dir"] = str(self.ledger / "constant-folding-screen-pr56")
        protocol["limits"]["max_address_space_bytes"] = 3 * 1024 * 1024 * 1024
        predecessor = self.freeze(protocol, self.root / f"pr56-predecessor{suffix}")
        predecessor_sha = (predecessor / "PROGRAM.sha256").read_text().split()[0]
        refusal = self.root / f"PRETARGET-REFUSAL{suffix}.md"
        refusal.write_text(
            "No D7 target run started. The frozen package SHA is " + predecessor_sha + ".\n"
            "The bounded-program requested max_address_space_bytes=3221225472, while the "
            "effective inherited address-space ceiling is 536870912 bytes. The preflight "
            "correctly launched no worker; there is no pending reservation.\n")
        return protocol, predecessor, refusal

    def _descriptor_pr56_fixture(self, suffix="", address_space=3 * 1024 * 1024 * 1024,
                                 ledger_root=None, freeze_fixture=True):
        """Build a descriptor-backed synthetic PR #56-shaped predecessor."""
        import research_pipeline

        protocol = self.protocol(max_wall=2.0, max_cpu=2.0)
        ledger_root = self.ledger if ledger_root is None else ledger_root
        protocol["protocol_id"] = "constant-folding-screen-20261119"
        protocol["program_budget"]["program_id"] = "constant-folding-screen-pr56"
        protocol["program_budget"]["ledger_dir"] = str(ledger_root / "constant-folding-screen-pr56")
        protocol["limits"]["max_address_space_bytes"] = address_space
        protocol.pop("command")

        assessment = self.root / f"assessment{suffix}.bin"
        assessment.write_bytes(b"synthetic assessment, never consumed by this fixture")
        spec = self.root / f"preflight-spec{suffix}.json"
        spec.write_text(json.dumps({"limits": {"wall_seconds": 5, "cpu_seconds": 5,
            "address_space_bytes": 512 * 1024 * 1024, "output_bytes": 1024 * 1024}}))
        executable = {"id": "python", "path": str(self.python), "sha256": sha(self.python),
                      "role": "pipeline-executable"}
        artifacts = [executable,
            {"id": "training", "path": str(self.input_file), "sha256": sha(self.input_file), "role": "training"},
            {"id": "synthetic-check-data", "path": str(assessment), "sha256": sha(assessment), "role": "input"},
            {"id": "preflight-spec", "path": str(spec), "sha256": sha(spec), "role": "preflight-spec"}]

        def stage(name, inputs, outputs):
            argv = [str(self.python), "{run_manifest}", *[f"{{{slot}}}" for slot in inputs],
                    *[f"{{{slot}}}" for slot in outputs]]
            return {"executable_artifact": "python", "entrypoint_artifact": "python", "argv": argv,
                    "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                    "version": sys.version.split()[0], "runtime_identity": f"CPython {sys.version.split()[0]}",
                    "dependencies": [], "input_roles": ["run_manifest", *inputs],
                    "output_roles": outputs}

        stages = {
            "runner": stage("runner", ["training_bundle"], ["candidate_outputs"]),
            "verifier": stage("verifier", ["candidate_outputs"], ["verified_receipts"]),
            "scorer": stage("scorer", ["candidate_outputs", "verified_receipts", "assessment_bundle"], ["scores_output"]),
            "aggregator": stage("aggregator", ["scores_input"], ["report_output"]),
        }
        descriptor = {"schema": 1, "stages": stages}
        descriptor["sha256"] = research_pipeline.descriptor_digest(descriptor)
        protocol["pipeline_descriptor"] = descriptor
        protocol["artifacts"] = artifacts

        bindings = {
            "synthetic-runner": {"run_manifest": {"kind": "controller_file", "path": "preflight/runner.json"},
                                 "training_bundle": {"kind": "artifact", "artifact_id": "training"}},
            "synthetic-verifier": {"run_manifest": {"kind": "controller_file", "path": "preflight/verifier.json"},
                                   "candidate_outputs": {"kind": "run_output", "run_id": "synthetic-runner", "slot": "candidate_outputs"}},
            "synthetic-scorer-a": {"run_manifest": {"kind": "controller_file", "path": "preflight/scorer-a.json"},
                                   "candidate_outputs": {"kind": "run_output", "run_id": "synthetic-runner", "slot": "candidate_outputs"},
                                   "verified_receipts": {"kind": "run_output", "run_id": "synthetic-verifier", "slot": "verified_receipts"},
                                   "assessment_bundle": {"kind": "artifact", "artifact_id": "synthetic-check-data"}},
            "synthetic-scorer-b": {"kind": "controller_file", "path": "preflight/scorer-b.json"},
            "synthetic-aggregator": {"run_manifest": {"kind": "controller_file", "path": "preflight/aggregator.json"},
                                     "scores_input": {"kind": "run_output", "run_id": "synthetic-scorer-a", "slot": "scores_output"}},
        }
        bindings["synthetic-scorer-b"] = {**bindings["synthetic-scorer-a"],
                                          "run_manifest": {"kind": "controller_file", "path": "preflight/scorer-b.json"}}
        run_rows = [
            ("synthetic-runner", "runner"), ("synthetic-verifier", "verifier"),
            ("synthetic-scorer-a", "scorer"), ("synthetic-scorer-b", "scorer"),
            ("synthetic-aggregator", "aggregator"),
        ]
        protocol["runs"] = [{"run_id": run_id, "phase_id": "preflight", "stage_id": stage_id,
                             "stdin_artifact": None, "slot_bindings": bindings[run_id]}
                            for run_id, stage_id in run_rows]
        protocol["limits"].update({"max_invocations": len(run_rows), "max_total_cpu_seconds": 50.0,
                                   "max_total_wall_seconds": 50.0})
        protocol["program_budget"].update({"max_lifetime_invocations": len(run_rows),
                                           "max_lifetime_cpu_seconds": 50.0,
                                           "max_lifetime_wall_seconds": 50.0})
        protocol["phase_plan"] = [{"phase_id": phase, "run_ids": [run_id for run_id, _ in run_rows]
                                   if phase == "preflight" else []}
                                  for phase in ("preflight", "campaign", "verification", "scoring", "aggregation", "recovery")]
        protocol["preflight_qualification"] = {
            "stage_run_ids": {"runner": "synthetic-runner", "verifier": "synthetic-verifier",
                              "scorer": "synthetic-scorer-a", "aggregator": "synthetic-aggregator"},
            "expected_score_run_ids": ["synthetic-scorer-a", "synthetic-scorer-b"],
            "expected_control_count": 2,
            "expected_score_bindings": [
                {"run_id": "synthetic-scorer-a", "control_id": "control-a", "method": "synthetic", "seed": 1},
                {"run_id": "synthetic-scorer-b", "control_id": "control-b", "method": "synthetic", "seed": 1}],
            "spec_artifact_id": "preflight-spec"}
        import research_execution
        source = self.root / f"descriptor-source{suffix}.json"
        source.write_text(json.dumps(protocol, sort_keys=True))
        predecessor = self.root / f"descriptor-pr56{suffix}"
        if freeze_fixture:
            with (mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", ledger_root.resolve()),
                  mock.patch.object(research_execution, "effective_coordinator_address_space_limit",
                                    return_value=max(address_space, 4 * 1024 * 1024 * 1024))):
                research_execution.freeze_program_protocol(source, predecessor)
        else:
            return protocol, predecessor, None
        predecessor_sha = (predecessor / "PROGRAM.sha256").read_text().split()[0]
        refusal = self.root / f"descriptor-refusal{suffix}.md"
        refusal.write_text(
            f"No D7 target run started. Frozen package SHA256 {predecessor_sha}. "
            f"The bounded-program requested max_address_space_bytes={address_space}, while the "
            "effective inherited address-space ceiling is 536870912 bytes. "
            "The preflight correctly launched no worker; there is no pending reservation.\n")
        return protocol, predecessor, refusal

    def _patch_synthetic_pr56_identity(self, predecessor, refusal):
        import research_execution
        protocol_sha = (predecessor / "PROGRAM.sha256").read_text().split()[0]
        return (mock.patch.object(research_execution, "PR56_PREDECESSOR_PROTOCOL_SHA256", protocol_sha),
                mock.patch.object(research_execution, "PR56_RETAINED_REFUSAL_SHA256", sha(refusal)))

    def _rational_limits_recovery_fixture(self, suffix=""):
        """Create a disposable old-format package and its one-field recovery inputs."""
        import research_execution

        protocol, predecessor, _ = self._descriptor_pr56_fixture(f"-rational{suffix}")
        protocol["limits"].update({"max_cpu_seconds": 30.0, "max_wall_seconds": 45.0,
                                   "max_output_bytes": 8 * 1024 * 1024})
        for run in protocol["runs"]:
            run["max_cpu_seconds"] = 2.0
            run["max_wall_seconds"] = 2.0
        artifact = next(item for item in protocol["artifacts"] if item["id"] == "preflight-spec")
        original_spec_path = Path(artifact["path"])
        rehearsal = json.loads(original_spec_path.read_text())
        rehearsal["limits"] = dict(research_execution.RATIONAL_SEEDED_LIMITS)
        limits_source = self.root / f"rational-limits-source{suffix}.json"
        limits_source.write_text(json.dumps(rehearsal, sort_keys=True))
        old_spec = {key: value for key, value in rehearsal.items() if key != "limits"}
        old_spec_path = self.root / f"rational-old-spec{suffix}.json"
        old_spec_path.write_text(json.dumps(old_spec, sort_keys=True))
        artifact["path"] = str(old_spec_path)
        artifact["sha256"] = sha(old_spec_path)
        protocol["protocol_id"] = "rational-seeded-fixed-budget-test-v1"
        protocol["program_budget"]["program_id"] = "rational-seeded-fixed-budget-test"
        protocol["program_budget"]["ledger_dir"] = str(
            (self.ledger / "rational-seeded-fixed-budget-test").resolve())
        predecessor_dir = self.root / f"rational-predecessor{suffix}"
        import os
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            config = research_execution._validate_bounded_program(protocol)
            ledger = config["ledger_dir"]
            if ledger.exists():
                shutil.rmtree(ledger)
            encoded = research_execution.canonical_json(protocol)
            predecessor_dir.mkdir(exist_ok=True)
            (predecessor_dir / "program.json").write_bytes(encoded)
            predecessor_sha = research_execution.sha256_bytes(encoded)
            (predecessor_dir / "PROGRAM.sha256").write_text(f"{predecessor_sha}  program.json\n")
            research_execution._initialize_process_ledger(config)
        refusal = self.root / f"rational-refusal{suffix}.md"
        refusal.write_text(
            "No bounded stage was launched and no target run started.\n"
            f"Frozen bounded-program package SHA256 {predecessor_sha}.\n"
            "Canonical lifetime ledger: 0 invocations reserved, 0 CPU seconds charged, "
            "0 wall seconds charged, no pending reservation; its only ledger event is creation.\n")
        candidate = dict(old_spec)
        candidate["limits"] = dict(rehearsal["limits"])
        candidate_path = self.root / f"rational-candidate-spec{suffix}.json"
        candidate_path.write_text(json.dumps(candidate, sort_keys=True))
        successor = json.loads(json.dumps(protocol))
        successor["protocol_id"] = "rational-seeded-fixed-budget-test-v2"
        successor["source_commit"] = "b" * 40
        successor_artifact = next(item for item in successor["artifacts"] if item["id"] == "preflight-spec")
        successor_artifact["path"] = str(candidate_path)
        successor_artifact["sha256"] = sha(candidate_path)
        source = self.root / f"rational-successor{suffix}.json"
        source.write_bytes(research_execution.canonical_json(successor))
        return protocol, predecessor_dir, refusal, limits_source, successor, source, candidate_path, ledger

    def _patch_rational_recovery_identities(self, predecessor, refusal, limits_source, old_spec):
        import research_execution
        predecessor_sha = (predecessor / "PROGRAM.sha256").read_text().split()[0]
        return (
            mock.patch.object(research_execution, "RATIONAL_SEEDED_PROGRAM_ID",
                              "rational-seeded-fixed-budget-test"),
            mock.patch.object(research_execution, "RATIONAL_SEEDED_PREDECESSOR_PROTOCOL_SHA256",
                              predecessor_sha),
            mock.patch.object(research_execution, "RATIONAL_SEEDED_REFUSAL_SHA256", sha(refusal)),
            mock.patch.object(research_execution, "RATIONAL_SEEDED_PREDECESSOR_SPEC_SHA256", sha(old_spec)),
            mock.patch.object(research_execution, "RATIONAL_SEEDED_LIMITS_SOURCE_SHA256", sha(limits_source)),
        )

    def test_rational_preflight_limits_successor_is_limits_only_and_hash_bound(self):
        import contextlib
        import io
        import research_execution
        from research_execution import read_frozen_program, resolve_active_successor_program

        (predecessor_protocol, predecessor, refusal, limits_source, successor, source,
         candidate_path, ledger) = self._rational_limits_recovery_fixture()
        old_spec = Path(next(item["path"] for item in predecessor_protocol["artifacts"]
                             if item["id"] == "preflight-spec"))
        identities = self._patch_rational_recovery_identities(predecessor, refusal, limits_source, old_spec)
        original_events = (ledger / "process-events.jsonl").read_bytes()
        original_state = (ledger / "process-budget.json").read_bytes()

        # Any scientific/budget change fails before package creation or ledger mutation.
        changed = json.loads(json.dumps(successor))
        changed["limits"]["max_cpu_seconds"] += 1
        changed_source = self._write_source(changed)
        with contextlib.ExitStack() as stack:
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            with self.assertRaisesRegex(GateError, "beyond the limits-only"):
                research_execution.successor_program_protocol(
                    predecessor, changed_source, self.root / "rational-changed-science",
                    preflight_limits_refusal=refusal, preflight_limits_source=limits_source)
        self.assertFalse((self.root / "rational-changed-science").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), original_state)

        # JSON numeric equality must not let a float stand in for the pinned
        # integer cpu_seconds value. Reject it before writing a package or
        # changing the existing lifetime ledger.
        candidate = json.loads(candidate_path.read_text())
        candidate["limits"]["cpu_seconds"] = 8.0
        candidate_path.write_text(json.dumps(candidate, sort_keys=True))
        float_successor = json.loads(json.dumps(successor))
        spec_artifact = next(item for item in float_successor["artifacts"]
                             if item["id"] == "preflight-spec")
        spec_artifact["sha256"] = sha(candidate_path)
        float_source = self._write_source(float_successor)
        float_destination = self.root / "rational-float-limits"
        float_stderr = io.StringIO()
        with contextlib.ExitStack() as stack, contextlib.redirect_stderr(float_stderr):
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            self.assertEqual(research_execution.main([
                "successor-program", "--predecessor-dir", str(predecessor), "--protocol", str(float_source),
                "--destination", str(float_destination), "--preflight-limits-refusal", str(refusal),
                "--preflight-limits-source", str(limits_source)]), 3)
        self.assertIn("cpu_seconds must be an integer", float_stderr.getvalue())
        self.assertFalse(float_destination.exists())
        self.assertFalse((ledger / "protocol-successor.json").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), original_state)

        # Keep the pipeline descriptor valid while changing one pinned stage
        # entrypoint path. Limits recovery must reject this unrelated software
        # pin even though the substitute file has identical bytes.
        candidate["limits"]["cpu_seconds"] = 8
        candidate_path.write_text(json.dumps(candidate, sort_keys=True))
        unchanged_successor = json.loads(json.dumps(successor))
        software_pin = next(item for item in unchanged_successor["artifacts"] if item["id"] == "python")
        alternate_runtime = self.root / "alternate-python"
        alternate_runtime.write_bytes(Path(software_pin["path"]).read_bytes())
        alternate_runtime.chmod(0o755)
        software_pin["path"] = str(alternate_runtime)
        software_pin["sha256"] = sha(alternate_runtime)
        for stage in unchanged_successor["pipeline_descriptor"]["stages"].values():
            stage["argv"][0] = str(alternate_runtime)
        from research_pipeline import descriptor_digest
        unchanged_successor["pipeline_descriptor"]["sha256"] = descriptor_digest(
            unchanged_successor["pipeline_descriptor"])
        pin_source = self._write_source(unchanged_successor)
        pin_destination = self.root / "rational-changed-software-pin"
        pin_stderr = io.StringIO()
        with contextlib.ExitStack() as stack, contextlib.redirect_stderr(pin_stderr):
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            self.assertEqual(research_execution.main([
                "successor-program", "--predecessor-dir", str(predecessor), "--protocol", str(pin_source),
                "--destination", str(pin_destination), "--preflight-limits-refusal", str(refusal),
                "--preflight-limits-source", str(limits_source)]), 3)
        self.assertIn("beyond the limits-only", pin_stderr.getvalue())
        self.assertFalse(pin_destination.exists())
        self.assertFalse((ledger / "protocol-successor.json").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), original_state)

        # Restore exact candidate bytes and pins for the positive successor.
        candidate["limits"]["cpu_seconds"] = 8
        candidate_path.write_text(json.dumps(candidate, sort_keys=True))
        next(item for item in successor["artifacts"] if item["id"] == "preflight-spec")["sha256"] = sha(candidate_path)
        source.write_bytes(research_execution.canonical_json(successor))

        destination = self.root / "rational-successor-package"
        args = ["successor-program", "--predecessor-dir", str(predecessor),
                "--protocol", str(source), "--destination", str(destination),
                "--preflight-limits-refusal", str(refusal),
                "--preflight-limits-source", str(limits_source)]
        with contextlib.ExitStack() as stack, contextlib.redirect_stdout(io.StringIO()):
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            self.assertEqual(research_execution.main(args), 0)
            active, config, _ = read_frozen_program(destination)
            self.assertEqual(config["program_id"], "rational-seeded-fixed-budget-test")
            self.assertEqual(resolve_active_successor_program(predecessor), destination.resolve())
        self.assertEqual(json.loads(candidate_path.read_text())["limits"], research_execution.RATIONAL_SEEDED_LIMITS)
        event = json.loads((ledger / "protocol-successor.json").read_text())
        self.assertEqual(event["amendment_kind"], "rational_seeded_preflight_limits")
        self.assertEqual(event["predecessor_protocol_sha256"],
                         (predecessor / "PROGRAM.sha256").read_text().split()[0])
        self.assertEqual(event["refusal_sha256"], sha(refusal))
        self.assertEqual(event["limits_source_sha256"], sha(limits_source))
        self.assertEqual(event["predecessor_spec_sha256"], sha(old_spec))
        self.assertEqual(event["successor_spec_sha256"], sha(candidate_path))
        state = json.loads((ledger / "process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 0)
        self.assertEqual(state["cpu_seconds_charged"], 0)
        self.assertEqual(state["wall_seconds_charged"], 0)
        self.assertIsNone(state["pending"])
        self.assertEqual(active["runs"], successor["runs"])
        events_after_success = (ledger / "process-events.jsonl").read_bytes()

        second = json.loads(json.dumps(successor))
        second["protocol_id"] = "rational-seeded-fixed-budget-test-v3"
        second["source_commit"] = "c" * 40
        second_source = self._write_source(second)
        with contextlib.ExitStack() as stack, contextlib.redirect_stderr(io.StringIO()):
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            self.assertEqual(research_execution.main([
                "successor-program", "--predecessor-dir", str(predecessor), "--protocol", str(second_source),
                "--destination", str(self.root / "rational-second-amendment"),
                "--preflight-limits-refusal", str(refusal), "--preflight-limits-source", str(limits_source)]), 3)
        self.assertFalse((self.root / "rational-second-amendment").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), events_after_success)

    def test_rational_preflight_limits_successor_rejects_started_ledger(self):
        import contextlib
        import io
        import research_execution

        (protocol, predecessor, refusal, limits_source, successor, source,
         _, ledger) = self._rational_limits_recovery_fixture("-started")
        old_spec = Path(next(item["path"] for item in protocol["artifacts"] if item["id"] == "preflight-spec"))
        identities = self._patch_rational_recovery_identities(predecessor, refusal, limits_source, old_spec)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_text())
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            state["ledger_head"] = research_execution._process_ledger_event(
                ledger / "process-events.jsonl", {"event": "program_started"}, state["ledger_head"])
            state["event_count"] += 1
            research_execution._replace_process_budget(ledger, state)
        with contextlib.ExitStack() as stack, contextlib.redirect_stderr(io.StringIO()):
            for patcher in identities:
                stack.enter_context(patcher)
            stack.enter_context(mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()))
            self.assertEqual(research_execution.main([
                "successor-program", "--predecessor-dir", str(predecessor), "--protocol", str(source),
                "--destination", str(self.root / "rational-started-successor"),
                "--preflight-limits-refusal", str(refusal), "--preflight-limits-source", str(limits_source)]), 3)
        self.assertFalse((self.root / "rational-started-successor").exists())
        self.assertFalse((ledger / "protocol-successor.json").exists())

    def test_refusal_backed_successor_reduces_only_address_space_on_same_ledger(self):
        import research_execution
        from research_execution import read_frozen_program, resolve_active_successor_program

        protocol, predecessor, refusal = self._descriptor_pr56_fixture()
        ledger = self.ledger / "constant-folding-screen-pr56"
        original_events = (ledger / "process-events.jsonl").read_bytes()
        successor = json.loads(json.dumps(protocol))
        successor["protocol_id"] = "constant-folding-screen-pr56-resource-v2"
        successor["source_commit"] = "b" * 40
        successor["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        source = self._write_source(successor)
        destination = self.root / "pr56-successor"
        identity_patches = self._patch_synthetic_pr56_identity(predecessor, refusal)
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            research_execution.successor_program_protocol(predecessor, source, destination, refusal)
        event = json.loads((ledger / "protocol-successor.json").read_text())
        self.assertEqual(event["amendment_kind"], "address_space_reduction")
        self.assertEqual(event["predecessor_program_dir"], str(predecessor.resolve()))
        self.assertEqual(event["predecessor_protocol_sha256"],
                         (predecessor / "PROGRAM.sha256").read_text().split()[0])
        self.assertEqual(event["refusal_path"], str(refusal.resolve()))
        self.assertEqual(event["refusal_sha256"], sha(refusal))
        self.assertEqual(event["previous_address_space_bytes"], 3 * 1024 * 1024 * 1024)
        self.assertEqual(event["requested_address_space_bytes"], 512 * 1024 * 1024)
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        state = json.loads((ledger / "process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 0)
        self.assertEqual(state["cpu_seconds_charged"], 0)
        self.assertEqual(state["wall_seconds_charged"], 0)
        self.assertIsNone(state["pending"])
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            active, config, _ = read_frozen_program(destination)
            self.assertEqual(config["limits"]["max_address_space_bytes"], 512 * 1024 * 1024)
            self.assertEqual(resolve_active_successor_program(predecessor), destination.resolve())
        self.assertEqual(active["runs"], protocol["runs"])

        second = json.loads(json.dumps(successor))
        second["protocol_id"] = "constant-folding-screen-pr56-resource-v3"
        second["source_commit"] = "c" * 40
        second["limits"]["max_address_space_bytes"] = 256 * 1024 * 1024
        rejected_destination = self.root / "pr56-second-successor"
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            with self.assertRaisesRegex(GateError, "exactly to 512 MiB"):
                research_execution.successor_program_protocol(
                    predecessor, self._write_source(second), rejected_destination, refusal)
        self.assertFalse(rejected_destination.exists())

    def test_descriptor_resource_successor_rejects_pin_limit_and_refusal_substitution_before_activation(self):
        import research_execution

        protocol, predecessor, refusal = self._descriptor_pr56_fixture("-rejections")
        successor = json.loads(json.dumps(protocol))
        successor["protocol_id"] = "constant-folding-screen-pr56-resource-v2"
        successor["source_commit"] = "b" * 40
        successor["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        ledger = self.ledger / "constant-folding-screen-pr56"
        original_events = (ledger / "process-events.jsonl").read_bytes()
        original_state = (ledger / "process-budget.json").read_bytes()
        identity_patches = self._patch_synthetic_pr56_identity(predecessor, refusal)

        # A changed runner/software pin is rejected even though the descriptor
        # and its artifact digest are internally consistent.
        changed_pin = json.loads(json.dumps(successor))
        changed_executable = self.root / "different-pinned-python"
        changed_executable.write_bytes(self.python.read_bytes())
        changed_executable.chmod(0o755)
        changed_pin["artifacts"][0]["path"] = str(changed_executable)
        changed_pin["artifacts"][0]["sha256"] = sha(changed_executable)
        for descriptor_stage in changed_pin["pipeline_descriptor"]["stages"].values():
            descriptor_stage["argv"][0] = str(changed_executable)
        import research_pipeline
        changed_pin["pipeline_descriptor"]["sha256"] = research_pipeline.descriptor_digest(
            changed_pin["pipeline_descriptor"])
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            with self.assertRaisesRegex(GateError, "pinned benchmark artifacts"):
                research_execution.successor_program_protocol(
                    predecessor, self._write_source(changed_pin), self.root / "bad-pin", refusal)

        # A new independently identified package with a different initial
        # ceiling still cannot use the PR #56 resource amendment.
        separate_ledger_root = self.root / "other-ledger-root"
        other_protocol, other_predecessor, other_refusal = self._descriptor_pr56_fixture(
            "-different-start", address_space=2 * 1024 * 1024 * 1024,
            ledger_root=separate_ledger_root)
        other_successor = json.loads(json.dumps(other_protocol))
        other_successor["protocol_id"] = "constant-folding-screen-pr56-resource-v2"
        other_successor["source_commit"] = "c" * 40
        other_successor["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        other_patches = self._patch_synthetic_pr56_identity(other_predecessor, other_refusal)
        other_ledger = separate_ledger_root / "constant-folding-screen-pr56"
        before_other = (other_ledger / "process-events.jsonl").read_bytes()
        with (other_patches[0], other_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", separate_ledger_root.resolve())):
            with self.assertRaisesRegex(GateError, "exactly to 512 MiB"):
                research_execution.successor_program_protocol(
                    other_predecessor, self._write_source(other_successor),
                    self.root / "bad-start-limit", other_refusal)
        self.assertFalse((self.root / "bad-start-limit").exists())
        self.assertFalse((other_ledger / "protocol-successor.json").exists())
        self.assertEqual((other_ledger / "process-events.jsonl").read_bytes(), before_other)

        # A substituted file with matching narrative markers is not the
        # independently retained refusal identity.
        substituted = self.root / "substituted-refusal.md"
        substituted.write_text(refusal.read_text() + "substituted\n")
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            with self.assertRaisesRegex(GateError, "refusal record hash changed"):
                research_execution.successor_program_protocol(
                    predecessor, self._write_source(successor), self.root / "bad-refusal", substituted)

        self.assertFalse((self.root / "bad-pin").exists())
        self.assertFalse((self.root / "bad-refusal").exists())
        self.assertFalse((ledger / "protocol-successor.json").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), original_state)

    def test_resource_successor_rejects_other_changes_and_started_ledger(self):
        protocol, predecessor, refusal = self._pr56_refusal_fixture()
        changed = json.loads(json.dumps(protocol))
        changed["protocol_id"] = "constant-folding-screen-pr56-invalid"
        changed["source_commit"] = "d" * 40
        changed["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        changed["limits"]["max_cpu_seconds"] += 1
        rejected = self.command("successor-program", "--predecessor-dir", predecessor,
                                "--protocol", self._write_source(changed),
                                "--destination", self.root / "pr56-other-change",
                                "--resource-reduction-refusal", refusal)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertFalse((self.root / "pr56-other-change").exists())

        started_protocol, started, started_refusal = self._pr56_refusal_fixture("-started")
        run = self.command("run-program", "--protocol-dir", started, "--run-id", "preflight-unit")
        self.assertEqual(run.returncode, 0, run.stderr)
        lowered = json.loads(json.dumps(started_protocol))
        lowered["protocol_id"] = "constant-folding-screen-pr56-started-v2"
        lowered["source_commit"] = "e" * 40
        lowered["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        refused = self.command("successor-program", "--predecessor-dir", started,
                               "--protocol", self._write_source(lowered),
                               "--destination", self.root / "pr56-started-successor",
                               "--resource-reduction-refusal", started_refusal)
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse((self.root / "pr56-started-successor").exists())

    def test_resource_successor_below_inherited_ceiling_fails_before_activation(self):
        import research_execution

        protocol, predecessor, refusal = self._descriptor_pr56_fixture("-low-parent")
        successor = json.loads(json.dumps(protocol))
        successor["protocol_id"] = "constant-folding-screen-pr56-resource-v2-low-parent"
        successor["source_commit"] = "f" * 40
        successor["limits"]["max_address_space_bytes"] = 512 * 1024 * 1024
        source = self._write_source(successor)
        destination = self.root / "pr56-successor-low-parent"
        ledger = self.ledger / "constant-folding-screen-pr56"
        original_events = (ledger / "process-events.jsonl").read_bytes()
        original_state = (ledger / "process-budget.json").read_bytes()
        identity_patches = self._patch_synthetic_pr56_identity(predecessor, refusal)
        with (identity_patches[0], identity_patches[1],
              mock.patch.object(research_execution, "effective_coordinator_address_space_limit",
                                return_value=256 * 1024 * 1024),
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve())):
            with self.assertRaisesRegex(GateError, r"536870912 bytes.*effective 268435456-byte"):
                research_execution.successor_program_protocol(predecessor, source, destination, refusal)

        self.assertFalse(destination.exists())
        self.assertFalse((ledger / "protocol-successor.json").exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), original_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), original_state)

    def test_successor_refuses_admission_after_any_invocation_reservation(self):
        import research_execution

        predecessor = self.freeze(destination=self.root / "predecessor")
        result = self.command("run-program", "--protocol-dir", predecessor, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 0, result.stderr)
        successor = self.protocol()
        successor["source_commit"] = "9" * 40
        successor["protocol_id"] = "program-test-v2"
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()):
            with self.assertRaisesRegex(GateError, "before any admission|unused ledger"):
                research_execution.successor_program_protocol(
                    predecessor, self._write_source(successor), self.root / "forbidden-successor")
        self.assertFalse((self.root / "forbidden-successor").exists())

    def test_successor_hash_chain_preserves_three_historical_event_hashes(self):
        from research_execution import (_active_protocol_sha256, _process_ledger_identity, _read_process_ledger_events,
                                        compact_json, sha256_bytes)

        ledger = self.root / "three-event-ledger"
        ledger.mkdir()
        old_protocol_sha = "1" * 64
        new_protocol_sha = "2" * 64
        allowance = {"invocations": 49, "cpu_seconds": 333.0, "wall_seconds": 426.0}
        plan = {"amendment_id": "continuation", "coordinator_allowance":
                {"cpu_seconds": 11.0, "exclusive_wall_seconds": 11.0},
                "overall_deadline_seconds": 426.0}
        budget = {"max_new_invocations": 49, "max_new_cpu_seconds": 333.0,
                  "max_new_wall_seconds": 426.0}
        identity = _process_ledger_identity({"budget": budget, "program_id": "study",
            "frozen_protocol_sha256": old_protocol_sha, "continuation_plan": plan})
        payloads = [
            {"event": "created", **identity},
            {"event": "historical_import", "import_id": "retained-v7"},
            {"event": "amendment_authorized", "authorization_sha256": "3" * 64,
             "allowance": allowance},
        ]
        previous = "0" * 64
        historical = []
        for payload in payloads:
            event = {**payload, "previous_hash": previous}
            previous = sha256_bytes(compact_json(event))
            event["event_sha256"] = previous
            historical.append(event)
        (ledger / "process-events.jsonl").write_bytes(
            b"".join(compact_json(event) + b"\n" for event in historical))
        event = {"schema": 1, "event": "protocol_successor_authorized", "program_id": "study",
                 "predecessor_protocol_sha256": old_protocol_sha,
                 "successor_protocol_sha256": new_protocol_sha,
                 "predecessor_program_dir": str(self.root / "v7"),
                 "successor_program_dir": str(self.root / "v8"), "event_index": 3,
                 "compatibility_sha256": "4" * 64, "authorization_sha256": "3" * 64,
                 "allowance": allowance, "previous_hash": previous}
        event["event_sha256"] = sha256_bytes(compact_json(event))
        (ledger / "protocol-successor.json").write_bytes(json.dumps(event, sort_keys=True).encode())

        events = _read_process_ledger_events(ledger)
        self.assertEqual(len(events), 4)
        self.assertEqual([item["event_sha256"] for item in events[:3]],
                         [item["event_sha256"] for item in historical])
        self.assertEqual(events[3]["event_sha256"], event["event_sha256"])
        self.assertEqual(_active_protocol_sha256(events), new_protocol_sha)

    def test_successor_allows_only_the_coordinator_supervisor_schema_upgrade(self):
        from research_execution import _validate_protocol_successor

        predecessor = {
            "schema": 1, "kind": "bounded_program", "protocol_id": "study-v7",
            "source_commit": "1" * 40,
            "program_budget": {"program_id": "study", "max_new_invocations": 49,
                               "max_new_cpu_seconds": 333, "max_new_wall_seconds": 426},
            "continuation_authorization": {"schema": 1, "amendment_id": "same-amendment",
                                            "prospective_allowance": {"invocations": 49}},
            "artifacts": [
                {"id": "source-execution", "role": "pipeline-dependency", "path": "/old/execution.py",
                 "sha256": "2" * 64},
                {"id": "authorization-amendment", "role": "authorization-amendment",
                 "path": "/data/authorization.json", "sha256": "3" * 64},
            ],
            "controls": ["control-a"], "run_matrix": ["run-a"],
            "acceptance_criteria": {"exact_recovery": 4}, "limits": {"memory": 512},
        }
        successor = json.loads(json.dumps(predecessor))
        successor["protocol_id"] = "study-v8"
        successor["source_commit"] = "4" * 40
        successor["continuation_authorization"]["schema"] = 2
        successor["continuation_authorization"]["coordinator_supervisor_artifact_id"] = "source-supervisor"
        successor["artifacts"][0]["path"] = "/new/execution.py"
        successor["artifacts"][0]["sha256"] = "5" * 64
        successor["artifacts"].append({"id": "source-supervisor", "role": "coordinator-entrypoint",
                                        "path": "/new/coordinator_supervisor.py", "sha256": "6" * 64})
        config = {"program_id": "study", "ledger_dir": self.ledger / "study"}
        compatibility = _validate_protocol_successor(predecessor, successor, config, config)
        self.assertEqual(len(compatibility), 64)

        changed_science = json.loads(json.dumps(successor))
        changed_science["controls"] = ["control-b"]
        with self.assertRaisesRegex(GateError, "changes frozen science"):
            _validate_protocol_successor(predecessor, changed_science, config, config)

    def test_successor_refuses_active_phase_and_started_deadline(self):
        from research_execution import _ensure_unstarted_ledger

        base_state = {"accounting_scope": "prospective_continuation_only",
            "invocations_reserved": 0, "pending": None,
            "qualification_status": "preflight_pending", "active_coordinator_phase": None,
            "terminal_status": None, "overall_start_monotonic_ns": None,
            "overall_deadline_monotonic_ns": None, "cpu_seconds_charged": 0.0,
            "wall_seconds_charged": 0.0, "coordinator_cpu_seconds_charged": 0.0,
            "coordinator_exclusive_wall_seconds_charged": 0.0}
        prefix = [{"event": "created"}, {"event": "historical_import"},
                  {"event": "amendment_authorized"}]
        for update in (
            {"active_coordinator_phase": {"phase_id": "primary_preflight"}},
            {"overall_start_monotonic_ns": 17, "overall_deadline_monotonic_ns": 443},
            {"terminal_status": "coordinator_memory_limit"},
        ):
            with self.assertRaisesRegex(GateError, "unused ledger"):
                _ensure_unstarted_ledger({**base_state, **update}, prefix)

    def test_pinned_python_process_streams_binary_stdin_and_both_outputs(self):
        frozen = self.freeze()
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        receipt_path = frozen / "runs/preflight-unit/receipt.json"
        receipt_detail = receipt_path.read_text() if receipt_path.exists() else "missing receipt"
        self.assertEqual(result.returncode, 0, f"{result.stderr}\n{receipt_detail}")
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "completed")
        self.assertGreaterEqual(receipt["charged_cpu_seconds"], receipt["cpu_seconds"])
        self.assertGreaterEqual(receipt["charged_wall_seconds"], receipt["wall_seconds"])
        self.assertIsInstance(receipt["target_cpu_seconds"], (int, float))
        self.assertIsInstance(receipt["supervisor_cpu_seconds"], (int, float))
        self.assertIsInstance(receipt["supervisor_wall_seconds"], (int, float))
        self.assertIsInstance(receipt["estimated_combined_peak_rss_bytes"], int)
        self.assertAlmostEqual(receipt["cpu_seconds"],
                               receipt["target_cpu_seconds"] + receipt["supervisor_cpu_seconds"], places=6)
        self.assertTrue(receipt["supervisor_cpu_is_lower_bound"])
        self.assertEqual((frozen / "runs/preflight-unit/stdout.bin").read_bytes(), b"OUT:payload-\x00-with-bytes")
        self.assertEqual((frozen / "runs/preflight-unit/stderr.bin").read_bytes(), b"ERR")
        verified = self.command("verify-program", "--protocol-dir", frozen)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertTrue(json.loads(verified.stdout)["status"] == "valid")
        self.assertFalse((self.solver_ledger / "sample-program").exists())


    def test_pinned_bounded_program_can_run_correlated_interactive_session(self):
        helper = ROOT / "scripts" / "bounded_interactive_session.py"
        request = self.root / "requester.py"
        response = self.root / "responder.py"
        request.write_text(
            "import sys\n"
            "print('{\\\"type\\\":\\\"query\\\",\\\"id\\\":\\\"q1\\\",\\\"input\\\":7}',flush=True)\n"
            "answer=sys.stdin.buffer.readline()\n"
            "print('{\\\"type\\\":\\\"final\\\",\\\"payload\\\":'+answer.strip().decode()+'}')\n")
        response.write_text(
            "import sys,json\n"
            "request=json.loads(sys.stdin.buffer.readline())\n"
            "print(json.dumps({'id':request['id'],'value':request['input']*2}),flush=True)\n")
        self._write_program(
            "import json,pathlib,sys\n"
            "assert sys.dont_write_bytecode\n"
            f"sys.path.insert(0,{str(ROOT / 'scripts')!r})\n"
            "from bounded_interactive_session import run_session\n"
            "import hashlib\n"
            "def pin(path): return {'executable':sys.executable,'sha256':hashlib.sha256(open(sys.executable,'rb').read()).hexdigest(),'runtime_files':[{'path':path,'sha256':hashlib.sha256(open(path,'rb').read()).hexdigest()}]}\n"
            "r=run_session([sys.executable," + repr(str(request)) + "],"
            "[sys.executable," + repr(str(response)) + "],cwd=pathlib.Path.cwd(),"
            "environment={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','PYTHONDONTWRITEBYTECODE':'1'},"
            "wall_seconds=1.5,max_frame_bytes=1024,max_protocol_bytes=8192,max_requests=4,"
            "max_cpu_seconds=2.0,max_memory_bytes=512*1024*1024,"
            "request_identity=pin(" + repr(str(request)) + "),response_identity=pin(" + repr(str(response)) + "))\n"
            "print(json.dumps(r,sort_keys=True,separators=(',',':')))\n"
            "sys.exit(0 if r['status']=='completed' else 3)\n")
        protocol = self.protocol(max_wall=3.0, max_total_wall=6.0)
        protocol["command"]["environment"]["PYTHONDONTWRITEBYTECODE"] = "1"
        protocol["command"]["runtime_files"] = [
            {"path": str(self.script), "sha256": sha(self.script)},
            {"path": str(helper), "sha256": sha(helper)},
            {"path": str(request), "sha256": sha(request)},
            {"path": str(response), "sha256": sha(response)},
        ]
        frozen = self.freeze(protocol, self.root / "interactive-frozen")
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "completed")
        captured = json.loads((frozen / "runs/preflight-unit/stdout.bin").read_text())
        self.assertEqual(captured["status"], "completed")
        self.assertEqual(captured["request_count"], 1)
        event = captured["events"][0]
        self.assertEqual(event["previous_sha256"], "0" * 64)
        self.assertEqual(len(event["sha256"]), 64)
        verified = self.command("verify-program", "--protocol-dir", frozen)
        self.assertEqual(verified.returncode, 0, verified.stderr)

    @unittest.skipUnless(os.environ.get("GENETIK_RESEARCH_CPP_FIXTURE"),
                         "native process fixture is supplied by CTest")
    def test_pinned_native_cpp_process_uses_the_same_bounded_contract(self):
        executable = Path(os.environ["GENETIK_RESEARCH_CPP_FIXTURE"]).resolve()
        protocol = self.protocol()
        protocol["program_budget"]["program_id"] = "native-cpp-program"
        protocol["program_budget"]["ledger_dir"] = str((self.ledger / "native-cpp-program").resolve())
        protocol["command"] = {
            "executable": str(executable), "sha256": sha(executable), "version": "fixture-v1",
            "args": [], "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
            "runtime_files": [],
        }
        protocol["program_budget"]["max_lifetime_invocations"] = 1
        if os.environ.get("GENETIK_RESEARCH_CPP_FIXTURE_SANITIZED", "").strip().lower() in {
            "1", "on", "true", "yes",
        }:
            # ASan reserves a very large virtual shadow mapping. Keep the
            # isolated test fixture's explicit cap above that reservation;
            # independent tests still exercise ordinary address-space limits.
            protocol["limits"]["max_address_space_bytes"] = 1 << 46
        destination = self.root / "frozen-cpp"
        frozen = self.freeze(protocol, destination)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        receipt_path = frozen / "runs/preflight-unit/receipt.json"
        receipt_detail = receipt_path.read_text() if receipt_path.exists() else "missing receipt"
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout}\nstderr={result.stderr}\n{receipt_detail}")
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual((frozen / "runs/preflight-unit/stdout.bin").read_bytes(),
                         b"CPP:" + self.input_file.read_bytes())
        self.assertEqual((frozen / "runs/preflight-unit/stderr.bin").read_bytes(), b"CPPERR")

    def test_protocol_requires_complete_phase_budget_before_freeze(self):
        protocol = self.protocol(max_total_cpu=2.0)
        protocol["program_budget"]["max_lifetime_invocations"] = 2
        protocol["program_budget"]["max_lifetime_cpu_seconds"] = 2.0
        protocol["limits"]["max_invocations"] = 2
        protocol["limits"]["max_cpu_seconds"] = 1.5
        protocol["limits"]["max_wall_seconds"] = 1.5
        protocol["limits"]["max_total_wall_seconds"] = 3.0
        protocol["program_budget"]["max_lifetime_wall_seconds"] = 3.0
        protocol["runs"].append({"run_id": "campaign-step", "phase_id": "campaign", "stdin_artifact": "training"})
        protocol["phase_plan"][0]["run_ids"] = ["preflight-unit"]
        protocol["phase_plan"][1]["run_ids"] = ["campaign-step"]
        result = self.command("freeze-program", "--protocol", self._write_source(protocol),
                              "--destination", self.root / "bad-frozen")
        self.assertEqual(result.returncode, 3)
        self.assertIn("phase plan", result.stderr)
        self.assertFalse((self.root / "bad-frozen").exists())

    def test_cumulative_charges_preserve_measured_overshoot_and_reserved_failure_envelope(self):
        from research_execution import charged_program_resources
        measured = {"target_cpu_seconds": 1.2, "target_wall_seconds": 1.5,
                    "cpu_seconds": 4.7, "worker_process_tree_cpu_seconds": 6.2,
                    "wall_seconds": 9.0, "process_group_rss_available": True}
        incomplete, cpu_charge, wall_charge = charged_program_resources(measured, "cpu_limit", 2.0, 3.0)
        self.assertTrue(incomplete)
        self.assertEqual(cpu_charge, 6.2)
        self.assertEqual(wall_charge, 9.0)
        measured_success = {**measured, "target_cpu_seconds": 5.2, "target_wall_seconds": 5.5,
                            "cpu_seconds": 8.6, "worker_process_tree_cpu_seconds": 8.7,
                            "wall_seconds": 9.0}
        incomplete, cpu_charge, wall_charge = charged_program_resources(
            measured_success, "completed", 2.0, 3.0)
        self.assertFalse(incomplete)
        self.assertEqual(cpu_charge, 8.7)
        self.assertEqual(wall_charge, 9.0)


    def test_lifetime_invocation_capacity_is_reserved_for_the_whole_remaining_plan(self):
        protocol = self.protocol(max_total_cpu=5.0, max_total_wall=5.0)
        protocol["program_budget"]["max_lifetime_invocations"] = 1
        first = self.freeze(protocol, self.root / "first-protocol")
        completed = self.command("run-program", "--protocol-dir", first, "--run-id", "preflight-unit")
        self.assertEqual(completed.returncode, 0, completed.stderr)

        second_protocol = json.loads(json.dumps(protocol))
        second_protocol["protocol_id"] = "second-program-protocol"
        second_protocol["runs"][0]["run_id"] = "second-run"
        second_protocol["phase_plan"][0]["run_ids"] = ["second-run"]
        second_protocol["program_budget"]["ledger_dir"] = protocol["program_budget"]["ledger_dir"]
        second_source = self._write_source(second_protocol)
        second = self.root / "second-protocol"
        result = self.command("freeze-program", "--protocol", second_source, "--destination", second)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lifetime identity/limits changed", result.stderr)
        self.assertFalse(second.exists())
        state = json.loads((self.ledger / "sample-program/process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 1)

    def _write_source(self, protocol):
        path = self.root / "bad-protocol.json"
        path.write_text(json.dumps(protocol, sort_keys=True))
        return path

    def test_runtime_dependency_tamper_refused_without_invocation(self):
        frozen = self.freeze()
        with self.script.open("a") as stream:
            stream.write("# tampered\n")
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 3)
        state = json.loads((self.ledger / "sample-program/process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 0)

    def test_coordinated_frozen_protocol_and_marker_tamper_refused_without_invocation(self):
        frozen = self.freeze()
        program_path = frozen / "program.json"
        protocol = json.loads(program_path.read_text())
        protocol["protocol_id"] = "substituted-frozen-plan"
        encoded = json.dumps(protocol, sort_keys=True, separators=(",", ":")).encode()
        program_path.chmod(0o644)
        program_path.write_bytes(encoded)
        marker_path = frozen / "PROGRAM.sha256"
        marker_path.chmod(0o644)
        marker_path.write_text(f"{hashlib.sha256(encoded).hexdigest()}  program.json\n")

        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 3)
        self.assertIn("different frozen protocol", result.stderr)
        state = json.loads((self.ledger / "sample-program/process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 0)
        self.assertFalse((frozen / "runs/preflight-unit").exists())

    def test_assessment_identity_is_not_opened_before_scoring(self):
        protocol = self.protocol()
        protocol["artifacts"].append({"id": "assessment", "path": str(self.root / "sealed-assessment.tsv"),
                                      "sha256": "f" * 64, "role": "assessment"})
        protocol["runs"][0]["stdin_artifact"] = "assessment"
        frozen = self.freeze(protocol)
        self.assertFalse((self.root / "sealed-assessment.tsv").exists())
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("scoring", result.stderr)
        self.assertFalse((frozen / "runs/preflight-unit/reservation.json").exists())

    def test_wall_timeout_is_explicit_and_charged_at_full_allowance(self):
        self._write_program("import time\ntime.sleep(2)\n")
        frozen = self.freeze(self.protocol(max_wall=0.15, max_total_wall=3.15))
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "timed_out")
        self.assertGreaterEqual(receipt["charged_wall_seconds"], 0.15)

    def test_combined_stdout_stderr_limit_is_enforced(self):
        self._write_program("import sys\nsys.stdout.write('x'*80)\nsys.stderr.write('y'*80)\n")
        frozen = self.freeze(self.protocol(max_output=100))
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "output_limit")
        self.assertLessEqual(receipt["stdout_bytes"] + receipt["stderr_bytes"], 100)

    def test_fast_exit_preserves_wait4_measurements_when_group_sampling_misses(self):
        self._write_program("import os\nos.write(1,b'fast')\n")
        protocol = self.protocol()
        protocol["runs"][0]["stdin_artifact"] = None
        frozen = self.freeze(protocol)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        # A fast process may disappear before the first /proc sample. Its
        # waited-child rusage remains available, while group RSS is explicit.
        self.assertIn(result.returncode, (0, 2), result.stderr)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertIn(receipt["status"], {"completed", "resource_accounting_unavailable"})
        self.assertIsNotNone(receipt["waited_child_peak_rss_bytes"])
        self.assertGreaterEqual(receipt["waited_child_cpu_seconds"], 0.0)
        if not receipt["process_group_rss_available"]:
            self.assertEqual(receipt["status"], "resource_accounting_unavailable")

    def test_partial_output_and_interactive_stdin_are_not_line_buffered(self):
        self._write_program(
            "import os,sys\nos.write(1,b'prompt:')\ndata=sys.stdin.buffer.read(7)\n"
            "os.write(1,b'answer='+data)\n"
        )
        frozen = self.freeze(self.protocol())
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual((frozen / "runs/preflight-unit/stdout.bin").read_bytes(), b"prompt:answer=payload")

    def test_simultaneous_stdout_and_stderr_larger_than_pipe_capacity(self):
        self._write_program(
            "import os,threading\ndef w(fd,b):\n  for _ in range(32): os.write(fd,b*32768)\n"
            "a=threading.Thread(target=w,args=(1,b'x')); b=threading.Thread(target=w,args=(2,b'y'))\n"
            "a.start();b.start();a.join();b.join()\n"
        )
        protocol = self.protocol(max_output=2 * 1024 * 1024, max_total_wall=5.0)
        protocol["runs"][0]["stdin_artifact"] = None
        protocol["limits"]["max_output_bytes"] = 2 * 1024 * 1024
        protocol["limits"]["max_total_wall_seconds"] = 5.0
        frozen = self.freeze(protocol)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        receipt_path = frozen / "runs/preflight-unit/receipt.json"
        receipt_detail = receipt_path.read_text() if receipt_path.exists() else "missing receipt"
        self.assertEqual(result.returncode, 0, f"{result.stderr}\n{receipt_detail}")
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(receipt["stdout_bytes"], 1024 * 1024)
        self.assertEqual(receipt["stderr_bytes"], 1024 * 1024)

    def test_abnormal_exit_is_distinct_from_timeout_and_resource_exhaustion(self):
        self._write_program("import os,signal\nos.kill(os.getpid(),signal.SIGTERM)\n")
        protocol = self.protocol()
        protocol["runs"][0]["stdin_artifact"] = None
        frozen = self.freeze(protocol)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "signaled")
        self.assertEqual(receipt["returncode"], -signal.SIGTERM)

    def test_leader_exit_cleans_up_a_surviving_descendant(self):
        pid_file = self.root / "descendant.pid"
        self._write_program(
            "import pathlib,subprocess,sys\np=subprocess.Popen([sys.executable,'-c','import time; time.sleep(10)'])\n"
            "pathlib.Path(sys.argv[1]).write_text(str(p.pid))\n",
        )
        protocol = self.protocol()
        protocol["runs"][0]["stdin_artifact"] = None
        protocol["command"]["args"].append(str(pid_file))
        protocol["command"]["runtime_files"][0]["sha256"] = sha(self.script)
        frozen = self.freeze(protocol)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "orphaned_process_group")
        descendant = int(pid_file.read_text())
        try:
            with open(f"/proc/{descendant}/stat") as stream:
                state = stream.read().rsplit(")", 1)[1].split()[0]
            self.assertEqual(state, "Z")
        except FileNotFoundError:
            pass

    def test_escaped_session_descendant_cannot_hold_output_pipe_past_deadline(self):
        pid_file = self.root / "escaped-descendant.pid"
        self._write_program(
            "import pathlib,subprocess,sys,time\n"
            "p=subprocess.Popen([sys.executable,'-c',\"import os,sys,time; os.setsid(); "
            "open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(10)\",str(sys.argv[1])])\n"
            "deadline=time.monotonic()+0.4\n"
            "while time.monotonic()<deadline and not pathlib.Path(sys.argv[1]).exists(): time.sleep(0.005)\n"
            "pathlib.Path(sys.argv[1]+'.parent').write_text(str(p.pid))\n",
        )
        protocol = self.protocol(max_wall=0.5, max_total_wall=3.5)
        protocol["runs"][0]["stdin_artifact"] = None
        protocol["command"]["args"].append(str(pid_file))
        frozen = self.freeze(protocol)
        started = time.monotonic()
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        elapsed = time.monotonic() - started
        self.assertEqual(result.returncode, 2)
        self.assertLess(elapsed, 2.0)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertIn(receipt["status"], {"orphaned_process_group", "timed_out"})
        child_pid = int(pid_file.read_text())
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            try:
                stat = Path(f"/proc/{child_pid}/stat")
                if not stat.exists() or stat.read_text().rsplit(")", 1)[1].split()[0] == "Z":
                    break
            except OSError:
                break
            time.sleep(0.01)
        else:
            self.fail("escaped descendant survived bounded process cleanup")

    def test_timeout_cleans_up_escaped_session_descendant(self):
        pid_file = self.root / "timeout-escaped.pid"
        self._write_program(
            "import pathlib,subprocess,sys,time\n"
            "p=subprocess.Popen([sys.executable,'-c',\"import os,sys,time; os.setsid(); "
            "open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(10)\",str(sys.argv[1])])\n"
            "pathlib.Path(sys.argv[1]+'.parent').write_text(str(p.pid))\n"
            "time.sleep(10)\n",
        )
        protocol = self.protocol(max_wall=0.3, max_total_wall=3.3)
        protocol["runs"][0]["stdin_artifact"] = None
        protocol["command"]["args"].append(str(pid_file))
        frozen = self.freeze(protocol)
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertIn(receipt["status"], {"timed_out", "orphaned_process_group"})
        child_pid = int(pid_file.read_text())
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            try:
                stat = Path(f"/proc/{child_pid}/stat")
                if not stat.exists() or stat.read_text().rsplit(")", 1)[1].split()[0] == "Z":
                    break
            except OSError:
                break
            time.sleep(0.01)
        else:
            self.fail("escaped descendant survived supervisor timeout")

    def test_preexisting_unrelated_child_is_not_killed(self):
        from bounded_process import run_bounded_process
        unrelated = subprocess.Popen([str(self.python), "-c", "import time; time.sleep(10)"])
        try:
            limits = {"max_cpu_seconds": 1, "max_wall_seconds": 2, "max_address_space_bytes": 256*1024*1024,
                      "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000}
            result = run_bounded_process([str(self.python), "-c", "import time; time.sleep(.1); print('ok')"], b"",
                {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, self.root, limits)
            self.assertEqual(result["status"], "completed")
            self.assertIsNone(unrelated.poll())
        finally:
            unrelated.terminate()
            unrelated.wait(timeout=2)

    def test_unrelated_child_started_during_supervision_is_not_killed(self):
        from bounded_process import run_bounded_process
        unrelated_processes = []
        limits = {"max_cpu_seconds": 1, "max_wall_seconds": 2, "max_address_space_bytes": 256*1024*1024,
                  "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000}
        env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}

        def launch_unrelated():
            time.sleep(0.03)
            unrelated_processes.append(subprocess.Popen(
                [str(self.python), "-c", "import time; time.sleep(10)"]))

        thread = threading.Thread(target=launch_unrelated)
        thread.start()
        try:
            result = run_bounded_process([str(self.python), "-c", "import time; time.sleep(.15); print('ok')"],
                b"", env, self.root, limits)
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
            self.assertEqual(result["status"], "completed")
            self.assertEqual(len(unrelated_processes), 1)
            self.assertIsNone(unrelated_processes[0].poll())
        finally:
            thread.join(timeout=2)
            for unrelated in unrelated_processes:
                if unrelated.poll() is None:
                    unrelated.terminate()
                unrelated.wait(timeout=2)

    def test_fast_and_delayed_process_resource_statuses_are_explicit(self):
        from bounded_process import run_bounded_process
        env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}
        limits = {"max_cpu_seconds": 1, "max_wall_seconds": 2, "max_address_space_bytes": 256*1024*1024,
                  "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000}
        fast = run_bounded_process([str(self.python), "-c", "pass"], b"", env, self.root, limits)
        if fast["process_group_rss_available"]:
            self.assertEqual(fast["status"], "completed")
            self.assertIsInstance(fast["peak_process_group_rss_bytes"], int)
        else:
            self.assertEqual(fast["status"], "resource_accounting_unavailable")
        delayed = run_bounded_process([str(self.python), "-c", "import time; time.sleep(.15); print('done')"],
                                      b"", env, self.root, limits)
        self.assertEqual(delayed["status"], "completed")
        self.assertTrue(delayed["process_group_rss_available"])
        self.assertIn(b"done", delayed["stdout"])
        self.assertGreaterEqual(delayed["waited_child_cpu_seconds"], 0)

    def test_target_cpu_measurement_is_separate_from_supervisor_cpu_budget(self):
        from bounded_process import run_bounded_process
        limits = {"max_cpu_seconds": 5.5, "max_wall_seconds": 8, "max_address_space_bytes": 256*1024*1024,
                  "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000}
        busy_target = ("import time\nend=time.process_time()+3.25\nvalue=0\n"
                       "while time.process_time()<end: value+=1\nprint(value)\n")
        result = run_bounded_process([str(self.python), "-c", busy_target],
            b"", {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, self.root, limits)
        self.assertEqual(result["status"], "completed", result.get("harness_diagnostic"))
        self.assertGreaterEqual(result["target_cpu_seconds"], 3.0)
        self.assertGreaterEqual(result["waited_child_cpu_seconds"], 3.0)
        self.assertLess(result["supervisor_cpu_seconds"], 2.0)

    def test_isolated_supervisor_can_monitor_a_long_bounded_wait(self):
        from bounded_process import run_bounded_process
        limits = {"max_cpu_seconds": 20, "max_wall_seconds": 20,
                  "max_address_space_bytes": 256*1024*1024,
                  "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000,
                  "supervisor_cpu_seconds": 8}
        result = run_bounded_process(
            [str(self.python), "-c", "import time; time.sleep(15); print('done')"], b"",
            {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, self.root, limits)
        self.assertEqual(result["status"], "completed", result.get("harness_diagnostic"))
        self.assertIn(b"done", result["stdout"])
        self.assertLess(result["supervisor_cpu_seconds"], 2.0)
        self.assertLess(result["worker_process_tree_cpu_seconds"], 8.0)

    def test_target_cpu_exhaustion_remains_distinct_from_supervisor_cpu_limit(self):
        from bounded_process import run_bounded_process
        limits = {"max_cpu_seconds": 1.0, "max_wall_seconds": 5,
                  "max_address_space_bytes": 256*1024*1024,
                  "max_stdin_bytes": 10, "max_output_bytes": 1000, "max_file_bytes": 1000}
        result = run_bounded_process(
            [str(self.python), "-c", "while True: pass"], b"",
            {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, self.root, limits)
        self.assertEqual(result["status"], "cpu_limit")
        self.assertIsNotNone(result["target_cpu_seconds"])
        self.assertLess(result["supervisor_cpu_seconds"], 3.0)

    def test_nonzero_and_signal_exit_are_distinct(self):
        self._write_program("import sys\nsys.stdin.buffer.read()\nsys.exit(7)\n")
        frozen = self.freeze()
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())["status"], "nonzero_exit")

        self._write_program("import os, signal, sys\nsys.stdin.buffer.read()\nos.kill(os.getpid(), signal.SIGTERM)\n")
        protocol = self.protocol()
        protocol["program_budget"]["program_id"] = "sample-program-signal"
        protocol["program_budget"]["ledger_dir"] = str((self.ledger / "sample-program-signal").resolve())
        frozen = self.freeze(protocol, self.root / "frozen-signal")
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())["status"], "signaled")

    def test_large_simultaneous_stdout_stderr_are_drained_without_deadlock(self):
        self._write_program("import sys\nsys.stdout.buffer.write(b'o'*200000)\nsys.stdout.flush()\nsys.stderr.buffer.write(b'e'*200000)\nsys.stderr.flush()\n")
        frozen = self.freeze(self.protocol(max_output=500000))
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["stdout_bytes"], 200000)
        self.assertEqual(receipt["stderr_bytes"], 200000)

    def test_orphaned_descendant_is_terminated_after_parent_exits(self):
        pid_file = self.root / "child.pid"
        self._write_program(f"import subprocess, sys\np=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'])\nopen({str(pid_file)!r},'w').write(str(p.pid))\n")
        frozen = self.freeze()
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(result.returncode, 2)
        receipt = json.loads((frozen / "runs/preflight-unit/receipt.json").read_text())
        self.assertEqual(receipt["status"], "orphaned_process_group")
        child_pid = int(pid_file.read_text())
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            try:
                stat = Path(f"/proc/{child_pid}/stat")
                if not stat.exists() or stat.read_text().split()[2] == "Z":
                    break
            except OSError:
                break
            time.sleep(.01)
        else:
            self.fail("orphaned child remained running after process-group cleanup")

    def test_concurrent_duplicate_run_id_has_one_atomic_admission(self):
        self._write_program("import time, sys\ntime.sleep(.1)\nprint('finished')\n")
        protocol = self.protocol()
        protocol["runs"][0]["stdin_artifact"] = None
        frozen = self.freeze(protocol)
        def invoke():
            return self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: invoke(), range(2)))
        details = [(result.returncode, result.stderr) for result in results]
        receipt_path = frozen / "runs/preflight-unit/receipt.json"
        receipt_detail = receipt_path.read_text() if receipt_path.exists() else "missing receipt"
        self.assertEqual(sorted(result.returncode for result in results), [0, 3],
                         f"{details}\n{receipt_detail}")
        state = json.loads((self.ledger / "sample-program/process-budget.json").read_text())
        self.assertEqual(state["invocations_reserved"], 1)

    def test_phase_order_and_repeated_run_are_rejected(self):
        frozen = self.freeze()
        result = self.command("run-program", "--protocol-dir", frozen, "--run-id", "campaign-step")
        self.assertEqual(result.returncode, 3)
        run = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(run.returncode, 0, run.stderr)
        again = self.command("run-program", "--protocol-dir", frozen, "--run-id", "preflight-unit")
        self.assertEqual(again.returncode, 3)

    def test_public_freeze_and_run_program_preserve_relative_and_absolute_paths(self):
        self._write_program(
            "import os,pathlib\n"
            "pathlib.Path('child-cwd.txt').write_text(os.getcwd())\n"
            "print('EXPECTED:'+os.getcwd())\n"
        )
        for mode in ("relative", "absolute"):
            with self.subTest(mode=mode):
                protocol = self.protocol()
                protocol["protocol_id"] = "program-cwd-" + mode
                protocol["program_budget"]["program_id"] = "cwd-" + mode
                protocol["program_budget"]["ledger_dir"] = str(self.ledger / ("cwd-" + mode))
                protocol["runs"][0]["stdin_artifact"] = None
                protocol["command"]["args"] = [str(self.script)]
                protocol["command"]["runtime_files"] = [{"path": str(self.script), "sha256": sha(self.script)}]
                source = self.root / ("protocol-" + mode + ".json")
                source.write_text(json.dumps(protocol, sort_keys=True))
                package_name = "package-" + mode
                package_arg = package_name if mode == "relative" else str(self.root / package_name)
                frozen = self.command("freeze-program", "--protocol", source.name,
                                      "--destination", package_arg, cwd=self.root)
                self.assertEqual(frozen.returncode, 0, frozen.stderr)
                launched = self.command("run-program", "--protocol-dir", package_arg,
                                        "--run-id", "preflight-unit", cwd=self.root)
                self.assertEqual(launched.returncode, 0, launched.stderr)
                package = self.root / package_name
                expected_cwd = str((package / "runs/preflight-unit").resolve())
                receipt = json.loads((package / "runs/preflight-unit/receipt.json").read_text())
                self.assertEqual(receipt["status"], "completed", receipt.get("harness_diagnostic"))
                self.assertEqual((package / "runs/preflight-unit/stdout.bin").read_text().strip(),
                                 "EXPECTED:" + expected_cwd)
                self.assertEqual((package / "runs/preflight-unit/child-cwd.txt").read_text(), expected_cwd)
                verified = self.command("verify-program", "--protocol-dir", package_arg, cwd=self.root)
                self.assertEqual(verified.returncode, 0, verified.stderr)
                self.assertEqual(json.loads(verified.stdout)["status"], "valid")

    def test_relative_supervisor_runs_synthetic_runner_verifier_scorer_aggregator(self):
        pipeline = self.root / "synthetic-chain.py"
        pipeline.write_text(
            "import json,pathlib,subprocess,sys\n"
            "from pathlib import Path\n"
            "root=Path.cwd(); stage=sys.argv[1] if len(sys.argv)>1 else None\n"
            "if stage is None:\n"
            " rows=json.load(sys.stdin); (root/'training.json').write_text(json.dumps(rows))\n"
            " for name in ('runner','verifier','scorer','aggregator'):\n"
            "  subprocess.run([sys.executable,str(Path(__file__).resolve()),name],check=True)\n"
            " print((root/'aggregate.json').read_text())\n"
            "elif stage=='runner':\n"
            " rows=json.loads((root/'training.json').read_text())\n"
            " (root/'candidate.json').write_text(json.dumps({'equation':'3*x-2','rows':len(rows)}))\n"
            "elif stage=='verifier':\n"
            " model=json.loads((root/'candidate.json').read_text()); rows=json.loads((root/'training.json').read_text())\n"
            " assert model['rows']==len(rows) and all(3*r['x']-2==r['y'] for r in rows)\n"
            " (root/'verified.json').write_text(json.dumps({'status':'verified'}))\n"
            "elif stage=='scorer':\n"
            " import os\n"
            " assert json.loads((root/'verified.json').read_text())['status']=='verified'\n"
            " assessment=json.loads(pathlib.Path(os.environ['SYNTHETIC_ASSESSMENT']).read_text())\n"
            " mse=sum((3*r['x']-2-r['y'])**2 for r in assessment)/len(assessment)\n"
            " (root/'scores.json').write_text(json.dumps({'equation':'3*x-2','heldout_mse':mse}))\n"
            "elif stage=='aggregator':\n"
            " score=json.loads((root/'scores.json').read_text())\n"
            " (root/'aggregate.json').write_text(json.dumps({'status':'passed',**score}))\n"
        )
        pipeline.chmod(0o755)
        training = self.root / "chain-training.json"
        assessment = self.root / "chain-assessment.json"
        training.write_text(json.dumps([{"x": x, "y": 3*x-2} for x in (-2, -1, 0, 1, 2)]))
        assessment.write_text(json.dumps([{"x": x/2, "y": 3*(x/2)-2} for x in (-3, -1, 1, 3)]))
        protocol = self.protocol()
        protocol["protocol_id"] = "program-relative-synthetic-chain"
        protocol["program_budget"]["program_id"] = "relative-synthetic-chain"
        protocol["program_budget"]["ledger_dir"] = str(self.ledger / "relative-synthetic-chain")
        protocol["command"].update({"args": [str(pipeline)],
            "environment": {"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C",
                            "SYNTHETIC_ASSESSMENT":str(assessment)},
            "runtime_files": [{"path":str(pipeline), "sha256":sha(pipeline)}]})
        protocol["artifacts"] = [{"id":"training", "path":str(training), "sha256":sha(training), "role":"input"},
                                 {"id":"assessment", "path":str(assessment), "sha256":sha(assessment), "role":"assessment"}]
        protocol["runs"][0]["stdin_artifact"] = "training"
        source = self.root / "relative-chain-protocol.json"
        source.write_text(json.dumps(protocol, sort_keys=True))
        package_arg = "relative-chain-package"
        frozen = self.command("freeze-program", "--protocol", source.name,
                              "--destination", package_arg, cwd=self.root)
        self.assertEqual(frozen.returncode, 0, frozen.stderr)
        launched = self.command("run-program", "--protocol-dir", package_arg,
                                "--run-id", "preflight-unit", cwd=self.root)
        self.assertEqual(launched.returncode, 0, launched.stderr)
        result = json.loads((self.root / package_arg / "runs/preflight-unit/stdout.bin").read_text())
        self.assertEqual(result, {"status":"passed", "equation":"3*x-2", "heldout_mse":0.0})
        verified = self.command("verify-program", "--protocol-dir", package_arg, cwd=self.root)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["status"], "valid")

    def test_coordinator_freeze_rejects_incompatible_address_space_before_writes(self):
        import research_execution

        for requested, inherited, expected_ceiling in (
            (3 * 1024**3, 512 * 1024**2, 512 * 1024**2),
            (512 * 1024**2, 256 * 1024**2, 256 * 1024**2),
        ):
            with self.subTest(requested=requested, inherited=inherited):
                ledger = self.root / f"ledger-{inherited}"
                destination = self.root / f"frozen-{inherited}"
                protocol_source = self.root / f"protocol-{inherited}.json"
                protocol_source.write_text('{"synthetic": true}\n')
                config = {"pipeline_descriptor": {"synthetic": True},
                          "continuation_plan": None,
                          "limits": {"max_address_space_bytes": requested},
                          "ledger_dir": ledger}
                with (mock.patch.object(research_execution, "_validate_bounded_program",
                                        return_value=config),
                      mock.patch("resource.getrlimit", return_value=(inherited, inherited)),
                      mock.patch.object(research_execution, "_initialize_process_ledger") as initialize):
                    with self.assertRaisesRegex(
                            GateError,
                            rf"{requested} bytes.*effective {expected_ceiling}-byte scientific preflight coordinator ceiling"):
                        research_execution.freeze_program_protocol(protocol_source, destination)
                    initialize.assert_not_called()
                self.assertFalse(destination.exists())
                self.assertFalse(ledger.exists())

    def test_coordinator_ceiling_matches_launcher_and_noncoordinator_freeze_path(self):
        import research_execution
        import scientific_pipeline_preflight

        cap = 256 * 1024**2
        self.assertEqual(scientific_pipeline_preflight.effective_coordinator_address_space_limit(cap), cap)
        self.assertEqual(scientific_pipeline_preflight.effective_coordinator_address_space_limit(4 * 1024**3),
                         512 * 1024**2)

        # A descriptor-backed program with a request equal to the effective
        # ceiling passes freeze and reaches the ordinary ledger/package writes.
        compatible_destination = self.root / "compatible-frozen"
        compatible_source = self.root / "compatible-protocol.json"
        compatible_source.write_text('{"synthetic": true}\n')
        spec_path = self.root / "compatible-spec.json"
        spec_path.write_text(json.dumps({"limits": {"wall_seconds": 5, "cpu_seconds": 5,
            "address_space_bytes": 512 * 1024 * 1024, "output_bytes": 1024 * 1024}}))
        compatible_config = {"pipeline_descriptor": {"synthetic": True},
                             "limits": {"max_address_space_bytes": 512 * 1024**2},
                             "ledger_dir": self.root / "compatible-ledger",
                             "preflight_qualification": {"spec_artifact_id": "preflight-spec"},
                             "artifacts": {"preflight-spec": {"path": str(spec_path),
                                 "sha256": sha(spec_path)}}}
        with (mock.patch.object(research_execution, "_validate_bounded_program",
                                return_value=compatible_config),
              mock.patch("resource.getrlimit", return_value=(512 * 1024**2, 512 * 1024**2)),
              mock.patch.object(research_execution, "_initialize_process_ledger") as initialize):
            research_execution.freeze_program_protocol(compatible_source, compatible_destination)
            initialize.assert_called_once()
        self.assertTrue((compatible_destination / "PROGRAM.sha256").is_file())

        destination = self.root / "ordinary-frozen"
        protocol_source = self.root / "ordinary-protocol.json"
        protocol_source.write_text('{"synthetic": true}\n')
        ledger = self.root / "ordinary-ledger"
        config = {"continuation_plan": None, "pipeline_descriptor": None, "ledger_dir": ledger}
        with (mock.patch.object(research_execution, "_validate_bounded_program",
                                return_value={**config, "limits": {"max_address_space_bytes": 4 * 1024**3}}),
              mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger.resolve()),
              mock.patch.object(research_execution, "_initialize_process_ledger") as initialize):
            with mock.patch("resource.getrlimit",
                            side_effect=AssertionError("unexpected coordinator limit lookup")):
                research_execution.freeze_program_protocol(protocol_source, destination)
            initialize.assert_called_once()
        self.assertTrue((destination / "PROGRAM.sha256").is_file())


class PostSmokeCorrectionRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.case_index = 0
        self.python = Path(sys.executable).resolve()
        self.script = self.root / "stub.py"
        self.script.write_text("import sys\nsys.exit(9 if sys.argv[-1] == 'smoke' else 0)\n")
        self.script.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def command(self, *args):
        env = os.environ.copy()
        env["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(self.ledger_root)
        return subprocess.run([sys.executable, str(HARNESS), *map(str, args)],
                              env=env, text=True, capture_output=True, timeout=15)

    def protocol(self, *, invocation_cap=8, total_cpu=80.0, total_wall=80.0):
        program_id = f"smoke-recovery-test-{self.case_index}"
        runs = [
            {"run_id": "build-old", "phase_id": "preflight", "method": "build",
             "stdin_artifact": None, "args": ["build"], "max_cpu_seconds": 1, "max_wall_seconds": 1},
            {"run_id": "smoke-old", "phase_id": "preflight", "method": "smoke",
             "stdin_artifact": None, "args": ["smoke"], "max_cpu_seconds": 1, "max_wall_seconds": 1},
            {"run_id": "measure-7101", "phase_id": "campaign", "method": "profile",
             "stdin_artifact": None, "seed": 7101, "args": ["measure"], "max_cpu_seconds": 1, "max_wall_seconds": 1},
        ]
        return {
            "schema": 1, "kind": "bounded_program", "protocol_id": "smoke-recovery-test",
            "source_commit": "a" * 40, "scope": "synthetic recovery gate fixture",
            "hypothesis": "the gate admits a single correction only after a failed smoke",
            "grammar": "synthetic fixed workload",
            "acceptance_criteria": ["preserve all scientific and resource settings"],
            "study": {"inputs": [{"id": "training", "sha256": "1" * 64}],
                      "seeds": [7101], "objective": "fixed-work profile"},
            "program_budget": {
                "program_id": program_id,
                "ledger_dir": str(self.ledger_root / program_id),
                "max_lifetime_invocations": invocation_cap,
                "max_lifetime_cpu_seconds": total_cpu,
                "max_lifetime_wall_seconds": total_wall,
            },
            "command": {
                "executable": str(self.python), "sha256": sha(self.python),
                "version": sys.version.split()[0],
                "args": ["-c", "import sys; sys.exit(9 if sys.argv[-1] == 'smoke' else 0)"],
                "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                                "PYTHONHASHSEED": "0"},
                "runtime_files": [],
            },
            "artifacts": [],
            "limits": {
                "max_invocations": len(runs), "max_total_cpu_seconds": total_cpu,
                "max_total_wall_seconds": total_wall, "max_cpu_seconds": 2,
                "max_wall_seconds": 2, "max_address_space_bytes": 512 * 1024 * 1024,
                "max_stdin_bytes": 0, "max_output_bytes": 4096,
                "max_file_bytes": 1024 * 1024,
            },
            "runs": runs,
            "phase_plan": [
                {"phase_id": phase, "run_ids": ids}
                for phase, ids in (("preflight", ["build-old", "smoke-old"]),
                                   ("campaign", ["measure-7101"]),
                                   ("verification", []), ("scoring", []),
                                   ("aggregation", []), ("recovery", []))
            ],
        }

    def prepare(self, *, changed=None, invocation_cap=8, total_cpu=80.0,
                total_wall=80.0, tamper_receipt=False, start_measurement=False,
                stale_head=False, interrupted=False, allocation=False,
                authority_artifact=False):
        import research_execution as gate

        self.case_index += 1
        self.ledger_root = self.root / f"process-ledgers-{self.case_index}"
        self.protocol_dir = self.root / f"predecessor-{self.case_index}"
        self.successor_dir = self.root / f"successor-{self.case_index}"

        predecessor = self.protocol(invocation_cap=invocation_cap,
                                    total_cpu=total_cpu, total_wall=total_wall)
        executable = predecessor["command"]["executable"]
        predecessor["artifacts"] = [{
            "id": "target-executable", "path": executable,
            "sha256": predecessor["command"]["sha256"], "role": "executable"}]
        if authority_artifact:
            gate_path = HARNESS.resolve()
            predecessor["artifacts"].append(
                {"id": "execution-gate", "path": str(gate_path),
                 "sha256": sha(gate_path), "role": "execution-gate"})
        if allocation:
            predecessor["runs"][2]["method"] = "neutral-full"
            for index in range(3, 20):
                predecessor["runs"].append({
                    "run_id": f"measure-{index:02d}", "phase_id": "campaign", "method": "profile",
                    "stdin_artifact": None, "seed": 7101, "args": ["measure"],
                    "max_cpu_seconds": 1, "max_wall_seconds": 1,
                })
                predecessor["runs"][-1]["method"] = (
                    "neutral-full", "throughput-o0", "profile-o2")[(index - 3) % 3]
            predecessor["phase_plan"][1]["run_ids"] = [r["run_id"] for r in predecessor["runs"][2:]]
            predecessor["limits"]["max_invocations"] = 20
            predecessor["program_budget"].update(max_new_cpu_seconds=1800.0, max_new_wall_seconds=2400.0)
            predecessor["study"]["resource_envelope"] = {
                "total_reserved_cpu_seconds": 1800.0, "total_reserved_wall_seconds": 2400.0,
                "phase_reserved_cpu_seconds": [300, 300, 600, 300],
                "phase_reserved_wall_seconds": [400, 400, 800, 400],
                "pipeline_preflight_cpu_seconds": 52, "pipeline_preflight_wall_seconds": 72,
                "analysis_and_reporting_cpu_seconds": 300, "analysis_and_reporting_wall_seconds": 400,
            }
        source = self.root / "predecessor.json"
        source.write_text(json.dumps(predecessor, sort_keys=True))
        frozen = self.command("freeze-program", "--protocol", source,
                              "--destination", self.protocol_dir)
        self.assertEqual(frozen.returncode, 0, frozen.stderr)
        build = self.command("run-program", "--protocol-dir", self.protocol_dir,
                             "--run-id", "build-old")
        self.assertEqual(build.returncode, 0, build.stderr)
        smoke = self.command("run-program", "--protocol-dir", self.protocol_dir,
                             "--run-id", "smoke-old")
        self.assertNotEqual(smoke.returncode, 0)
        if start_measurement:
            measurement = self.command("run-program", "--protocol-dir", self.protocol_dir,
                                       "--run-id", "measure-7101")
            self.assertEqual(measurement.returncode, 0, measurement.stderr)
        receipt = self.protocol_dir / "runs" / "smoke-old" / "receipt.json"
        if tamper_receipt:
            receipt.chmod(0o644)
            receipt.write_bytes(receipt.read_bytes() + b" ")

        state_path = self.ledger_root / predecessor["program_budget"]["program_id"] / "process-budget.json"
        state = json.loads(state_path.read_bytes())
        successor = copy.deepcopy(predecessor)
        successor["source_commit"] = "b" * 40
        successor["command"]["executable"] = str(Path("/bin/true").resolve())
        successor["command"]["sha256"] = sha(successor["command"]["executable"])
        successor["command"]["version"] = "coreutils-true"
        target_artifact = next(row for row in successor["artifacts"]
                               if row["id"] == "target-executable")
        target_artifact["path"] = successor["command"]["executable"]
        target_artifact["sha256"] = successor["command"]["sha256"]
        replacements = {"build-old": "build-corrected", "smoke-old": "smoke-corrected"}
        for run in successor["runs"]:
            if run["run_id"] in replacements:
                run["run_id"] = replacements[run["run_id"]]
        for phase in successor["phase_plan"]:
            phase["run_ids"] = [replacements.get(run_id, run_id) for run_id in phase["run_ids"]]
        if allocation:
            successor["program_budget"].update(
                max_lifetime_invocations=22,
                max_lifetime_cpu_seconds=state["cpu_seconds_charged"] + 1800.0,
                max_lifetime_wall_seconds=state["wall_seconds_charged"] + 2400.0)
        if changed == "criteria":
            successor["acceptance_criteria"] = ["different threshold"]
        elif changed == "input":
            successor["study"]["inputs"][0]["sha256"] = "2" * 64
        elif changed == "seed":
            successor["study"]["seeds"] = [7102]
            successor["runs"][-1]["seed"] = 7102
        successor_source = self.root / "successor.json"
        successor_source.write_text(json.dumps(successor, sort_keys=True))
        predecessor_sha = (self.protocol_dir / "PROGRAM.sha256").read_text().split()[0]
        successor_sha = hashlib.sha256(canonical_json(successor)).hexdigest()
        spec = {
            "schema": 1, "correction_id": "smoke-config-fix-r1",
            "program_id": predecessor["program_budget"]["program_id"],
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_ledger_head": "0" * 64 if stale_head else state["ledger_head"],
            "premeasurement_phase_ids": ["preflight"],
            "measurement_phase_ids": ["campaign"],
            "replacement_run_ids": replacements,
            "fresh_qualification_run_ids": list(replacements.values()),
            "failed_smoke_run_ids": ["smoke-old"],
            "declared_changes": gate._smoke_protocol_changes(predecessor, successor),
            "preserved_science_sha256": hashlib.sha256(canonical_json(
                gate._smoke_recovery_projection(predecessor, replacements, set(replacements)))).hexdigest(),
            "deadline_monotonic_ns": time.monotonic_ns() + 120_000_000_000,
            "deadline_boot_id": gate._kernel_boot_id(),
        }
        if allocation:
            spec.pop("deadline_monotonic_ns")
            spec.pop("deadline_boot_id")
            spec["deadline_seconds"] = 2400
            spec["allocation_amendment"] = {
                "schema": 1, "kind": "one_shot_failed_smoke_allocation",
                "prior_invocation_ceiling": 20, "prior_invocations_reserved": 2,
                "prior_cpu_ceiling_seconds": 1800.0,
                "prior_cpu_charged_seconds": state["cpu_seconds_charged"],
                "prior_wall_ceiling_seconds": 2400.0,
                "prior_wall_charged_seconds": state["wall_seconds_charged"],
                "additional_invocations": 20, "additional_cpu_seconds": 1800.0,
                "additional_wall_seconds": 2400.0,
                "new_invocation_ceiling": 22,
                "new_cpu_ceiling_seconds": successor["program_budget"]["max_lifetime_cpu_seconds"],
                "new_wall_ceiling_seconds": successor["program_budget"]["max_lifetime_wall_seconds"],
            }
        spec_path = self.root / "correction-spec.json"
        spec_path.write_text(json.dumps(spec, sort_keys=True))
        authorization = {
            "schema": 1, "authorization_id": "operator-approval-smoke-r1",
            "authorized": True, "program_id": spec["program_id"],
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_ledger_head": spec["predecessor_ledger_head"],
            "correction_spec_sha256": sha(spec_path), "max_correction_attempts": 1,
        }
        if allocation:
            authorization["deadline_seconds"] = 2400
            authorization["allocation_amendment_sha256"] = hashlib.sha256(
                canonical_json(spec["allocation_amendment"])).hexdigest()
        else:
            authorization["deadline_monotonic_ns"] = spec["deadline_monotonic_ns"]
            authorization["deadline_boot_id"] = spec["deadline_boot_id"]
        authorization_path = self.root / "authorization.json"
        authorization_path.write_text(json.dumps(authorization, sort_keys=True))
        review_log = self.root / "review.jsonl"
        review_log.write_text('{"event":"inspected","commands":3}\n')
        review = {
            "decision": "ready", "inspected": True,
            "candidate_protocol_sha256": successor_sha,
            "correction_spec_sha256": sha(spec_path),
            "commands": [{"command": "python3 -B -m unittest", "exit_code": 0}],
            "review_log_path": str(review_log), "review_log_sha256": sha(review_log),
        }
        review_path = self.root / "review-decision.json"
        review_path.write_text(json.dumps(review, sort_keys=True))
        return predecessor, successor, source, successor_source, spec_path, authorization_path, review_path, state

    def activate(self, prepared, *, dry_run=False):
        import shutil

        _, _, predecessor_source, successor_source, spec, authorization, review, _ = prepared
        args = [
            "continue-smoke-correction", "--predecessor-dir", self.protocol_dir,
            "--protocol", successor_source, "--destination", self.successor_dir,
            "--correction-spec", spec, "--authorization", authorization,
            "--review-decision", review]
        if dry_run:
            ledger = self.ledger_root / prepared[0]["program_budget"]["program_id"]
            snapshot = self.root / "ledger-snapshot"
            snapshot.mkdir(exist_ok=True)
            for name in ("process-events.jsonl", "process-budget.json", "process-budget.lock",
                         "protocol-successor.json"):
                source = ledger / name
                if source.exists():
                    shutil.copy2(source, snapshot / name)
            args.append("--dry-run")
            args.extend(("--ledger-snapshot", str(snapshot)))
        return self.command(*args)

    def test_stage_b_phase_reservations_cover_run_and_pipeline_envelopes(self):
        import research_execution as gate

        runs = [{"method": "build", "max_cpu_seconds": 220, "max_wall_seconds": 260},
                {"method": "smoke", "max_cpu_seconds": 60, "max_wall_seconds": 80}]
        runs.extend({"method": f"neutral-{mode}", "max_cpu_seconds": 25, "max_wall_seconds": 40}
                    for _ in range(3) for mode in ("full", "count", "off"))
        runs.extend({"method": f"throughput-{arm}", "max_cpu_seconds": 50, "max_wall_seconds": 75}
                    for _ in range(3) for arm in ("o0", "o2"))
        runs.extend({"method": "profile-o2", "max_cpu_seconds": 80, "max_wall_seconds": 120}
                    for _ in range(3))
        protocol = {"runs": runs, "study": {"resource_envelope": {
            "phase_reserved_cpu_seconds": [338, 252, 567, 300],
            "phase_reserved_wall_seconds": [418, 387, 837, 420],
            "pipeline_preflight_cpu_seconds": 52,
            "pipeline_preflight_wall_seconds": 72,
            "analysis_and_reporting_cpu_seconds": 300,
            "analysis_and_reporting_wall_seconds": 420,
        }}}
        gate._verify_stage_b_phase_run_reservations(
            protocol, {"max_cpu_seconds": 220, "max_wall_seconds": 260})

        protocol["study"]["resource_envelope"]["phase_reserved_cpu_seconds"] = [337, 253, 567, 300]
        with self.assertRaisesRegex(gate.GateError, "phase reservation"):
            gate._verify_stage_b_phase_run_reservations(
                protocol, {"max_cpu_seconds": 220, "max_wall_seconds": 260})
        protocol["study"]["resource_envelope"]["phase_reserved_cpu_seconds"] = [338, 252, 567, 300]
        protocol["study"]["resource_envelope"]["phase_reserved_wall_seconds"] = [417, 388, 837, 420]
        with self.assertRaisesRegex(gate.GateError, "phase reservation"):
            gate._verify_stage_b_phase_run_reservations(
                protocol, {"max_cpu_seconds": 220, "max_wall_seconds": 260})

    def test_amended_stage_b_allocation_dry_run_and_append_only_activation(self):
        import research_execution

        prepared = self.prepare(allocation=True, invocation_cap=20,
                                total_cpu=1800.0, total_wall=2400.0)
        ledger = self.ledger_root / prepared[0]["program_budget"]["program_id"]
        before_events = (ledger / "process-events.jsonl").read_bytes()
        before_state = (ledger / "process-budget.json").read_bytes()
        dry = self.activate(prepared, dry_run=True)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertFalse(self.successor_dir.exists())
        self.assertEqual((ledger / "process-events.jsonl").read_bytes(), before_events)
        self.assertEqual((ledger / "process-budget.json").read_bytes(), before_state)

        admitted = self.activate(prepared)
        self.assertEqual(admitted.returncode, 0, admitted.stderr)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        self.assertEqual(state["invocations_reserved"], 2)
        self.assertEqual(state["max_lifetime_invocations"], 22)
        self.assertEqual(state["max_lifetime_cpu_seconds"],
                         json.loads(prepared[4].read_text())["allocation_amendment"]["new_cpu_ceiling_seconds"])
        self.assertEqual(state["ledger_head"], json.loads(
            (ledger / "protocol-successor.json").read_text())["event_sha256"])
        verified = self.command("verify-program", "--protocol-dir", self.successor_dir)
        self.assertEqual(verified.returncode, 0, verified.stderr)

    def test_amended_allocation_requires_exact_authorization_and_rejects_resource_overrun(self):
        import research_execution
        import shutil

        unauthorized = self.prepare(allocation=True, invocation_cap=20,
                                    total_cpu=1800.0, total_wall=2400.0)
        authorization = json.loads(unauthorized[5].read_text())
        authorization["allocation_amendment_sha256"] = "0" * 64
        unauthorized[5].write_text(json.dumps(authorization, sort_keys=True))
        result = self.activate(unauthorized, dry_run=True)
        self.assertEqual(result.returncode, 3)
        self.assertIn("allocation amendment", result.stderr)
        self.assertFalse(self.successor_dir.exists())

        over_budget = self.prepare(allocation=True, invocation_cap=20,
                                   total_cpu=1800.0, total_wall=2400.0)
        successor = json.loads(over_budget[3].read_text())
        successor["study"]["resource_envelope"]["phase_reserved_wall_seconds"] = [800, 800, 800, 800]
        over_budget[3].write_text(json.dumps(successor, sort_keys=True))
        spec = json.loads(over_budget[4].read_text())
        spec["successor_protocol_sha256"] = hashlib.sha256(canonical_json(successor)).hexdigest()
        spec["declared_changes"] = research_execution._smoke_protocol_changes(over_budget[0], successor)
        spec["preserved_science_sha256"] = hashlib.sha256(canonical_json(
            research_execution._smoke_recovery_projection(
                over_budget[0], spec["replacement_run_ids"], set(spec["replacement_run_ids"])))).hexdigest()
        over_budget[4].write_text(json.dumps(spec, sort_keys=True))
        authorization = json.loads(over_budget[5].read_text())
        authorization["successor_protocol_sha256"] = spec["successor_protocol_sha256"]
        authorization["correction_spec_sha256"] = sha(over_budget[4])
        authorization["allocation_amendment_sha256"] = hashlib.sha256(
            canonical_json(spec["allocation_amendment"])).hexdigest()
        over_budget[5].write_text(json.dumps(authorization, sort_keys=True))
        review = json.loads(over_budget[6].read_text())
        review["candidate_protocol_sha256"] = spec["successor_protocol_sha256"]
        review["correction_spec_sha256"] = sha(over_budget[4])
        over_budget[6].write_text(json.dumps(review, sort_keys=True))
        review["review_log_path"] = str(self.root / "review.jsonl")
        review_log = Path(review["review_log_path"])
        review_log.write_text('{"event":"inspected","commands":3}\n')
        review["review_log_sha256"] = sha(review_log)
        over_budget[6].write_text(json.dumps(review, sort_keys=True))
        result = self.activate(over_budget, dry_run=True)
        self.assertEqual(result.returncode, 3)
        self.assertIn("phase, pipeline, analysis, or reporting", result.stderr)
        self.assertFalse(self.successor_dir.exists())

        stale = self.prepare(allocation=True, invocation_cap=20,
                             total_cpu=1800.0, total_wall=2400.0)
        ledger = self.ledger_root / stale[0]["program_budget"]["program_id"]
        snapshot = self.root / "stale-ledger-snapshot"
        snapshot.mkdir()
        for name in ("process-events.jsonl", "process-budget.json", "process-budget.lock"):
            shutil.copy2(ledger / name, snapshot / name)
        with (snapshot / "process-events.jsonl").open("ab") as stream:
            stream.write(b"tamper\n")
        args = ["continue-smoke-correction", "--predecessor-dir", self.protocol_dir,
                "--protocol", stale[3], "--destination", self.successor_dir,
                "--correction-spec", stale[4], "--authorization", stale[5],
                "--review-decision", stale[6], "--dry-run", "--ledger-snapshot", snapshot]
        result = self.command(*args)
        self.assertEqual(result.returncode, 3)
        self.assertIn("snapshot is missing, stale, or differs", result.stderr)
        self.assertFalse(self.successor_dir.exists())

    def test_correctable_smoke_activation_preserves_history_and_runs_corrected_preflight(self):
        prepared = self.prepare()
        state_path = self.ledger_root / prepared[0]["program_budget"]["program_id"] / "process-budget.json"
        before = json.loads(state_path.read_bytes())
        old_receipts = {name: sha(self.protocol_dir / "runs" / name / "receipt.json")
                        for name in ("build-old", "smoke-old")}
        result = self.activate(prepared)
        self.assertEqual(result.returncode, 0, result.stderr)
        after = json.loads(state_path.read_bytes())
        self.assertEqual(after["invocations_reserved"], before["invocations_reserved"])
        self.assertEqual(after["cpu_seconds_charged"], before["cpu_seconds_charged"])
        self.assertEqual(after["wall_seconds_charged"], before["wall_seconds_charged"])
        self.assertEqual(after["event_count"], before["event_count"] + 1)
        self.assertEqual(json.loads((self.ledger_root / prepared[0]["program_budget"]["program_id"] / "protocol-successor.json").read_bytes())["event"],
                         "post_smoke_correction_authorized")
        self.assertEqual({name: sha(self.protocol_dir / "runs" / name / "receipt.json")
                          for name in old_receipts}, old_receipts)
        inactive = self.command("run-program", "--protocol-dir", self.protocol_dir,
                                "--run-id", "measure-7101")
        self.assertNotEqual(inactive.returncode, 0)
        build = self.command("run-program", "--protocol-dir", self.successor_dir,
                             "--run-id", "build-corrected")
        self.assertEqual(build.returncode, 0, build.stderr)
        smoke = self.command("run-program", "--protocol-dir", self.successor_dir,
                             "--run-id", "smoke-corrected")
        self.assertEqual(smoke.returncode, 0, smoke.stderr)
        verified = self.command("verify-program", "--protocol-dir", self.successor_dir)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        summary = json.loads(verified.stdout)
        self.assertEqual(summary["invocations_reserved"], before["invocations_reserved"] + 2)
        self.assertGreater(summary["cpu_seconds_charged"], before["cpu_seconds_charged"])

    def test_corrected_scientific_criteria_inputs_and_seeds_are_protected(self):
        for changed in ("criteria", "input", "seed"):
            with self.subTest(changed=changed):
                prepared = self.prepare(changed=changed)
                result = self.activate(prepared)
                self.assertEqual(result.returncode, 3)
                self.assertIn("protected scientific", result.stderr)
                self.assertFalse(self.successor_dir.exists())

    def test_corrected_runner_path_is_normalized_only_through_its_declared_artifact(self):
        import research_execution

        predecessor, successor, *_ = self.prepare()
        predecessor_target = copy.deepcopy(next(row for row in predecessor["artifacts"]
                                                if row["id"] == "target-executable"))
        successor_target = copy.deepcopy(next(row for row in successor["artifacts"]
                                              if row["id"] == "target-executable"))
        predecessor["artifacts"] = [
            {"id": "bounded-driver", "path": "/old/driver.py",
             "sha256": "1" * 64, "role": "pipeline-dependency"}, predecessor_target]
        successor["artifacts"] = [
            {"id": "bounded-driver", "path": "/new/driver.py",
             "sha256": "2" * 64, "role": "pipeline-dependency"}, successor_target]
        predecessor["command"]["args"] = ["/old/driver.py"]
        successor["command"]["args"] = ["/new/driver.py"]
        predecessor["admission_preflight"] = {"protocol_binding_sha256": "old-preflight"}
        successor.pop("admission_preflight", None)
        predecessor["study"]["common_flags"] = ["-std=c++20", "-I", "/old/source/genetik"]
        successor["study"]["common_flags"] = ["-std=c++20", "-I", "/new/source/genetik"]
        self.assertEqual(research_execution._smoke_recovery_projection(
            predecessor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
            {"build-old", "smoke-old"}),
            research_execution._smoke_recovery_projection(
                successor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
                {"build-corrected", "smoke-corrected"}))
        successor["study"]["common_flags"][0] = "-ffast-math"
        self.assertNotEqual(research_execution._smoke_recovery_projection(
            predecessor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
            {"build-old", "smoke-old"}),
            research_execution._smoke_recovery_projection(
                successor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
                {"build-corrected", "smoke-corrected"}))
        successor["study"]["common_flags"][0] = "-std=c++20"
        successor["command"]["args"] = ["/unrelated/command.py"]
        self.assertNotEqual(research_execution._smoke_recovery_projection(
            predecessor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
            {"build-old", "smoke-old"}),
            research_execution._smoke_recovery_projection(
                successor, {"build-old": "build-corrected", "smoke-old": "smoke-corrected"},
                {"build-corrected", "smoke-corrected"}))

    def test_smoke_projection_compares_eight_measurement_arms_after_qualification_replacement(self):
        import research_execution

        predecessor_runs = [{"run_id": "failed-preflight", "phase_id": "preflight",
                             "method": "smoke", "args": ["old"]}]
        successor_runs = [
            {"run_id": "fresh-build", "phase_id": "preflight", "method": "build", "args": ["new"]},
            {"run_id": "fresh-smoke", "phase_id": "preflight", "method": "smoke", "args": ["new"]},
        ]
        for index in range(8):
            run = {"run_id": f"measurement-{index}", "phase_id": "measurement",
                   "method": "profile", "seed": 7100 + index,
                   "workload": {"rows": 100, "arm": index}}
            predecessor_runs.append(copy.deepcopy(run))
            successor_runs.append(copy.deepcopy(run))
        predecessor = {"runs": predecessor_runs, "phase_plan": [
            {"phase_id": "preflight", "run_ids": ["failed-preflight"]},
            {"phase_id": "measurement", "run_ids": [f"measurement-{i}" for i in range(8)]}],
            "study": {"acceptance_criteria": ["unchanged"], "seeds": list(range(8))}}
        successor = {"runs": successor_runs, "phase_plan": [
            {"phase_id": "preflight", "run_ids": ["fresh-build", "fresh-smoke"]},
            {"phase_id": "measurement", "run_ids": [f"measurement-{i}" for i in range(8)]}],
            "study": copy.deepcopy(predecessor["study"])}
        replacements = {"failed-preflight": "fresh-build"}
        old_projection = research_execution._smoke_recovery_projection(
            predecessor, replacements, {"failed-preflight"})
        corrected_projection = research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"})
        self.assertEqual(old_projection, corrected_projection)
        self.assertEqual(len(corrected_projection["runs"]), 8)
        self.assertEqual(corrected_projection["phase_plan"][1]["run_ids"],
                         [f"measurement-{i}" for i in range(8)])
        successor["runs"][-1]["workload"]["rows"] = 101
        self.assertNotEqual(old_projection, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))

    def test_stage_d_projection_allows_qualification_provenance_refresh_only(self):
        import research_execution

        measurement_specs = [
            {"run_id": f"arm-{index}", "phase_id": "campaign", "seed": 7101 + index,
             "build": "base" if index % 2 == 0 else "candidate", "repetitions": 12,
             "max_cpu_seconds": 350, "max_wall_seconds": 420}
            for index in range(8)
        ]
        predecessor_specs = [{"run_id": "preflight-candidate", "phase_id": "preflight",
                              "seed": 7101, "build": "candidate", "repetitions": 1,
                              "max_cpu_seconds": 90, "max_wall_seconds": 120}, *measurement_specs]
        predecessor = {
            "runs": [{"run_id": "preflight-candidate", "phase_id": "preflight",
                      "args": ["old"]}, *copy.deepcopy(measurement_specs)],
            "phase_plan": [{"phase_id": "preflight", "run_ids": ["preflight-candidate"]},
                           {"phase_id": "campaign", "run_ids": [row["run_id"] for row in measurement_specs]}],
            "study": {"run_specs": predecessor_specs, "source_sha256": "a" * 64,
                      "wrapper_sha256": "b" * 64, "candidate_revision": "c" * 40,
                      "source_tree_identity": {"base_genetik_tree": "d" * 40,
                                               "candidate_genetik_tree": "e" * 40,
                                               "candidate_revision": "c" * 40,
                                               "shared_profile_source_sha256": "a" * 64},
                      "builds": {"base": {"sha256": "1" * 64},
                                 "candidate": {"sha256": "2" * 64}},
                      "common_flags": ["-O3", "-fno-fast-math", "-ffp-contract=off"],
                      "seeds": [7101, 7102, 7103], "acceptance_criteria": ["fixed-work"]},
        }
        successor_specs = copy.deepcopy(measurement_specs)
        successor = {
            "runs": [{"run_id": "fresh-build", "phase_id": "preflight", "method": "build"},
                      {"run_id": "fresh-smoke", "phase_id": "preflight", "method": "smoke"},
                      *copy.deepcopy(measurement_specs)],
            "phase_plan": [{"phase_id": "preflight", "run_ids": ["fresh-build", "fresh-smoke"]},
                           {"phase_id": "campaign", "run_ids": [row["run_id"] for row in measurement_specs]}],
            "study": {"run_specs": successor_specs, "source_sha256": "f" * 64,
                      "wrapper_sha256": "0" * 64, "candidate_revision": "1" * 40,
                      "source_tree_identity": {"base_genetik_tree": "d" * 40,
                                               "candidate_genetik_tree": "e" * 40,
                                               "candidate_revision": "1" * 40,
                                               "shared_profile_source_sha256": "f" * 64},
                      "builds": {"base": {"sha256": "3" * 64},
                                 "candidate": {"sha256": "4" * 64}},
                      "common_flags": ["-O3", "-fno-fast-math", "-ffp-contract=off"],
                      "seeds": [7101, 7102, 7103], "acceptance_criteria": ["fixed-work"]},
        }
        manifest_old = self.root / "manifest-old.json"
        manifest_new = self.root / "manifest-new.json"
        manifest_value = {"schema": 1,
                          "builds": {"base": {"path": "/old/base", "sha256": "1" * 64}},
                          "inputs": {"rows": {"sha256": "2" * 64}}}
        manifest_old.write_bytes(canonical_json(manifest_value))
        manifest_value["builds"]["base"] = {"path": "/new/base", "sha256": "3" * 64}
        manifest_new.write_bytes(canonical_json(manifest_value))
        manifest_old_sha, manifest_new_sha = sha(manifest_old), sha(manifest_new)
        predecessor["artifacts"] = [
            {"id": "profile-wrapper", "path": "/old/run_profile.py", "role": "profile-source",
             "sha256": "a" * 64},
            {"id": "profile-binary", "path": "/old/profile-candidate", "role": "executable",
             "sha256": "b" * 64},
            {"id": "run-manifest", "path": str(manifest_old), "role": "run-manifest",
             "sha256": manifest_old_sha},
        ]
        successor["artifacts"] = [
            {"id": "profile-wrapper", "path": "/new/run_profile.py", "role": "profile-source",
             "sha256": "c" * 64},
            {"id": "profile-binary", "path": "/new/profile-candidate", "role": "executable",
             "sha256": "d" * 64},
            {"id": "run-manifest", "path": str(manifest_new), "role": "run-manifest",
             "sha256": manifest_new_sha},
        ]
        predecessor["command"] = {
            "args": ["/old/run_profile.py", "--manifest", str(manifest_old),
                     "--manifest-sha256", manifest_old_sha], "executable": "/usr/bin/python3.12",
            "sha256": "e" * 64, "version": "CPython 3.12", "runtime_files": [
                {"path": "/old/run_profile.py", "sha256": "a" * 64},
                {"path": "/old/profile-candidate", "sha256": "b" * 64},
                {"path": str(manifest_old), "sha256": manifest_old_sha},
                {"path": "/usr/lib/libc.so.6", "sha256": "f" * 64},
            ]}
        successor["command"] = {
            "args": ["/new/run_profile.py", "--manifest", str(manifest_new),
                     "--manifest-sha256", manifest_new_sha], "executable": "/usr/bin/python3.12",
            "sha256": "e" * 64, "version": "CPython 3.12", "runtime_files": [
                {"path": "/new/run_profile.py", "sha256": "c" * 64},
                {"path": "/new/profile-candidate", "sha256": "d" * 64},
                {"path": str(manifest_new), "sha256": manifest_new_sha},
                {"path": "/usr/lib/libc.so.6", "sha256": "f" * 64},
            ]}
        replacements = {"preflight-candidate": "fresh-build"}
        before = research_execution._smoke_recovery_projection(
            predecessor, replacements, {"preflight-candidate"})
        after = research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"})
        self.assertEqual(before, after)
        self.assertEqual(len(after["study"]["run_specs"]), 8)
        self.assertEqual([row["run_id"] for row in after["study"]["run_specs"]],
                         [f"arm-{index}" for index in range(8)])
        successor["study"]["run_specs"][0]["seed"] += 1
        self.assertNotEqual(before, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))
        successor["study"]["run_specs"][0]["seed"] -= 1
        successor["command"]["executable"] = "/usr/bin/python3.13"
        self.assertNotEqual(before, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))
        successor["command"]["executable"] = "/usr/bin/python3.12"
        successor["command"]["runtime_files"][2]["sha256"] = "0" * 64
        self.assertNotEqual(before, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))
        successor["command"]["runtime_files"][2]["sha256"] = manifest_new_sha
        successor["command"]["runtime_files"][3]["sha256"] = "0" * 64
        self.assertNotEqual(before, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))
        successor["command"]["runtime_files"][3]["sha256"] = "f" * 64
        altered_manifest = json.loads(manifest_new.read_bytes())
        altered_manifest["inputs"]["rows"]["sha256"] = "9" * 64
        manifest_new.write_bytes(canonical_json(altered_manifest))
        successor["artifacts"][-1]["sha256"] = sha(manifest_new)
        successor["command"]["args"][-1] = sha(manifest_new)
        successor["command"]["runtime_files"][2]["sha256"] = sha(manifest_new)
        self.assertNotEqual(before, research_execution._smoke_recovery_projection(
            successor, replacements, {"fresh-build", "fresh-smoke"}))

    def test_uninspected_review_and_expired_original_deadline_are_refused(self):
        unreviewed = self.prepare()
        review = json.loads(unreviewed[6].read_bytes())
        review["inspected"] = False
        unreviewed[6].write_text(json.dumps(review, sort_keys=True))
        result = self.activate(unreviewed)
        self.assertEqual(result.returncode, 3)
        self.assertIn("independent review", result.stderr)
        self.assertFalse(self.successor_dir.exists())

        expired = self.prepare()
        spec = json.loads(expired[4].read_bytes())
        spec["deadline_monotonic_ns"] = time.monotonic_ns() - 1
        expired[4].write_text(json.dumps(spec, sort_keys=True))
        authorization = json.loads(expired[5].read_bytes())
        authorization["deadline_monotonic_ns"] = spec["deadline_monotonic_ns"]
        authorization["correction_spec_sha256"] = sha(expired[4])
        expired[5].write_text(json.dumps(authorization, sort_keys=True))
        review = json.loads(expired[6].read_bytes())
        review["correction_spec_sha256"] = sha(expired[4])
        expired[6].write_text(json.dumps(review, sort_keys=True))
        result = self.activate(expired)
        self.assertEqual(result.returncode, 3)
        self.assertIn("deadline", result.stderr)
        self.assertFalse(self.successor_dir.exists())

    def test_resource_exhaustion_stale_head_and_tampered_receipt_refuse_without_activation(self):
        cases = (({"invocation_cap": 3}, "invocation ceiling"),
                 ({"stale_head": True}, "stale"),
                 ({"tamper_receipt": True}, "missing or tampered"))
        for kwargs, diagnostic in cases:
            with self.subTest(diagnostic=diagnostic):
                prepared = self.prepare(**kwargs)
                result = self.activate(prepared)
                self.assertEqual(result.returncode, 3)
                self.assertIn(diagnostic, result.stderr)
                self.assertFalse(self.successor_dir.exists())

    def test_measurement_started_duplicate_authorization_and_replay_are_fail_closed(self):
        started = self.prepare(start_measurement=True)
        refused = self.activate(started)
        self.assertEqual(refused.returncode, 3)
        self.assertIn("out-of-phase", refused.stderr)
        self.assertFalse(self.successor_dir.exists())

        prepared = self.prepare()
        first = self.activate(prepared)
        self.assertEqual(first.returncode, 0, first.stderr)
        auth = json.loads(prepared[5].read_bytes())
        auth["authorization_id"] = "duplicate-operator-authorization"
        duplicate_auth = self.root / "duplicate-authorization.json"
        duplicate_auth.write_text(json.dumps(auth, sort_keys=True))
        duplicate = self.command(
            "continue-smoke-correction", "--predecessor-dir", self.protocol_dir,
            "--protocol", prepared[3], "--destination", self.successor_dir,
            "--correction-spec", prepared[4], "--authorization", duplicate_auth,
            "--review-decision", prepared[6])
        self.assertEqual(duplicate.returncode, 3)
        self.assertIn("one-shot correction", duplicate.stderr)
        verified = self.command("verify-program", "--protocol-dir", self.successor_dir)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        program_id = prepared[0]["program_budget"]["program_id"]
        events = (self.ledger_root / program_id / "process-events.jsonl").read_text().splitlines()
        self.assertEqual(sum('post_smoke_correction_authorized' in line for line in events), 0)
        self.assertEqual(json.loads((self.ledger_root / program_id / "protocol-successor.json").read_bytes())["event"],
                         "post_smoke_correction_authorized")

    def test_interrupted_activation_reconciles_exact_successor_without_duplicate_charges(self):
        import research_execution as gate

        prepared = self.prepare()
        predecessor, successor, _, _, spec_path, authorization_path, review_path, _ = prepared
        successor_sha = hashlib.sha256(canonical_json(successor)).hexdigest()
        ledger = self.ledger_root / predecessor["program_budget"]["program_id"]
        with mock.patch.object(gate, "PROCESS_LEDGER_ROOT", self.ledger_root):
            with mock.patch.object(gate, "_replace_process_budget", side_effect=OSError("injected interruption")):
                with self.assertRaises(OSError):
                    gate.recover_smoke_correction(self.protocol_dir, prepared[3], self.successor_dir,
                                                  spec_path, authorization_path, review_path)
        stale_state = json.loads((ledger / "process-budget.json").read_bytes())
        self.assertEqual(stale_state["frozen_protocol_sha256"],
                         (self.protocol_dir / "PROGRAM.sha256").read_text().split()[0])
        with mock.patch.object(gate, "PROCESS_LEDGER_ROOT", self.ledger_root):
            gate.read_frozen_program(self.successor_dir)
        repaired = json.loads((ledger / "process-budget.json").read_bytes())
        self.assertEqual(repaired["frozen_protocol_sha256"], successor_sha)
        count = repaired["event_count"]
        retry = self.activate(prepared)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(json.loads((ledger / "process-budget.json").read_bytes())["event_count"], count)

    def test_production_correction_handler_runs_real_gate_against_disposable_history(self):
        import research_execution
        import local_research_authority as authority
        import local_research_authority_service as service

        prepared = self.prepare(authority_artifact=True)
        predecessor, successor, _, successor_source, spec_path, authorization_path, review_path, _ = prepared
        successor["artifacts"] = copy.deepcopy(predecessor["artifacts"])
        target_artifact = next(row for row in successor["artifacts"]
                               if row["id"] == "target-executable")
        target_artifact["path"] = successor["command"]["executable"]
        target_artifact["sha256"] = successor["command"]["sha256"]
        successor_source.write_text(json.dumps(successor, sort_keys=True))
        spec = json.loads(spec_path.read_text())
        successor_sha = hashlib.sha256(canonical_json(successor)).hexdigest()
        spec["successor_protocol_sha256"] = successor_sha
        spec["declared_changes"] = research_execution._smoke_protocol_changes(predecessor, successor)
        spec["preserved_science_sha256"] = hashlib.sha256(canonical_json(
            research_execution._smoke_recovery_projection(
                predecessor, spec["replacement_run_ids"], set(spec["replacement_run_ids"])))).hexdigest()
        spec_path.write_text(json.dumps(spec, sort_keys=True))
        authorization = json.loads(authorization_path.read_text())
        authorization.update(successor_protocol_sha256=successor_sha,
                             correction_spec_sha256=sha(spec_path))
        authorization_path.write_text(json.dumps(authorization, sort_keys=True))
        review = json.loads(review_path.read_text())
        review.update(candidate_protocol_sha256=successor_sha,
                      correction_spec_sha256=sha(spec_path))
        review_path.write_text(json.dumps(review, sort_keys=True))
        review_log = Path(review["review_log_path"])

        successor_bundle = self.root / "successor-bundle"
        successor_bundle.mkdir()
        (successor_bundle / "program.json").write_bytes(canonical_json(successor))
        (successor_bundle / "PROGRAM.sha256").write_text(f"{successor_sha}  program.json\n")
        ledger_dir = self.ledger_root / predecessor["program_budget"]["program_id"]
        state_root = self.root / "authority-state"
        state_root.mkdir(mode=0o700)
        gate_path = HARNESS.resolve()
        boot = research_execution._kernel_boot_id()
        now_boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        slots = [
            {"invocation_id": "build-corrected", "role": "qualification",
             "cpu_seconds": 4.0, "elapsed_seconds": 20.0},
            {"invocation_id": "smoke-corrected", "role": "qualification",
             "cpu_seconds": 4.0, "elapsed_seconds": 20.0},
            {"invocation_id": "measure-7101", "role": "measurement",
             "cpu_seconds": 4.0, "elapsed_seconds": 20.0},
        ]
        capture_rows = []
        events = [json.loads(line) for line in (ledger_dir / "process-events.jsonl").read_text().splitlines()]
        for event in events:
            if event.get("event") != "completed":
                continue
            run_dir = self.protocol_dir / "runs" / event["run_id"]
            receipt = json.loads((run_dir / "receipt.json").read_bytes())
            for name in ("receipt.json", "stdout.bin", "stderr.bin"):
                capture_rows.append({"run_id": event["run_id"], "kind": name,
                                     "sha256": sha(run_dir / name)})
            for slot, output in sorted(receipt.get("output_slots", {}).items()):
                capture_rows.append({"run_id": event["run_id"], "kind": "output-slot",
                                     "slot": slot, "sha256": output["sha256"]})
        state_before = json.loads((ledger_dir / "process-budget.json").read_bytes())
        predecessor_sha = (self.protocol_dir / "PROGRAM.sha256").read_text().split()[0]
        pred_snapshot = service._snapshot_protocol(
            self.protocol_dir, state_root, predecessor_sha, "f" * 64, [], None)
        with mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger_root):
            verified_capture = service._verified_capture_digest(
                self.protocol_dir, pred_snapshot.snapshot_program_directory,
                pred_snapshot.protected_ledger_directory,
                state_root / "successors" / predecessor["program_budget"]["program_id"] / successor_sha,
                successor_sha)
        recovery = {
            "schema": 1, "correction_id": "disposable-correction-1",
            "predecessor_protocol_dir": str(self.protocol_dir),
            "predecessor_protocol_sha256": (self.protocol_dir / "PROGRAM.sha256").read_text().split()[0],
            "predecessor_ledger_head": state_before["ledger_head"],
            "failed_receipt_sha256": next(event["receipt_sha256"] for event in events
                                           if event.get("event") == "completed"
                                           and event.get("run_id") == "smoke-old"),
            "predecessor_outputs_sha256": verified_capture[1],
            "correction_spec_path": str(spec_path), "correction_spec_sha256": sha(spec_path),
            "authorization_path": str(authorization_path), "authorization_sha256": sha(authorization_path),
            "review_decision_path": str(review_path), "review_decision_sha256": sha(review_path),
            "review_events_path": str(review_log), "review_events_sha256": sha(review_log),
            "activation_cpu_seconds": 10.0, "activation_elapsed_seconds": 30.0,
            "activation_attempts": 1,
        }
        delegation = {
            "delegation_id": "disposable-recovery-integration",
            "program_id": predecessor["program_budget"]["program_id"],
            "protocol_sha256": successor_sha,
            "objective_sha256": hashlib.sha256(b"disposable recovery integration").hexdigest(),
            "max_cpu_seconds": 25.0, "max_elapsed_seconds": 90.0,
            "max_invocations": len(slots), "max_repair_attempts": 1,
            "max_measurement_attempts": 1, "max_parallel": 1,
            "deadline_boot_id": boot, "deadline_boottime_ns": now_boot + 180_000_000_000,
            "access_allowlist": ["synthetic-only"], "scope_allowlist": ["recovery-integration"],
            "repair_path_allowlist": [], "source_path_allowlist": [], "run_plan": slots,
            "protocol_dir": str(successor_bundle), "gate_path": str(gate_path),
            "gate_sha256": sha(gate_path), "recovery": recovery,
        }
        test_policy = {"schema": 1, "authority_id": "test-only", "policy_revision": 1,
                       "submitter_uids": [os.getuid()], "delegations": [delegation]}
        authority.validate_policy(test_policy, now_boot_id=boot, now_boottime_ns=now_boot)
        request = {"schema": 1, "operation": "activate-correction", "request_id": "request-1",
                   "delegation_id": delegation["delegation_id"], "program_id": delegation["program_id"],
                   "correction_id": recovery["correction_id"]}
        def direct_real_gate(command, **kwargs):
            env = os.environ.copy()
            env["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(kwargs["process_ledger_root"])
            started = time.monotonic()
            result = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=30, check=False)
            return {"reason": None, "returncode": result.returncode,
                    "output": result.stdout + result.stderr, "cpu_seconds": 0.1,
                    "elapsed_seconds": time.monotonic() - started}

        with mock.patch.object(service, "_is_root_authority", return_value=True), \
             mock.patch.object(authority, "require_protected_file", return_value=None), \
             mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", self.ledger_root), \
             mock.patch.object(service, "_execute_gate", side_effect=direct_real_gate):
            result = service.activate_reviewed_correction(
                request, test_policy, state_root=state_root, cpu_reader=lambda: 0)
        self.assertEqual(result["status"], "correction_activated")
        self.assertEqual(result["protocol_sha256"], successor_sha)
        protected_ledger = state_root / "canonical-ledgers" / delegation["program_id"]
        migrated = json.loads((protected_ledger / "process-budget.json").read_bytes())
        self.assertEqual(migrated["invocations_reserved"], state_before["invocations_reserved"])
        self.assertEqual(migrated["cpu_seconds_charged"], state_before["cpu_seconds_charged"])
        self.assertEqual(migrated["wall_seconds_charged"], state_before["wall_seconds_charged"])
        self.assertEqual(migrated["frozen_protocol_sha256"], successor_sha)
        authority_events = [json.loads(line) for line in (
            state_root / "accounting" / delegation["program_id"] / "events.jsonl").read_text().splitlines()]
        self.assertTrue(any(event.get("event") == "correction_activated" for event in authority_events))

    def test_concurrent_activation_has_one_append_only_authorization(self):
        prepared = self.prepare()
        args = ("continue-smoke-correction", "--predecessor-dir", str(self.protocol_dir),
                "--protocol", str(prepared[3]), "--destination", str(self.successor_dir),
                "--correction-spec", str(prepared[4]), "--authorization", str(prepared[5]),
                "--review-decision", str(prepared[6]))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.command(*args), range(2)))
        self.assertTrue(all(result.returncode == 0 for result in results),
                        [result.stderr for result in results])
        program_id = prepared[0]["program_budget"]["program_id"]
        events = (self.ledger_root / program_id / "process-events.jsonl").read_text().splitlines()
        self.assertEqual(sum('post_smoke_correction_authorized' in line for line in events), 0)
        event = json.loads((self.ledger_root / program_id / "protocol-successor.json").read_bytes())
        self.assertEqual(event["event"], "post_smoke_correction_authorized")



class ContinuationLifecycleContractTests(unittest.TestCase):
    """Offline pure-state tests; these never create a process ledger or launch a program."""

    def setUp(self):
        self.plan = {
            "amendment_id": "amendment-test",
            "coordinator_phase_ids": ["primary_preflight", "recovery_preflight",
                                       "campaign_orchestration", "final_scoring_orchestration"],
            "slots": {"primary_preflight": ["p1", "p2"], "recovery_preflight": ["r1", "r2"],
                      "campaign": ["c1"], "final_scoring": ["s1"]},
        }
        self.events = [{"event": "program_started", "protocol_sha256": "a" * 64,
                        "amendment_id": self.plan["amendment_id"],
                        "start_monotonic_ns": 1, "deadline_monotonic_ns": 426_000_000_001,
                        "deadline_seconds": 426.0, "boot_id": "boot"}]

    def start_phase(self, phase, token):
        self.events.append({"event": "coordinator_phase_started", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "phase_id": phase, "token": token,
            "pid": 100, "pid_starttime_ticks": 1000,
            "boot_id": "boot", "start_monotonic_ns": 1000, "start_cpu_seconds": 1.0})

    def finish_phase(self, phase, token, status, category=None):
        self.events.append({"event": "coordinator_phase", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "phase_id": phase, "token": token,
            "pid": 100, "pid_starttime_ticks": 1000,
            "status": status, "receipt_sha256": "b" * 64,
            "failure_category": None if status == "completed" else (category or "stage_failure"),
            "coordinator_peak_rss_bytes": 4096, "coordinator_proc_vm_hwm_bytes": 4096,
            "coordinator_cpu_seconds": 0.1, "coordinator_exclusive_wall_seconds": 0.2})

    def supervise_phase(self, phase, token):
        self.events.append({"event": "coordinator_worker_supervised", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "phase_id": phase, "token": token,
            "script_path": "/pinned/coordinator.py", "script_sha256": "d" * 64,
            "pid": 100, "pid_starttime_ticks": 1000,
            "worker_self_peak_rss_bytes": 4096, "worker_self_vm_hwm_bytes": 4096,
            "wait4_ru_maxrss_including_waited_children_bytes": 8192,
            "supervisor_ru_maxrss_diagnostic_bytes": 8192,
            "supervisor_vm_hwm_bytes": 4096, "supervisor_vm_rss_bytes": 2048,
            "supervisor_memory_limit_bytes": 512 * 1024 * 1024,
            "supervisor_cpu_seconds": 0.01, "supervisor_exclusive_wall_seconds": 0.02,
            "status": "verified", "failure_category": None, "reason": None})

    def run_slots(self, ids, *, status="completed"):
        for run_id in ids:
            self.events.append({"event": "reserved", "run_id": run_id})
            self.events.append({"event": "completed", "run_id": run_id,
                                "status": status if run_id == ids[-1] else "completed"})

    def test_primary_success_retires_recovery_before_campaign(self):
        self.start_phase("primary_preflight", "primary-token")
        self.run_slots(self.plan["slots"]["primary_preflight"])
        self.assertEqual(continuation_next_action(self.plan, self.events)["state"],
                         "primary_qualification_required")
        self.events.append({"event": "qualification_prepared", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "qualification_path": "primary",
            "evidence_sha256": "c" * 64})
        self.finish_phase("primary_preflight", "primary-token", "completed")
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "qualified", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "qualification_path": "primary",
            "preflight_evidence_sha256": "c" * 64, "coordinator_phase_receipt_sha256": "b" * 64})
        for run_id in self.plan["slots"]["recovery_preflight"]:
            self.events.append({"event": "recovery_retired", "run_id": run_id,
                "amendment_id": self.plan["amendment_id"], "charged_cpu_seconds": 0,
                "charged_wall_seconds": 0})
        action = validate_continuation_events(self.plan, self.events)
        self.assertEqual(action["state"], "campaign")
        self.assertEqual(action["next_run_id"], "c1")

    def test_no_primary_run_can_be_admitted_outside_measured_phase(self):
        self.events.append({"event": "reserved", "run_id": "p1"})
        with self.assertRaises(GateError):
            validate_continuation_events(self.plan, self.events)

    def test_primary_failure_opens_exactly_one_recovery_path(self):
        self.start_phase("primary_preflight", "primary-token")
        self.run_slots(["p1"], status="failed")
        self.finish_phase("primary_preflight", "primary-token", "failed")
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "preflight_rejected", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "failure_category": "stage_failure",
            "reason": "synthetic failure"})
        self.assertEqual(continuation_next_action(self.plan, self.events)["state"], "recovery")
        self.assertEqual(continuation_next_action(self.plan, self.events)["next_run_id"], "r1")
        self.start_phase("recovery_preflight", "recovery-token")
        self.run_slots(self.plan["slots"]["recovery_preflight"], status="failed")
        self.finish_phase("recovery_preflight", "recovery-token", "failed")
        self.supervise_phase("recovery_preflight", "recovery-token")
        self.events.append({"event": "recovery_rejected", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "failure_category": "stage_failure",
            "reason": "recovery failed"})
        self.assertEqual(continuation_next_action(self.plan, self.events)["state"], "terminal_failure")

    def test_admission_refusal_is_terminal_and_never_enters_recovery(self):
        self.events.append({"event": "admission_refused", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "phase_id": "primary_preflight",
            "requested_phase_id": "primary_preflight", "failure_category": "admission_refused",
            "reason": "deadline expired before phase launch"})
        self.events.append({"event": "program_terminal", "status": "coordinator_admission_refused"})
        state = validate_continuation_events(self.plan, self.events)
        self.assertEqual(state["state"], "terminal_failure")

    def test_concurrent_admission_refusal_does_not_close_active_phase(self):
        self.start_phase("primary_preflight", "primary-token")
        self.events.append({"event": "coordinator_admission_attempt_refused",
            "protocol_sha256": "a" * 64, "amendment_id": self.plan["amendment_id"],
            "active_phase_token": "primary-token", "requested_phase_id": "primary_preflight",
            "requester_pid": 200, "requester_pid_starttime_ticks": 2000,
            "reason": "another coordinator phase is active"})
        action = validate_continuation_events(self.plan, self.events)
        self.assertEqual(action["state"], "primary_preflight")
        self.assertEqual(action["next_run_id"], "p1")
        self.finish_phase("primary_preflight", "primary-token", "completed")
        self.supervise_phase("primary_preflight", "primary-token")
        self.assertEqual(validate_continuation_events(self.plan, self.events)["state"],
                         "primary_preflight")

    def test_concurrent_admission_refusal_requires_current_active_token(self):
        self.start_phase("primary_preflight", "primary-token")
        self.events.append({"event": "coordinator_admission_attempt_refused",
            "protocol_sha256": "a" * 64, "amendment_id": self.plan["amendment_id"],
            "active_phase_token": "different-token", "requested_phase_id": "primary_preflight",
            "requester_pid": 200, "requester_pid_starttime_ticks": 2000,
            "reason": "forged contender"})
        with self.assertRaisesRegex(GateError, "malformed"):
            validate_continuation_events(self.plan, self.events)

    def test_coordinator_resource_failure_cannot_be_relabelled_as_recovery_eligible(self):
        self.start_phase("primary_preflight", "primary-token")
        self.run_slots(["p1"], status="failed")
        self.finish_phase("primary_preflight", "primary-token", "failed", "coordinator_phase_failure")
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "program_terminal", "status": "primary_preflight_failed"})
        action = validate_continuation_events(self.plan, self.events)
        self.assertEqual(action["state"], "terminal_failure")

    def test_active_phase_terminal_request_closes_before_supervision_and_terminal(self):
        self.start_phase("primary_preflight", "primary-token")
        request = {"event": "coordinator_phase_failure_requested", "protocol_sha256": "a" * 64,
                   "amendment_id": self.plan["amendment_id"], "phase_id": "primary_preflight",
                   "token": "primary-token", "terminal_status": "coordinator_or_wall_budget_exhausted",
                   "reason": "future-stage reserve no longer fits"}
        self.events.append(request)
        self.assertEqual(continuation_next_action(self.plan, self.events)["state"], "terminal_failure")
        closed = {"event": "coordinator_phase", "protocol_sha256": "a" * 64,
                  "amendment_id": self.plan["amendment_id"], "phase_id": "primary_preflight",
                  "token": "primary-token", "pid": 100, "pid_starttime_ticks": 1000,
                  "status": "failed", "receipt_sha256": "b" * 64,
                  "failure_category": "coordinator_phase_failure",
                  "terminal_status": request["terminal_status"],
                  "coordinator_peak_rss_bytes": 4096, "coordinator_proc_vm_hwm_bytes": 4096,
                  "coordinator_cpu_seconds": 0.1, "coordinator_exclusive_wall_seconds": 0.2}
        self.events.append(closed)
        with self.assertRaisesRegex(GateError, "precedes coordinator parent supervision"):
            self.events.append({"event": "program_terminal", "status": request["terminal_status"]})
            validate_continuation_events(self.plan, self.events)
        self.events.pop()
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "program_terminal", "status": request["terminal_status"]})
        self.assertEqual(validate_continuation_events(self.plan, self.events)["state"], "terminal_failure")

    def test_interrupted_phase_terminal_transition_is_incomplete_and_fail_closed(self):
        self.start_phase("primary_preflight", "primary-token")
        self.run_slots(["p1"], status="failed")
        self.finish_phase("primary_preflight", "primary-token", "failed", "stage_failure")
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "preflight_rejected", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "failure_category": "stage_failure",
            "reason": "synthetic primary failure"})
        self.start_phase("recovery_preflight", "recovery-token")
        self.events.append({"event": "coordinator_phase_failure_requested", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "phase_id": "recovery_preflight",
            "token": "recovery-token", "terminal_status": "overall_wall_deadline",
            "reason": "deadline reached during recovery admission"})
        result = validate_continuation_events(self.plan, self.events)
        self.assertEqual(result["state"], "terminal_failure")
        self.assertFalse(any(row["event"] == "program_terminal" for row in self.events))

    def test_recovery_phase_cannot_start_before_primary_failure_authorizes_it(self):
        self.start_phase("recovery_preflight", "recovery-token")
        with self.assertRaises(GateError):
            validate_continuation_events(self.plan, self.events)

    def test_campaign_cannot_begin_until_every_recovery_slot_is_retired(self):
        self.start_phase("primary_preflight", "primary-token")
        self.run_slots(self.plan["slots"]["primary_preflight"])
        self.events.append({"event": "qualification_prepared", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "qualification_path": "primary",
            "evidence_sha256": "c" * 64})
        self.finish_phase("primary_preflight", "primary-token", "completed")
        self.supervise_phase("primary_preflight", "primary-token")
        self.events.append({"event": "qualified", "protocol_sha256": "a" * 64,
            "amendment_id": self.plan["amendment_id"], "qualification_path": "primary",
            "preflight_evidence_sha256": "c" * 64, "coordinator_phase_receipt_sha256": "b" * 64})
        self.events.append({"event": "recovery_retired", "run_id": "r1",
            "amendment_id": self.plan["amendment_id"], "charged_cpu_seconds": 0,
            "charged_wall_seconds": 0})
        action = validate_continuation_events(self.plan, self.events)
        self.assertEqual(action["state"], "retire_recovery")

    def test_history_import_preserves_exact_measurements_and_unknowns(self):
        history = {
            "source_protocol_artifact_id": "historical-protocol",
            "evidence_manifest_artifact_id": "historical-manifest",
            "prior_declared_invocation_cap": 45,
            "known_governed_preflight": {
                "count": 16, "status": "successful", "cpu_seconds": None,
                "stage_wall_seconds": 4.365234316792339,
                "stage_wall_scope": "sum_of_16_bounded_stage_wall_records_only; coordinator_total_unknown",
                "receipt_sha256_by_version": {
                    "v2": "8d0f868433735f8188135b7bc7f493332622e66caa8d3ca1612921a2f0049263",
                    "v3": "6c2bb1b4106b2baa674c925f034a20f7740d44512ea07d1051bfbc258a2db581",
                    "v4": "ac8e835f2b9fdc1dcbf565737c8b1df83c4be3a8e9c9c70a73b9b5727f776074",
                    "v5": "6d85cee6426bde045ffcd3dd88addb6493cbb6eac74fd77ea66d21f3f26fb540",
                },
            },
            "unmeasured_pre_freeze_executions": {"count": 2, "cpu_seconds": None, "wall_seconds": None},
            "prior_v1_activity": {"invocations": None, "cpu_seconds": None, "wall_seconds": None},
        }
        self.assertEqual(validate_continuation_history(history), history)
        for mutate in (
            lambda value: value["known_governed_preflight"].update(cpu_seconds=0.0),
            lambda value: value["known_governed_preflight"].update(stage_wall_seconds=0.0),
            lambda value: value["unmeasured_pre_freeze_executions"].update(wall_seconds=0.0),
            lambda value: value["prior_v1_activity"].update(invocations=0),
        ):
            corrupted = json.loads(json.dumps(history))
            mutate(corrupted)
            with self.assertRaises(GateError):
                validate_continuation_history(corrupted)

    def test_amended_phase_plan_orders_recovery_before_science(self):
        slots = {"primary_preflight": ["p"], "recovery_preflight": ["r"],
                 "campaign": ["c"], "final_scoring": ["s"]}
        runs = [{"run_id": "p", "phase_id": "preflight"},
                {"run_id": "r", "phase_id": "recovery"},
                {"run_id": "c", "phase_id": "campaign"},
                {"run_id": "s", "phase_id": "scoring"}]
        plan = [{"phase_id": "primary_preflight", "run_ids": ["p"]},
                {"phase_id": "recovery_preflight", "run_ids": ["r"]},
                {"phase_id": "campaign", "run_ids": ["c"]},
                {"phase_id": "final_scoring", "run_ids": ["s"]}]
        self.assertEqual(validate_continuation_phase_plan(plan, runs, slots), ["p", "r", "c", "s"])
        late_recovery = [plan[0], plan[2], plan[3], plan[1]]
        with self.assertRaises(GateError):
            validate_continuation_phase_plan(late_recovery, runs, slots)
        wrong_slot = [*plan]
        wrong_slot[1] = {"phase_id": "recovery_preflight", "run_ids": ["c"]}
        with self.assertRaises(GateError):
            validate_continuation_phase_plan(wrong_slot, runs, slots)

    def test_recovery_preflight_controller_files_and_receipt_binding(self):
        _validate_controller_file_phase("preflight", "run_manifest")
        _validate_controller_file_phase("recovery", "run_manifest")
        _validate_controller_file_phase("recovery", "assessment_bundle")
        with self.assertRaises(GateError):
            _validate_controller_file_phase("campaign", "run_manifest")
        receipt = {"coordinator_cpu_seconds": 0.125,
                   "coordinator_exclusive_wall_seconds": 0.25,
                   "coordinator_peak_rss_bytes": 4096}
        _require_receipt_measurements(receipt, dict(receipt), tuple(receipt))
        altered = dict(receipt, coordinator_cpu_seconds=0.126)
        with self.assertRaises(GateError):
            _require_receipt_measurements(receipt, altered, tuple(receipt))

    def test_begin_phase_writes_start_events_to_canonical_ledger_directory(self):
        from research_execution import begin_coordinator_phase
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            frozen_dir, ledger = root / "frozen", root / "ledger"
            frozen_dir.mkdir()
            ledger.mkdir()
            (ledger / "process-budget.lock").write_bytes(b"")
            (ledger / "process-events.jsonl").write_bytes(b"")
            state = {"ledger_head": "0" * 64, "event_count": 0,
                     "active_coordinator_phase": None, "terminal_status": None,
                     "overall_start_monotonic_ns": None,
                     "overall_deadline_monotonic_ns": None, "kernel_boot_id": None}
            (ledger / "process-budget.json").write_text(json.dumps(state))
            plan = {"amendment_id": "test-amendment",
                    "coordinator_phase_ids": ["primary_preflight"],
                    "overall_deadline_seconds": 426.0,
                    "slots": {"primary_preflight": ["p1"], "recovery_preflight": ["r1"],
                              "campaign": ["c1"], "final_scoring": ["s1"]}}
            config = {"continuation_plan": plan, "ledger_dir": ledger}
            with (mock.patch("research_execution.read_frozen_program", return_value=({}, config, "a" * 64)),
                  mock.patch("research_execution._verify_process_ledger", return_value=[]),
                  mock.patch("research_execution.validate_continuation_events",
                             return_value={"state": "primary_preflight"}),
                  mock.patch("research_execution._enforce_coordinator_address_space"),
                  mock.patch("research_execution._self_peak_rss_bytes", return_value=1024),
                  mock.patch("research_execution._coordinator_memory_measurements", return_value=(1024, 1024, 512)),
                  mock.patch("research_execution._process_starttime_ticks", return_value=12345),
                  mock.patch("research_execution._kernel_boot_id", return_value="test-boot")):
                begin_coordinator_phase(frozen_dir, "primary_preflight")
            rows = [json.loads(line) for line in (ledger / "process-events.jsonl").read_text().splitlines()]
            self.assertEqual([row["event"] for row in rows], ["program_started", "coordinator_phase_started"])
            self.assertFalse((frozen_dir / "process-events.jsonl").exists())

    def test_coordinator_cpu_guard_uses_user_and_system_cpu_timer(self):
        from research_execution import coordinator_phase_guard
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger = root / "ledger"
            ledger.mkdir()
            state = {"active_coordinator_phase": {"token": "t", "phase_id": "campaign_orchestration",
                     "pid": os.getpid(), "start_monotonic_ns": time.monotonic_ns(),
                     "start_cpu_seconds": 0.0},
                     "max_coordinator_cpu_seconds": 11.0,
                     "max_coordinator_exclusive_wall_seconds": 11.0,
                     "coordinator_cpu_seconds_charged": 0.0,
                     "coordinator_exclusive_wall_seconds_charged": 0.0,
                     "overall_deadline_monotonic_ns": time.monotonic_ns() + 20_000_000_000}
            (ledger / "process-budget.json").write_text(json.dumps(state))
            (ledger / "process-events.jsonl").write_text("")
            plan = {"slots": {"primary_preflight": [], "recovery_preflight": [],
                              "campaign": ["c1"], "final_scoring": []}}
            config = {"continuation_plan": plan, "ledger_dir": ledger}
            timer_calls = []
            with (mock.patch("research_execution.read_frozen_program", return_value=({}, config, "a" * 64)),
                  mock.patch("research_execution._self_cpu_seconds", return_value=0.01),
                  mock.patch("research_execution.signal.getitimer", return_value=(0.0, 0.0)),
                  mock.patch("research_execution.signal.signal"),
                  mock.patch("research_execution.signal.setitimer",
                             side_effect=lambda which, seconds: timer_calls.append((which, seconds)))):
                with coordinator_phase_guard(root, "t"):
                    pass
            self.assertIn(signal.ITIMER_PROF, [which for which, _ in timer_calls])
            self.assertNotIn(signal.ITIMER_VIRTUAL, [which for which, _ in timer_calls])

    def test_ordered_candidate_output_fan_in_binding_is_strict(self):
        prior = {"run-a": {"stage_id": "runner"}, "run-b": {"stage_id": "runner"}}
        refs = [{"kind": "run_output", "run_id": "run-a", "slot": "candidate_outputs"},
                {"kind": "run_output", "run_id": "run-b", "slot": "candidate_outputs"}]
        self.assertEqual(validate_run_output_list_binding(refs, "candidate_outputs", "verify", prior), refs)
        with self.assertRaises(GateError):
            validate_run_output_list_binding(refs, "verified_receipts", "verify", prior)
        with self.assertRaises(GateError):
            validate_run_output_list_binding([refs[0], refs[0]], "candidate_outputs", "verify", prior)
        with self.assertRaises(GateError):
            validate_run_output_list_binding([*refs, {"kind": "run_output", "run_id": "missing",
                                                       "slot": "candidate_outputs"}],
                                             "candidate_outputs", "verify", prior)
        with self.assertRaises(GateError):
            validate_run_output_list_binding([{"kind": "artifact", "run_id": "run-a",
                                                "slot": "candidate_outputs"}],
                                             "candidate_outputs", "verify", prior)

    def test_address_space_incompatibility_is_rejected_before_run_reservation(self):
        import research_execution
        from research_execution import GateError, run_program

        cap = 512 * 1024 * 1024
        config = {
            "runs": [{"run_id": "candidate", "phase_id": "campaign"}],
            "limits": {"max_address_space_bytes": 4 * 1024 * 1024 * 1024},
            "continuation_plan": None,
        }
        with (mock.patch.object(research_execution, "read_frozen_program",
                                return_value=({}, config, "a" * 64)),
              mock.patch.object(research_execution.resource, "getrlimit",
                                return_value=(cap, cap)),
              mock.patch.object(research_execution, "_authorize_program_run") as authorize):
            with self.assertRaisesRegex(
                    GateError,
                    "requested address-space limit 4294967296 bytes exceeds inherited RLIMIT_AS hard limit 536870912 bytes; no invocation reserved"):
                run_program(Path("/unused"), "candidate")
            authorize.assert_not_called()

    def test_candidate_output_argv_expansion_preserves_order_and_scalar_behavior(self):
        first, second = Path("/tmp/candidate-a.json"), Path("/tmp/candidate-b.json")
        descriptor = {"stages": {"verifier": {"argv": ["/usr/bin/python3", "verify.py",
                                                             "--candidate-output-index", "{candidate_outputs}"]}}}
        self.assertEqual(expand_argv(descriptor, "verifier", {
            "candidate_outputs": [str(first), str(second)]}),
            ["/usr/bin/python3", "verify.py", "--candidate-output-index",
             str(first), str(second)])
        scalar_descriptor = {"stages": {"runner": {"argv": ["/usr/bin/python3", "runner.py",
                                                                  "--candidate-output", "{candidate_outputs}"]}}}
        self.assertEqual(expand_argv(scalar_descriptor, "runner", {"candidate_outputs": str(first)}),
                         ["/usr/bin/python3", "runner.py", "--candidate-output", str(first)])
        with self.assertRaises(PipelineDescriptorError):
            expand_argv(descriptor, "verifier", {"candidate_outputs": [str(first), "relative.json"]})

    def test_candidate_output_resolution_authenticates_each_receipt_and_hash_in_order(self):
        from research_execution import _resolve_pipeline_inputs, verify_program
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            protocol_sha = "a" * 64
            events = []
            refs = []
            expected = []
            for run_id, payload in (("run-a", b"first"), ("run-b", b"second")):
                run_dir = root / "runs" / run_id
                output_dir = run_dir / "outputs"
                output_dir.mkdir(parents=True)
                output = output_dir / "candidate_outputs.json"
                output.write_bytes(payload)
                receipt_path = run_dir / "receipt.json"
                receipt = {"protocol_sha256": protocol_sha, "run_id": run_id,
                           "invocation_id": f"inv-{run_id}", "status": "completed",
                           "output_slots": {"candidate_outputs": {"path": str(output.resolve()),
                                                                    "sha256": sha(output)}}}
                receipt_path.write_text(json.dumps(receipt, sort_keys=True))
                events.append({"event": "completed", "protocol_sha256": protocol_sha,
                               "run_id": run_id, "invocation_id": f"inv-{run_id}",
                               "status": "completed", "receipt_path": str(receipt_path.resolve()),
                               "receipt_sha256": sha(receipt_path)})
                refs.append({"kind": "run_output", "run_id": run_id, "slot": "candidate_outputs"})
                expected.append((output.resolve(), sha(output)))
            resolved = [_resolve_authenticated_run_output(root, protocol_sha, events, ref) for ref in refs]
            self.assertEqual(resolved, expected)
            run_by_id = {run_id: {"stage_id": "runner", "run_id": run_id}
                         for run_id in ("run-a", "run-b")}
            bindings = [dict(reference) for reference in refs]
            config = {"run_by_id": run_by_id | {"verify": {"run_id": "verify", "stage_id": "verifier"}},
                "pipeline_descriptor": {"schema": 1, "stages": {"verifier": {
                    "argv": ["/usr/bin/python3", "verify.py", "--candidate-output-index", "{candidate_outputs}"],
                    "input_roles": ["candidate_outputs"], "output_roles": ["verified_receipts"]}}},
                "artifacts": {}, "pipeline_identity": None,
                "commands_by_stage": {}, "ledger_dir": root / "ledger", "continuation_plan": None}
            target_run = {"run_id": "verify", "stage_id": "verifier", "phase_id": "scoring",
                          "slot_bindings": {"candidate_outputs": bindings}}
            verify_run_dir = root / "runs" / "verify"
            verify_run_dir.mkdir(parents=True)
            argv, input_hashes, output_slots, input_paths = _resolve_pipeline_inputs(
                root, config, target_run, verify_run_dir, protocol_sha, events)
            self.assertEqual(argv[-2:], [str(path) for path, _ in expected])
            self.assertEqual(input_hashes["candidate_outputs"], [digest for _, digest in expected])
            self.assertEqual(input_paths["candidate_outputs"], [str(path) for path, _ in expected])

            # Round-trip the resolved list through a normal run receipt and the
            # same immutable-input verification used by verify_program().
            stdout_path, stderr_path = verify_run_dir / "stdout.bin", verify_run_dir / "stderr.bin"
            stdout_path.write_bytes(b"")
            stderr_path.write_bytes(b"")
            verified_output = verify_run_dir / "outputs" / "verified_receipts.json"
            verified_output.parent.mkdir()
            verified_output.write_bytes(b"[]")
            receipt = {"run_id": "verify", "invocation_id": "inv-verify", "status": "completed",
                       "stdout_sha256": sha(stdout_path), "stderr_sha256": sha(stderr_path),
                       "input_slot_paths": input_paths, "input_slot_hashes": input_hashes,
                       "output_slots": {"verified_receipts": {"path": str(verified_output.resolve()),
                                                                 "sha256": sha(verified_output)}}}
            receipt_path = verify_run_dir / "receipt.json"
            receipt_path.write_text(json.dumps(receipt, sort_keys=True))
            (root / "ledger").mkdir()
            (root / "ledger" / "process-budget.json").write_text(json.dumps({
                "pending": None, "invocations_reserved": 1,
                "cpu_seconds_charged": 1.0, "wall_seconds_charged": 1.0}))
            target_events = [{"event": "completed", "protocol_sha256": protocol_sha,
                "run_id": "verify", "invocation_id": "inv-verify", "status": "completed",
                "receipt_path": str(receipt_path.resolve()), "receipt_sha256": sha(receipt_path)},
                {"event": "qualified", "protocol_sha256": protocol_sha}]
            with (mock.patch("research_execution.read_frozen_program",
                             return_value=({}, config, protocol_sha)),
                  mock.patch("research_execution._verify_process_ledger", return_value=target_events)):
                self.assertEqual(verify_program(root)["status"], "valid")
                second_input = Path(input_paths["candidate_outputs"][1])
                second_input.write_bytes(b"mutated")
                with self.assertRaises(GateError):
                    verify_program(root)
            bad_slot = {"kind": "run_output", "run_id": "run-a", "slot": "missing_slot"}
            with self.assertRaises(GateError):
                _resolve_authenticated_run_output(root, protocol_sha, events, bad_slot)
            second_output = root / "runs" / "run-b" / "outputs" / "candidate_outputs.json"
            second_output.unlink()
            with self.assertRaises(GateError):
                _resolve_authenticated_run_output(root, protocol_sha, events, refs[1])
            second_output.write_bytes(b"altered")
            with self.assertRaises(GateError):
                _resolve_authenticated_run_output(root, protocol_sha, events, refs[1])

    def test_process_ledger_roundtrips_emitted_coordinator_receipt_measurements(self):
        from research_execution import (_process_ledger_identity, _verify_process_ledger,
                                        canonical_json, compact_json, sha256_bytes)

        def build_ledger(cpu_event):
            with tempfile.TemporaryDirectory() as temp:
                ledger = Path(temp)
                protocol_sha = "a" * 64
                history = {"prior": "unknown"}
                source_hashes = {"source_protocol": "b" * 64, "evidence_manifest": "c" * 64}
                allowance = {"invocations": 49, "cpu_seconds": 333.0, "wall_seconds": 426.0}
                plan = {"amendment_id": "amendment", "coordinator_allowance":
                        {"cpu_seconds": 11.0, "exclusive_wall_seconds": 11.0},
                        "overall_deadline_seconds": 426.0, "history": history,
                        "history_artifact_sha256": source_hashes, "allowance": allowance,
                        "authorization_sha256": "d" * 64}
                budget = {"max_new_invocations": 49, "max_new_cpu_seconds": 333.0,
                          "max_new_wall_seconds": 426.0}
                identity = _process_ledger_identity({"budget": budget, "program_id": "program",
                    "frozen_protocol_sha256": protocol_sha, "continuation_plan": plan})
                receipt_path = ledger / "coordinator-receipt.json"
                receipt = {"invocation_id": "inv-1", "run_id": "r1",
                           "measurement_method": "RUSAGE_SELF_AND_EXCLUSIVE_WALL",
                           "cpu_seconds": 0.125, "exclusive_wall_seconds": 0.25}
                receipt_path.write_text(json.dumps(receipt, sort_keys=True))
                payloads = [
                    {"event": "created", **identity},
                    {"event": "historical_import", "history": history,
                     "history_sha256": sha256_bytes(canonical_json(history)),
                     "source_artifact_sha256": source_hashes},
                    {"event": "amendment_authorized", "allowance": allowance,
                     "authorization_sha256": "d" * 64},
                    {"event": "reserved", "invocation_id": "inv-1", "run_id": "r1"},
                    {"event": "completed", "protocol_sha256": protocol_sha,
                     "invocation_id": "inv-1", "run_id": "r1", "status": "completed",
                     "charged_cpu_seconds": 1.0, "charged_wall_seconds": 2.0},
                    {"event": "coordinator_accounted", "protocol_sha256": protocol_sha,
                     "invocation_id": "inv-1", "run_id": "r1",
                     "receipt_path": str(receipt_path.resolve()),
                     "receipt_sha256": sha(receipt_path),
                     "coordinator_cpu_seconds": cpu_event,
                     "coordinator_exclusive_wall_seconds": 0.25},
                ]
                previous = "0" * 64
                encoded = []
                for payload in payloads:
                    event = {**payload, "previous_hash": previous}
                    previous = sha256_bytes(compact_json(event))
                    encoded.append(compact_json({**event, "event_sha256": previous}) + b"\n")
                events_path = ledger / "process-events.jsonl"
                events_path.write_bytes(b"".join(encoded))
                state = {**identity, "invocations_reserved": 1, "cpu_seconds_charged": 1.0,
                         "wall_seconds_charged": 2.0, "pending": None,
                         "qualification_status": "preflight_pending", "event_count": len(payloads),
                         "ledger_head": previous, "coordinator_cpu_seconds_charged": cpu_event,
                         "coordinator_exclusive_wall_seconds_charged": 0.25,
                         "overall_start_monotonic_ns": None, "overall_deadline_monotonic_ns": None,
                         "kernel_boot_id": None, "terminal_status": None,
                         "active_coordinator_phase": None}
                (ledger / "process-budget.json").write_text(json.dumps(state, sort_keys=True))
                with mock.patch("research_execution.validate_continuation_events"):
                    if cpu_event == 0.125:
                        verified = _verify_process_ledger(ledger, state, protocol_sha, plan)
                        self.assertEqual(len(verified), len(payloads))
                    else:
                        with self.assertRaisesRegex(GateError, "receipt disagrees"):
                            _verify_process_ledger(ledger, state, protocol_sha, plan)

        build_ledger(0.125)
        build_ledger(0.126)


if __name__ == "__main__":
    unittest.main()
