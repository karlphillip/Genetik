#!/usr/bin/env python3
"""Disposable negative tests for the published Stage B evidence verifier."""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
VERIFIER = HERE / "verify_evidence.py"
CAPSULE = HERE / "evidence"
SPEC = importlib.util.spec_from_file_location("stageb_public_verifier", VERIFIER)
assert SPEC is not None and SPEC.loader is not None
VERIFIER_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER_MODULE)


class CapsuleVerificationTests(unittest.TestCase):
    def run_verifier(self, capsule: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-B", str(VERIFIER), "--capsule", str(capsule)],
                              text=True, capture_output=True, check=False)

    def copy_capsule(self, root: Path) -> Path:
        target = root / "capsule"
        shutil.copytree(CAPSULE, target)
        shutil.copytree(HERE / "source", root / "source")
        return target

    def temporary_directory(self, prefix: str):
        return tempfile.TemporaryDirectory(prefix=prefix,
                                           dir=os.environ.get("GENETIK_TEST_TMPDIR"))

    def test_authentic_capsule_passes(self) -> None:
        with self.temporary_directory("stageb-authentic-copy-") as temp:
            capsule = self.copy_capsule(Path(temp))
            result = self.run_verifier(capsule)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout[-2000:])

    def test_modified_original_receipt_digest_fails(self) -> None:
        with self.temporary_directory("stageb-receipt-tamper-") as temp:
            capsule = self.copy_capsule(Path(temp))
            path = capsule / "provenance.json"
            provenance = json.loads(path.read_text())
            provenance["runs"][0]["receipt_sha256"] = "0" * 64
            path.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
            result = self.run_verifier(capsule)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("provenance manifest digest", result.stderr)
            VERIFIER_MODULE.PINNED_PROVENANCE_SHA256 = hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaisesRegex(SystemExit, "provenance receipt digest differs"):
                VERIFIER_MODULE.verify_capsule(capsule)

    def test_modified_profile_executable_and_rehashed_output_fail(self) -> None:
        with self.temporary_directory("stageb-executable-tamper-") as temp:
            capsule = self.copy_capsule(Path(temp))
            rid = "throughput-o2-7101"
            out_path = capsule / "runs" / rid / "stdout.json.gz"
            with gzip.open(out_path, "rt", encoding="utf-8") as stream:
                output = json.load(stream)
            output["profile_executable_sha256"] = "0" * 64
            with out_path.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as packed:
                packed.write((json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n").encode())
            provenance_path = capsule / "provenance.json"
            provenance = json.loads(provenance_path.read_text())
            item = next(row for row in provenance["runs"] if row["run_id"] == rid)
            item["published_stdout_sha256"] = hashlib.sha256(out_path.read_bytes()).hexdigest()
            provenance_path.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
            result = self.run_verifier(capsule)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("provenance manifest digest", result.stderr)
            VERIFIER_MODULE.PINNED_PROVENANCE_SHA256 = hashlib.sha256(provenance_path.read_bytes()).hexdigest()
            with self.assertRaisesRegex(SystemExit, "profile executable differs from frozen build record"):
                VERIFIER_MODULE.verify_capsule(capsule)


if __name__ == "__main__":
    unittest.main()
