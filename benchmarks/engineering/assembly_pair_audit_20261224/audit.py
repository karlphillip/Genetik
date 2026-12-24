"""Read-only recount and fixed-term pair residual analysis. Requires Python 3 and NumPy."""
import argparse
import ast
import collections
import csv
import functools
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess

import numpy as np

REF = "8cddc1b61d098633b77567df84776d54b3e51b23"
PREFIX = "benchmarks/engineering/nonlinear_argument_coverage_20261224/results"
MANIFEST = "f88d2ddccd670f314b21e4d9d8a6df040e6565b7683b6ebe426c762d2246593a"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def inputs(directory):
    def read(name):
        if directory is not None:
            return (directory / name).read_bytes()
        return subprocess.check_output(["git", "show", f"{REF}:{PREFIX}/{name}"])

    sums = read("ASSEMBLY-OUTPUTS.SHA256SUMS")
    check(hashlib.sha256(sums).hexdigest() == MANIFEST, "manifest")
    hashes = {Path(p).name: h for h, p in (line.split() for line in sums.decode().splitlines())}
    result = {}
    for kind in ("shortlist", "pairs", "raw", "witnesses"):
        name = "assembly-" + kind + (".jsonl" if kind == "witnesses" else ".tsv")
        raw = read(name)
        check(hashlib.sha256(raw).hexdigest() == hashes[name], name)
        stream = io.StringIO(raw.decode())
        if kind == "witnesses":
            result[kind] = [json.loads(line) for line in stream]
        elif kind == "raw":
            result[kind] = list(csv.reader(stream, delimiter="\t"))
        else:
            result[kind] = list(csv.DictReader(stream, delimiter="\t"))
    return result


def recount(data):
    finals = [r for r in data["raw"] if r[0] == "FINAL"]
    witnesses = {w["id"]: w for w in data["witnesses"]}
    keys = set()
    print("arm joint_train_interpolation_at_1e-4_1e-6_1e-8_1e-12")
    for arm in ("B", "guided", "random"):
        errors = []
        for f in finals:
            if f[3] != arm:
                continue
            key = "/".join([*f[1:4], "selected"])
            check(key not in keys, "duplicate final")
            keys.add(key)
            w = witnesses[key]
            lo, hi = map(int, w["candidate_bounds"])
            a, b = map(int, w["target_bounds"])
            check(w["status"] == "disproved" and lo <= hi and a <= b and (hi < a or b < lo), key)
            tr, inter = map(float, f[5:7])
            check(all(math.isfinite(x) and x >= 0 for x in (tr, inter)), key)
            errors.append(max(tr, inter))
        check(len(errors) == 4, arm)
        print(arm, *(sum(x <= limit for x in errors) for limit in (1e-4, 1e-6, 1e-8, 1e-12)))
    check(len(keys) == len(finals) == len(witnesses) == 12, "coverage")
    for f in finals:
        if f[3] == "guided":
            print("guided", f[2], *f[5:8])
    return finals


def group(records):
    pools = collections.defaultdict(list)
    for row in records:
        pools[int(row["seed"]), int(row["generation"])].append(row)
    return pools


def columns(program, data, finals):
    names = {(int(t["seed"]), t["term_expression"]) for t in data["shortlist"]}
    names.update((int(f[2]), f[10]) for f in finals)
    names.update((int(t["seed"]), t["complete_expression"]) for t in data["pairs"]
                 if t["status"] == "valid")
    names.update((int(f[2]), "target") for f in finals)
    names = sorted(names)
    request = "".join(f"{seed}\t{expr}\n" for seed, expr in names)
    proc = subprocess.run([str(program.resolve())], input=request, capture_output=True,
                          text=True, check=True)
    values = np.loadtxt(io.StringIO(proc.stdout))
    check(values.shape == (len(names), 128) and np.isfinite(values).all(), "columns")
    table = dict(zip(names, values))
    def verify(seed, expr, mse):
        err = table[int(seed), expr] - table[int(seed), "target"]
        check(math.isclose(float(err @ err / len(err)), float(mse), rel_tol=1e-9, abs_tol=1e-16),
              ("score", seed, expr, mse, err @ err / len(err)))
    for f in finals:
        verify(f[2], f[10], f[5])
    valid = [t for t in data["pairs"] if t["status"] == "valid"]
    for row in valid:
        verify(row["seed"], row["complete_expression"], row["training_mse"])
    print("verified_training_scores", len(finals), len(valid))
    return table


