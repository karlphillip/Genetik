"""Independently check the loss ledger and derive scheduled comparisons offline."""

import csv
import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from fixtures import CONTROL, schedule

ARMS = "BTFGJVW"


def verify(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_route(base, alt, draw, arm):
    prefix = [x.split("\t") for x in base["raw"].splitlines()[2:-1]]
    data = [x.split("\t") for x in alt["raw"].splitlines()[2:-1]]
    verify(len(prefix) == 8 and data[:8] == prefix, "original eight calls")
    spent = sum(int(t[5]) for t in prefix)
    verify(0 < spent <= 1024, "spent")
    candidates = [n for n in range(2, 7) if prefix[n][5] == "128"]
    admitted = any(float(r[7]) <= 1.0e-12 for r in prefix)
    if admitted or not candidates or spent == 1024 or (arm == "G" and spent > 896):
        verify(len(data) == 8, "unexpected retry")
        return {"source": 0, "cap": 0, "used": 0}
    cap = min(128, 1024 - spent)
    verify(len(data) == 9, "missing retry")
    last = data[-1]
    if arm == "V":
        origin = min(candidates, key=lambda k: float(prefix[k][7]))
    elif arm == "W":
        origin = candidates[draw % len(candidates)]
    else:
        origin = candidates[0]
    verify(last[1] == prefix[origin][1], "source")
    verify(int(last[13]) == cap and 0 < int(last[5]) <= cap, "grant")
    return {
        "source": origin + 1,
        "cap": cap,
        "used": int(last[5]),
        "evaluations": int(last[9]),
        "stop": last[14],
    }


def paired(cases, stats, a, b, m):
    delta = [int(stats[x, a][m]) - int(stats[x, b][m]) for x in cases]
    w = delta.count(1)
    l = delta.count(-1)
    result = {"wins": w, "losses": l, "ties": len(cases) - w - l, "net": w - l}
    if m == "proof":
        result["p"] = min(
            1, 2 * sum(math.comb(w + l, k) for k in range(min(w, l) + 1)) / 2 ** (w + l)
        )
    return result


def analyze(directory, audit):
    with (audit / "per_case.csv").open() as f:
        rows = list(csv.DictReader(f))
    stats = {(int(r["case"]), r["arm"]): r for r in rows}
    keys = [i for i, *_ in schedule()]
    verify(
        len(rows) == len(set(keys)) * 7 and set(stats) == {(k, a) for k in keys for a in ARMS},
        "record set",
    )

    def read(name):
        return list(
            map(
                json.loads,
                gzip.decompress((directory / (name + ".jsonl.gz")).read_bytes()).splitlines(),
            )
        )

    fresh = [i for i in keys if str(i) not in CONTROL]
    verify(len(fresh) == 192 and len(keys) == 210, "fresh count")
    paths = {}
    inherited = []
    b_attempts = Counter()
    for i, r, s in zip(keys, read("runs"), read("scores"), strict=True):
        verify(i == r["case"] == s["case"], "order")
        runs = r["runs"]
        b_attempts["fresh" if i in fresh else "control"] += int(runs["B"]["raw"].split("\t")[4])
        if "T" not in runs:
            inherited.append(i)
            continue
        paths[i] = {}
        for a, v in runs.items():
            row = stats[i, a]
            model = s["scores"].get(a, {}).get("expression", ".")
            if a == "B":
                verify(model == v["raw"].split("\t")[6], "baseline")
                continue
            terms = [line.split("\t") for line in v["raw"].splitlines()[2:-1]]
            done = v["raw"].splitlines()[-1].split("\t")
            attempts = sum(int(t[5]) for t in terms)
            verify(int(row["losses"]) == attempts == int(done[3]) <= 1024, "attempt total")
            verify(all(0 < int(t[5]) <= int(t[13]) <= 128 for t in terms), "attempt bound")
            candidate = min(
                ((float(t[8]), k) for k, t in enumerate(terms) if float(t[7]) <= 1e-12),
                default=(math.inf, -1),
            )[1]
            verify(
                int(done[4]) == candidate
                and model == done[5] == (terms[candidate][12] if candidate >= 0 else "."),
                "chosen expression",
            )
            verify((candidate >= 0) == bool(int(row["returned"])), "admission")
            if candidate >= 0:
                mse = s["scores"][a]["mse"]
                valid = all(m is not None and math.isfinite(m) for m in mse)
                verify((valid and max(mse[:3]) <= 1e-24) == bool(int(row["strict"])), "score")
            if a in "GJVW":
                paths[i][a] = check_route(runs["T"], v, int(r["seed"]), a)
                if "T" in s["scores"]:
                    verify(s["scores"]["T"] == s["scores"].get(a), "lost T")
        if "G" in s["scores"]:
            verify(s["scores"]["G"] == s["scores"].get("J"), "lost G")
        if paths[i]["J"]["cap"] == 128:
            verify(
                runs["G"]["raw"].rsplit("\t", 2)[0] == runs["J"]["raw"].rsplit("\t", 2)[0],
                "full retry",
            )

    def panel(ids):
        out = {}
        for a in ARMS:
            records = [stats[x, a] for x in ids]
            out[a] = {
                m: sum(int(r[m]) for r in records)
                for m in ("returned", "proof", "strict", "invalid")
            }
            costs = [float(r["cpu"]) for r in records]
            out[a].update(cpu=sum(costs), median_cpu=median(costs), peak_cpu=max(costs))
            if a in "GJVW":
                trials = [paths[k][a] for k in ids if k in paths and paths[k][a]["cap"]]
                sub = [k for k in ids if k in paths and 0 < paths[k][a]["cap"] < 128]
                out[a].update(
                    starts=len(trials),
                    partial_count=len(sub),
                    partial_proofs=[i for i in sub if stats[i, a]["proof"] == "1"],
                    partial_strict=[i for i in sub if stats[i, a]["strict"] == "1"],
                    extra_evals=sum(v["evaluations"] for v in trials),
                    extra_spent=sum(v["used"] for v in trials),
                    partial_stops=Counter(paths[k][a]["stop"] for k in sub),
                )
        return out

    by_group = {"fresh": panel(fresh), "controls": panel([i for i in keys if i not in fresh])}
    comparisons = {
        a + b: {m: paired(fresh, stats, a, b, m) for m in ("proof", "strict", "returned")}
        for a, b in ("JG", "JT", "JF", "JV", "JW", "VW", "VG", "WG", "FT")
    }
    previous = 0
    for j, key in enumerate(sorted(("JG", "JT", "JF"), key=lambda k: comparisons[k]["proof"]["p"])):
        p = comparisons[key]["proof"]
        previous = max(previous, min(1, p["p"] * (3 - j)))
        p["holm"] = previous
    fresh_counts = by_group["fresh"]
    gates = {
        "fresh_addition": comparisons["JG"]["proof"]["wins"] > 0,
        "earlier_primary": all(
            stats[i, "J"]["proof"] == "1" for i in (131900332, 131900430, 131900440)
        ),
        "counterexample": all(stats[133900028, a]["proof"] == "1" for a in "TGJVW")
        and stats[133900028, "F"]["returned"] == "0",
        "zero_budget": all(paths[131901113][a]["cap"] == 0 for a in "GJVW"),
        "no_invalid": all(r["invalid"] == "0" for r in rows),
        "excluded": all(
            r["returned"] == "0"
            for r in rows
            if r["family"] == "triple_sin" and int(r["case"]) in fresh
        ),
        "cpu": all(fresh_counts["J"]["cpu"] <= 1.10 * fresh_counts[a]["cpu"] for a in "GF"),
    }
    return {
        "panels": by_group,
        "compared": comparisons,
        "checks": gates,
        "retries": paths,
        "shared_B_attempts": b_attempts,
        "inherited": inherited,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            analyze(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, indent=2, allow_nan=False
        )
    )
