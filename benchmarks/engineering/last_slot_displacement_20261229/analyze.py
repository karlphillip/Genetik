"""Replay decisions, check identities, and locate the first loss of compatible support."""

import ast
import csv
import gzip
import json
import math
import random
import sys
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from statistics import median

from bindings import Library, check_source
from fixtures import FAMILIES, law, rows, schedule, seed_for, stratum
from run import BASE, HERE, check, digest, encoded, final, result

sys.path.insert(0, str(HERE.parent / "equation_discovery_20261221" / "equation_witness"))
import witness


# A polynomial is a sorted tuple of (commutative monomial, rational coefficient).
# Each function call is an atom tagged by its argument's canonical polynomial.
# The grammar has only total real operators. Never simplify log or sqrt here.
def clean(p):
    return tuple(sorted((k, v) for k, v in p.items() if v))


def neg(p):
    return tuple((k, -v) for k, v in p)


def poly(t):
    if isinstance(t, ast.Constant) and type(t.value) in (float, int):
        return clean({(): Fraction(float(t.value))})
    if isinstance(t, ast.Name) and t.id in ("x0", "x1", "x2"):
        return ((((t.id, ()),), Fraction(1)),)
    if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub):
        return neg(poly(t.operand))
    if isinstance(t, ast.BinOp):
        a, b = poly(t.left), poly(t.right)
        if isinstance(t.op, (ast.Add, ast.Sub)):
            out = Counter(dict(a))
            out.update(dict(b if isinstance(t.op, ast.Add) else neg(b)))
            return clean(out)
        if isinstance(t.op, ast.Mult):
            out = Counter()
            for u, cu in a:
                for v, cv in b:
                    out[tuple(sorted(u + v))] += cu * cv
            return clean(out)
    if (
        isinstance(t, ast.Call)
        and isinstance(t.func, ast.Name)
        and t.func.id in ("sin", "cos", "exp")
        and len(t.args) == 1
        and not t.keywords
    ):
        a = poly(t.args[0])
        op = t.func.id
        flip = op in ("sin", "cos") and neg(a) < a
        arg = neg(a) if flip else a
        sign = -1 if flip and op == "sin" else 1
        return ((((op, arg),), Fraction(sign)),)
    raise ValueError("unsupported canonical operator")


@lru_cache(maxsize=8192)
def canonical(text):
    return poly(ast.parse(text, mode="eval").body)


def support(p):
    return tuple(
        sorted(tuple(sorted((op, support(arg)) for op, arg in term)) for term, _ in p if term)
    )


@lru_cache(maxsize=8192)
def identity(a, b):
    try:
        return canonical(a) == canonical(b)
    except ValueError:
        return False


@lru_cache(maxsize=8192)
def shape(text):
    try:
        return support(canonical(text))
    except ValueError:
        return ()


def decode(library):
    terms = {"main": [], "side": []}
    expressions = {"main": [], "side": []}
    for line in library.splitlines():
        key, expr = line.split("\t")
        terms[key].append(shape(expr))
        expressions[key].append(expr)
    check(list(map(len, terms.values())) == [1152, 45], "basis dimensions")
    main, side = terms.values()
    return Library(expressions, [tuple(sorted(a + b)) for a in main for b in [*side, ()]])


def exact_p(w, l):
    n = w + l
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(w, l) + 1)) / 2**n)


def pair(panel, a, b, metric="proof"):
    changes = [c[a][metric] - c[b][metric] for c in panel]
    w, l = changes.count(1), changes.count(-1)
    return {"wins": w, "losses": l, "ties": changes.count(0), "net": w - l, "p": exact_p(w, l)}


def adjust(tests):
    prev = 0
    for i, k in enumerate(sorted(tests, key=lambda x: tests[x]["p"])):
        prev = max(prev, min(1.0, tests[k]["p"] * (len(tests) - i)))
        tests[k]["holm"] = prev


