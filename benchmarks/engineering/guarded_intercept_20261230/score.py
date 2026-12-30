"""Independent split scoring of frozen N/P decisions; no selection is performed here."""

import gzip
import hashlib
import json
import math
import resource
import subprocess
import sys
import time
from pathlib import Path

from fixtures import rows

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
N_COMMIT = "b32cf3ec94bef77b3789f8ce1feb47e22462dcb8"


def show(revision, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{revision}:{path}"])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def final(raw):
    for line in raw.splitlines():
        parts = line.split("\t")
        if parts[0] == "final":
            return parts[5]
    raise ValueError("missing training final record")


def prefix(raw):
    for line in raw.splitlines():
        parts = line.split("\t")
        if parts[0] == "final":
            if len(parts) >= 11:
                return parts[10]
    eligible = []
    for index, line in enumerate(row for row in raw.splitlines() if row.startswith("trial\t")):
        if index == 8:
            break
        parts = line.split("\t")
        relative, loss = float(parts[7]), float(parts[8])
        if relative <= 1e-12 and math.isfinite(loss):
            eligible.append((loss, index, parts[12]))
    return min(eligible)[2] if eligible else "."


def call(binary, expression, splits):
    data = (expression + "\n").encode("ascii") + b"".join(
        splits[name] for name in ("train", "interpolation", "outside", "boundary")
    )
    result = subprocess.run([str(binary), "score"], input=data, capture_output=True,
                            check=True, timeout=10)
    fields = result.stdout.decode("ascii").strip().split("\t")
    if len(fields) != 6:
        raise ValueError("bad score output")
    return {"nodes": int(fields[0]), "depth": int(fields[1]),
            "mse": [None if value == "inf" else float(value) for value in fields[2:]]}


def main():
    if len(sys.argv) != 4:
        raise SystemExit("frozen training results and score output required")
    training_file, binary, output = map(Path, sys.argv[1:])
    records = [json.loads(line) for line in training_file.read_text().splitlines()]
    archived = [
        json.loads(line)
        for line in gzip.decompress(
            show(N_COMMIT, "benchmarks/engineering/full_ninth_20261229/evidence/runs.jsonl.gz")
        ).splitlines()
    ]
    targets = {int(item["case"]): item["target"] for item in archived}
    if output.exists():
        raise SystemExit("refusing to overwrite score output")
    started = time.monotonic()
    cpu_started = time.process_time() + resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    with output.open("xb") as stream:
        for item in records:
            splits = {
                name: rows(item["case"], targets[item["case"]], name)
                for name in ("train", "interpolation", "outside", "boundary")
            }
            if digest(splits["train"]) != item["train_sha256"]:
                raise SystemExit(f"scoring training digest mismatch at {item['case']}")
            arms = {}
            for arm, run in item["runs"].items():
                if run.get("returncode") != 0:
                    arms[arm] = {"status": "worker_failure"}
                    continue
                raw = run["raw"]
                arms[arm] = {}
                for variant, expression in (("final", final(raw)), ("eight_start", prefix(raw))):
                    arms[arm][variant] = (
                        {"status": "refused"} if expression == "." else
                        {"status": "scored", "expression": expression,
                         **call(binary, expression, splits)}
                    )
            stream.write(json.dumps({"case": item["case"], "group": item["group"],
                                     "sha256": {name: digest(value) for name, value in splits.items()},
                                     "scores": arms}, separators=(",", ":"), sort_keys=True,
                                    allow_nan=False).encode() + b"\n")
            stream.flush()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    meta = {"cases": len(records), "elapsed_seconds": time.monotonic() - started,
            "process_tree_cpu_seconds": time.process_time() + usage.ru_utime + usage.ru_stime - cpu_started,
            "python_children_peak_rss_kib": usage.ru_maxrss,
            "scores_sha256": digest(output.read_bytes()), "selection": "none; all expressions frozen before scoring"}
    Path(str(output) + ".meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
