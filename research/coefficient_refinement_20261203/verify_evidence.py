#!/usr/bin/env python3
"""Read-only hash and numerical verification for this synthetic diagnostic."""
import hashlib, subprocess, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
manifest=HERE/'SHA256SUMS'
for line in manifest.read_text().splitlines():
    expected,rel=line.split('  ',1)
    path=(HERE/rel).resolve()
    if HERE.resolve() not in path.parents:
        raise SystemExit(f'unsafe manifest path: {rel}')
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=expected:
        raise SystemExit(f'checksum mismatch: {rel}: {actual} != {expected}')
print('frozen evidence checksums: valid')
subprocess.run([sys.executable,str(HERE/'assess.py')],check=True)
subprocess.run([sys.executable,str(HERE/'test_assess.py')],check=True)
