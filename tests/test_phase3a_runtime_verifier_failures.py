"""CLI-level regressions for structured Phase 3A verifier failure dispositions."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "benchmarks/engineering/phase3a_execution_infrastructure_recovery_20270101/runtime/stage_pipeline.py"


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class Phase3AVerifierFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.training = self.root / "training.txt"
        self.training.write_bytes(b"1 2\n0 0\n1 1\n")
        self.rescorer = self.root / "rescore.py"
        self.rescorer.write_text("""#!/usr/bin/env python3
import json,sys
raw=sys.stdin.buffer.read().decode().splitlines()
rows=[list(map(float,row.split())) for row in raw[1:]]
print(json.dumps({"valid":True,"round_trip":True,"grammar_valid":True,
 "expression":"x0","nodes":1,"depth":1,"predictions":[r[0] for r in rows],
 "mse":0.0,"disposition":"valid"}))
""")
        self.rescorer.chmod(0o755)
        self.manifest = self.root / "manifest.json"
        self.candidates = self.root / "candidates.json"
        self.verified = self.root / "verified.json"
        self.run = {"run_id":"run-one", "control_id":"control-1", "method":"pair", "seed":9,
                    "training_path":str(self.training), "training_sha256":digest(self.training.read_bytes())}
        self.manifest.write_text(json.dumps({"protocol_id":"fixture-v1", "runs":[self.run]}))

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, status="completed", returncode=0, input_complete=True,
               stdout=None,
               parse_error=None, binding="verified"):
        if stdout is None:
            stdout = json.dumps({"run_id":"run-one", "control_id":"control-1", "method":"pair", "seed":9,
                "expression":"x0", "predictions":[0.0,1.0], "candidate_returned":True,
                "training_sha256":self.run["training_sha256"]}, separators=(",", ":")).encode()
        try:
            parsed = json.loads(stdout)
            row = dict(parsed) if isinstance(parsed, dict) else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            row = {}
        row.update({"run_id":"run-one", "control_id":"control-1", "method":"pair", "seed":9,
               "training_sha256":self.run["training_sha256"],
               "runner_disposition":{"status":status,"returncode":returncode,
                   "stdin_delivery_complete":input_complete},
               "stdout_base64":base64.b64encode(stdout).decode("ascii"),
               "stdout_sha256":digest(stdout), "stderr_base64":"",
               "stderr_sha256":digest(b""), "export_parse_error":parse_error,
               "binding_status":binding})
        self.candidates.write_text(json.dumps([row]))
        result = subprocess.run([sys.executable, str(STAGE), "--stage", "verifier",
            "--manifest", str(self.manifest), "--candidate-outputs", str(self.candidates),
            "--verified-output", str(self.verified), "--rescorer", str(self.rescorer)],
            cwd=ROOT, text=True, capture_output=True, timeout=5, check=False)
        return result

    def test_completed_valid_export_still_passes_common_rescore(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "verified")
        self.assertEqual(records[0]["common_training_mse"], 0.0)

    def test_supervisor_failure_is_structured_before_empty_stdout_json_parse(self):
        result = self.invoke(status="harness_error", returncode=None,
                            input_complete=False, stdout=b"", parse_error="missing_output",
                            binding="not_parseable")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "execution_failed")
        self.assertEqual(records[0]["runner_disposition"]["status"], "harness_error")

    def test_incomplete_stdin_is_structured_before_empty_stdout_json_parse(self):
        result = self.invoke(status="harness_error", returncode=None,
                            input_complete=False, stdout=b"", parse_error="missing_output",
                            binding="not_parseable")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "execution_failed")
        self.assertIs(records[0]["runner_disposition"]["stdin_delivery_complete"], False)

    def test_missing_export_with_completed_wrapper_is_structured(self):
        result = self.invoke(stdout=b"", parse_error="missing_output", binding="not_parseable")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "malformed_or_missing_export")
        self.assertEqual(records[0]["export_parse_error"], "missing_output")

    def test_malformed_json_is_structured(self):
        result = self.invoke(stdout=b"{invalid", parse_error="malformed_json", binding="not_parseable")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "malformed_or_missing_export")
        self.assertEqual(records[0]["export_parse_error"], "malformed_json")

    def test_valid_native_refusal_remains_a_completed_non_candidate_outcome(self):
        refusal = json.dumps({"run_id":"run-one", "control_id":"control-1", "method":"pair", "seed":9,
            "training_sha256":self.run["training_sha256"], "candidate_returned":False,
            "native_status":"unsupported"}, separators=(",", ":")).encode()
        result = self.invoke(stdout=refusal, parse_error=None, binding="verified")
        self.assertEqual(result.returncode, 0, result.stderr)
        records = json.loads(self.verified.read_text())
        self.assertEqual(records[0]["status"], "verified_no_candidate")
        self.assertEqual(records[0]["native_status"], "unsupported")

    def test_stdout_digest_mismatch_remains_fatal_evidence_integrity_error(self):
        self.invoke()
        row = json.loads(self.candidates.read_text())
        row[0]["stdout_sha256"] = "0" * 64
        self.candidates.write_text(json.dumps(row))
        result = subprocess.run([sys.executable, str(STAGE), "--stage", "verifier",
            "--manifest", str(self.manifest), "--candidate-outputs", str(self.candidates),
            "--verified-output", str(self.verified), "--rescorer", str(self.rescorer)],
            cwd=ROOT, text=True, capture_output=True, timeout=5, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("raw stdout digest differs", result.stderr)


if __name__ == "__main__":
    unittest.main()
