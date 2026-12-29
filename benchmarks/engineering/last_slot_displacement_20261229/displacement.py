"""Report lost final fits, grouped by the preselected translation pairs."""

import collections
import csv
import gzip
import json
import sys
from pathlib import Path

from analyze import decode, shape
from fixtures import schedule, stratum
from guard import route, trials
from run import HERE, check, final, result


def summarize(directory, audit):
    rank = json.loads((HERE / "selection.json").read_text())
    scanned = {r["case"]: r for r in rank["records"]}
    chosen = set(rank["selected"])
    raw = gzip.decompress((directory / "runs.jsonl.gz").read_bytes())
    records = {r["case"]: r for r in map(json.loads, raw.splitlines())}
    check(list(records) == [i for i, *_ in schedule()], "pair order")
    with (audit / "per_case.csv").open() as stream:
        counts = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(stream)}
    codes = decode(gzip.decompress((directory / "library.tsv.gz").read_bytes()).decode())
    pairs = {}
    by_group = {}
    costs = collections.Counter()
    old = []
    mismatches = []
    for parent in sorted(i for i in records if i % 2 == 0):
        group = stratum(parent)
        g = by_group.setdefault(group, collections.Counter())
        g["pairs"] += 1
        data = []
        basis = []
        for i in (parent, parent + 1):
            record = records[i]
            runs = record["runs"]
            if i % 2:
                check(
                    record["target"].startswith("(" + records[parent]["target"] + ")+"),
                    "translation",
                )
            state = route(record)
            outcome = {"reason": state["reason"], "id": i}
            if "T" in runs:
                t = trials(runs["T"])
                ids = [int(v[1]) for v in t]
                basis.append(ids)
                if i % 2 and parent in chosen:
                    check(scanned[i]["sha"] == record["sha"], "screen input")
                    if ids != scanned[i]["ids"]:
                        mismatches.append(i)
                slot = next(
                    (k + 1 for k, v in enumerate(ids) if codes[v] == shape(record["target"])), 0
                )
                outcome.update(first_matching_slot=slot, t_winner=int(result(runs["T"])[4]) + 1)
                if slot == 8:
                    g["last_shape_" + str(i % 2)] += 1
                check(final(runs["G"]) == final(runs[state["source"]]), "guard selection")
                for arm in "CRF":
                    if final(runs["T"]) != "." and final(runs[arm]) != final(runs["T"]):
                        check(
                            state["reason"] == "protected" and final(runs[arm]) == ".",
                            "unexpected loss",
                        )
                if state["reason"] == "protected":
                    old.append(
                        {
                            "case": i,
                            "target": record["target"],
                            "winner": final(runs["T"]),
                            "fit_attempts": [int(x[5]) for x in t],
                            "prefit": t[-1][10],
                            "proof": int(counts[i, "T"]["proof"]),
                            "strict": int(counts[i, "T"]["strict"]),
                            "relative": t[-1][7],
                            "retry_relative": {a: trials(runs[a])[-1][7] for a in "CRF"},
                        }
                    )
                if state["reason"] == "retry":
                    costs["ninth"] += 1
                    costs["attempts"] += state["extra"]
                    costs["evaluations"] += state["extra_eval"]
                costs["max_spent"] = max(costs["max_spent"], int(result(runs["G"])[3]))
            g[state["reason"] + "_" + str(i % 2)] += 1
            data.append(outcome)
        if len(basis) == 2:
            g["same_eight"] += int(basis[0] == basis[1])
            g["same_last"] += int(basis[0][-1] == basis[1][-1])
        g["both_protected"] += int(all(v["reason"] == "protected" for v in data))
        pairs[parent] = data
    return {
        "preselection_id_changes": mismatches,
        "groups": by_group,
        "work": costs,
        "losses": old,
        "pairs": pairs,
    }


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, indent=2))
