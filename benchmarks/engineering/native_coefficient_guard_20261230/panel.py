"""Rehydrate only training rows and incumbents. Keep decisions out of both workers."""

import gzip
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WITNESS = HERE.parent / "equation_discovery_20261221" / "equation_witness"
MANIFEST = {
    "audit": "2288dd2026efa42911e624794ad2ef14f30c2bd5b42de4501c349e030f816450",
    "confirmation": "6d6046cef5e0adacfce1aa8468db457dcab86461e601891628147d85a23a0da3",
}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def check_source(panel, folder):
    require("CONFIRM_DATA" not in os.environ, "unset CONFIRM_DATA")
    sums = (folder / "SHA256SUMS").read_bytes()
    require(hashlib.sha256(sums).hexdigest() == MANIFEST[panel], "manifest")
    for line in sums.decode().splitlines():
        sha, name = line.split("  ")
        require(hashlib.sha256((folder / name).read_bytes()).hexdigest() == sha, name)
    sys.path[:0] = [str(folder), str(WITNESS)]


def packet(folder):
    from dataset import digest, inputs, rows, text

    meta = json.loads((folder / "evidence/meta.json").read_text())
    raw = gzip.decompress((folder / "evidence/proposals.jsonl.gz").read_bytes())
    require(meta["complete"] and meta["log"] == digest(raw), "closed log")
    out = bytearray()
    ids = []
    for i, (inp, line) in enumerate(zip(inputs(), raw.splitlines(), strict=True)):
        log = json.loads(line)
        require((inp["case"], inp["sha"]) == (log["case"], log["sha"]), "input integrity")
        expr = inp["expression"] if "expression" in inp else log["expression"]
        sample = rows(i, inp["case"], "train", inp["sha"])
        if expr == ".":
            continue
        require("\n" not in expr, "single tree")
        out.extend((expr + "\n").encode())
        out.extend(text(sample))
        ids.append(inp["case"])
    return bytes(out), ids


def run(panel, folder, binary, out, mode):
    check_source(panel, folder)
    body, ids = packet(folder)
    if mode == "native":
        cmd = [binary]
        cpu, wall = 180, 300
    elif mode == "reference":
        cmd = [sys.executable, "-B", HERE / "reference.py", folder]
        cpu, wall = 300, 450
    else:
        raise ValueError(mode)

    def bound():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)

    worker = Path(cmd[0] if mode == "native" else cmd[2])
    worker_hash = hashlib.sha256(worker.read_bytes()).hexdigest()
    stage = out / panel / mode
    stage.mkdir(exist_ok=False, parents=True)
    t = time.monotonic()
    with (stage / "raw").open("xb") as stream:
        r = subprocess.run(
            cmd, input=body, preexec_fn=bound, timeout=wall, stdout=stream, check=False
        )
    elapsed = time.monotonic() - t
    use = resource.getrusage(resource.RUSAGE_CHILDREN)
    raw = (stage / "raw").read_bytes()
    records = list(map(json.loads, raw.splitlines()))
    meta = {
        "panel": panel,
        "mode": mode,
        "workers": 1,
        "exit": r.returncode,
        "cpu": use.ru_utime + use.ru_stime,
        "elapsed": elapsed,
        "maxrss_kib": use.ru_maxrss,
        "calls": len(ids),
        "inner_cpu": sum(z["cpu"] for z in records),
        "sha": hashlib.sha256(body).hexdigest(),
        "log": hashlib.sha256(raw).hexdigest(),
        "worker": worker_hash,
    }
    print(json.dumps(meta))
    (stage / "meta.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    require(
        hashlib.sha256(worker.read_bytes()).hexdigest() == worker_hash
        and len(records) == len(ids)
        and r.returncode == 0
        and 0 < meta["cpu"] <= cpu
        and elapsed <= wall,
        "incomplete",
    )
    (stage / "out.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))


if __name__ == "__main__":
    _, panel, source, binary, out, mode = sys.argv
    run(panel, Path(source).resolve(), Path(binary).resolve(), Path(out), mode)
