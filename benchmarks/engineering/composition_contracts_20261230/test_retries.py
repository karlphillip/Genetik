"""Reproduce the interrupted-first-child scenario without launching any fits."""

import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import retries


class RetryTests(unittest.TestCase):
    def test_timeout_preserves_partial_record_and_runs_second(self):
        data = {i: (str(i).encode(), ["final"]) for i in retries.CASES}
        jobs = [
            subprocess.TimeoutExpired(["worker"], 1, output=b"partial", stderr=b"diag"),
            subprocess.CompletedProcess(
                ["worker"], 0, b"final\npeakrss_kib\t12\n", b""
            ),
        ]
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            out = Path(tmp) / "records"
            with (
                patch.object(retries, "load_cases", return_value=data),
                patch.object(subprocess, "run", side_effect=jobs) as calls,
            ):
                self.assertEqual(retries.main(None, "worker", out), 1)
                self.assertEqual(
                    [c.kwargs["input"] for c in calls.call_args_list],
                    [d[0] for d in data.values()],
                )
            first, second = [out / str(i) for i in retries.CASES]
            self.assertEqual(first.with_suffix(".out").read_bytes(), b"partial")
            self.assertEqual(first.with_suffix(".err").read_bytes(), b"diag")
            for path, state in ((first, "timeout"), (second, "passed")):
                record = json.loads(path.with_suffix(".json").read_text())
                self.assertEqual(record["status"], state)
            with (
                patch.object(retries, "load_cases", return_value=data),
                self.assertRaises(FileExistsError),
            ):
                retries.main(None, "worker", out)

    def test_refuse_mismatch_diagnostic_empty_and_nonzero(self):
        for rc, stdout, stderr in [
            (0, b"wrong\npeakrss_kib\t23\n", b""),
            (0, b"final\npeakrss_kib\t23\n", b"warning"),
            (0, b"", b""),
            (1, b"final\npeakrss_kib\t23\n", b""),
            (0, b"final\npeakrss_kib\t?\n", b""),
        ]:
            job = subprocess.CompletedProcess(["worker"], rc, stdout, stderr)
            with (
                tempfile.TemporaryDirectory() as tmp,
                redirect_stdout(StringIO()),
                patch.object(subprocess, "run", return_value=job),
            ):
                self.assertFalse(
                    retries.run_one("worker", b"input", ["final"], Path(tmp) / "case")
                )


if __name__ == "__main__":
    unittest.main()
