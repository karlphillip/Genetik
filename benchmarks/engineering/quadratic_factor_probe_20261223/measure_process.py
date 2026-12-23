#!/usr/bin/env python3
"""Run one local command and record child CPU, wall time and peak RSS."""
import json
import resource
import subprocess
import sys
import time

args = sys.argv[1:]
output_path = None
if len(args) >= 2 and args[0] == "--stdout":
    output_path, args = args[1], args[2:]
if not args:
    raise SystemExit("usage: python3 measure_process.py [--stdout FILE] COMMAND [ARG ...]")
before = resource.getrusage(resource.RUSAGE_CHILDREN)
start = time.monotonic()
completed = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
elapsed = time.monotonic() - start
after = resource.getrusage(resource.RUSAGE_CHILDREN)
if output_path:
    with open(output_path, "w", encoding="utf-8") as output:
        output.write(completed.stdout)
else:
    sys.stdout.write(completed.stdout)
sys.stderr.write(completed.stderr)
print(json.dumps({
    "exit_code": completed.returncode,
    "process_cpu_seconds": (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime),
    "elapsed_seconds": elapsed,
    "peak_rss_kib": after.ru_maxrss,
}, sort_keys=True))
raise SystemExit(completed.returncode)
