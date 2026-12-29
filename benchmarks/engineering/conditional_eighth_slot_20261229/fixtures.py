"""Generate known synthetic laws outside the native fitter."""

import ast
import hashlib
import math
import random

FAMILIES = (
    "triple_exp",
    "trig_times",
    "mixed_argument",
    "cos_contrast",
    "nonlinear_product",
    "square_exp",
    "exp_pair",
    "cos_difference",
    "triple_sin",
    "nested_sum",
    "biased_exp",
    "biased_product",
    "biased_trig",
    "sine_cosine_product",
    "exp_contrast",
)
START = 131900000


def schedule(test=False):
    first = 34110 if test else START
    cases = [
        (first + 100 * i + j, name, j % 2 == 0)
        for i, name in enumerate(FAMILIES)
        for j in range(1 if test else (56 if i < 6 else (8 if i < 10 else (24 if i < 13 else 20))))
    ]
    random.Random(296071).shuffle(cases)
    return cases


def seed_for(case, label):
    return int.from_bytes(hashlib.sha256(f"genetik-v1/{case}/{label}".encode()).digest()[:8], "big")


def law(case, family, grid):
    rng = random.Random(seed_for(case, "law"))
    i, j, k = rng.sample(range(3), 3)
    x, y, z = (f"x{n}" for n in (i, j, k))

    def coefficient():
        return rng.choice((0.375, 0.5, 0.625, 0.75, 0.875)) if grid else rng.uniform(0.32, 0.89)

    a, b, c, d = (coefficient() for _ in range(4))
    a *= rng.choice((-1, 1))
    d *= rng.choice((-1, 1))
    laws = (
        f"{a}*exp({b}*({x}*{y}+{z}))+{c}*cos({d}*{x})",
        f"{a}*sin({b}*{x})*cos({c}*{y})+{d}*{z}",
        f"{a}*sin({b}*{x}+{c}*{y}*{z})+{d}",
        f"{a}*cos({b}*{x}*{y}-{c}*{z})+{d}*sin({b}*{x})",
        f"{a}*sin({b}*{x}*{y})*exp({d}*{z})+{c}*cos({b}*{y})",
        f"{a}*exp({b}*{x}*{x}+{d}*{y})+{c}*{z}",
        f"{a}*exp({b}*{x}*{y})+{c}*sin({d}*{z})",
        f"{a}*cos({b}*({x}-{y}))+{c}*exp({d}*{z})",
        f"{a}*sin({b}*{x}*{y}*{z})+{c}*cos({d}*{x})",
        f"{a}*cos({b}*sin({c}*{x}*{y})+{d}*{z})",
    )
    idx = FAMILIES.index(family)
    if idx < 10:
        return laws[idx]
    if idx == 13:
        return f"{a}*sin({b}*{x}*{y})*cos({c}*{z})+{d}*cos({b}*{x})"
    if idx == 14:
        return f"{a}*exp({b}*{x}*{y}-{c}*{z}*{z})+{d}*cos({b}*{y})"
    bias = rng.choice((-1, 1)) * coefficient()
    return f"({laws[(0, 4, 1)[idx - 10]]})+{bias}"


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
    rng = random.Random(seed_for(case, split))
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