def shape(n):
    if isinstance(n, ast.Name):
        return (n.id,)
    if isinstance(n, ast.Constant) or (isinstance(n, ast.UnaryOp)
            and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant)):
        return ("c",)
    if isinstance(n, ast.Call):
        return (n.func.id, shape(n.args[0]))
    op = {ast.Add: "+", ast.Mult: "*", ast.Div: "/", ast.Sub: "-"}[type(n.op)]
    parts = [shape(n.left), shape(n.right)]
    if op in ("+", "*"):
        parts = sorted(x for p in parts for x in (p[1:] if p[0] == op else [p]))
    return (op, *parts)


@functools.lru_cache(None)
def signatures(expr):
    root = ast.parse(expr, mode="eval").body
    return {shape(n) for n in ast.walk(root) if isinstance(n, ast.Call)}


def label(family, expr):
    # Reference syntax is inspected only for retrospective attribution.
    refs = {"log_radical": ("log(x0+1)", "sqrt(x1+1)"),
            "exp_product3": ("exp(1*x0*x1)", "sin(1*x2)")}
    return sum(1 << i for i, ref in enumerate(refs[family])
               if signatures(ref) <= signatures(expr))


def project(x, y, pool):
    # Unconstrained centered pair projection. Screen only; no model is materialized.
    x = x - x.mean(axis=1, keepdims=True)
    y = y - y.mean()
    norms = np.linalg.norm(x, axis=1)
    check(np.all(norms > 0), "constant term")
    z = x / norms[:, None]
    r = z @ y
    yy = y @ y
    single = (yy - r*r) / len(y)
    check(np.allclose(single, [float(t["single_mse"]) for t in pool],
                      rtol=1e-8, atol=1e-12), "single score")
    i, j = np.triu_indices(len(pool), 1)
    rho = (z @ z.T)[i, j]
    det = 1 - rho*rho
    keep = det > 1e-10
    i, j, rho, det = (v[keep] for v in (i, j, rho, det))
    err = single[i] - (r[j] - r[i]*rho)**2 / det / len(y)
    # Approximate scores are used only for ordering. Resolve near-ties deterministically.
    order = np.lexsort((j, i, np.round(err, 14)))
    return i[order], j[order], err[order]


def native(program, candidates, data, table, output):
    request = "".join(f"{seed}\t{left}\t{right}\n"
                      for seed, gen, family, left, right, score in candidates)
    proc = subprocess.run([str(program.resolve())], input=request, capture_output=True,
                          text=True, check=True)
    answers = proc.stdout.splitlines()
    check(len(candidates) == len(answers) == 640, "native pair count")
    legal = collections.defaultdict(list)
    counts = collections.defaultdict(collections.Counter)
    records = [["seed", "generation", "rank", "left", "right", "status", "training_mse", "expression"]]
    for index, ((seed, gen, family, left, right, projected), row) in enumerate(zip(candidates, answers)):
        f = row.split("\t")
        check(f[0] in ("ok", "rank", "pivot", "bound", "size"), "solver output")
        records.append([seed, gen, index % 8 + 1, left, right, *f] + [""] * (3 - len(f)))
        counts[family][f[0]] += 1
        if f[0] == "ok":
            mse = float(f[1])
            check(math.isclose(mse, projected, abs_tol=1e-12, rel_tol=1e-7), (row, projected))
            y = table[seed, "target"]
            d = np.column_stack((np.ones_like(y), table[seed, left], table[seed, right]))
            coef, _, rank, _ = np.linalg.lstsq(d, y, rcond=None)
            check(rank == 3 and math.isclose(np.mean((d @ coef - y)**2), mse,
                                             rel_tol=1e-7, abs_tol=1e-12), "direct least squares")
            legal[seed, gen].append((mse, f[2]))
    if output:
        with output.open("x", encoding="utf-8", newline="") as stream:
            csv.writer(stream, delimiter="\t", lineterminator="\n").writerows(records)
    stored = {(int(f[2]), int(f[3])): float(f[28]) for f in data["raw"] if f[0] == "BATCH"}
    check(len(stored) == 80, "recorded batch count")
    by_seed = collections.defaultdict(list)

    def winner_key(item):
        score, text = item
        size = sum(isinstance(n, (ast.BinOp, ast.Call, ast.Constant)) or
                   (isinstance(n, ast.Name) and n.id.startswith("x"))
                   for n in ast.walk(ast.parse(text, mode="eval")))
        return score, size, text

    print("seed gen legal_trials contains_both best_has_both best_train_mse")
    for seed, gen in sorted(stored):
        family = "log_radical" if seed < 2026128000 else "exp_product3"
        finalists = sorted(legal[seed, gen], key=winner_key)
        count = counts[family]
        if not finalists:
            print(seed, gen, 0, 0, 0, "NA")
            continue
        flags = [label(family, expr) == 3 for _, expr in finalists]
        count["both_in_legal"] += int(any(flags))
        count["both_in_best"] += int(flags[0])
        score, expr = finalists[0]
        count["lower_than_saved_guided_by_1e-12"] += int(score + 1e-12 < stored[seed, gen])
        print(seed, gen, len(finalists), int(any(flags)), int(flags[0]), f"{score:.8g}")
        by_seed[seed].append((score, expr))
    for family, count in counts.items():
        print(family, "native", dict(count))
    for seed, choices in by_seed.items():
        print("best_training_only", seed, *min(choices, key=winner_key))


