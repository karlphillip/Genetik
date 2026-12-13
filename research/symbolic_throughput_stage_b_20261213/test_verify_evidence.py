#!/usr/bin/env python3
"""Read-only regression tests for the published Stage B evidence verifier."""
from __future__ import annotations

import copy
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
VERIFIER = HERE / "verify_evidence.py"
CAPSULE = HERE / "evidence"
SPEC = importlib.util.spec_from_file_location("stageb_public_verifier", VERIFIER)
assert SPEC is not None and SPEC.loader is not None
VERIFIER_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER_MODULE)


class CapsuleVerificationTests(unittest.TestCase):
    def test_authentic_capsule_passes(self) -> None:
        self.assertEqual(VERIFIER_MODULE.verify_capsule(CAPSULE)["status"], "public_capsule_pass")

    def test_receipt_digest_corruption_is_rejected_by_summary_binding(self) -> None:
        provenance = json.loads((CAPSULE / "provenance.json").read_text())
        item = copy.deepcopy(provenance["runs"][0])
        receipt = json.loads((CAPSULE / "runs" / item["run_id"] / "receipt-summary.json").read_text())
        item["receipt_sha256"] = "0" * 64
        with self.assertRaisesRegex(SystemExit, "provenance receipt digest differs from receipt summary"):
            VERIFIER_MODULE.verify_receipt_summary_binding(item, receipt, item["run_id"])

    def test_changed_profile_binary_is_rejected_after_output_rehash(self) -> None:
        rid = "throughput-o2-7101"
        with gzip.open(CAPSULE / "runs" / rid / "stdout.json.gz", "rt", encoding="utf-8") as stream:
            output = json.load(stream)
        output["profile_executable_sha256"] = "0" * 64
        repacked = gzip.compress((json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n").encode(),
                                 mtime=0)
        provenance = json.loads((CAPSULE / "provenance.json").read_text())
        item = copy.deepcopy(next(row for row in provenance["runs"] if row["run_id"] == rid))
        item["published_stdout_sha256"] = hashlib.sha256(repacked).hexdigest()
        self.assertNotEqual(item["published_stdout_sha256"],
                            next(row for row in provenance["runs"] if row["run_id"] == rid)["published_stdout_sha256"])
        build_path = CAPSULE / "runs" / "build-stageb-correction-20261213" / "stdout.json.gz"
        with gzip.open(build_path, "rt", encoding="utf-8") as stream:
            binaries = json.load(stream)["build"]["binaries"]
        receipt = json.loads((CAPSULE / "runs" / rid / "receipt-summary.json").read_text())
        with self.assertRaisesRegex(SystemExit, "profile executable differs from frozen build record"):
            VERIFIER_MODULE.verify_profile_binary_binding(rid, output, binaries,
                                                          receipt["runtime_file_sha256"])


if __name__ == "__main__":
    unittest.main()
