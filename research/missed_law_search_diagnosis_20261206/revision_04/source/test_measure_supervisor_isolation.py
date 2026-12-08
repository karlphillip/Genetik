"""Disposable regression for per-invocation bounded-supervisor output accounting."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("measure_supervisor", HERE / "measure_supervisor.py")
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)


class SupervisorOutputIsolationTests(unittest.TestCase):
    def test_failed_second_invocation_cannot_credit_first_invocation_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            first = measure.new_invocation_dir(output_root, "first")
            (first / "candidate-output.json").write_text("[]\n")
            capture = first / "capture"
            capture.mkdir()
            (capture / "trace.jsonl").write_text('{"sequence":0}\n')
            (capture / "snapshots.jsonl").write_text('{"generation":0}\n')
            first_result = measure.invocation_outputs(first)
            self.assertTrue(first_result["candidate_output_exists"])
            self.assertEqual(first_result["trace_rows"], 1)
            self.assertEqual(first_result["snapshot_rows"], 1)

            # This represents the next process failing before it creates any
            # candidate, trace, or snapshot files. It must own a distinct dir.
            second = measure.new_invocation_dir(output_root, "second")
            self.assertNotEqual(first, second)
            second_result = measure.invocation_outputs(second)
            self.assertFalse(second_result["candidate_output_exists"])
            self.assertEqual(second_result["trace_rows"], 0)
            self.assertEqual(second_result["snapshot_rows"], 0)
            self.assertEqual(measure.invocation_outputs(first), first_result)

    def test_output_root_must_be_outside_archived_study(self):
        with self.assertRaisesRegex(ValueError, "outside archived evidence"):
            measure.require_external_output_root(measure.STUDY / "revision_04/outputs")


if __name__ == "__main__":
    unittest.main()