def report(data, table, program, output):
    candidates = []
    possible, screened = 0, 0
    pools, pairs = group(data["shortlist"]), group(data["pairs"])
    check(len(pools) == 80 and pools.keys() == pairs.keys(), "batches")
    stats = collections.defaultdict(collections.Counter)
    print("seed gen first_rank second_rank anchor_mask full_pool_first_match_rank best_projected_mse")
    for key, pool in sorted(pools.items()):
        seed, gen = key
        family = pool[0]["family"]
        names = [t["term_expression"] for t in pool]
        check(all(int(t["rank"]) == i and int(t["shortlisted"]) == (i < 32)
                  for i, t in enumerate(pool)), "ranks")
        records = pairs[key]
        check(len(records) == 16 and all(t["anchor"] == names[0] and t["partner"] in names[1:32]
                                      for t in records), "shared anchor")
        i, j, err = project(np.stack([table[seed, n] for n in names]), table[seed, "target"], pool)
        possible += len(names) * (len(names) - 1) // 2
        screened += len(i)
        # Fix the eight trial indices before inspecting any target shapes.
        candidates.extend((seed, gen, family, names[a], names[b], score)
                          for a, b, score in zip(i[:8], j[:8], err[:8]))
        flags = np.array([label(family, n) for n in names])
        matches = (flags[i] | flags[j]) == 3
        positions = [next((k + 1 for k, v in enumerate(flags) if v & bit), None) for bit in (1, 2)]
        rank = int(np.argmax(matches)) + 1 if matches.any() else None
        print(seed, gen, *positions, flags[0], rank, f"{err[0]:.6g}")
        c = stats[family]
        c["batches"] += 1
        c["single_legal_pool"] += int(all(positions))
        c["both_in_32"] += int(all(k and k <= 32 for k in positions))
        c["anchor_contains_component"] += int(flags[0] != 0)
        c["any_partner_shared_anchor"] += int(np.any((flags[0] | flags[1:]) == 3))
        c["anchor_32"] += int(np.any((flags[0] | flags[1:32]) == 3))
        for arm in ["guided", "random"]:
            selected = [t for t in records if t["arm"] == arm]
            check(len(selected) == 8, "pair cap")
            c[arm] += int(any((flags[0] | label(family, t["partner"])) == 3 for t in selected))
        for policy, mask in [("fixed_anchor_all", i == 0), ("any_anchor_32", j < 32),
                             ("any_anchor_all", i >= 0)]:
            c[policy + "_top8"] += int(matches[mask][:8].any())
            c[policy + "_top1"] += int(matches[mask][:1].any())
    for name, counts in stats.items():
        print(name, dict(counts))
    print("term_rows unordered_pairs nonsingular_screen", len(data["shortlist"]), possible, screened)
    native(program, candidates, data, table, output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=Path)
    p.add_argument("--columns", type=Path, required=True)
    p.add_argument("--trials", type=Path, help="write a new TSV, refusing overwrites")
    args = p.parse_args()
    evidence = inputs(args.results)
    final = recount(evidence)
    report(evidence, columns(args.columns, evidence, final), args.columns, args.trials)
