"""Read the completed training record. Verify the choices before opening assessment rows."""

import csv
import gzip
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

import sympy as sp

from algebra import exact, identity, shape
from dataset import DATA, HERE, SIZES, check, digest, inputs, rows, text
from oracle import controls, summarize
from polish import (
    classes,
    compact,
    forms,
    neighbors,
    parse,
    policies,
    remove_small,
    render,
)

sys.path.insert(0, str(HERE.parent / "equation_discovery_20261221" / "equation_witness"))
import witness

ARMS = "NPIAU"


def read_closed(folder):
    meta = json.loads((folder / "meta.json").read_text())
    check(meta["complete"] and 0 < meta["cpu"] <= 400 and 0 < meta["elapsed"] <= 600, "incomplete")
    sources = [
        "PLAN.md",
        "train.py",
        "dataset.py",
        "polish.py",
        "native.cpp",
        "build.sh",
        "data/train.f64",
        "data/inputs.json",
    ]
    check(meta["sources"] == {k: digest((HERE / k).read_bytes()) for k in sources}, "source hashes")
    path = folder / "proposals.jsonl"
    raw = (
        path.read_bytes()
        if path.exists()
        else gzip.decompress((folder / "proposals.jsonl.gz").read_bytes())
    )
    check(digest(raw) == meta["log"], "training log")
    records = [json.loads(line) for line in raw.splitlines()]
    result = []
    for src, log in zip(inputs(), records, strict=True):
        check((src["case"], src["sha"]) == (log["case"], log["sha"]), "binding")
        old = src["expression"]
        if old == ".":
            check(set(log) == {"case", "sha"}, "refusal")
            choices = {}
        else:
            choices = verify_choices(old, log["proposal"])
        result.append((src, log.get("proposal"), choices))
    return result


def verify_choices(old, p):
    if p["exact"] == 128:
        decisions = {k: (old, "keep") for k in "PIAU"}
    else:
        check(0 <= p["exact"] < 128, "match count")
        root, original = parse(old)
        base, q = compact(remove_small(root, original), original)
        layout = forms(base)
        check(len(layout) == p["layouts"] and len(original) - len(q) == p["pruned"], "reduction")
        for mode in ["ind", "tied"]:
            rec = p[mode]
            groups = classes(q, mode == "tied")
            if mode == "tied" and len(groups) == len(q):
                check(rec == {"hits": [], "checks": 0, "candidates": 0}, "tied skips")
                continue
            center = rec["center"]
            check(
                rec["groups"] == groups
                and len(center) == len(q)
                and 0 < rec["candidates"] <= 5 ** len(groups) * len(layout)
                and rec["candidates"] <= rec["checks"] <= 5000000
                and len(rec["hits"]) <= 256,
                "work",
            )
            for h in rec["hits"]:
                v = h["p"]
                check(
                    len(v) == len(center)
                    and all(
                        x in neighbors(z) and 0 < abs(x) <= 2 and x * y > 0
                        for x, z, y in zip(v, center, q, strict=True)
                    ),
                    "bounds",
                )
                check(all(len({abs(v[j]) for j in g}) == 1 for g in groups), "ties")
                check(
                    0 <= h["order"] < len(layout) and render(layout[h["order"]], v) == h["expr"],
                    "render",
                )
        decisions = policies(old, p["ind"], p["tied"])
    check({k: list(v) for k, v in decisions.items()} == p["choices"], "selection")
    return {"N": (old, "incumbent"), **decisions}


def native(binary, points, exprs):
    payload = (str(len(exprs)) + "\n").encode() + text(points) + ("\n".join(exprs) + "\n").encode()
    got = subprocess.run([binary], input=payload, stdout=subprocess.PIPE, timeout=12, check=True)
    by = {}
    for s, line in zip(exprs, got.stdout.decode().splitlines(), strict=True):
        fields = line.split()
        check(len(fields) == 10, "score width")
        scores = list(map(float, fields[3::2]))
        bits = list(map(int, fields[2::2]))
        check(
            all(math.isfinite(x) and x >= 0 for x in scores)
            and all(0 <= x <= n for x, n in zip(bits, SIZES.values(), strict=True)),
            "scores",
        )
        by[s] = {
            "nodes": int(fields[0]),
            "depth": int(fields[1]),
            "bits": bits,
            "mse": scores,
            "strict": max(scores[:3]) <= 1.0e-24,
        }
    return by


