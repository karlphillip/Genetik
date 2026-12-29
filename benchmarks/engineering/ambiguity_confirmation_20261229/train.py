"""Sequential unprivileged, bounded training. The scorer opens assessment files later."""

import json
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

import mpmath

from dataset import DATA, HERE, check, digest, inputs, rows, text

BASE = "7f9e845780d1c9442822dccf1d1a2b0dedd38aab"
SOURCES = [
    "PLAN.md",
    "generate.py",
    "prior.json",
    "train.py",
    "guard.py",
    "polish.py",
    "dataset.py",
    "build.sh",
    "screen.cpp",
    "native.cpp",
    "algebra.py",
    "bindings.py",
]


def binding():
    result = {name: digest((HERE / name).read_bytes()) for name in SOURCES}
    for name in ["train.f64", "inputs.json"]:
        result["data/" + name] = digest((DATA / name).read_bytes())
    return result


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime + time.process_time()


def invoke(args, raw, limit, wall):
    def cap():
        resource.setrlimit(resource.RLIMIT_CPU, (limit, limit))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)

    start, t = cpu(), time.monotonic()
    p = subprocess.run(
        args, input=raw, preexec_fn=cap, timeout=wall, capture_output=True, check=False
    )
    rec = {"cpu": cpu() - start, "elapsed": time.monotonic() - t}
    check(p.returncode == 0, (args[0], p.returncode, p.stderr.decode()[-1500:]))
    check(0 < rec["cpu"] <= limit and 0 < rec["elapsed"] <= wall, "process ceiling")
    return rec, p.stdout


def run(binary, out):
    born = time.monotonic()
    out.mkdir(exist_ok=False, parents=True)
    records = inputs()
    meta = {
        "complete": False,
        "base": BASE,
        "arch": platform.machine(),
        "mpmath": mpmath.__version__,
        "python": platform.python_version(),
        "source": binding(),
        "n": len(records),
        "binary_sha": digest(binary.read_bytes()),
    }
    try:
        with (out / "proposals.jsonl").open("x") as stream:
            for i, item in enumerate(records):
                check(cpu() < 575 and time.monotonic() - born < 850, "stop margin")
                points = rows(i, item["case"], "train", item["sha"])
                raw = text(points)
                record = {**item, "runs": {}}
                try:
                    if i == 0:
                        meta["library_cost"], lib = invoke([binary, "L", "0"], raw, 3, 10)
                        (out / "library.tsv").write_bytes(lib)
                        meta["library_hash"] = digest(lib)
                    for arm in ["B", "N"]:
                        r, stdout = invoke([binary, arm, "0"], raw, 3, 10)
                        r["raw"] = stdout.decode()
                        record["runs"][arm] = r
                        fields = r["raw"].splitlines()[-1].split("\t")
                        if arm == "B" and fields[1] != "residual":
                            check(fields[1] == "accepted", "unexpected refusal")
                            break
                    s = fields[-2 if arm == "B" else -3]
                    record.update(source=arm, expression=s)
                    if s != ".":
                        cost, body = invoke(
                            [sys.executable, "-B", str(HERE / "guard.py")],
                            json.dumps({"expression": s, "rows": points}, allow_nan=False).encode(),
                            8,
                            15,
                        )
                        record["worker"] = cost
                        record.update(json.loads(body))
                    check(
                        sum(k["cpu"] for k in record["runs"].values())
                        + record.get("worker", {}).get("cpu", 0)
                        <= 10,
                        "case CPU",
                    )
                except BaseException as e:
                    record["failure"] = str(e)
                    raise
                finally:
                    stream.write(
                        json.dumps(record, allow_nan=False, sort_keys=True, separators=(",", ":"))
                        + "\n"
                    )
                    stream.flush()
                if (i + 1) % 16 == 0:
                    print("closed", i + 1, flush=True)
        meta["log"] = digest((out / "proposals.jsonl").read_bytes())
        check(cpu() <= 600 and time.monotonic() - born <= 900, "training limits")
        meta["complete"] = True
    finally:
        meta.update(
            cpu=cpu(),
            elapsed=time.monotonic() - born,
            largest_child_rss_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        )
        (out / "meta.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
        print(meta["cpu"], meta["elapsed"], meta["largest_child_rss_KiB"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
