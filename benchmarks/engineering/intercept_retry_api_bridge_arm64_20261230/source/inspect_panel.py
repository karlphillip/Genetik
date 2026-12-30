"""Read the completed ARM64 panel offline. Never launch, retrain or rescore a fit."""

import argparse
import ast
import hashlib
import json
from collections import Counter
from pathlib import Path


def degrees(expression):
    """Syntactic degree bounds of the polynomial arguments in this dictionary."""

    def degree(node):
        if isinstance(node, ast.Name) and node.id in ("x0", "x1", "x2"):
            return 1
        if isinstance(node, ast.Constant):
            return 0
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return degree(node.operand)
        if isinstance(node, ast.BinOp):
            left, right = degree(node.left), degree(node.right)
            if isinstance(node.op, ast.Mult):
                return left + right
            if isinstance(node.op, (ast.Add, ast.Sub)):
                return max(left, right)
        raise ValueError(ast.dump(node))

    return [
        (f.func.id, degree(f.args[0]))
        for f in ast.walk(ast.parse(expression, mode="eval"))
        if isinstance(f, ast.Call)
    ]


def read(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(path.name)
    return [json.loads(r) for r in data.splitlines()]


def inspect(results):
    data = read(
        results / "training.jsonl",
        "ae18e44dbcf6206691d168d77408a13362cd42ea587e12ed1a9253e75225c2c3",
    )
    scored = read(
        results / "scores.jsonl",
        "1bbfc1cf1761cd5ee0ca5f22acff27981ed02b858f105270a22a1f369bf3eaef",
    )
    scores = {(r["case"], r["policy"]): r for r in scored if "case" in r}
    counts = Counter()
    reasons = Counter()
    missed = []
    triple = Counter()
    for r in data:
        if r.get("policy") != "S":
            continue
        i = r["case"]
        n, s, u = (scores[i, k] for k in "NSU")
        lines = [l.split("\t") for l in r["stdout"].splitlines()]
        trials = [l for l in lines if l[0] == "trial"]
        if n["status"] == "refused":
            (slot,) = (int(l[3]) for l in lines if l[0] == "route")
            if slot >= 0:
                reasons["tried"] += 1
            elif r["attempts"] > 1024:
                reasons["insufficient_budget"] += 1
            else:
                reasons["no_eligible_start"] += 1
            if s["status"] == "scored":
                if slot < 0 or not s["strict_numerical_recovery"]:
                    raise ValueError(i)
                counts[
                    f"{r['family']} / {'grid' if r['grid'] else 'continuous'} / {s['mathematical_disposition']}"
                ] += 1
        if u.get("restricted_identity") and not s.get("restricted_identity"):
            missed.append(i)
        if r["family"] == "triple_sin":
            triple["targets"] += 1
            triple["targets_with_cubic_sine"] += int(("sin", 3) in degrees(s["target"]))
            triple["trials"] += len(trials)
            for trial in trials:
                for name, degree in degrees(trial[12]):
                    triple[f"{name}_degree_{degree}"] += 1
    return {
        "N_refusals": reasons,
        "new_S_returns": counts,
        "U_proofs_lost_to_S": sorted(missed),
        "triple_sin": triple,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("results", type=Path)
    print(json.dumps(inspect(cli.parse_args().results), indent=2, sort_keys=True))