def audit_run(run, truth, code, arm, target):
    check(0 < run["cpu"] <= 3 and 0 < run["elapsed"] <= 10, "limits")
    fields = result(run)
    if arm == "B":
        check(
            fields[0] == "base" and fields[1] in ("accepted", "residual"), "unexpected base status"
        )
        check((final(run) != ".") == (fields[1] == "accepted"), "B decision")
        check(
            int(fields[2]) <= 599352 and int(fields[3]) <= 12 and int(fields[4]) <= 1536,
            "base work",
        )
        return {"losses": int(fields[4]), "before": fields[5], "pool": None}
    parts = [s.split("\t") for s in run["raw"].splitlines()]
    ninth = arm == "G" and len(parts) == 12
    check(
        [x[0] for x in parts] == ["pool", "pool"] + ["trial"] * (8 + int(ninth)) + ["final"],
        "records",
    )
    groups = [[int(v) for v in x[1:]] for x in parts[:2]]
    check([len(set(g)) for g in groups] == [32, 128], "pool sizes")
    check(
        all(
            0 <= idx < 52992 and (idx % 46 == 45) == (z == 0)
            for z, g in enumerate(groups)
            for idx in g
        ),
        "pool binding",
    )
    token = list(map(int, (fields[1], fields[2], fields[3], fields[4])))
    check(token[0] == 52992 and 0 <= token[1] < 52992, "screen")
    trials = parts[2:-1]
    ids = [t[1] for t in trials]
    check(len(set(ids[:7])) == 7, "prefix must be distinct")
    reused = ids[7] in ids[:7]
    check(not ninth or ids[8] in ids[2:7], "extra basis")
    check(not reused or (arm in "CRF" and ids[7] in ids[2:7]), "last pair")
    for segment in (trials[:2], trials[2:7] if reused else trials[2:8]):
        order = [(float(t[4]), int(t[2])) for t in segment]
        check(order == sorted(order), "tangent order")
    eligible = []
    for i, t in enumerate(trials):
        check(len(t) == 13, "trial fields")
        code.bind(int(t[1]), t[10], (reused and i == 7) or i == 8)
        rank = int(t[2])
        check(0 <= rank < len(groups[i >= 2]) and groups[i >= 2][rank] == int(t[1]), "slot")
        check(0 < int(t[5]) <= 128 and 0 < int(t[9]) <= 100000, "trial work")
        check(all(math.isfinite(float(t[k])) for k in (3, 4, 6, 7, 8)), "finite trial")
        if float(t[7]) <= 1.0e-12:
            eligible.append((float(t[8]), i))
    check(sum(int(t[5]) for t in trials) == token[2] <= 1024, "attempts")
    best = min(eligible)[1] if eligible else -1
    check(
        best == token[3] and final(run) == (trials[best][12] if eligible else "."),
        "training-only winner",
    )
    matches = [(z, r) for z, g in enumerate(groups) for r, k in enumerate(g) if code[k] == truth]
    return {
        "losses": token[2],
        "before": trials[best][11] if eligible else ".",
        "pool": groups,
        "source_slot": ids.index(ids[-1]),
        "substitution": int(reused),
        "extra_start": int(ninth),
        "starts": len(trials),
        "recon_evaluations": sum(int(x[9]) for x in trials),
        "shortlisted": int(bool(matches)),
        "slot": int(any(code[int(t[1])] == truth for t in trials)),
        "fitted_any": int(any(shape(t[11]) == truth for t in trials)),
        "exact_any": int(any(identity(t[12], target) for t in trials)),
        "screen": float(fields[-2]),
        "eligible": len(eligible),
    }


def source_slot(prefix, arm, draw):
    check(len(prefix) == 7 and 0 <= draw < 60 and arm in ("T", "C", "R", "F"), "inputs")
    if arm == "T" or any(float(row[7]) <= 1.0e-12 for row in prefix):
        return 7
    capped = [i for i in range(2, 7) if int(prefix[i][5]) == 128]
    if not capped:
        return 7
    if arm == "C":
        return min(capped, key=lambda i: (float(prefix[i][7]), i))
    if arm == "R":
        return capped[draw % len(capped)]
    return capped[0]


