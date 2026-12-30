"""Prepare immutable training-only byte inputs from the pinned archived laws."""

import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from fixtures import rows

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
N_COMMIT = "b32cf3ec94bef77b3789f8ce1feb47e22462dcb8"


def show(revision, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{revision}:{path}"])


def main():
    if len(sys.argv) != 2:
        raise SystemExit("output training directory required")
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    schedule = json.loads((HERE / "schedule.json").read_text())
    archived = [
        json.loads(line)
        for line in gzip.decompress(
            show(N_COMMIT, "benchmarks/engineering/full_ninth_20261229/evidence/runs.jsonl.gz")
        ).splitlines()
    ]
    by_case = {int(item["case"]): item for item in archived}
    manifest = []
    for item in schedule["training_only_schedule"]:
        reference = by_case[item["case"]]
        data = rows(item["case"], reference["target"], "train")
        digest = hashlib.sha256(data).hexdigest()
        if digest != item["train_sha256"]:
            raise SystemExit(f"training fixture digest mismatch at {item['case']}")
        path = output / f"{item['case']}.txt"
        path.write_bytes(data)
        manifest.append({"case": item["case"], "path": path.name, "sha256": digest})
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"cases": len(manifest), "training_dir": str(output)}, sort_keys=True))


if __name__ == "__main__":
    main()
