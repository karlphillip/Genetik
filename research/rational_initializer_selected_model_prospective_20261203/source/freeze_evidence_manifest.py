#!/usr/bin/env python3
"""Explicit maintenance command: write the additive evidence SHA manifest."""
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'results/EVIDENCE-SHA256SUMS'
paths=[]
for top in ('closure','frozen','inputs','plan','rehearsal','results','source'):
    for path in (ROOT/top).rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts and path != MANIFEST:
            paths.append(path)
for name in ('README.md','BUILD-RECIPE.md'):
    path=ROOT/name
    if path.is_file(): paths.append(path)
lines=[]
for path in sorted(set(paths)):
    lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(ROOT).as_posix()}")
MANIFEST.write_text('\n'.join(lines)+'\n')
print(f'wrote {MANIFEST.relative_to(ROOT)} with {len(lines)} entries')
