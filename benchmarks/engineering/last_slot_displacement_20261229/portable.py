"""Replay the panel with byte-identical synthetic rows across math libraries.

The fixed fitter reads only its stdin. The driver asks for assessment splits
only after it has closed the complete training log. The saved targets contain
no fitted coefficients, candidate strings, ranks or decisions.
"""

import gzip
import json
import struct
import sys
from functools import lru_cache
from pathlib import Path

import fixtures
import run

ROOT = run.HERE / "evidence"
SIZES = {"train": 128, "interpolation": 256, "outside": 256, "boundary": 27}
CASES = fixtures.schedule()
INDEX = {case: n for n, (case, *_) in enumerate(CASES)}


def pack(dest):
    dest.mkdir(exist_ok=False)
    manifest = [
        json.loads(s) for s in gzip.decompress((ROOT / "scores.jsonl.gz").read_bytes()).splitlines()
    ]
    for idx, (split, count) in enumerate(SIZES.items()):
        blob = bytearray()
        for (case, name, grid), record in zip(CASES, manifest, strict=True):
            original = fixtures.rows(case, fixtures.law(case, name, grid), split)
            run.check(
                record["case"] == case and record["sha"][idx] == run.digest(original),
                "host differs from original",
            )
            blob += struct.pack(
                f"<{count}d", *(float(row.split()[-1]) for row in original.splitlines())
            )
        (dest / (split + ".f64")).write_bytes(blob)


@lru_cache(maxsize=4)
def labels(split):
    data = (ROOT / "targets" / (split + ".f64")).read_bytes()
    run.check(len(data) == len(CASES) * SIZES[split] * 8, "target count")
    return data


def fixed(case, target, split):
    # Uniform input samples are reconstructed using the original Python
    # generator. Only the transcendental targets may depend on libm.
    lines = fixtures.rows(case, target, split).splitlines()
    n = SIZES[split]
    values = struct.unpack_from(f"<{n}d", labels(split), INDEX[case] * n * 8)
    return b"".join(
        line.rsplit(b" ", 1)[0] + b" " + repr(y).encode() + b"\n"
        for line, y in zip(lines, values, strict=True)
    )


def main():
    mode, *args = sys.argv[1:]
    if mode == "pack":
        pack(Path(args[0]))
    elif mode == "run":
        run.rows = fixed
        run.execute(Path(args[0]).resolve(), Path(args[1]), False)
    elif mode == "audit":
        import analyze

        analyze.rows = fixed
        analyze.analyze(Path(args[0]), Path(args[1]))
    elif mode == "crosscheck":
        import crosscheck

        crosscheck.rows = fixed
        crosscheck.crosscheck(Path(args[0]), Path(args[1]))
    else:
        raise ValueError(mode)


if __name__ == "__main__":
    main()