def arms_match(runs, draw):
    def trials(key):
        return [s.split("\t") for s in runs[key]["raw"].splitlines()[2:-1]]

    reference = trials("T")
    prefix = reference[:7]
    same = {7: reference[7]}
    for arm in "CRF":
        values = trials(arm)
        check(values[:7] == prefix, "different training prefixes")
        j = source_slot(prefix, arm, draw)
        last = values[7]
        check(last[:5] == reference[j][:5], "wrong final choice")
        if j in same:
            check(same[j] == last, "identical choice changed")
        if j == 7:
            continue
        same[j] = last
        seed = ast.parse(reference[j][10], mode="eval").body
        check(
            isinstance(seed, ast.BinOp)
            and isinstance(seed.op, ast.Add)
            and type(ast.literal_eval(seed.right)) in (int, float)
            and ast.dump(seed.left) == ast.dump(ast.parse(last[10], mode="eval").body),
            "incorrect intercept removal",
        )

    g = trials("G")
    charge = sum(int(t[5]) for t in reference)
    expected = final(runs["T"]) == "." and charge <= 896 and source_slot(prefix, "F", draw) != 7
    check(
        g == reference + ([trials("F")[-1]] if expected else []),
        "guard deviated from T then eligible F",
    )
    check(final(runs["G"]) == final(runs["F" if expected else "T"]), "guard selection")


def outcome(expr, target, score, case, arm, witnesses):
    result_row = {
        "proof": 0,
        "strict": 0,
        "invalid": 0,
        "shape": 0,
        "returned": 0,
        "classification": "refused",
        "nodes": None,
        "worst": None,
        "outside": None,
    }
    if expr == ".":
        check(score is None, "unbound score")
        return result_row
    check(
        score["expression"] == expr and 1 <= score["nodes"] <= 31 and 1 <= score["depth"] <= 8,
        "score binding",
    )
    valid = all(m is not None and math.isfinite(m) and m >= 0 for m in score["mse"])
    worst = max(score["mse"][:3]) if valid else None
    proof = identity(expr, target)
    key = f"{case}_{arm}"
    w = witness.check({"id": key, "target": target, "expression": expr, "box": [[-0.9, 0.9]] * 3})
    check(not (proof and w["status"] == "disproved"), "identity contradiction")
    witnesses[key] = w
    return {
        "proof": int(proof),
        "strict": int(valid and worst <= 1e-24),
        "invalid": int(not valid),
        "shape": int(shape(expr) == shape(target)),
        "returned": 1,
        "nodes": score["nodes"],
        "worst": worst,
        "outside": score["mse"][2],
        "classification": "proof" if proof else w["status"],
    }


def tally(panel):
    counts = {}
    for arm in "BTCRFG":
        data = [v[arm] for v in panel]
        values = {
            k: sum(r[k] for r in data)
            for k in ("returned", "shape", "before_proof", "proof", "strict", "invalid")
        }
        nodes = [r["nodes"] for r in data if r["returned"]]
        values.update(
            n=len(data),
            cpu=sum(r["cpu"] for r in data),
            peak=max((r["cpu"] for r in data), default=0),
            extra_cpu=sum(r["extra_cpu"] for r in data),
            median_nodes=median(nodes) if nodes else None,
            classifications=dict(Counter(r["classification"] for r in data)),
        )
        if arm != "B":
            values.update(
                {
                    k: sum(r.get(k, 0) for r in data)
                    for k in ("shortlisted", "slot", "fitted_any", "exact_any")
                }
            )
        counts[arm] = values
    return counts


