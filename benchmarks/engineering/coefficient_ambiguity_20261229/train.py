"""Run one isolated training child per returned incumbent. Never load the target law or assessment."""

import json
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

import mpmath

from dataset import HERE, check, digest, inputs, rows


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime + time.process_time()


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)


def run(out):
    start = time.monotonic()
    out.mkdir(exist_ok=False, parents=True)
    meta = {
        "complete": False,
        "arch": platform.machine(),
        "python": platform.python_version(),
        "mpmath": mpmath.__version__,
        "sources": {
            n: digest((HERE / n).read_bytes())
            for n in (
                "PLAN.md",
                "train.py",
                "dataset.py",
                "polish.py",
                "native.cpp",
                "build.sh",
                "guard.py",
                "data/ninth-train.f64",
                "data/transfer-train.f64",
                "data/inputs.json",
            )
        },
    }
    try:
        cases = inputs()
        with (out / "proposals.jsonl").open("x") as f:
            for index, row in enumerate(cases):
                check(cpu() < 580 and time.monotonic() - start < 875, "guard")
                points = rows(index, row["case"], "train", row["sha"])
                record = {"case": row["case"], "sha": row["sha"]}
                expression = row["expression"]
                if expression != ".":
                    then = cpu()
                    proc = subprocess.run(
                        [sys.executable, "-B", str(HERE / "guard.py")],
                        input=json.dumps(
                            {"expression": expression, "rows": points}, allow_nan=False
                        ).encode(),
                        timeout=15,
                        preexec_fn=limits,
                        capture_output=True,
                        check=False,
                    )
                    record["cpu"] = cpu() - then
                    check(
                        proc.returncode == 0,
                        (row["case"], proc.returncode, proc.stderr.decode()[-800:]),
                    )
                    record.update(json.loads(proc.stdout))
                f.write(
                    json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":"))
                    + "\n"
                )
                f.flush()
                if (index + 1) % 32 == 0:
                    print("processed", index + 1, flush=True)
        meta["log"] = digest((out / "proposals.jsonl").read_bytes())
        meta["complete"] = True
    finally:
        meta.update(
            cpu=cpu(),
            elapsed=time.monotonic() - start,
            largest_child_rss_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        )
        (out / "meta.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
        print(meta["cpu"], meta["elapsed"], meta["largest_child_rss_KiB"])
    check(meta["cpu"] <= 600 and meta["elapsed"] <= 900, "runner budget")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
