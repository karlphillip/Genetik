"""Generate known synthetic laws outside the native fitter."""

import ast
import hashlib
import json
import math
import random
from pathlib import Path

FAMILIES = ("exp_sum", "offset_exp_sum", "product", "offset_product")
FIRST = 132900000
CONTROL = FIRST + 10000
LIMIT = 2500
QUOTA = 32


def stratum(case):
    return "rank_six" if FIRST <= case < CONTROL else "unfiltered"


def make_panel(selected):
    panel = []
    for case in list(selected) + list(range(CONTROL, CONTROL + 64, 2)):
        start = 2 if case >= CONTROL + 32 else 0
        panel.extend((case + i, FAMILIES[start + i], True) for i in range(2))
    random.Random(211209).shuffle(panel)
    return panel


def schedule(test=False):
    if test:
        return [(n, FAMILIES[2 * ((n // 2) % 2) + n % 2], True) for n in range(64000, 64012)]
    chosen = json.loads(Path(__file__).with_name("selection.json").read_text())["selected"]
    if (
        chosen != sorted(set(chosen))
        or len(chosen) > QUOTA
        or any(c % 2 or not FIRST <= c < FIRST + 2 * LIMIT for c in chosen)
    ):
        raise ValueError("invalid rank selection")
    return make_panel(chosen)


def seed_for(case, label):
    return int.from_bytes(hashlib.sha256(f"genetik-v1/{case}/{label}".encode()).digest()[:8], "big")


def law(case, family, grid):
    if family not in FAMILIES or not grid or family.startswith("offset_") != bool(case % 2):
        raise ValueError("law")
    parent = case - case % 2
    rng = random.Random(seed_for(parent, "law"))
    x, y, z = (f"x{n}" for n in rng.sample(range(3), 3))

    def coefficient():
        return rng.choice((0.375, 0.5, 0.625, 0.75, 0.875))

    a, b, c, d = (coefficient() for _ in range(4))
    a *= rng.choice((-1, 1))
    d *= rng.choice((-1, 1))
    bias = rng.choice((-1, 1)) * coefficient()
    if stratum(case) == "rank_six":
        b = rng.choice((0.375, 0.5))
    base = (
        f"{a}*exp({b}*({x}*{y}+{z}))+{c}*cos({d}*{x})"
        if family.endswith("exp_sum")
        else f"{a}*sin({b}*{x}*{y})*exp({d}*{z})+{c}*cos({b}*{y})"
    )
    return f"({base})+{bias}" if case % 2 else base


def function(text):
    """Interpret a closed set of scalar expressions without executing source."""

    def read(t):
        if isinstance(t, ast.Constant) and type(t.value) in (float, int):
            return lambda x: float(t.value)
        if isinstance(t, ast.Name) and t.id in ("x0", "x1", "x2"):
            idx = int(t.id[-1])
            return lambda x: x[idx]
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub):
            f = read(t.operand)
            return lambda x: -f(x)
        if isinstance(t, ast.BinOp):
            left, right = read(t.left), read(t.right)
            if isinstance(t.op, ast.Mult):
                return lambda x: left(x) * right(x)
            if isinstance(t.op, ast.Add):
                return lambda x: left(x) + right(x)
            if isinstance(t.op, ast.Sub):
                return lambda x: left(x) - right(x)
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and len(t.args) == 1
            and not t.keywords
        ):
            f = {"exp": math.exp, "cos": math.cos, "sin": math.sin}[t.func.id]
            argument = read(t.args[0])
            return lambda x: f(argument(x))
        raise ValueError("unsupported target")

    return read(ast.parse(text, mode="eval").body)


def rows(case, target, split):
    rng = random.Random(seed_for(case - case % 2, split))
    fn = function(target)
    count = {"train": 128, "interpolation": 256, "outside": 256, "boundary": 27}[split]
    radius = 1.4 if split == "outside" else 0.9
    data = []
    while len(data) < count:
        if split == "boundary":
            x = [(-0.9, 0.0, 0.9)[len(data) // 3**k % 3] for k in range(3)]
        else:
            x = [rng.uniform(-radius, radius) for _ in range(3)]
        if split == "outside" and max(map(abs, x)) <= 0.9:
            continue
        data.append(" ".join(map(repr, (*x, fn(x)))) + "\n")
    return "".join(data).encode("ascii")
