"""Post-hoc proximity audit of the closed U selections. Does not select or refit."""

import gzip
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from dataset import DATA, SIZES, check, rows
from oracle import edits
from polish import parse, render
from score import identity, native, read_closed, witness


def ulp_distance(a, b):
    check(a * b > 0, "sign")
    bits = lambda x: struct.unpack("<Q", struct.pack("<d", x))[0]
    return abs(bits(a) - bits(b))


def decode(folder, stem):
    return [json.loads(x) for x in gzip.open(folder / (stem + ".jsonl.gz"))]


def measure(binary, folder, audit):
    choices = read_closed(folder)
    scores = decode(audit, "scores")
    keys = json.loads((DATA / "audit_keys.json").read_text())
    observed = []
    comparisons = 0
    families = {}
    attempts = Counter()
    for i, ((src, pr, chosen), record, key) in enumerate(zip(choices, scores, keys, strict=True)):
        case = key["case"]
        check(src["case"] == record["case"] == case, "binding")
        if not key["grid"]:
            tally = families.setdefault(
                key["name"], Counter({a + "_" + k: 0 for a in "NPIAU" for k in ("proof", "strict")})
            )
            tally.update(n=1, returned=int(bool(pr)))
            if pr:
                for a, m in record["arms"].items():
                    tally.update({a + "_proof": int(m["proof"]), a + "_strict": int(m["strict"])})
        if not pr:
            continue
        for mode in ("ind", "tied"):
            if mode in pr:
                attempts.update(
                    {
                        mode + "_rows": pr[mode]["checks"],
                        mode + "_vectors_layouts": pr[mode]["candidates"],
                    }
                )
        u = record["arms"]["U"]
        check(chosen["U"] == (u["expression"], u["status"]), "selection")
        if u["status"] != "matched":
            continue
        tree, p = parse(u["expression"])
        candidates = []
        for mode, ids, move, q in edits(p):
            if mode == "single":
                candidates.append((ids[0], move, render(tree, q)))
        points = [
            row
            for split, sha in zip(SIZES, key["sha"], strict=True)
            for row in rows(i, case, split, sha)
        ]
        actual = native(binary, points, [u["expression"]] + [s for _, _, s in candidates])
        check(actual[u["expression"]]["bits"] == u["bits"], "native drift")
        comparisons += len(candidates)
        entry = {"case": case, "grid": key["grid"], "selected_proof": u["proof"], "neighbors": []}
        for j, d, s in candidates:
            if actual[s]["bits"][0] != 128:
                continue
            check(not identity(u["expression"], s), "identical alternate")
            ref = witness.check(
                {
                    "id": str(case),
                    "target": u["expression"],
                    "expression": s,
                    "box": [[-0.9, 0.9]] * 3,
                }
            )
            check(ref["status"] == "disproved", "unresolved neighbor")
            entry["neighbors"].append(
                {
                    "index": j,
                    "step": d,
                    "expression": s,
                    "proof": identity(s, key["target"]),
                    "bits": actual[s]["bits"],
                    "vs_selected": ref,
                }
            )
        if not u["proof"]:
            # Inspect the radius of the actual winning vector in occurrence order.
            for mode in ("ind", "tied"):
                hits = [h for h in pr[mode]["hits"] if h["expr"] == u["expression"]]
                if not hits:
                    continue
                h = hits[0]
                center = pr[mode]["center"]
                entry["winner"] = {
                    "mode": mode,
                    "layout": h["order"],
                    "ulp_from_center": [
                        ulp_distance(a, b) for a, b in zip(h["p"], center, strict=True)
                    ],
                }
                break
        observed.append(entry)
    # Descriptive only. Intersect the prior outcomes with training-bit collisions.
    # No replacement, refit or new expression enters the closed policy records.
    flagged = {v["case"] for v in observed if v["neighbors"]}
    counts = {}
    for grid in (False, True):
        panel = [v for v in scores if v["grid"] == grid]
        drops = [v["arms"]["N"] for v in panel if v["case"] in flagged]
        kept = [v["arms"]["U"] for v in panel if v["case"] not in flagged and v["arms"]]
        counts["grid" if grid else "continuous"] = {
            "n": len(panel),
            "flags": len(drops),
            "proofs": sum(r["proof"] for r in drops + kept),
            "strict": sum(r["strict"] for r in drops + kept),
            "proof_losses": sum(
                v["arms"]["N"]["proof"] and not v["arms"]["U"]["proof"]
                for v in panel
                if v["arms"] and v["case"] not in flagged
            ),
            "strict_losses": sum(
                v["arms"]["N"]["strict"] and not v["arms"]["U"]["strict"]
                for v in panel
                if v["arms"] and v["case"] not in flagged
            ),
            "wrong_changes": sum(r["status"] == "matched" and not r["proof"] for r in kept),
        }
    return {
        "posthoc_retain_incumbent_if_flagged": counts,
        "changed": len(observed),
        "trials": comparisons,
        "screen": dict(attempts),
        "matches": sum(len(v["neighbors"]) for v in observed),
        "continuous": families,
        "ambiguous": [v for v in observed if v["neighbors"]],
        "errors": [v for v in observed if not v["selected_proof"]],
    }


if __name__ == "__main__":
    print(json.dumps(measure(*map(Path, sys.argv[1:])), allow_nan=False, indent=2, sort_keys=True))
