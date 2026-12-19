"""CLI-level qualification gates must fail closed on missing or misbound exports."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline_stage
from test_pipeline_qualification import write


class QualificationCliFailClosed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.train = self.root / "train.json"
        self.assess = self.root / "assess.json"
        write(self.train, {"rows": [{"inputs": [0.0], "expected": 0.0},
                                    {"inputs": [1.0], "expected": 0.0}]})
        write(self.assess, {"rows": [{"inputs": [0.5], "expected": 0.0}]})
        self.manifest = {"preflight_id": "cli-contract", "qualification": True,
            "expected_run_count": 1,
            "controls": [{"id": "ctrl", "training": {"id": "train", "path": str(self.train),
                         "sha256": pipeline_stage.sha(self.train)},
                         "assessment": {"id": "assessment", "path": str(self.assess),
                         "sha256": pipeline_stage.sha(self.assess)}}],
            "runs": [{"run_id": "ctrl-A-seed-9", "control_id": "ctrl", "method": "A",
                      "task": "ctrl", "task_family": "recent", "configuration": "A",
                      "seed": 9, "training_artifact": "train",
                      "assessment_artifact": "assessment"}]}
        self.manifest_path = write(self.root / "manifest.json", self.manifest)
        self.candidate_path = self.root / "candidate.json"
        self.output = self.root / "output.json"
        self._cli("runner", "--manifest", self.manifest_path, "--output", self.candidate_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _cli(self, stage, *args, succeeds=True):
        command = [sys.executable, str(HERE / "pipeline_stage.py"), stage,
                   "--manifest", str(self.manifest_path), *map(str, args)]
        result = subprocess.run(command, text=True, capture_output=True)
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def _verify(self, candidates, succeeds=False):
        path = write(self.root / "candidates.json", candidates)
        return self._cli("verifier", "--candidate-output", path, "--output", self.output,
                         succeeds=succeeds)

    def test_valid_cli_qualification_passes_and_missing_candidate_fails(self):
        candidates = json.loads(self.candidate_path.read_text())
        self._verify(candidates, succeeds=True)
        self._verify([], succeeds=False)

    def test_timed_out_candidate_without_expression_fails_qualification(self):
        candidates = json.loads(self.candidate_path.read_text())
        candidates[0]["expression"] = None
        candidates[0]["dispatch_status"] = "timed_out"
        self._verify(candidates)

    def test_wrong_protocol_seed_and_configuration_fail_through_cli(self):
        for field, value in (("seed", 10), ("configuration", "B"), ("config", "B")):
            candidates = json.loads(self.candidate_path.read_text())
            candidates[0][field] = value
            with self.subTest(field=field):
                self._verify(candidates)

    def test_unexpected_candidate_identity_fails_through_cli(self):
        candidates = json.loads(self.candidate_path.read_text())
        extra = dict(candidates[0], run_id="unexpected-run")
        candidates.append(extra)
        self._verify(candidates)

    def test_assessment_hash_mismatch_fails_cli_scoring_as_integrity_error(self):
        candidates = json.loads(self.candidate_path.read_text())
        receipts = self.root / "receipts.json"
        pipeline_stage.verifier(type("Args", (), {"output": str(self.output),
            "candidate_output": [str(self.candidate_path)]})(), self.manifest)
        write(receipts, json.loads(self.output.read_text()))
        broken = json.loads(self.manifest_path.read_text())
        broken["controls"][0]["assessment"]["sha256"] = "0" * 64
        self.manifest_path = write(self.root / "broken-manifest.json", broken)
        bundle = write(self.root / "bundle.json", {"controls": broken["controls"]})
        self._cli("scorer", "--candidate-output", self.candidate_path,
                  "--verified-receipts", receipts, "--assessment-bundle", bundle,
                  "--output", self.root / "scores.json", succeeds=False)


if __name__ == "__main__":
    unittest.main()
