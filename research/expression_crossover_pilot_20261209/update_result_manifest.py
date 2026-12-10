#!/usr/bin/env python3
"""Refresh the result-bundle SHA256 manifest from saved evidence files."""
import hashlib
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent / "results-r02"
MANIFEST = ROOT / "EVIDENCE.SHA256"
rows = []
for path in sorted(p for p in ROOT.rglob("*") if p.is_file() and p != MANIFEST):
    rows.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(ROOT).as_posix()}")
MANIFEST.write_text("\n".join(rows) + "\n")
print(f"{len(rows)} files; {hashlib.sha256(MANIFEST.read_bytes()).hexdigest()}")
