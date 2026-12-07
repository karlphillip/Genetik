#!/usr/bin/env python3
"""Restore the qualified adapter from its immutable reviewed Git blob."""
import argparse
import hashlib
from pathlib import Path
import subprocess

COMMIT = "eed30b677f707a24e75127323fa462a1693bbbe7"
REPO_PATH = "research/missed_law_search_diagnosis_20261206/revision_02/binaries/search_adapter"
EXPECTED = "66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path, help="ignored output path outside the source tree")
    args = parser.parse_args()
    destination = args.destination.resolve()
    if destination.exists():
        parser.error(f"refusing to overwrite existing file: {destination}")
    raw = subprocess.run(
        ["git", "show", f"{COMMIT}:{REPO_PATH}"],
        check=True, stdout=subprocess.PIPE,
    ).stdout
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED:
        parser.error(f"restored bytes have SHA-256 {digest}, expected {EXPECTED}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(raw)
    destination.chmod(0o755)
    print(f"{destination}  {digest}")


if __name__ == "__main__":
    main()
