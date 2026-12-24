"""Read existing records only. No generator, fit, or search is invoked."""
import ast
import csv
import hashlib
import math
import statistics
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

root = Path(sys.argv[1]) / "results"
methods = ("F", "F_factor", "Q")
keys = {(i, m) for i in range(240) for m in methods}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(name, side=False):
    with (root / (name + ".tsv")).open(newline="", encoding="utf-8") as src:
        rows = list(csv.DictReader(src, delimiter="\t"))
    grid = {(int(r["case"]), r["method"]): r for r in rows}
    require(len(rows) == len(grid) and set(grid) == keys, f"bad grid {name}")
    for i, method in keys:
        row = grid[i, method]
        if side:
            ref = confirmation[i, method]
            require(row["seed"] == ref["dataset_seed"] and row["family"] == ref["family"]
                    and row["dimensions"] == ref["dimensions"]
                    and int(row["candidate_present"]) == bool(ref["candidate_expression"]), name)
        else:
            require(identity(row) == identity(grid[i, "F"]), f"arm mismatch {i}")
    return grid


def identity(row):
    # A recorded case identity, not a hash of the unretained observation vectors.
    return tuple(row[k] for k in ("dataset_seed", "dimensions", "train_rows", "family", "target_expression"))


def polynomial(text, dims):
    # Independent exact expansion for the positive set's literals, + and *.
    # A monomial key is the sorted tuple of its variable indices.
    def visit(n):
        if isinstance(n, ast.Constant) and type(n.value) in (float, int):
            return {(): Fraction(n.value)}
        if isinstance(n, ast.Name) and n.id.startswith("x"):
            i = int(n.id[1:])
            require(0 <= i < dims, "variable range")
            return {(i,): Fraction(1)}
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return {p: -c for p, c in visit(n.operand).items()}
        if isinstance(n, ast.BinOp):
            left, right = visit(n.left), visit(n.right)
            if isinstance(n.op, ast.Add):
                result = Counter(left)
                result.update(right)
                return result
            if isinstance(n.op, ast.Mult):
                result = Counter()
                for p, a in left.items():
                    for q, b in right.items():
                        result[tuple(sorted(p + q))] += a * b
                return result
        raise ValueError(text)
    return {p: c for p, c in visit(ast.parse(text, mode="eval").body).items() if c}


for line in (root / "SHA256SUMS").read_text().splitlines():
    digest, filename = line.split()
    require(hashlib.sha256((root / Path(filename).name).read_bytes()).hexdigest() == digest, filename)

pilot = read("development-pilot")
confirmation = read("confirmation-qualification")
disjoint = read("disjoint-extrapolation", side=True)
anchors = read("identity-challenges", side=True)
for stage in ("pre-timing", "pre-detail"):
    earlier = read("confirmation-qualification-" + stage)
    require(all(identity(earlier[k]) == identity(confirmation[k]) and
                earlier[k]["candidate_expression"] == confirmation[k]["candidate_expression"]
                for k in keys), stage)
print("Both earlier confirmation files match all 720 case/method identities and candidate strings.")

p, c = [{identity(grid[i, "F"]) for i in range(240)} for grid in (pilot, confirmation)]
ps, cs = [{r[0] for r in phase} for phase in (p, c)]
print("Pilot / confirmation / overlap / union (identity)", len(p), len(c), len(p & c), len(p | c))
print("Pilot / confirmation / overlap / union (seed)", len(ps), len(cs), len(ps & cs), len(ps | cs))
mask = (1 << 64) - 1
changes = Counter()
for i in range(240):
    r = confirmation[i, "F"]
    require((identity(r) in p) == (i >= 160), f"unexpected overlap {i}")
    if i < 160:
        require(r["dataset_seed"] not in ps, "repeated positive seed")
        require(int(r["dataset_seed"]) == (0x7F3A5C91 + i * 0x9e3779b97f4a7c15) & mask, "positive seed")
        continue
    require(int(r["dataset_seed"]) == (0xC0FFEE129 + i * 0x94d049bb133111eb) & mask, "challenge seed")
    for method in methods:
        x, y = pilot[i, method], confirmation[i, method]
        require(identity(x) == identity(y), f"challenge identity {i}")
        for field in ("candidate_expression", "work_units", "train_mse", "interpolation_mse",
                      "extrapolation_mse", "max_normalized_mse"):
            require(x[field] == y[field], (i, method, field))
        if x["status"] != y["status"]:
            changes[x["status"], y["status"]] += 1
print("All 240 challenge method records match on expression, work and stored error fields.")
print("Changed labels", sorted(changes.items()))

for method in methods:
    degrees, identities, challenges = Counter(), Counter(), Counter()
    direct, combined = [], []
    for i in range(240):
        r, e, a = (x[i, method] for x in (confirmation, disjoint, anchors))
        require(int(r["work_units"]) <= 100_000_000 and
                int(r["estimated_workspace_bytes"]) <= 64 * 1024**2, "recorded budget")
        if i >= 160:
            if r["candidate_expression"]:
                challenges[r["family"]] += 1
            continue
        require(r["status"] == "success" and e["invalid_predictions"] == a["invalid"] == "0",
                "invalid result")
        require(all(0 <= float(value) <= 1e-12 for value in (r["max_normalized_mse"], e["normalized_mse"])),
                "joint error")
        require(r["candidate_expression"] == confirmation[i, "F"]["candidate_expression"], "method mismatch")
        t, y = (polynomial(r[k], int(r["dimensions"])) for k in ("target_expression", "candidate_expression"))
        require(t.keys() == y.keys(), "support")
        degree = max(map(len, t))
        degrees[degree] += 1
        identities[degree] += int(t == y)
        direct.append(float(r["fit_cpu_seconds"]) + float(r["public_score_cpu_seconds"]))
        combined.append(float(r["fit_plus_score_cpu_seconds"]))
    print(method, "exact by degree", [(k, identities[k], degrees[k]) for k in sorted(degrees)])
    print(method, "challenge acceptances", sum(challenges.values()), sorted(challenges.items()))
    print(method, "fit + public score median / max ms", *(round(z * 1000, 6) for z in
                                                        (statistics.median(direct), max(direct))))
    print(method, "including assessment and overhead median / max ms",
          *(round(z * 1000, 6) for z in (statistics.median(combined), max(combined))))
