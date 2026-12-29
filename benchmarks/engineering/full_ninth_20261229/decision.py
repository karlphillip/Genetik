"""Second pass over raw trials, assessment rows and the frozen PLAN.md gates."""

import csv
import gzip
import json
import math
import sys
from pathlib import Path

from fixtures import CONTROL, alternatives, schedule
from run import check, digest, final, result


def tests(winners):
    # Probability-ordering implementation of the conditional binomial test.
    out = {}
    for a in "JR":
        wins, losses, ties = winners[a]
        n = wins + losses
        observed = math.comb(n, wins)
        p = sum(x for x in (math.comb(n, k) for k in range(n + 1)) if x <= observed) / (2**n)
        out[a] = {"wins": wins, "losses": losses, "ties": ties, "net": wins - losses, "p": p}
    lo, hi = sorted(out.values(), key=lambda x: x["p"])
    lo["holm"] = min(1.0, lo["p"] * 2)
    hi["holm"] = max(lo["holm"], hi["p"])
    return out


def inspect(runs, seed):
    """Recover eligibility from actual charges and require a common eight-fit prefix."""
    observed = {}
    prefix = None
    for a, item in runs.items():
        if a == "B":
            continue
        trials = [s.split("\t") for s in item["raw"].splitlines()[2:-1]]
        counts = [int(t[5]) for t in trials]
        if prefix is None:
            prefix = trials[:8]
        check(len(prefix) == 8 and trials[:8] == prefix, "ordinary fits changed")
        check(all(int(t[13]) == 128 and 1 <= int(t[5]) <= 128 for t in prefix), "ordinary cap")
        passing = [j for j, t in enumerate(prefix) if float(t[7]) <= 1.0e-12]
        sources = [j for j in range(2, 7) if counts[j] == 128]
        slack = 1024 - sum(counts[:8])
        which = 8
        cap = 0
        if not passing and sources and a != "T" and (a != "J" or slack > 0):
            which = sources[seed % len(sources) if a == "R" else 0]
            cap = min(128, slack) if a == "J" else 128
        check(len(trials) == 8 + int(cap > 0), "unexpected start count")
        if cap:
            check(
                int(trials[8][13]) == cap
                and 0 < counts[8] <= cap
                and trials[8][:5] == prefix[which][:5],
                "retry source or charge",
            )
        charge = sum(counts)
        check(charge == int(result(item)[3]) and charge <= (1024 if a in "TJ" else 1152), "charge")
        if passing:
            index = min(passing, key=lambda j: float(prefix[j][8]))
            check(
                final(item) == prefix[index][12] and int(result(item)[4]) == index,
                "original admission displaced",
            )
        observed[a] = {
            "attempts": charge,
            "headroom": slack,
            "candidates": len(sources),
            "source": which if cap else None,
            "cap": cap,
            "used": counts[8] if cap else 0,
            "stop": trials[8][14] if cap else None,
            "excess": max(0, charge - 1024),
            "ordinary": bool(passing),
        }
    if "R" in observed:
        check(observed["R"]["cap"] == observed["N"]["cap"], "control budget")
        if observed["J"]["cap"] == 128:
            check(
                final(runs["J"]) == final(runs["N"]) and observed["J"] == observed["N"],
                "full grant differs",
            )
    return observed


