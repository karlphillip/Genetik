#!/usr/bin/env python3
"""Refresh the top-level result evidence manifest, excluding Python caches."""
import hashlib
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = HERE / "RESULTS.EVIDENCE.SHA256"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


rows = []
for path in sorted(p for p in HERE.rglob("*") if p.is_file()):
    if path == MANIFEST or "__pycache__" in path.parts or path.suffix == ".pyc":
        continue
    rows.append(f"{sha(path)}  {path.relative_to(HERE).as_posix()}")
MANIFEST.write_text("\n".join(rows) + "\n")
print(f"{len(rows)} files; {sha(MANIFEST)}")