def measure(binary, out):
    log = read_closed(out)
    results, oracle, witnesses = [], [], {}

    def witness_for(case, target, s):
        key = str(case) + "-" + digest(s.encode())
        if key not in witnesses:
            evidence = witness.check(
                {"id": key, "target": target, "expression": s, "box": [[-0.9, 0.9]] * 3}
            )
            witnesses[key] = {**evidence, "target": target, "expression": s}
        return key

    keys = json.loads((DATA / "audit_keys.json").read_text())
    for i, ((src, pr, choices), k) in enumerate(zip(log, keys, strict=True)):
        case = src["case"]
        check(
            (case, src["sha"], src["expression"])
            == (k["case"], k["sha"][0], (k["N"] or {}).get("expression", ".")),
            "assessment binding",
        )
        target = k["target"]
        points = [
            row
            for split, sha in zip(SIZES, k["sha"], strict=True)
            for row in rows(i, case, split, sha)
        ]
        if not k["grid"]:
            oracle.append(controls(case, target, points[:128], witness_for))
        result = {f: k[f] for f in ("case", "name", "grid")}
        result["arms"] = {}
        if pr:
            visited = list(
                dict.fromkeys(
                    [s for s, _ in choices.values()]
                    + [
                        h["expr"]
                        for mode in ("ind", "tied")
                        for h in pr.get(mode, {}).get("hits", [])
                    ]
                )
            )
            scores = {}
            for j in range(0, len(visited), 64):
                scores.update(native(binary, points, visited[j : j + 64]))
            baseline = scores[src["expression"]]
            check(pr["exact"] == baseline["bits"][0], (case, "training parity"))
            check(
                all(baseline[z] == k["N"][z] for z in ("nodes", "depth", "mse")),
                (case, "archived MSE"),
            )
            for s, row in scores.items():
                if s != src["expression"]:
                    check(row["bits"][0] == 128, (case, "invalid proposal"))
                row["proof"] = identity(s, target)
                row["support"] = shape(s) == shape(target)
                row["expanded"] = sp.expand(exact(s) - exact(target), power_exp=False) == 0
                check(not row["proof"] or row["expanded"], (case, "symbolic mismatch"))
                if not row["proof"]:
                    key = witness_for(case, target, s)
                    row["witness"] = key
                    row["disposition"] = witnesses[key]["status"]
                    check(
                        not (row["expanded"] and row["disposition"] == "disproved"), "contradiction"
                    )
                else:
                    row["disposition"] = "proved"
            for arm, (s, status) in choices.items():
                result["arms"][arm] = {"expression": s, "status": status, **scores[s]}
            result["alternatives"] = {
                s: row for s, row in scores.items() if s not in {x[0] for x in choices.values()}
            }
        results.append(result)
    return results, oracle, witnesses


def stats(panel):
    out = {"n": len(panel), "returned": sum(bool(i["arms"]) for i in panel)}
    for arm in ARMS:
        returned = [i["arms"][arm] for i in panel if i["arms"]]
        z = {k: sum(r[k] for r in returned) for k in ["proof", "expanded", "strict", "support"]}
        z["status"] = dict(Counter(r["status"] for r in returned))
        z["outcomes"] = dict(Counter(r["disposition"] for r in returned))
        z["train_bits"] = sum(r["bits"][0] == 128 for r in returned)
        z["all_bits"] = sum(r["bits"] == list(SIZES.values()) for r in returned)
        z["wrong_changes"] = [
            r["case"]
            for r in panel
            if r["arms"] and r["arms"][arm]["status"] == "matched" and not r["arms"][arm]["proof"]
        ]
        for metric in ["proof", "strict"]:
            d = [
                int(i["arms"][arm][metric]) - int(i["arms"]["N"][metric]) if i["arms"] else 0
                for i in panel
            ]
            z[metric + "_vs_n"] = [d.count(j) for j in (1, -1, 0)]
        out[arm] = z
    return out


def summarize_panel(result):
    z = {
        ("grid" if flag else "continuous"): stats([r for r in result if r["grid"] == flag])
        for flag in [False, True]
    }
    check(len(result) == 256 and z["continuous"]["n"] == 64, "strata")
    check(
        (z["grid"]["N"]["proof"], z["continuous"]["N"]["proof"], z["continuous"]["N"]["strict"])
        == (144, 0, 48),
        "original counts",
    )
    z["all"] = stats(result)
    z["advance"] = (
        z["continuous"]["U"]["proof"] >= 8
        and z["all"]["U"]["proof_vs_n"][1] == z["all"]["U"]["strict_vs_n"][1] == 0
        and not z["all"]["U"]["wrong_changes"]
    )
    return z


def dump(dest, name, record):
    (dest / name).write_text(json.dumps(record, allow_nan=False, indent=2, sort_keys=True) + "\n")


def audit(binary, folder, dest):
    dest.mkdir(exist_ok=False, parents=True)
    result, oracle, witnesses = measure(binary, folder)
    z = summarize_panel(result)
    z["oracle"] = summarize(oracle)
    z["witness_records"] = dict(Counter(w["status"] for w in witnesses.values()))
    dump(dest, "summary.json", z)
    for name, obj in [
        ("scores", result),
        ("controls", oracle),
        ("witnesses", list(witnesses.values())),
    ]:
        raw = "".join(
            json.dumps(x, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
            for x in obj
        )
        (dest / (name + ".jsonl.gz")).write_bytes(gzip.compress(raw.encode(), mtime=0))
    with (dest / "cases.csv").open("x") as f:
        csvout = csv.writer(f, lineterminator="\n")
        csvout.writerow(
            [
                "case",
                "family",
                "grid",
                "arm",
                "status",
                "disposition",
                "strict",
                "train_bits",
                "interp_bits",
                "outside_bits",
                "boundary_bits",
            ]
        )
        for r in result:
            for a in ARMS:
                row = r["arms"].get(a)
                csvout.writerow(
                    [r["case"], r["name"], int(r["grid"]), a]
                    + (
                        [row["status"], row["disposition"], int(row["strict"]), *row["bits"]]
                        if row
                        else ["refused"] + [""] * 6
                    )
                )
    print("advance to disjoint experiment:", z["advance"])
    for k in ["continuous", "grid"]:
        print(k, {a: (z[k][a]["proof"], z[k][a]["strict"]) for a in ARMS})


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
