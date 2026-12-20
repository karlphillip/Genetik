"""Disposable integration replay of the persistent post-PR #133 successor.

Run with GENETIK_RETAINED_DURABLE_BENCHMARK_SNAPSHOT set to the verified
activated-recovery-r1-snapshot. The test only mutates disposable ledger and
package copies under Genetik-data.
"""
import json
import concurrent.futures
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


class DurableBenchmarkSuccessorReplay(unittest.TestCase):
    def test_complete_plan_must_fit_after_historical_resource_charges(self):
        config = {"budget": {"max_lifetime_cpu_seconds": 18_000,
                             "max_lifetime_wall_seconds": 25_200,
                             "max_lifetime_invocations": 282},
                  "limits": {"max_total_cpu_seconds": 18_000,
                             "max_total_wall_seconds": 25_200},
                  "runs": [{}, {}, {}], "planned_cpu_seconds": 17_000,
                  "planned_wall_seconds": 23_000}
        state = {"max_lifetime_cpu_seconds": 18_000, "max_lifetime_wall_seconds": 25_200,
                 "invocations_reserved": 9, "cpu_seconds_charged": 29.462596,
                 "wall_seconds_charged": 31.128899}
        gate._validate_durable_successor_resource_fit(config, state)
        for field, value in (("cpu_seconds_charged", 1_100),
                             ("wall_seconds_charged", 2_300),
                             ("invocations_reserved", 280)):
            rejected = dict(state, **{field: value})
            with self.assertRaises(gate.GateError):
                gate._validate_durable_successor_resource_fit(config, rejected)

    def test_scoped_successor_policy_changes_only_memory_and_invocation_cap(self):
        with tempfile.TemporaryDirectory(prefix="durable-policy-") as temp:
            root = Path(temp)
            source = root / "source"
            source.mkdir()
            for name in ("pipeline_stage.py", "assess.py", "run_genetik.cpp", "run_genetik"):
                (source / name).write_text("# reviewed fixture\n", encoding="utf-8")
            executable = source / "run_genetik"
            executable.chmod(0o500)
            manifests = {}
            artifacts = [
                {"id": "source-pipeline_stage", "path": "old/pipeline_stage.py", "sha256": "0" * 64},
                {"id": "source-assess", "path": "old/assess.py", "sha256": "0" * 64},
                {"id": "train", "path": str(root / "train.csv"), "sha256": "1" * 64},
                {"id": "runtime-07", "path": "/old/run_genetik", "sha256": "2" * 64},
            ]
            runs = []
            for framework in ("Genetik", "PySR", "PyOperon"):
                manifest_path = root / f"{framework}.json"
                manifest_path.write_text(json.dumps({"framework": framework, "config": "A",
                    "training_artifact": "train", "training_sha256": "1" * 64}), encoding="utf-8")
                artifact_id = f"manifest-{framework}"
                artifacts.append({"id": artifact_id, "role": "run-manifest", "path": str(manifest_path)})
                runs.append({"run_id": framework, "stage_id": "runner", "slot_bindings": {
                    "run_manifest": {"kind": "artifact", "artifact_id": artifact_id}}})
            qualification_manifest = root / "qualification.json"
            qualification_manifest.write_text(json.dumps({"framework": "Genetik", "run_id": "qual-historical-a",
                "training_artifact": "train", "training_sha256": "1" * 64,
                "output_directory": "old-output"}), encoding="utf-8")
            artifacts.append({"id": "manifest-qual-historical-a", "role": "run-manifest",
                              "path": str(qualification_manifest)})
            runs.append({"run_id": "qual-historical-a", "stage_id": "runner", "slot_bindings": {
                "run_manifest": {"kind": "artifact", "artifact_id": "manifest-qual-historical-a"}}})
            adapter_manifest = root / "adapter-qualification.json"
            adapter_manifest.write_text(json.dumps({"qualification": True, "runs": [
                {"run_id": "qual-historical-a"}]}), encoding="utf-8")
            artifacts.append({"id": "manifest-qualification-check", "role": "run-manifest",
                              "path": str(adapter_manifest)})
            stages = {name: {"argv": ["/usr/bin/python3.12", "/old/source/pipeline_stage.py", name]}
                      for name in ("runner", "verifier", "scorer", "aggregator")}
            predecessor = {"artifacts": artifacts, "runs": runs, "limits": {
                "max_address_space_bytes": gate.ORDINARY_ADDRESS_SPACE_BYTES},
                "program_budget": {"max_lifetime_invocations": 277},
                "pipeline_descriptor": {"schema": 1, "stages": stages, "sha256": "0" * 64},
                "pipeline_identity": {"descriptor_sha256": "0" * 64,
                    "stage_argv_sha256": {}, "stage_entrypoints": {}}}
            runtime = {name: f"/qualified/{name}" for name in (
                "genetik_executable", "pysr_python", "operon_python",
                "julia_executable", "julia_project", "julia_depot")}
            with (mock.patch.object(gate, "BENCHMARK_SOURCE_ROOT", source),
                  mock.patch.object(gate, "GENETIK_RESEARCH_EXECUTABLE", executable),
                  mock.patch.object(gate, "_durable_runtime_claims", return_value=runtime)):
                successor = gate._durable_successor_protocol(predecessor, root / "durable")
            self.assertEqual(predecessor["program_budget"]["max_lifetime_invocations"], 277)
            self.assertEqual(successor["program_budget"]["max_lifetime_invocations"], 282)
            self.assertEqual(successor["limits"]["max_address_space_bytes"],
                             gate.ORDINARY_ADDRESS_SPACE_BYTES)
            self.assertEqual(successor["limits"]["max_run_address_space_bytes"],
                             gate.PYSR_ADDRESS_SPACE_BYTES)
            self.assertEqual((successor["runs"][0]["max_cpu_seconds"],
                              successor["runs"][0]["max_wall_seconds"],
                              successor["runs"][0]["max_supervisor_cpu_seconds"]), (30, 40, 3))
            self.assertEqual((successor["runs"][1]["max_cpu_seconds"],
                              successor["runs"][1]["max_wall_seconds"],
                              successor["runs"][1]["max_supervisor_cpu_seconds"]), (135, 205, 8))
            self.assertEqual(successor["runs"][1]["max_address_space_bytes"],
                             gate.PYSR_ADDRESS_SPACE_BYTES)
            self.assertEqual((successor["runs"][2]["max_cpu_seconds"],
                              successor["runs"][2]["max_wall_seconds"],
                              successor["runs"][2]["max_supervisor_cpu_seconds"]), (65, 90, 8))
            self.assertNotIn("max_address_space_bytes", successor["runs"][0])
            self.assertNotIn("max_address_space_bytes", successor["runs"][2])
            replacement = next(run for run in successor["runs"]
                               if run["run_id"] == "qual-historical-a-durable-r2")
            self.assertEqual(replacement["slot_bindings"]["run_manifest"]["artifact_id"],
                             "manifest-qual-historical-a")
            q_artifact = next(item for item in successor["artifacts"]
                              if item["id"] == "manifest-qualification-check")
            q_relative = Path(q_artifact["path"]).resolve().relative_to((root / "durable").resolve())
            with mock.patch.object(gate, "_durable_runtime_claims", return_value=runtime):
                payloads = gate._durable_manifest_payloads(predecessor, successor, root / "durable")
            q_manifest = json.loads(payloads[q_relative])
            self.assertEqual(q_manifest["runs"][0]["run_id"], "qual-historical-a-durable-r2")
            self.assertEqual(q_manifest["runs"][0]["training_artifact"], "train")
            pipeline_path = str((source / "pipeline_stage.py").resolve())
            self.assertTrue(all(pipeline_path in stage["argv"]
                                for stage in successor["pipeline_descriptor"]["stages"].values()))
            self.assertEqual(successor["pipeline_descriptor"]["sha256"],
                             gate.pipeline_descriptor_digest(successor["pipeline_descriptor"]))

    @unittest.skipUnless(os.environ.get("GENETIK_RETAINED_DURABLE_BENCHMARK_SNAPSHOT"),
                         "requires retained durable synthetic successor snapshot")
    def test_append_restart_tamper_and_storage_independence(self):
        source = Path(os.environ["GENETIK_RETAINED_DURABLE_BENCHMARK_SNAPSHOT"]).resolve()
        predecessor, predecessor_sha = gate._read_frozen_program_unchecked(source)
        self.assertEqual(predecessor_sha, gate.SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR)
        canonical_ledger = Path(predecessor["program_budget"]["ledger_dir"]).resolve()
        original_names = ("process-events.jsonl", "process-budget.json", "process-budget.lock",
                          "protocol-successor.json")
        canonical_hashes = {name: gate.sha256_file(canonical_ledger / name) for name in original_names}
        original_data_root = gate.RESEARCH_DATA_ROOT
        scratch_parent = original_data_root / "research-runs"
        scratch_parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".durable-successor-replay-", dir=scratch_parent) as temp:
            root = Path(temp).resolve()
            data_root = root / "Genetik-data"
            data_root.mkdir()
            durable_source = data_root / "research-runs" / "activated-recovery-r1-snapshot"
            durable_source.parent.mkdir(parents=True)
            shutil.copytree(source, durable_source)
            ledger = root / "ledger"
            ledger.mkdir()
            for name in original_names:
                shutil.copy2(canonical_ledger / name, ledger / name)
            historical_prefix = (ledger / "process-events.jsonl").read_bytes()
            destination = data_root / "research-runs" / "durable-successor-r2"
            reviewed_source_root = Path(os.environ["GENETIK_RESEARCH_BENCHMARK_SOURCE_ROOT"]).resolve()
            real_validator = gate._validate_bounded_program
            ledger_binding = [ledger]

            def validate_disposable(protocol, **kwargs):
                config = real_validator(protocol, **kwargs)
                if config["program_id"] == gate.SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM:
                    config["ledger_dir"] = ledger_binding[0]
                return config

            with (mock.patch.object(gate, "RESEARCH_DATA_ROOT", data_root),
                  mock.patch.object(gate, "BENCHMARK_SOURCE_ROOT", reviewed_source_root),
                  mock.patch.object(gate, "_validate_bounded_program", side_effect=validate_disposable)):
                before = json.loads((ledger / "process-budget.json").read_bytes())
                before_events = gate._read_process_ledger_events(ledger)
                protocol = gate._durable_successor_protocol(predecessor, destination)
                digest = gate.sha256_bytes(gate.canonical_json(protocol))
                self.assertEqual(before["invocations_reserved"], 9)
                self.assertEqual(before["max_lifetime_invocations"], 277)
                self.assertEqual(digest, gate.sha256_bytes(gate.canonical_json(protocol)))
                stale_head_ledger = root / "stale-head-ledger"
                stale_head_ledger.mkdir()
                for name in original_names:
                    shutil.copy2(ledger / name, stale_head_ledger / name)
                stale_head_state_path = stale_head_ledger / "process-budget.json"
                stale_head_state = json.loads(stale_head_state_path.read_bytes())
                stale_head_state["ledger_head"] = "0" * 64
                stale_head_state_path.write_bytes(gate.canonical_json(stale_head_state))
                ledger_binding[0] = stale_head_ledger
                with self.assertRaises(gate.GateError):
                    gate.reconcile_durable_synthetic_successor(
                        durable_source, destination, digest, stale_head_ledger)
                ledger_binding[0] = ledger
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    calls = [pool.submit(gate.reconcile_durable_synthetic_successor,
                                         durable_source, destination, digest, ledger)
                             for _ in range(2)]
                    self.assertEqual([call.result(timeout=30) for call in calls], [digest, digest])
                active = json.loads((ledger / "process-budget.json").read_bytes())
                events = gate._read_process_ledger_events(ledger)
                self.assertEqual(len(events), len(before_events) + 1)
                self.assertEqual(events[:-1], before_events)
                self.assertTrue((ledger / "process-events.jsonl").read_bytes().startswith(historical_prefix))
                self.assertEqual(active["invocations_reserved"], 9)
                self.assertEqual(active["max_lifetime_invocations"], 282)
                self.assertEqual(active["cpu_seconds_charged"], before["cpu_seconds_charged"])
                self.assertEqual(active["wall_seconds_charged"], before["wall_seconds_charged"])
                self.assertEqual(active["frozen_protocol_sha256"], digest)
                self.assertEqual(gate.read_frozen_program(destination)[2], digest)
                self.assertEqual(gate.resolve_active_successor_program(durable_source), destination)
                protocol = gate.read_frozen_program(destination)[0]
                artifact_map = {item["id"]: item for item in protocol["artifacts"]}
                profiles = {"Genetik": (30, 40, 36, 3), "PySR": (135, 205, 198, 8),
                            "PyOperon": (65, 90, 83, 8)}
                checked_manifests = 0
                for run in protocol["runs"]:
                    binding = run.get("slot_bindings", {}).get("run_manifest", {})
                    if run.get("stage_id") != "runner" or binding.get("kind") != "artifact":
                        continue
                    manifest = json.loads(Path(artifact_map[binding["artifact_id"]]["path"]).read_bytes())
                    framework = manifest["framework"]
                    cpu, wall, deadline, supervisor = profiles[framework]
                    self.assertEqual((run["max_cpu_seconds"], run["max_wall_seconds"],
                                      run["max_supervisor_cpu_seconds"]), (cpu, wall, supervisor))
                    self.assertEqual(manifest["process_seconds"], deadline)
                    self.assertIn("runtime", manifest)
                    checked_manifests += 1
                self.assertEqual(checked_manifests, 265)

                # Restart repair after the append committed but the budget cache did not.
                stale_ledger = root / "stale-ledger"
                stale_ledger.mkdir()
                for name in original_names:
                    shutil.copy2(ledger / name, stale_ledger / name)
                stale_state_path = stale_ledger / "process-budget.json"
                stale_state = json.loads(stale_state_path.read_bytes())
                stale_state.update(frozen_protocol_sha256=gate.SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR,
                                   max_lifetime_invocations=277, event_count=20,
                                   ledger_head=gate.SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD)
                stale_state_path.write_bytes(gate.canonical_json(stale_state))
                ledger_binding[0] = stale_ledger
                self.assertEqual(gate.reconcile_durable_synthetic_successor(
                    durable_source, destination, digest, stale_ledger), digest)
                self.assertEqual(json.loads(stale_state_path.read_bytes())["frozen_protocol_sha256"], digest)
                ledger_binding[0] = ledger

                # Exercise all five actual framework configurations across
                # both synthetic workload schemas, then verify their exports
                # through the production adapter-qualification stage.
                stage_ids = {
                    "runner": "preflight-runner-durable-preflight-r2",
                    "verifier": "preflight-verifier-durable-preflight-r2",
                    "scorer": "preflight-scorer-durable-preflight-r2",
                    "aggregator": "preflight-aggregator-durable-preflight-r2",
                }
                for run_id in stage_ids.values():
                    result = gate.run_program(destination, run_id)
                    self.assertEqual(result["status"], "completed", result)
                adapter_ids = [run["run_id"] for run in protocol["runs"]
                               if run["phase_id"] == "preflight" and run["stage_id"] == "runner"
                               and run.get("slot_bindings", {}).get("run_manifest", {}).get("kind") == "artifact"]
                self.assertEqual(len(adapter_ids), 10)
                self.assertEqual(set(adapter_ids), {
                    "qual-historical-a-durable-r2", "qual-historical-b", "qual-historical-c",
                    "qual-historical-pysr", "qual-historical-pyoperon", "qual-recent-a",
                    "qual-recent-b", "qual-recent-c", "qual-recent-pysr", "qual-recent-pyoperon"})
                for adapter_id in adapter_ids:
                    result = gate.run_program(destination, adapter_id)
                    diagnostic = (destination / "runs" / adapter_id / "stderr.bin").read_bytes().decode(
                        "utf-8", errors="replace") if result["status"] != "completed" else ""
                    self.assertEqual(result["status"], "completed", diagnostic)
                    candidate_path = destination / "runs" / adapter_id / "outputs" / "candidate_outputs.json"
                    candidate_value = json.loads(candidate_path.read_bytes())
                    self.assertTrue(candidate_value.get("expression"),
                                    f"adapter returned no expression: {adapter_id}: {candidate_value}")
                qualification_manifest = next(item for item in protocol["artifacts"]
                                              if item["id"] == "manifest-qualification-check")
                qualification_ids = {row["run_id"] for row in json.loads(
                    Path(qualification_manifest["path"]).read_bytes())["runs"]}
                self.assertEqual(qualification_ids, set(adapter_ids))
                adapter_verification = gate.run_program(destination, "qualify-adapters")
                verifier_stderr = (destination / "runs" / "qualify-adapters" / "stderr.bin").read_bytes().decode(
                    "utf-8", errors="replace") if adapter_verification["status"] != "completed" else ""
                self.assertEqual(adapter_verification["status"], "completed",
                                 f"{adapter_verification}\n{verifier_stderr}")
                adapter_receipt = json.loads((destination / "runs" / "qualify-adapters" /
                                              "outputs" / "verified_receipts.json").read_bytes())
                self.assertEqual(len(adapter_receipt), 10)
                self.assertTrue(all(row.get("status") == "verified" and row.get("native_parity") == "match"
                                    for row in adapter_receipt))
                qualified = gate.qualify_program(destination)
                self.assertEqual(qualified["status"], "qualified")
                self.assertRegex(qualified["preflight_evidence_sha256"], r"^[0-9a-f]{64}$")
                report = json.loads((destination / "runs" / stage_ids["aggregator"] /
                                     "outputs" / "report_output.json").read_bytes())
                self.assertEqual((report["exact_run_count"], report["run_count"]), (255, 255))

                # Restart is idempotent and does not append another transition.
                qualified_event_count = len(gate._read_process_ledger_events(ledger))
                self.assertEqual(gate.reconcile_durable_synthetic_successor(
                    durable_source, destination, digest, ledger), digest)
                self.assertEqual(len(gate._read_process_ledger_events(ledger)), qualified_event_count)
                with self.assertRaises(gate.GateError):
                    gate.reconcile_durable_synthetic_successor(
                        durable_source, data_root / "research-runs" / "duplicate", digest, ledger)

                # No operation on the active successor consults the old temporary package path.
                read_unchecked = gate._read_frozen_program_unchecked

                def reject_temporary(path):
                    if Path(path).resolve() == Path("/tmp/dry-recovery-check").resolve():
                        raise AssertionError("temporary successor package was consulted")
                    return read_unchecked(path)

                with mock.patch.object(gate, "_read_frozen_program_unchecked", side_effect=reject_temporary):
                    self.assertEqual(gate.read_frozen_program(destination)[2], digest)

                # A changed durable artifact invalidates the package on restart.
                artifact = next((destination / "inputs").rglob("candidate-outputs.json"))
                saved_bytes = artifact.read_bytes()
                saved_mode = artifact.stat().st_mode & 0o777
                artifact.chmod(0o600)
                artifact.write_bytes(saved_bytes + b" ")
                with self.assertRaises(gate.GateError):
                    gate.read_frozen_program(destination)
                artifact.write_bytes(saved_bytes)
                artifact.chmod(saved_mode)
                self.assertEqual(gate.read_frozen_program(destination)[2], digest)

            self.assertEqual(canonical_hashes,
                             {name: gate.sha256_file(canonical_ledger / name) for name in original_names})


if __name__ == "__main__":
    unittest.main()
