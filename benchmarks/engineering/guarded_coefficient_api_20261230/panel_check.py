"""One panel per process. Execute only the incumbents, then compare API observations."""

import argparse
import csv
import gzip
import json
import os
import resource
import subprocess
import sys
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path

REASONS = {
    "keep": "alreadyMatched",
    "miss": "noMatch",
    "ambiguous": "ambiguous",
    "matched": "refined",
    "veto": "neighborCollision",
}
SIZES = {"audit": (513, 363, 301, 10), "confirmation": (256, 247, 162, 3)}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def validate_trace(case, row, expected):
    def mode(name):
        m = expected[name]
        return [m[key] for key in ("candidates", "checks", "rows", "iterations")] + [
            len(m["hits"])
        ]

    name = expected["G"][1]
    core = [REASONS[name], expected["G"][0]]
    core.extend(
        expected[k]
        for k in ("exact", "layouts", "pruned", "validation", "checks", "trials")
    )
    core.extend(
        [
            len(expected["collisions"]),
            mode("ind"),
            mode("tied"),
            128,
            27 if expected["validation"] else 0,
        ]
    )
    count = (
        core[11] + core[12] + core[5] + core[6] + sum(s[1] + s[2] for s in core[9:11])
    )
    core.extend([count, int(name == "matched")])
    require(row == core, f"case {case}: {row} vs {core}")


def validate_metadata(meta, ids, mode):
    require(mode in ("release", "sanitize") and meta["mode"] == mode, "mode")
    sanitized = mode == "sanitize"
    width = 16 if sanitized else len(ids)
    require(
        0 < meta["cpu"] <= (900 if sanitized else 180)
        and 0 < meta["elapsed"] <= (1200 if sanitized else 300)
        and meta["maxrss_kib"] > 0
        and len(bytes.fromhex(meta["binary"])) == 32,
        "resource record",
    )
    for start, chunk in zip(range(0, len(ids), width), meta["chunks"], strict=True):
        require(
            (chunk["first"], chunk["calls"])
            == (ids[start], len(ids[start : start + width]))
            and 0 < chunk["elapsed"] <= (180 if sanitized else 300),
            "chunk coverage",
        )


def compare(args, body, ids, reference):
    from audit import worker

    expected, _ = worker(reference, "native", body, ids)
    raw = gzip.decompress((args.output / "records.jsonl.gz").read_bytes())
    meta = json.loads((args.output / "meta.json").read_bytes())
    require(
        meta["input"] == digest(body)
        and meta["output"] == digest(raw)
        and meta["panel"] == args.panel,
        "hashes",
    )
    mode = args.mode if args.mode != "verify" else args.output.parent.name
    validate_metadata(meta, ids, mode)
    if args.binary:
        require(digest(args.binary.read_bytes()) == meta["binary"], "worker digest")
    decoded = [json.loads(line) for line in raw.splitlines()]
    with (reference / "cases.csv").open() as stream:
        cases = list(csv.DictReader(stream))
    eligible = [r for r in cases if r["G"] != "refused"]
    require(
        [int(r["case"]) for r in eligible] == ids and len(set(ids)) == len(ids),
        "schedule",
    )
    counts = Counter()
    for case, (saved_id, row), audit in zip(ids, decoded, eligible, strict=True):
        require(case == saved_id, "id")
        validate_trace(case, row, expected[case])
        require(audit["G"] == expected[case]["G"][1], "status")
        counts[row[0]] += 1
    n = sum(int(r["G_proof"]) for r in eligible)
    require(
        (len(cases), len(ids), n, counts["neighborCollision"]) == SIZES[args.panel],
        "panel totals",
    )
    return {
        "panel": args.panel,
        "observed": len(ids),
        "upstream_refusals": len(cases) - len(ids),
        "decisions": dict(counts),
        "reference_proofs": n,
        "max_rows": max(r[-2] for _, r in decoded),
        "rows": sum(r[-2] for _, r in decoded),
        "record_sha256": digest(raw),
    }


def execute(args, body, ids):
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    sanitized = args.mode == "sanitize"
    binary = args.binary.resolve(strict=True)
    binary_digest = digest(binary.read_bytes())
    lines = body.splitlines(keepends=True)
    require(len(lines) == 129 * len(ids), "packet length")
    width = 16 if sanitized else len(ids)

    def bound():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
        if not sanitized:
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)

    chunks = []
    results = []
    start = time.monotonic()
    for i in range(0, len(ids), width):
        part = body if not sanitized else b"".join(lines[129 * i : 129 * (i + width)])
        before = time.monotonic()
        left = (1200 if sanitized else 300) - (before - start)
        used = resource.getrusage(resource.RUSAGE_CHILDREN)
        remaining = (900 if sanitized else 180) - used.ru_utime - used.ru_stime
        cpu_limit = min(180, int(remaining))
        require(cpu_limit > 0 and left > 0, "panel budget")
        outfile = output / f"chunk-{i:03}.tmp"
        with outfile.open("xb") as fp:
            subprocess.run(
                [binary],
                input=part,
                check=True,
                stdout=fp,
                timeout=min(left, 180 if sanitized else 300),
                preexec_fn=bound,
            )
        lines_out = outfile.read_bytes().splitlines()
        chunks.append(
            {
                "first": ids[i],
                "calls": len(lines_out),
                "elapsed": time.monotonic() - before,
            }
        )
        results.extend(
            [case, json.loads(line)]
            for case, line in zip(ids[i : i + width], lines_out, strict=True)
        )
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    raw = b"".join(
        json.dumps(item, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        for item in results
    )
    info = {
        "binary": binary_digest,
        "mode": args.mode,
        "panel": args.panel,
        "cpu": usage.ru_utime + usage.ru_stime,
        "elapsed": time.monotonic() - start,
        "maxrss_kib": usage.ru_maxrss,
        "input": digest(body),
        "output": digest(raw),
        "chunks": chunks,
    }
    (output / "records.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    (output / "meta.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    for temp in output.glob("chunk-*.tmp"):
        temp.unlink()
    print(
        {
            k: v
            for k, v in info.items()
            if k not in ("chunks", "binary", "output", "input")
        }
    )
    require(
        info["cpu"] <= (900 if sanitized else 180)
        and info["elapsed"] <= (1200 if sanitized else 300),
        "budget",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("panel", choices=SIZES)
    parser.add_argument("ref", type=Path)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=("release", "sanitize", "verify"))
    parser.add_argument("binary", nargs="?", type=Path)
    args = parser.parse_args()
    require("CONFIRM_DATA" not in os.environ, "unset CONFIRM_DATA")
    sys.path.insert(0, str(args.ref.resolve()))
    import panel

    panel.check_source(args.panel, args.fixtures / args.panel)
    body, ids = panel.packet(args.fixtures / args.panel)
    if args.mode != "verify":
        execute(args, body, ids)
    summary = compare(args, body, ids, args.ref / "evidence" / args.panel)
    text = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    if args.mode == "verify":
        require((args.output / "summary.json").read_text() == text, "summary")
    else:
        (args.output / "summary.json").write_text(text)
    print(summary)


if __name__ == "__main__":
    main()
