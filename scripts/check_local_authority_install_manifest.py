#!/usr/bin/env python3
"""Verify every pinned file in the local authority installation capsule."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


EXPECTED = {
    "scripts/local_research_authority.py",
    "scripts/local_research_authority_service.py",
    "scripts/bounded_process.py",
    "scripts/research_execution.py",
    "scripts/scientific_pipeline_preflight.py",
    "scripts/missed_law_continuation.py",
    "scripts/research_pipeline.py",
    "scripts/check_local_research_authority.py",
    "scripts/qualify_installed_local_research_authority.py",
    "scripts/submit_local_research_invocation.py",
    "scripts/systemd/genetik-research-authority.socket",
    "scripts/systemd/genetik-research-authority.service",
    "docs/LOCAL_RESEARCH_AUTHORITY.md",
    "scripts/install_local_research_authority.sh",
    "scripts/uninstall_local_research_authority.sh",
}


def verify(root: Path) -> list[str]:
    manifest = root / "scripts/local_authority_install_manifest.sha256"
    errors: list[str] = []
    rows: dict[str, str] = {}
    try:
        for line_number, line in enumerate(manifest.read_text().splitlines(), 1):
            fields = line.split()
            if len(fields) != 2 or len(fields[0]) != 64:
                errors.append(f"manifest line {line_number} is malformed")
                continue
            digest, relative = fields
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts or relative in rows:
                errors.append(f"manifest line {line_number} has an unsafe or duplicate path")
                continue
            rows[relative] = digest
    except OSError as error:
        return [f"cannot read installation manifest: {error}"]
    if set(rows) != EXPECTED:
        errors.append("manifest entries differ from the complete expected installation file set")
    for relative, expected in rows.items():
        path = root / relative
        try:
            if path.is_symlink() or not path.is_file():
                errors.append(f"{relative}: not a regular non-symlink file")
                continue
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != expected:
                errors.append(f"{relative}: SHA-256 mismatch (expected {expected}, got {actual})")
        except OSError as error:
            errors.append(f"{relative}: cannot read file: {error}")
    return errors


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
    errors = verify(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("local authority installation manifest verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
