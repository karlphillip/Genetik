"""CLI and transaction tests on copies of the actual charged process ledger."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import missed_law_continuation as policy
from research_pipeline import descriptor_digest, pipeline_identity

GATE = ROOT / "scripts/research_execution.py"
ARCHIVE = policy.STUDY / "outputs/qualification/failed-admission"


def synthetic_runtime(protocol, adapter):
    # The archived ARM binaries are host-specific. Exercise the same admission
    # transaction and ordered bindings with native, inert fixture stages.
    root = adapter.parent
    protocol["program_budget"]["ledger_dir"] = str(root / "ledgers" / policy.PROGRAM)
    worker = root / "fixture.py"
    executable = str(Path(sys.executable).resolve())
    artifacts = []
    for artifact in protocol["artifacts"]:
        key = artifact["id"]
        if key == "taskset":
            path, role = Path(executable), "pipeline-executable"
        elif key == "bounded-stage":
            path, role = worker, "pipeline-dependency"
        elif key.startswith("config-") or key.startswith("manifest-") or key == "assessment-bundle":
            path, role = root / key, artifact["role"]
        else:
            continue
        artifacts.append({"id": key, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "role": role})
    protocol["artifacts"] = artifacts
    descriptor = protocol["pipeline_descriptor"]
    for name, stage in descriptor["stages"].items():
        stage["dependencies"] = []
        stage["environment"] = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C"}
        stage["argv"] = [executable, str(worker), *stage["argv"][stage["argv"].index(name):]]
    descriptor["sha256"] = descriptor_digest(descriptor)
    protocol["pipeline_identity"] = pipeline_identity(descriptor)


class ChargedPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ledger = self.root / "ledgers" / policy.PROGRAM
        shutil.copytree(ARCHIVE / "ledger", self.ledger)
        self.old = self.root / "old"
        run = self.old / "runs/preflight-runner"
        shutil.copytree(ARCHIVE / "runs/preflight-runner", run)
        (run / "stderr.bin").write_bytes(gzip.decompress((run / "stderr.bin.gz").read_bytes()))
        shutil.copyfile(policy.STUDY / "plan/bounded-program-protocol.json", self.old / "program.json")
        (self.old / "PROGRAM.sha256").write_text(policy.PREDECESSOR + "  program.json\n")
        protocol = json.loads((self.old / "program.json").read_bytes())
        for item in protocol["artifacts"]:
            key = item["id"]
            if key.startswith(("config-", "manifest-")) or key == "assessment-bundle":
                (self.root / key).write_text('{"synthetic":true}')
        self.worker = self.root / "fixture.py"
        self.worker.write_text(
            "from pathlib import Path\nimport sys, time\n"
            "root = Path(__file__).parent\n"
            "with (root/'launches').open('a') as f: f.write(sys.argv[1]+'\\n')\n"
            "if (root/'interrupt').exists(): time.sleep(2)\n"
            "Path(sys.argv[sys.argv.index('--output')+1]).write_text('[]')\n")
        self.destination = self.root / "new"
        self.env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                    "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": str(self.ledger.parent)}
        self.args = ["--predecessor-dir", str(self.old), "--adapter", str(self.root / "fixture-adapter")]

    def process(self, command, *args):
        # Only construction of native runtime/data bindings is substituted in
        # plan/admit. Run and verify invoke the ordinary unmodified CLI binary.
        entry = ([str(Path(__file__).resolve()), "--fixture-cli"] if command in
                 {"plan-charged-program", "admit-charged-program"} else [str(GATE)])
        return subprocess.Popen([sys.executable, "-B", *entry, command, *map(str, args)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def result(self, process, expected=0):
        out, err = process.communicate(timeout=20)
        self.assertEqual(process.returncode, expected, (out, err))
        return out.strip() if expected == 0 else err

    def admission(self):
        digest = self.result(self.process("plan-charged-program", *self.args))
        return [*self.args, "--destination", self.destination, "--reviewed-sha256", digest]

    def state(self):
        return json.loads((self.ledger / "process-budget.json").read_bytes())

    def run_slot(self, index):
        return self.process("run-program", "--protocol-dir", self.destination, "--run-id", policy.SLOTS[index])

    def test_retry_concurrent_admission_and_all_nine_synthetic_slots(self):
        args = self.admission()
        proposal = self.root / "proposal.json"
        digest = self.result(self.process("plan-charged-program", *self.args, "--write-proposal", proposal))
        self.assertEqual(digest, hashlib.sha256(proposal.read_bytes()).hexdigest())
        self.assertEqual(self.state()["event_count"], 3)
        self.result(self.process("freeze-program", "--protocol", proposal, "--destination", self.destination), 3)
        before = (self.ledger / "process-events.jsonl").read_bytes()
        first = self.process("admit-charged-program", *args)
        second = self.process("admit-charged-program", *args)
        self.assertEqual(self.result(first), self.result(second))
        self.assertEqual(before, (self.ledger / "process-events.jsonl").read_bytes())
        self.assertEqual(self.state()["event_count"], 4)
        self.assertEqual(self.state()["cpu_seconds_charged"], 3.270748)
        self.result(self.run_slot(1), 3)
        first, second = self.run_slot(0), self.run_slot(0)
        self.assertEqual(self.result(first), self.result(second))
        for index in range(1, 9):
            self.result(self.run_slot(index))
        self.result(self.run_slot(0))
        self.result(self.process("admit-charged-program", *args))
        summary = json.loads(self.result(self.process("verify-program", "--protocol-dir", self.destination)))
        self.assertEqual(summary["status"], "valid")
        self.assertEqual(summary["invocations_reserved"], 10)
        self.assertEqual(len(summary["receipts"]), 9)
        self.assertEqual(len((self.root / "launches").read_text().splitlines()), 9)
        self.assertEqual(self.state()["event_count"], 22)
        events = [json.loads(l) for l in (self.ledger / "process-events.jsonl").read_bytes().splitlines()]
        completed = [e for e in events if e["event"] == "completed"]
        for field in ("cpu", "wall"):
            self.assertAlmostEqual(summary[field + "_seconds_charged"], sum(
                e["charged_" + field + "_seconds"] for e in completed))
        self.result(self.process("run-program", "--protocol-dir", self.destination,
                                 "--run-id", "preflight-runner"), 3)

    def test_refusals_and_recover_admission_cache(self):
        args = self.admission()
        self.result(self.process("admit-charged-program", *args[:-1], "0" * 64), 3)
        state_file = self.ledger / "process-budget.json"
        original = state_file.read_bytes()
        corrupted = self.state()
        corrupted["ledger_head"] = "0" * 64
        state_file.write_text(json.dumps(corrupted))
        self.result(self.process("admit-charged-program", *args), 3)
        self.assertFalse(self.destination.exists())
        state_file.write_bytes(original)
        self.result(self.process("admit-charged-program", *args))
        recorded = state_file.read_bytes()
        state_file.write_bytes(original)  # interruption immediately before cache publication
        self.result(self.process("admit-charged-program", *args))
        self.assertEqual(state_file.read_bytes(), recorded)
        receipt = self.old / "runs/preflight-runner/receipt.json"
        receipt.chmod(0o600)
        receipt.write_bytes(receipt.read_bytes() + b" ")
        self.result(self.process("admit-charged-program", *args), 3)
        self.assertEqual(state_file.read_bytes(), recorded)

    def assert_damaged_admission_refuses_without_ledger_write(self, damage):
        args = self.admission()
        self.result(self.process("admit-charged-program", *args))
        program = self.destination / "program.json"
        marker = self.destination / "PROGRAM.sha256"
        program.chmod(0o600)
        marker.chmod(0o600)
        damage(program, marker)
        state_before = (self.ledger / "process-budget.json").read_bytes()
        events_before = (self.ledger / "process-events.jsonl").read_bytes()
        self.result(self.process("admit-charged-program", *args), 3)
        self.assertEqual((self.ledger / "process-budget.json").read_bytes(), state_before)
        self.assertEqual((self.ledger / "process-events.jsonl").read_bytes(), events_before)

    def test_retry_refuses_missing_program_file(self):
        self.assert_damaged_admission_refuses_without_ledger_write(
            lambda program, marker: program.unlink())

    def test_retry_refuses_changed_protocol_bytes(self):
        self.assert_damaged_admission_refuses_without_ledger_write(
            lambda program, marker: program.write_bytes(program.read_bytes() + b" "))

    def test_retry_refuses_bad_checksum_marker(self):
        self.assert_damaged_admission_refuses_without_ledger_write(
            lambda program, marker: marker.write_text("0" * 64 + "  program.json\n"))

    def test_interrupted_reservation_blocks_relaunch(self):
        self.result(self.process("admit-charged-program", *self.admission()))
        (self.root / "interrupt").touch()
        child = self.run_slot(0)
        try:
            deadline = time.monotonic() + 10
            while not (self.root / "launches").exists():
                if child.poll() is not None or time.monotonic() >= deadline:
                    self.fail("fixture failed to reach its durable reservation and child launch")
                time.sleep(0.01)
            child.send_signal(signal.SIGKILL)
        finally:
            child.kill()
            child.communicate(timeout=10)
        before = self.state()
        self.assertIsNotNone(before["pending"])
        self.assertIn("unresolved", self.result(self.run_slot(0), 3))
        self.assertEqual(self.state(), before)
        self.assertEqual((self.root / "launches").read_text().splitlines(), ["runner"])

    def test_altered_saved_evidence(self):
        study = self.root / "study"
        dest = study / "revision_02/outputs"
        shutil.copytree(policy.STUDY / "revision_02/outputs", dest)
        capture = dest / "synthetic-qualification-02/runner-work/capture-qualification.json"
        capture.write_bytes(capture.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            policy.qualification(study)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fixture-cli"]:
        import research_execution
        policy.bind_runtime = synthetic_runtime
        raise SystemExit(research_execution.main(sys.argv[2:]))
    unittest.main()
