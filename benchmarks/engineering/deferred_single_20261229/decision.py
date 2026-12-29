"""Audit final-slot decisions directly from the raw trials, then apply PLAN.md."""

import csv
import gzip
import json
import math
import sys
from pathlib import Path

from fixtures import CONTROL, schedule
from run import check, final, result

ARMS = "BTFJDW"


def paired(rows, arm, key="proof"):
    wins = [r["case"] for r in rows if r["D"][key] > r[arm][key]]
    losses = [r["case"] for r in rows if r["D"][key] < r[arm][key]]
    n = len(wins) + len(losses)
    p = min(1.0, sum(math.comb(n, i) for i in range(min(len(wins), len(losses)) + 1)) * 2 / (2**n))
    return {
        "wins": wins,
        "losses": losses,
        "net": len(wins) - len(losses),
        "ties": len(rows) - n,
        "p": p,
    }


def events(entry):
    r = entry["runs"]
    if "T" not in r:
        return ["inherited"]

    def read(arm):
        return [s.split("\t") for s in r[arm]["raw"].splitlines()[2:-1]]

    t = read("T")
    admitted = {i for i, v in enumerate(t) if float(v[7]) <= 1.0e-12}
    capped = [i for i in range(2, 7) if int(t[i][5]) == 128]
    replace = bool(capped) and admitted.issubset({1})
    out = ["routed"]
    if 1 in admitted:
        out.append("second_admitted")
    if result(r["T"])[4] == "1":
        out.append("second_won")
    if admitted == {1}:
        out.append("second_only")
    if admitted == {7}:
        out.append("sixth_pair_only")
    if result(r["T"])[4] == "7" and final(r["F"]) != final(r["T"]):
        out.append("F_displaced_sixth")
    for arm in "DW":
        seq = read(arm)
        check(len(seq) == 8 and seq[:7] == [t[0], *t[2:]], "retained pairs")
        if replace:
            src = capped[0 if arm == "D" else int(entry["seed"]) % len(capped)]
            check(
                seq[7][:5] == t[src][:5] and seq[7][10] != t[src][10] and seq[7][13] == "128",
                "wrong retry",
            )
        else:
            check(seq[7] == t[1] and final(r[arm]) == final(r["T"]), "second solo retention")
    if replace:
        out.append("swapped")
        if 1 in admitted:
            out.append("displaced_admitted_second")
        if len(capped) > 1:
            out.append("multiple_sources")
        if read("D")[7][1] != read("W")[7][1]:
            out.append("different_sources")
        if final(r["D"]) != ".":
            out.append("D_retry_admitted")
    return out


def recount(directory, audit):
    meta = json.loads((directory / "meta.json").read_text())
    check(not meta["test"] and meta["complete"], "incomplete panel")
    with (audit / "per_case.csv").open() as f:
        rows = list(csv.DictReader(f))
    plan = schedule()
    check(len({i for i, _, _ in plan}) == len(plan), "duplicate cases")
    check(
        [(int(v["case"]), v["arm"]) for v in rows] == [(i, a) for i, _, _ in plan for a in ARMS],
        "panel order",
    )
    by = {(int(v["case"]), v["arm"]): v for v in rows}
    groups = {"controls": [], "challenge": [], "fresh": []}

    def raw(name):
        return map(
            json.loads,
            gzip.decompress((directory / (name + ".jsonl.gz")).read_bytes()).splitlines(),
        )

    calls = 0
    for (i, family, _), item, score in zip(plan, raw("runs"), raw("scores"), strict=True):
        check(i == item["case"] == score["case"] and "failure" not in item, "raw binding")
        calls += len(item["runs"])
        group = (
            "controls" if str(i) in CONTROL else ("challenge" if family == "challenge" else "fresh")
        )
        rec = {"case": i, "events": events(item)}
        for a in ARMS:
            v = by[i, a]
            model = a if a in item["runs"] else "B"
            r = item["runs"][model]
            s = score["scores"].get(model)
            check((final(r) != ".") == bool(s), "output")
            if s:
                check(final(r) == s["expression"], "expression")
            valid = s and all(k is not None and math.isfinite(k) and k >= 0 for k in s["mse"])
            strict = int(bool(valid and max(s["mse"][:3]) <= 1e-24))
            check(int(v["returned"]) == bool(s) and int(v["strict"]) == strict, "endpoint")
            check(int(v["invalid"]) == int(bool(s and not valid)), "invalid")
            if model != "B":
                trials = [z.split("\t") for z in r["raw"].splitlines()[2:-1]]
                used = sum(int(t[5]) for t in trials)
                check(
                    used == int(v["losses"]) <= 1024
                    and all(0 < int(t[5]) <= int(t[13]) <= 128 for t in trials),
                    "charge",
                )
                check(len(trials) == 8 or (len(trials) == 9 and a == "J"), "start count")
            inclusive = item["runs"]["B"]["cpu"] + (0 if model == "B" else r["cpu"])
            check(0 < inclusive == float(v["cpu"]) <= 6, "inclusive CPU")
            rec[a] = {k: int(v[k]) for k in ("proof", "strict", "returned", "invalid")}
            rec[a]["cpu"] = inclusive
        groups[group].append(rec)
    report = {"calls": calls}
    for key, rs in groups.items():
        report[key] = {
            "n": len(rs),
            "events": {
                e: [r["case"] for r in rs if e in r["events"]]
                for e in sorted({s for r in rs for s in r["events"]})
            },
            "D_vs": {
                a: {k: paired(rs, a, k) for k in ("proof", "strict", "returned")} for a in "TFJW"
            },
            "totals": {
                a: {
                    k: sum(r[a][k] for r in rs)
                    for k in ("proof", "strict", "returned", "invalid", "cpu")
                }
                for a in ARMS
            },
        }
    fresh = report["fresh"]
    primary = sorted([fresh["D_vs"][a]["proof"] for a in "JW"], key=lambda t: t["p"])
    primary[0]["holm"] = min(1.0, primary[0]["p"] * 2)
    primary[1]["holm"] = max(primary[1]["p"], primary[0]["holm"])
    drift = json.loads((audit / "summary.json").read_text())["control_drift"]
    usage = meta["resources"]
    gates = {
        "full_panel": [report[k]["n"] for k in ("controls", "challenge", "fresh")] == [13, 32, 192],
        "controls": all(r["D"]["proof"] for r in groups["controls"])
        and not any(k != "loss" for i, a, k in drift),
        "challenge_preservation": all(
            not v["losses"] for v in report["challenge"]["D_vs"]["T"].values()
        ),
        "fresh_preservation": all(
            not fresh["D_vs"][a][k]["losses"] for a in "TJF" for k in ("proof", "strict")
        ),
        "fresh_gain": fresh["D_vs"]["J"]["proof"]["net"] >= 5,
        "both_comparisons": all(p["net"] > 0 and p["holm"] < 0.05 for p in primary),
        "no_invalid": all(r["D"]["invalid"] == 0 for rs in groups.values() for r in rs),
        "cpu": fresh["totals"]["D"]["cpu"] <= 1.15 * fresh["totals"]["T"]["cpu"],
        "resources": usage["cpu"] <= 800
        and usage["elapsed"] <= 1200
        and usage["largest_child_rss_KiB"] <= 524288,
    }
    report["gates"] = gates
    report["passes"] = all(gates.values())
    return report


if __name__ == "__main__":
    print(json.dumps(recount(*map(Path, sys.argv[1:])), sort_keys=True, indent=2, allow_nan=False))
