"""Regenerate archived coordinates and check the hash of each split."""

import hashlib
import json
import os
import random
import struct
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CONFIRM_DATA", HERE / "data"))
SIZES = {"train": 128, "interpolation": 256, "outside": 256, "boundary": 27}


def check(ok, what):
    if not ok:
        raise ValueError(what)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def inputs():
    rows = json.loads((DATA / "inputs.json").read_text())
    check(
        len(rows)
        == len({r["case"] for r in rows})
        == len({r["sha"] for r in rows})
        == (256 if DATA.resolve() == (HERE / "data").resolve() else 8),
        "input count",
    )
    return rows


@lru_cache(maxsize=4)
def bits(split):
    data = (DATA / (split + ".f64")).read_bytes()
    check(len(data) == len(inputs()) * SIZES[split] * 8, "labels")
    return data


def coordinates(case, split):
    n = SIZES[split]
    rng = random.Random(
        int.from_bytes(hashlib.sha256(f"genetik-v1/{case}/{split}".encode()).digest()[:8], "big")
    )
    radius = 1.4 if split == "outside" else 0.9
    points = []
    while len(points) < n:
        if split == "boundary":
            x = [(-0.9, 0.0, 0.9)[len(points) // 3**k % 3] for k in range(3)]
        else:
            x = [rng.uniform(-radius, radius) for _ in range(3)]
        if split == "outside" and max(map(abs, x)) <= 0.9:
            continue
        points.append(tuple(x))
    return points


def rows(i, case, split, expected):
    n = SIZES[split]
    labels = struct.unpack_from(f"<{n}d", bits(split), 8 * i * n)
    points = [(*x, y) for x, y in zip(coordinates(case, split), labels, strict=True)]
    check(digest(text(points)) == expected, (case, split, "input hash"))
    return points


def text(points):
    return "".join(" ".join(map(repr, r)) + "\n" for r in points).encode()
