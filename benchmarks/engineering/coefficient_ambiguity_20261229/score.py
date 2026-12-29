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
from guard import choices as apply_guard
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

ARMS = "OUGH"


def read_closed(folder):
    meta = json.loads((folder / "meta.json").read_text())
    check(meta["complete"] and 0 < meta["cpu"] <= 600 and 0 < meta["elapsed"] <= 900, "incomplete")
    sources = [
        "PLAN.md",
        "train.py",
        "dataset.py",
        "polish.py",
        "native.cpp",
        "build.sh",
        "guard.py",
        "data/ninth-train.f64",
        "data/transfer-train.f64",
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
    guard = p["guard"]
    if guard is not None:
        check(
            decisions["U"][1] == "matched"
            and 0 < guard["single_trials"] <= 12
            and guard["trials"] <= 19656
            and guard["checks"] <= 2515968
            and len(guard["collisions"]) <= 256,
            "guard envelope",
        )
    guarded = apply_guard(old, decisions["U"], guard)
    check({k: list(v) for k, v in guarded.items()} == p["guarded"], "veto")
    return {"O": (old, "incumbent"), "U": decisions["U"], **guarded}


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
    results, witnesses = [], {}

    def witness_for(case, target, s):
        key = str(case) + "-" + digest(s.encode())
        if key not in witnesses:
            evidence = witness.check(
                {"id": key, "target": target, "expression": s, "box": [[-0.9, 0.9]] * 3}
            )
            witnesses[key] = {**evidence, "target": target, "expression": s}
        return key

    keys = json.loads((DATA / "keys.json").read_text())
    for i, ((src, pr, choices), k) in enumerate(zip(log, keys, strict=True)):
        case = src["case"]
        check(
            (case, src["sha"], src["expression"])
            == (k["case"], k["sha"][0], (k["base"] or {}).get("expression", ".")),
            "assessment binding",
        )
        target = k["target"]
        points = [
            row
            for split, sha in zip(SIZES, k["sha"], strict=True)
            for row in rows(i, case, split, sha)
        ]
        result = {f: k[f] for f in ("case", "name", "grid", "panel", "source")}
        result["arms"] = {}
        if pr:
            visited = list(
                dict.fromkeys(
                    [s for s, _ in choices.values()]
                    + [h["expression"] for h in (pr["guard"] or {}).get("collisions", [])]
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
                all(baseline[z] == k["base"][z] for z in ("nodes", "depth", "mse")),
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
            result["collisions"] = []
            for collision in (pr["guard"] or {}).get("collisions", []):
                alt = collision["expression"]
                primary = choices["U"][0]
                same_law = identity(primary, alt)
                record = {**collision, "same_as_u": same_law, "is_truth": scores[alt]["proof"]}
                if not same_law:
                    record["pair_witness"] = witness.check(
                        {
                            "id": str(case),
                            "target": primary,
                            "expression": alt,
                            "box": [[-0.9, 0.9]] * 3,
                        }
                    )
                result["collisions"].append(record)
            result["alternatives"] = {
                s: row for s, row in scores.items() if s not in {x[0] for x in choices.values()}
            }
        results.append(result)
    return results, witnesses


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
                int(i["arms"][arm][metric]) - int(i["arms"]["O"][metric]) if i["arms"] else 0
                for i in panel
            ]
            z[metric + "_vs_o"] = [d.count(j) for j in (1, -1, 0)]
        out[arm] = z
    return out


def sections(result):
    return {
        "ordinary": [r for r in result if 135900000 <= r["case"] < 135910000],
        "controls": [
            r for r in result if r["panel"] == "ninth" and not 135900000 <= r["case"] < 135910000
        ],
        "transfer": [r for r in result if r["panel"] == "transfer"],
    }


def summarize_panel(result):
    z = {}
    sections0 = sections(result)
    check([len(v) for v in sections0.values()] == [192, 49, 272], "panels")
    for section, panel in sections0.items():
        z[section] = stats(panel)
        for flag, sub in [(False, "continuous"), (True, "grid")]:
            z[section + "_" + sub] = stats([v for v in panel if v["grid"] == flag])
    check(z["ordinary_continuous"]["n"] == 48 and z["transfer_continuous"]["n"] == 136, "strata")
    tests = {}
    for arm in "UGH":
        gains = {
            k: z[k][arm]["proof"] - z[k]["O"]["proof"]
            for k in ("ordinary_continuous", "transfer_continuous")
        }
        q = {
            "ordinary_gain": gains["ordinary_continuous"],
            "transfer_gain": gains["transfer_continuous"],
        }
        q["unverified"] = [k for section in sections0 for k in z[section][arm]["wrong_changes"]]
        for metric in ("proof", "strict"):
            q[metric + "_losses"] = [
                r["case"]
                for r in result
                if r["arms"] and r["arms"]["O"][metric] and not r["arms"][arm][metric]
            ]
        q["outcome_criteria"] = (
            q["ordinary_gain"] >= 8
            and q["transfer_gain"] > 0
            and not (q["unverified"] or q["proof_losses"] or q["strict_losses"])
        )
        tests[arm] = q
    z["criteria"] = tests
    z["different_guards"] = [
        r["case"] for r in result if r["arms"] and r["arms"]["G"] != r["arms"]["H"]
    ]
    return z


def audit(binary, folder, dest):
    dest.mkdir(exist_ok=False, parents=True)
    result, witnesses = measure(binary, folder)
    z = summarize_panel(result)
    z["witness_records"] = dict(Counter(w["status"] for w in witnesses.values()))
    z["collision_comparisons"] = dict(
        Counter(
            c.get("pair_witness", {}).get("status", "proved")
            for r in result
            for c in r.get("collisions", [])
        )
    )
    (dest / "summary.json").write_text(
        json.dumps(z, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    for name, obj in [("scores", result), ("witnesses", list(witnesses.values()))]:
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
                "section",
                "source",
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
        for section, panel in sections(result).items():
            for r in panel:
                for a in ARMS:
                    row = r["arms"].get(a)
                    csvout.writerow(
                        [r["case"], section, r["source"], r["name"], int(r["grid"]), a]
                        + (
                            [row["status"], row["disposition"], int(row["strict"]), *row["bits"]]
                            if row
                            else ["refused"] + [""] * 6
                        )
                    )
    print("outcome criteria subject to separate work verification", z["criteria"])
    for k in sections(result):
        print(k, {a: (z[k][a]["proof"], z[k][a]["strict"]) for a in ARMS})


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
