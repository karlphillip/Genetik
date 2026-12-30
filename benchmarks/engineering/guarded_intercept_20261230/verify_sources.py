"""Verify every archive input against its pinned Git object and SHA-256."""

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def main():
    manifest = json.loads((HERE / "inputs.json").read_text())
    for label, item in manifest["files"].items():
        source = manifest["sources"][item["source"]]
        object_id = f"{source['rev']}:{source['dir']}/{item['path']}"
        data = subprocess.check_output(["git", "-C", str(REPO), "show", object_id])
        observed = hashlib.sha256(data).hexdigest()
        if observed != item["sha256"]:
            raise SystemExit(f"pinned input digest mismatch: {label}: {observed}")
        print(f"{label}\t{observed}")
    print(f"verified {len(manifest['files'])} pinned input objects")


if __name__ == "__main__":
    main()
