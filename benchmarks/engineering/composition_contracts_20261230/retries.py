"""Replay only the two successful S retry fixtures. No assessment or search."""

import gzip
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

CASES = (141900100, 141900201)
CPU_SECONDS = 900
WALL_SECONDS = 1200


def load_cases(source):
    sys.path.insert(0, str(source))
    import fixtures

    found = {}
    with gzip.open(source / "records.jsonl.gz", "rt") as inp:
        for record in map(json.loads, inp):
            case = record["case"]
            if case not in CASES or (record["build"], record["policy"]) != (
                "candidate",
                "S",
            ):
                continue
            lines = record["stdout"].splitlines()
            if (
                case in found
                or not lines[-1].startswith("peakrss_kib\t")
                or not lines[-2].startswith("final\t")
                or lines[-2].endswith("\t.")
                or not lines[-3].startswith("profile\t")
                or not lines[-4].startswith("start\t2\t")
                or int(lines[-2].split("\t")[4]) != len(lines) - 4
            ):
                raise ValueError(
                    f"expected a unique successful profile winner for {case}"
                )
            law = fixtures.law(case, record["family"], record["grid"])
            data = fixtures.rows(case, law, "train")
            if hashlib.sha256(data).hexdigest() != record["training_sha256"]:
                raise ValueError(f"training input changed on {case}")
            found[case] = data, lines[:-1]
    if set(found) != set(CASES):
        raise ValueError("incomplete fixture set")
    return found


def child_limit():
    _, hard = resource.getrlimit(resource.RLIMIT_CPU)
    cap = CPU_SECONDS if hard == resource.RLIM_INFINITY else min(CPU_SECONDS, hard)
    resource.setrlimit(resource.RLIMIT_CPU, (cap, cap))


def run_one(binary, data, expected, path):
    before = os.times()
    start = time.monotonic()
    try:
        job = subprocess.run(
            [binary, "S"],
            input=data,
            check=False,
            capture_output=True,
            timeout=WALL_SECONDS,
            preexec_fn=child_limit,
        )
        raw, err, code = job.stdout, job.stderr, job.returncode
        lines = raw.decode("utf-8", "replace").splitlines()
        match = (
            lines[:-1] == expected
            and lines[-1].startswith("peakrss_kib\t")
            and lines[-1].split("\t", 1)[1].isdigit()
        )
        status = "passed" if code == 0 and not err and match else "failed"
    except subprocess.TimeoutExpired as exc:
        raw, err, code, status = exc.stdout or b"", exc.stderr or b"", None, "timeout"
    except OSError as exc:
        raw, err, code, status = b"", str(exc).encode(), None, "launch_error"
    after = os.times()
    record = {
        "status": status,
        "returncode": code,
        "elapsed": time.monotonic() - start,
        "cpu": after.children_user
        - before.children_user
        + after.children_system
        - before.children_system,
        "training_sha256": hashlib.sha256(data).hexdigest(),
    }
    path.with_suffix(".out").write_bytes(raw)
    path.with_suffix(".err").write_bytes(err)
    path.with_suffix(".json").write_text(json.dumps(record, sort_keys=True) + "\n")
    print(path.name, record, flush=True)
    return status == "passed"


def main(source, binary, out):
    cases = load_cases(source)
    out.mkdir()
    outcomes = [run_one(binary, *cases[i], out / str(i)) for i in CASES]
    return int(not all(outcomes))


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:])))
