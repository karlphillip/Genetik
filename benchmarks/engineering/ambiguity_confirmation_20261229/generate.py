"""Production uses 256 fixed IDs. Rehearsal has eight distinct disposable IDs."""

import json
import math
import random
import struct
import sys
from pathlib import Path

from dataset import HERE, SIZES, check, coordinates, digest, text
from polish import evaluator, parse

FAMILIES = (
    "sine_cosine",
    "sine_exp",
    "cos_contrast",
    "square_exp",
    "sine_sum_exp",
    "cos_mix_exp",
    "cos_sine_sine",
    "sine_exp_square",
)
LEVELS = (0.375, 0.5, 0.625, 0.75, 0.875)


def schedule(test):
    cases = []
    for f, name in enumerate(FAMILIES):
        for j in range(1 if test else 32):
            h = f % 3 if test else (0 if j < 16 else 1 if j < 24 else 2)
            cases.append(
                (
                    (82000 + f if test else 138900000 + f * 100 + j),
                    name,
                    ("continuous", "grid", "adjacent")[h],
                )
            )
    random.Random(29120673).shuffle(cases)
    return cases


def laws(case, name, kind):
    rng = random.Random(int(digest(f"ambiguity-c1/{case}/law".encode())[:16], 16))
    x, y, z = [f"x{i}" for i in rng.sample(range(3), 3)]

    def draw():
        return rng.uniform(0.32, 0.89) if kind == "continuous" else rng.choice(LEVELS)

    a, b, c, d, e = [draw() for _ in range(5)]
    a *= rng.choice([-1, 1])
    d *= rng.choice([-1, 1])

    def form(c):
        return (
            f"{a}*sin({b}*{x}*{y})*cos({c}*{z})+{d}*cos({b}*{y})",
            f"{a}*sin({b}*{x}*{y})*exp({c}*{z})+{d}*cos({b}*{y})",
            f"{a}*cos({b}*{x}*{y}-{c}*{z})+{d}*sin({b}*{x})",
            f"{a}*exp({b}*{x}*{x}+{c}*{y})+{d}*{z}",
            f"{a}*sin({b}*{x}+{c}*{y}*{y})+{d}*exp({e}*{z})",
            f"{a}*cos({b}*{x}-{c}*{y}*{z})+{d}*exp({e}*{z})",
            f"{a}*cos({b}*{x})*sin({c}*{y})+{d}*sin({e}*{z})",
            f"{a}*sin({b}*{x})*exp({c}*{y})+{d}*{z}*{z}",
        )[FAMILIES.index(name)]

    if kind == "adjacent":
        step = 1 if case % 2 else -1
        return form(math.nextafter(c, step * math.inf)), form(c)
    return form(c), None


def make(dest, test):
    dest.mkdir(exist_ok=False, parents=True)
    past = json.loads((HERE / "prior.json").read_text())
    out = {s: bytearray() for s in SIZES}
    inputs = []
    keys = []
    for case, name, kind in schedule(test):
        law, control = laws(case, name, kind)
        tree, p = parse(law)
        fn = evaluator(tree)
        sha = []
        for split, n in SIZES.items():
            data = [(*x, fn(x, p)) for x in coordinates(case, split)]
            check(len(data) == n and all(math.isfinite(x[3]) for x in data), "labels")
            out[split].extend(struct.pack(f"<{n}d", *(x[3] for x in data)))
            sha.append(digest(text(data)))
        check(str(case) not in past and sha[0] not in past.values(), "historical overlap")
        inputs.append({"case": case, "sha": sha[0]})
        keys.append(
            {
                "case": case,
                "name": name,
                "kind": kind,
                "sha": sha,
                "target": law,
                "grid_control": control,
                "panel": "familiar" if FAMILIES.index(name) < 4 else "transfer",
            }
        )
    check(len({x["sha"] for x in inputs}) == len(inputs), "duplicate inputs")
    for split, data in out.items():
        (dest / (split + ".f64")).write_bytes(data)
    for name, obj in [("inputs", inputs), ("keys", keys)]:
        (dest / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
        )
    print(len(inputs), digest((dest / "inputs.json").read_bytes()))


if __name__ == "__main__":
    check(sys.argv[1] in ("scheduled", "rehearsal"), "mode")
    test = sys.argv[1] == "rehearsal"
    dest = Path(sys.argv[2]) if test else HERE / "data"
    check(test == (dest.resolve() != (HERE / "data").resolve()), "destination")
    make(dest, test)
