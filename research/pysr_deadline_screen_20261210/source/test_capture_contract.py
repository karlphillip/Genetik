#!/usr/bin/env python3
"""Synthetic qualification for durable deadline-bound HOF snapshots."""
import json
from pathlib import Path
import tempfile
import time
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_support import DurableHofCapture, sha256


HEADER = b"Complexity,Loss,Equation\n"
VALID = HEADER + b'1,0.0,"x0"\n2,1.0,"x0 + x1"\n'
PARTIAL = HEADER + b'1,0.0,"x0\n'


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "pysr" / "run" / "hall_of_fame.csv"
        self.dest = self.root / "capture"
        self.source.parent.mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def make_capture(self, deadline_seconds=5):
        started = time.monotonic_ns()
        return DurableHofCapture(self.source, self.dest, "frozen-run", started,
                                 deadline_seconds=deadline_seconds,
                                 settle_seconds=0.01)

    def stable_capture(self, cap):
        now = time.monotonic_ns()
        self.assertFalse(cap.capture_once(now_ns=now))
        time.sleep(0.02)
        return cap.capture_once(now_ns=time.monotonic_ns())

    def test_complete_pre_cutoff_hof_qualifies_and_binds_hash_and_run(self):
        self.source.write_bytes(VALID)
        cap = self.make_capture()
        self.assertTrue(self.stable_capture(cap))
        record = json.loads((self.dest / "latest.json").read_text())
        self.assertEqual(record["run_id"], "frozen-run")
        self.assertEqual(record["sha256"], sha256(VALID))
        self.assertTrue(record["deadline_eligible"])
        self.assertLessEqual(record["durable_recorded_monotonic_ns"], record["supervisor_deadline_monotonic_ns"])
        self.assertEqual(record["candidate_count"], 2)

    def test_partial_csv_is_excluded(self):
        self.source.write_bytes(PARTIAL)
        cap = self.make_capture()
        self.assertFalse(self.stable_capture(cap))
        self.assertFalse((self.dest / "latest.json").exists())

    def test_complete_artifact_after_cutoff_is_excluded(self):
        self.source.write_bytes(VALID)
        cap = self.make_capture(deadline_seconds=0.001)
        self.assertFalse(cap.capture_once(now_ns=cap.deadline_ns + 1))
        self.assertFalse((self.dest / "latest.json").exists())

    def test_earlier_valid_capture_survives_later_interrupted_write(self):
        self.source.write_bytes(VALID)
        cap = self.make_capture()
        self.assertTrue(self.stable_capture(cap))
        first = json.loads((self.dest / "latest.json").read_text())
        first_bytes = (self.dest / first["artifact"]).read_bytes()
        self.source.write_bytes(PARTIAL)
        self.assertFalse(self.stable_capture(cap))
        latest = json.loads((self.dest / "latest.json").read_text())
        self.assertEqual(latest, first)
        self.assertEqual((self.dest / first["artifact"]).read_bytes(), first_bytes)
        self.assertEqual(sha256(first_bytes), first["sha256"])


if __name__ == "__main__":
    unittest.main()
