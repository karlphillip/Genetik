#!/usr/bin/env python3
"""Explicit maintenance command for the additive study evidence manifest."""
import argparse, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--write',action='store_true');args=parser.parse_args()
manifest=ROOT/'EVIDENCE-SHA256SUMS'
paths=sorted(p for p in ROOT.rglob('*') if p.is_file() and p!=manifest and '.git' not in p.parts and '__pycache__' not in p.parts)
text=''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n' for p in paths)
if not args.write:
    raise SystemExit('manifest generation is maintenance-only; pass --write explicitly')
manifest.write_text(text)
print(f'wrote {len(paths)} additive checksums')
