"""Regression tests for bounded execution inside an inherited finite limit."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NestedBoundedProcessTests(unittest.TestCase):
    def run_in_wrapper(self, *, cpu_hard: int, max_cpu: float = 5,
                       supervisor_cpu: int = 3, address_hard: int = 512 * 1024 * 1024,
                       file_hard: int = 1024 * 1024, requested_file_bytes: int = 1024 * 1024,
                       payload_bytes: int = 262144) -> dict:
        wrapper = f'''\
import json, os, resource, sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (min(1, {cpu_hard}), {cpu_hard}))
resource.setrlimit(resource.RLIMIT_AS, ({address_hard}, {address_hard}))
resource.setrlimit(resource.RLIMIT_FSIZE, ({file_hard}, {file_hard}))
sys.path.insert(0, {str(ROOT / "scripts")!r})
from bounded_process import run_bounded_process
payload = b"z" * {payload_bytes}
limits = {{"max_cpu_seconds": {max_cpu!r}, "max_wall_seconds": 4,
          "supervisor_cpu_seconds": {supervisor_cpu},
          "max_address_space_bytes": 512 * 1024 * 1024,
          "max_stdin_bytes": 1024 * 1024, "max_output_bytes": 4096,
          "max_file_bytes": {requested_file_bytes}}}
command = [sys.executable, "-c", "import hashlib,sys; d=sys.stdin.buffer.read(); print(len(d),hashlib.sha256(d).hexdigest())"]
result = run_bounded_process(command, payload,
    {{"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C", "PYTHONHASHSEED":"0"}},
    Path({str(ROOT)!r}), limits)
result["stdout"] = result["stdout"].decode("ascii", "replace")
result["stderr"] = result["stderr"].decode("ascii", "replace")
print(json.dumps(result, sort_keys=True))
'''
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        process = subprocess.run([sys.executable, "-c", wrapper], cwd=ROOT, env=env,
                                 text=True, capture_output=True, timeout=12, check=False)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def test_direct_bounded_process_still_completes(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from bounded_process import run_bounded_process
        payload = b"direct-input"
        limits = {"max_cpu_seconds": 2, "max_wall_seconds": 3,
                  "supervisor_cpu_seconds": 3,
                  "max_address_space_bytes": 512 * 1024 * 1024,
                  "max_stdin_bytes": 1024, "max_output_bytes": 1024,
                  "max_file_bytes": 1024 * 1024}
        result = run_bounded_process(
            [sys.executable, "-c", "import sys; d=sys.stdin.buffer.read(); print(d.decode())"],
            payload, {"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C"}, ROOT, limits)
        self.assertEqual(result["status"], "completed", result.get("harness_diagnostic"))
        self.assertTrue(result["stdin_delivery_complete"])
        self.assertEqual(result["stdout"], b"direct-input\n")
        self.assertTrue(result["process_group_rss_available"])
        self.assertEqual(result["target_launch_status"], "confirmed_launched")

    def test_direct_target_launch_applies_single_cpu_affinity(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from bounded_process import run_bounded_process
        cpu = min(os.sched_getaffinity(0))
        limits = {"max_cpu_seconds": 2, "max_wall_seconds": 3,
                  "supervisor_cpu_seconds": 3,
                  "max_address_space_bytes": 512 * 1024 * 1024,
                  "max_stdin_bytes": 1024, "max_output_bytes": 1024,
                  "max_file_bytes": 1024 * 1024}
        result = run_bounded_process(
            [sys.executable, "-c", "import os; print(','.join(map(str, sorted(os.sched_getaffinity(0)))))"],
            b"", {"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C"}, ROOT, limits,
            cpu_affinity=cpu)
        self.assertEqual(result["status"], "completed", result.get("harness_diagnostic"))
        self.assertEqual(result["stdout"].decode().strip(), str(cpu))
        self.assertEqual(result["target_launch_status"], "confirmed_launched")

    def test_invalid_assigned_cpu_is_confirmed_prelaunch_refusal(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from bounded_process import run_bounded_process
        cpu = max(os.sched_getaffinity(0)) + 10000
        limits = {"max_cpu_seconds": 2, "max_wall_seconds": 3,
                  "supervisor_cpu_seconds": 3,
                  "max_address_space_bytes": 512 * 1024 * 1024,
                  "max_stdin_bytes": 1024, "max_output_bytes": 1024,
                  "max_file_bytes": 1024 * 1024}
        result = run_bounded_process(
            [sys.executable, "-c", "raise SystemExit('must not launch')"], b"",
            {"PATH":"/usr/bin:/bin", "LANG":"C", "LC_ALL":"C"}, ROOT, limits,
            cpu_affinity=cpu)
        self.assertEqual(result["status"], "harness_error")
        self.assertIn("outside the inherited CPU affinity", result["harness_diagnostic"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")

    def test_nested_finite_cpu_hard_limit_completes_and_delivers_all_stdin(self):
        payload_bytes = 262144
        result = self.run_in_wrapper(cpu_hard=20, payload_bytes=payload_bytes)
        self.assertEqual(result["status"], "completed", result.get("harness_diagnostic"))
        self.assertEqual(result["returncode"], 0)
        self.assertTrue(result["stdin_delivery_complete"])
        self.assertEqual(result["stdin_bytes_sent"], payload_bytes)
        self.assertIn(f"{payload_bytes} {hashlib.sha256(b'z' * payload_bytes).hexdigest()}", result["stdout"])
        self.assertTrue(result["process_group_rss_available"])
        self.assertGreaterEqual(result["cpu_seconds"], result["target_cpu_seconds"])
        self.assertGreaterEqual(result["total_invocation_wall_seconds"], result["target_wall_seconds"])
        self.assertEqual(result["target_launch_status"], "confirmed_launched")

    def test_incompatible_supervisor_cpu_hard_limit_refuses_before_launch(self):
        result = self.run_in_wrapper(cpu_hard=2, supervisor_cpu=3)
        self.assertEqual(result["status"], "harness_error")
        self.assertIn("supervisor RLIMIT_CPU request 3 seconds exceeds inherited hard limit 2", result["harness_diagnostic"])
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["stdin_bytes_sent"], 0)
        self.assertFalse(result["stdin_delivery_complete"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")

    def test_incompatible_target_cpu_hard_limit_refuses_before_launch(self):
        result = self.run_in_wrapper(cpu_hard=4, max_cpu=5)
        self.assertEqual(result["status"], "harness_error")
        self.assertIn("requested target RLIMIT_CPU 5 exceeds inherited hard limit 4", result["harness_diagnostic"])
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")
        self.assertEqual(result["stdin_bytes_sent"], 0)

    def test_incompatible_address_space_limit_refuses_before_launch(self):
        result = self.run_in_wrapper(cpu_hard=20, address_hard=256 * 1024 * 1024)
        self.assertEqual(result["status"], "harness_error")
        self.assertIn("requested target RLIMIT_AS 536870912 exceeds inherited hard limit 268435456", result["harness_diagnostic"])
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")

    def test_incompatible_file_size_limit_refuses_before_launch(self):
        result = self.run_in_wrapper(cpu_hard=20, file_hard=4096, requested_file_bytes=1024 * 1024, payload_bytes=0)
        self.assertEqual(result["status"], "harness_error")
        self.assertIn("requested target RLIMIT_FSIZE 1048576 exceeds inherited hard limit 4096", result["harness_diagnostic"])
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")

    def test_popen_failure_is_recorded_with_unknown_launch_status(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from bounded_process import run_bounded_process
        result = run_bounded_process(
            [str(ROOT / "missing-disposable-target")], b"",
            {"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C"}, ROOT,
            {"max_cpu_seconds":2,"max_wall_seconds":3,"supervisor_cpu_seconds":3,
             "max_address_space_bytes":512*1024*1024,"max_stdin_bytes":1024,
             "max_output_bytes":1024,"max_file_bytes":1024*1024})
        self.assertEqual(result["status"], "launch_error")
        self.assertIsNone(result["returncode"])
        self.assertEqual(result["target_launch_status"], "confirmed_not_launched")

    def test_interrupted_popen_startup_keeps_launch_status_unknown(self):
        wrapper = f'''\
import json,sys
sys.path.insert(0,{str(ROOT / "scripts")!r})
from unittest import mock
import bounded_process
with mock.patch.object(bounded_process.subprocess,"Popen",side_effect=KeyboardInterrupt("startup interrupted")):
 result=bounded_process._run_bounded_process_locked(
  [sys.executable,"-c","pass"],b"",{{"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C"}},
  {str(ROOT)!r},{{"max_cpu_seconds":2,"max_wall_seconds":3,"supervisor_cpu_seconds":3,
   "max_address_space_bytes":512*1024*1024,"max_stdin_bytes":1024,"max_output_bytes":1024,
   "max_file_bytes":1024*1024}})
print(json.dumps({{k:v for k,v in result.items() if not isinstance(v,bytes)}}))
'''
        process = subprocess.run([sys.executable, "-c", wrapper], cwd=ROOT, text=True,
                                 capture_output=True, timeout=5, check=False)
        self.assertEqual(process.returncode, 0, process.stderr)
        result = json.loads(process.stdout)
        self.assertEqual(result["status"], "harness_error")
        self.assertEqual(result["target_launch_status"], "unknown")


if __name__ == "__main__":
    unittest.main()
