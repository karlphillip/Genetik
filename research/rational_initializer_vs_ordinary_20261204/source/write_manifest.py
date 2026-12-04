#!/usr/bin/env python3
"""Explicit maintenance command for the additive study evidence manifest."""
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'EVIDENCE-SHA256SUMS'
rows=[]
for path in sorted(ROOT.rglob('*')):
    if not path.is_file() or path==MANIFEST or '__pycache__' in path.parts or path.suffix=='.pyc': continue
    rows.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(ROOT).as_posix()}")
MANIFEST.write_text('\n'.join(rows)+'\n')
print(f'wrote {len(rows)} additive checksums')