def analyze(directory, output):
    output.mkdir(exist_ok=False, parents=True)
    metadata = json.loads((directory / "meta.json").read_text())
    check(metadata.get("complete") and metadata["base"] == BASE, "source")
    for s, h in metadata["source"].items():
        check_source(s, h)
    panel = schedule(metadata["test"])

    def read(name):
        return gzip.decompress((directory / (name + ".gz")).read_bytes())

    raw = read("runs.jsonl")
    check(digest(raw) == metadata["training_sha"], "training checksum")
    runs = [json.loads(line) for line in raw.splitlines()]
    scores = [json.loads(line) for line in read("scores.jsonl").splitlines()]
    codes = decode(read("library.tsv").decode())
    support_set = set(codes)
    audit = []
    cases = []
    witnesses = {}
    for (case, name, grid), data, evals in zip(panel, runs, scores, strict=True):
        target = law(case, name, grid)
        check(
            case == data["case"] == evals["case"]
            and data["name"] == name
            and data["grid"] == grid
            and target == data["target"]
            and "failure" not in data,
            "schedule",
        )
        check(data["seed"] == str(random.Random(seed_for(case, "control")).randrange(60)), "seed")
        hashes = [
            digest(rows(case, target, k)) for k in ("train", "interpolation", "outside", "boundary")
        ]
        check(hashes == evals["sha"] and data["sha"] == hashes[0], "split hashes")
        runs_by_arm = data["runs"]
        b = runs_by_arm["B"]
        order = list("TCRFG")
        random.Random(seed_for(case, "order")).shuffle(order)
        expected = ["B"] + (order if result(b)[1] == "residual" else [])
        check(data["order"] == expected and sorted(runs_by_arm) == sorted(expected), "arm set")
        check(
            set(evals["scores"]) == {k for k, r in runs_by_arm.items() if final(r) != "."},
            "score set",
        )
        if len(expected) > 1:
            arms_match(runs_by_arm, int(data["seed"]))
        rec = {"case": case, "family": name, "grid": grid}
        common = None
        truth = shape(target)
        check(truth in support_set, "grammar misses covered shape")
        for arm in "BTCRFG":
            if arm not in runs_by_arm:
                rec[arm] = rec["B"].copy()
                rec[arm]["inherited"] = 1
            else:
                r = runs_by_arm[arm]
                metrics = audit_run(r, truth, codes, arm, target)
                pool = metrics.pop("pool")
                if arm != "B":
                    if common is None:
                        common = pool
                    check(common == pool, "shortlists differ")
                expr = final(r)
                before = metrics.pop("before")
                o = outcome(expr, target, evals["scores"].get(arm), case, arm, witnesses)
                extra = 0 if arm == "B" else r["cpu"]
                check(extra + b["cpu"] <= 6, "policy CPU")
                rec[arm] = dict(
                    **o,
                    **metrics,
                    inherited=0,
                    cpu=extra + b["cpu"],
                    extra_cpu=extra,
                    before_proof=int(before != "." and identity(before, target)),
                )
            audit.append(dict(case=case, family=name, dyadic=int(grid), arm=arm, **rec[arm]))
        cases.append(rec)

    def describe(group):
        out = tally(group)
        for arm in "TCRFG":
            out[arm]["total_starts"] = sum(r[arm].get("starts", 0) for r in group)
            out[arm]["extra_starts"] = sum(r[arm].get("extra_start", 0) for r in group)
            out[arm]["substitutions"] = sum(r[arm].get("substitution", 0) for r in group)
            out[arm]["attempts"] = sum(r[arm]["losses"] for r in group if not r[arm]["inherited"])
            out[arm]["recon_evaluations"] = sum(r[arm].get("recon_evaluations", 0) for r in group)
            out[arm]["paired_vs_T"] = {}
            for metric in ("proof", "strict", "returned"):
                diffs = [r[arm][metric] - r["T"][metric] for r in group]
                out[arm]["paired_vs_T"][metric] = [diffs.count(k) for k in (1, -1, 0)]
        return out

    summary = {
        "all": describe(cases),
        "groups": {
            s + "_" + bias: describe(
                [r for r in cases if stratum(r["case"]) == s and r["case"] % 2 == i]
            )
            for s in ("rank_six", "unfiltered")
            for i, bias in enumerate(("base", "offset"))
        },
        "by_family": {f: describe([r for r in cases if r["family"] == f]) for f in FAMILIES},
        "calls": sum(len(r["runs"]) for r in runs),
        "lost_eighth": {
            arm: {
                m: [r["case"] for r in cases if r["T"][m] > r[arm][m]]
                for m in ("returned", "proof", "strict")
            }
            for arm in "CRFG"
        },
    }
    with (output / "per_case.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in audit for k in row)), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(audit)
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    (output / "witnesses.json").write_bytes(encoded(witnesses))
    for name, group in summary["groups"].items():
        print(name, {arm: (v["proof"], v["strict"], v["returned"]) for arm, v in group.items()})
    return summary


if __name__ == "__main__":
    analyze(Path(sys.argv[1]), Path(sys.argv[2]))
