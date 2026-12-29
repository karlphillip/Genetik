"""Descriptive attribution on the saved schedule. This script cannot run fits."""

import csv
import gzip
import json
import random
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from analyze import arms_match, decode, shape
from fixtures import FAMILIES
from run import check, final, result


def trials(run):
    return [s.split("\t") for s in run["raw"].splitlines()[2:-1]]


def summarize(records, rows, lib):
    origins = Counter()
    opportunities = Counter()
    choices = Counter()
    choices_when_several = Counter()
    admissions = Counter()
    stalled = Counter()
    work = Counter()
    selected_after = Counter()
    pre = Counter()
    counts = Counter()
    last_cost = {a: [] for a in "TCRF"}
    details = []
    for r in records:
        case, runs = r["case"], r["runs"]
        if "T" not in runs:
            origins["shared_B"] += 1
            continue
        arms_match(runs, int(r["seed"]))
        t = trials(runs["T"])
        first = t[:7]
        capped = [i for i in range(2, 7) if int(first[i][5]) == 128]
        if any(float(v[7]) <= 1.0e-12 for v in first):
            reason = "prefix_success"
        elif not capped:
            reason = "no_capped_pair"
        else:
            reason = "substitute"
        origins[reason] += 1
        truth = shape(r["target"])
        matched = {i for i in range(2, 7) if lib[int(first[i][1])] == truth}
        chosen = {}
        for arm in "TCRF":
            a = rows[case, arm]
            eff = int(a["source_slot"])
            items = trials(runs[arm])
            check((eff != 7) == (reason == "substitute" and arm != "T"), "activation")
            work[arm] += int(a["losses"])
            pre[arm] += int(a["before_proof"])
            selected_after[arm] += int(a["proof"])
            counts[arm] += int(a["returned"])
            if reason != "substitute":
                check(
                    items == t and final(runs[arm]) == final(runs["T"]), "inactive result differs"
                )
                continue
            last = items[7]
            check(int(result(runs[arm])[4]) in (-1, 7), "changed prefix decision")
            last_cost[arm].append(int(last[5]))
            choices[arm] += int(lib[int(last[1])] == truth)
            if len(capped) > 1:
                choices_when_several[arm] += int(lib[int(last[1])] == truth)
            admissions[arm] += int(a["returned"])
            stalled[arm] += int(int(last[5]) == 128)
            chosen[arm] = {
                "source": eff,
                "attempts": int(last[5]),
                "returned": int(a["returned"]),
                "strict": int(a["strict"]),
                "proof": int(a["proof"]),
            }
        if reason == "substitute":
            opportunities[len(capped)] += 1
            details.append(
                {
                    "case": case,
                    "family": r["name"],
                    "grid": r["grid"],
                    "eligible": capped,
                    "compatible_prefix_pairs": sorted(matched),
                    "choices": chosen,
                }
            )

    attribution = {}
    for other in "TRF":
        attribution[other] = {}
        for m in ("proof", "strict", "returned"):
            gain = [v["case"] for v in details if v["choices"]["C"][m] > v["choices"][other][m]]
            loss = [v["case"] for v in details if v["choices"]["C"][m] < v["choices"][other][m]]
            attribution[other][m] = {"gain": gain, "loss": loss}
    return {
        "n": len(records),
        "route": origins,
        "work_excluding_B": work,
        "extensions_returned": counts,
        "winner_proofs_before_reconstruction": pre,
        "winner_proofs_after_reconstruction": selected_after,
        "capped_pair_histogram": opportunities,
        "compatible_available": sum(
            bool(set(e["eligible"]) & set(e["compatible_prefix_pairs"])) for e in details
        ),
        "compatible_chosen": choices,
        "compatible_chosen_when_several": choices_when_several,
        "source_agreement_with_C": {
            k: sum(v["choices"]["C"]["source"] == v["choices"][k]["source"] for v in details)
            for k in "RF"
        },
        "last_slot_returns_when_triggered": admissions,
        "last_slot_median_attempts_when_triggered": {
            a: median(v) if v else None for a, v in last_cost.items()
        },
        "last_slot_capped_when_triggered": stalled,
        "C_changes": attribution,
        "details": details,
    }


def uncertainty(records, rows):
    """Descriptive stratified percentile intervals on the scheduled primary cases."""
    groups = []
    for family in FAMILIES[:6]:
        for grid in (False, True):
            group = sorted(r["case"] for r in records if r["name"] == family and r["grid"] == grid)
            check(len(group) == 28, "stratum")
            groups.append(group)
    out = {}
    for metric in ("proof", "strict"):
        for arm in "TRF":
            rng = random.Random(741133)
            deltas = [
                [int(rows[i, "C"][metric]) - int(rows[i, arm][metric]) for i in g] for g in groups
            ]
            draws = sorted(sum(sum(rng.choices(a, k=len(a))) for a in deltas) for _ in range(10000))
            out[metric + "_C_" + arm] = {
                "net": sum(map(sum, deltas)),
                "interval95_counts": [draws[249], draws[9749]],
            }
    return out


def inspect(panel, audit):
    with (audit / "per_case.csv").open() as fh:
        rows = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(fh)}
    with gzip.open(panel / "runs.jsonl.gz", "rb") as stream:
        records = [json.loads(line) for line in stream]
    check(len(records) == 480 and len(rows) == 2400, "full coverage")
    lib = decode(gzip.decompress((panel / "library.tsv.gz").read_bytes()).decode())
    groups = {
        "primary": FAMILIES[:6],
        "supported": FAMILIES[6:8],
        "excluded": FAMILIES[8:10],
        "offset": FAMILIES[10:13],
        "transfer": FAMILIES[13:],
    }
    summaries = {
        k: summarize([r for r in records if r["name"] in names], rows, lib)
        for k, names in groups.items()
    }
    summaries["primary"]["exploratory_bootstrap"] = uncertainty(records, rows)
    return summaries


if __name__ == "__main__":
    print(
        json.dumps(
            inspect(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, allow_nan=False, indent=2
        )
    )