def recount(folder, audit):
    meta = json.loads((folder / "meta.json").read_text())
    check(not meta["test"] and meta["complete"], "incomplete")
    check(
        digest(gzip.decompress((folder / "runs.jsonl.gz").read_bytes())) == meta["training_sha"],
        "training log",
    )

    def read(key):
        return map(
            json.loads, gzip.decompress((folder / (key + ".jsonl.gz")).read_bytes()).splitlines()
        )

    with (audit / "per_case.csv").open() as f:
        csv_rows = list(csv.DictReader(f))
    index = {(int(x["case"]), x["arm"]): x for x in csv_rows}
    plan = schedule()
    check(
        len(index) == len(csv_rows) == sum(1 + len(alternatives(i)) for i, _, _ in plan), "arm keys"
    )
    hashes = set()
    grouped = {}
    calls = 0
    for (i, name, _), row, score in zip(plan, read("runs"), read("scores"), strict=True):
        check(
            i == row["case"] == score["case"]
            and row["sha"] == score["sha"][0]
            and "failure" not in row,
            "case",
        )
        hashes.add(row["sha"])
        runs = row["runs"]
        calls += len(runs)
        actual = inspect(runs, int(row["seed"]))
        values = {}
        for a in "B" + alternatives(i):
            v = index[i, a]
            turn = a if a in runs else "B"
            evals = score["scores"].get(turn)
            cpu = runs["B"]["cpu"] + (0 if turn == "B" else runs[a]["cpu"])
            check(0 < cpu == float(v["cpu"]) <= 6, "inclusive CPU")
            check(bool(evals) == (final(runs[turn]) != "."), "missing score")
            if evals:
                check(evals["expression"] == final(runs[turn]), "wrong model")
            valid = bool(evals) and all(
                t is not None and math.isfinite(t) and t >= 0 for t in evals["mse"]
            )
            strict = valid and max(evals["mse"][:3]) <= 1e-24
            check(
                int(v["returned"]) == bool(evals)
                and int(v["strict"]) == strict
                and int(v["invalid"]) == (bool(evals) and not valid),
                "endpoint",
            )
            check(turn == "B" or int(v["losses"]) == actual[a]["attempts"], "loss total")
            values[a] = {k: int(v[k]) for k in ("proof", "strict", "invalid", "returned")}
            values[a]["cpu"] = cpu
        key = CONTROL.get(str(i), {}).get("group", "fresh")
        grouped.setdefault(key, []).append(
            {"id": i, "family": name, "work": actual, "values": values}
        )
    check(len(hashes) == len({i for i, _, _ in plan}) == 497, "distinct cases")
    summary = json.loads((audit / "summary.json").read_text())
    result_group = {}
    for group, rows in grouped.items():
        totals = {}
        for a in rows[0]["values"]:
            stats = {
                k: sum(r["values"][a][k] for r in rows)
                for k in ("proof", "strict", "returned", "invalid", "cpu")
            }
            work = [r["work"][a] for r in rows if a in r["work"]]
            stats.update({k: sum(x[k] for x in work) for k in ("attempts", "used", "excess")})
            stats.update(
                {
                    "max": max((x["attempts"] for x in work), default=0),
                    "over": sum(x["excess"] > 0 for x in work),
                    "retries": sum(x["cap"] > 0 for x in work),
                    "partial": sum(0 < x["cap"] < 128 for x in work),
                }
            )
            totals[a] = stats
            ref = summary["groups"][group][a]
            for k in ("proof", "strict", "invalid", "returned", "cpu"):
                check(stats[k] == ref[k], "summary")
            if a != "B":
                check(stats["attempts"] == ref["attempts"], "attempt sum")
        result_group[group] = totals
    new = grouped["fresh"]

    def ids(a, metric, delta):
        return [r["id"] for r in new if r["values"]["N"][metric] - r["values"][a][metric] == delta]

    discord = {
        a: {
            metric: {"wins": ids(a, metric, 1), "losses": ids(a, metric, -1)}
            for metric in ("proof", "strict", "returned")
        }
        for a in "TJR"
    }
    primary = tests({a: [len(ids(a, "proof", s)) for s in (1, -1, 0)] for a in "JR"})
    check(primary == summary["primary"], "paired statistics")
    old = result_group["archive"]["N"]
    legacy = {r["id"]: r for r in grouped["legacy"]}
    n = result_group["fresh"]["N"]
    j = result_group["fresh"]["J"]
    gates = {
        "complete": calls == summary["calls"]
        and len(new) == 256
        and len(grouped["archive"]) == 192,
        "archive": old["attempts"] == 139391
        and old["over"] == 18
        and old["proof"] == 98
        and old["strict"] == 135
        and all(k not in ("expression", "choices", "score") for _, k in summary["control_drift"]),
        "controls": result_group["regression"]["N"]["proof"] == 13
        and result_group["stress"]["N"]["proof"] == 15,
        "legacy": all(
            legacy[i]["values"][a]["proof"] == 1
            for i in [131900332, 131900430, 131900440]
            for a in "JN"
        )
        and legacy[131901113]["work"]["J"]["headroom"]
        == legacy[131901113]["work"]["J"]["cap"]
        == 0,
        "preservation": all(not discord[a][m]["losses"] for m in ("proof", "strict") for a in "TJ"),
        "accuracy": primary["J"]["net"] >= 6
        and primary["R"]["net"] > 0
        and max(p["holm"] for p in primary.values()) < 0.05,
        "valid": all(not g["N"]["invalid"] for g in result_group.values()),
        "cost": n["cpu"] <= 1.1 * j["cpu"] and n["attempts"] <= 1.1 * j["attempts"],
        "limits": meta["resources"]["cpu"] <= 800
        and meta["resources"]["elapsed"] <= 1200
        and meta["resources"]["largest_child_rss_KiB"] <= 524288,
    }
    details = {
        r["id"]: r["work"]
        for bucket in grouped.values()
        for r in bucket
        if r["work"].get("N", {}).get("cap")
    }
    return {
        "gates": gates,
        "passes": all(gates.values()),
        "groups": result_group,
        "paired": primary,
        "fresh_discordances": discord,
        "live_retries": details,
        "drift": summary["control_drift"],
        "calls": calls,
    }


if __name__ == "__main__":
    print(json.dumps(recount(*map(Path, sys.argv[1:])), sort_keys=True, indent=2, allow_nan=False))
