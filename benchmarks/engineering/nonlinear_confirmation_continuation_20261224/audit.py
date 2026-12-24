"""Read-only replay of compact evidence at 16691cc. No search or scoring."""
import argparse
import csv
import json
import math
from decimal import Decimal
from pathlib import Path
from statistics import median

FIRST = 2026129401
PAUSED = 2026129527
FAMILIES = {"log_radical": range(FIRST, FIRST + 40), "exp_product3": range(PAUSED - 26, PAUSED + 14)}
SCHEDULE = {s: f for f, seeds in FAMILIES.items() for s in seeds}
DONE = set(SCHEDULE) - {FIRST} - set(range(PAUSED, PAUSED + 14))
POOLS = ("full", "top32")
EPS = 1e-12


def check(ok, issue):
    if not ok:
        raise ValueError(issue)


def table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def key_rows(rows, key):
    result = {}
    for row in rows:
        k = key(row)
        check(k not in result, f"duplicate row {k}")
        result[k] = row
    return result


def error(value):
    x = float(value)
    check(x >= 0, "negative or NaN score")
    return x  # positive infinity is the published invalid-prediction marker


def exact(w, l):
    n = w + l
    return min(1., 2 * sum(math.comb(n, i) for i in range(min(w, l) + 1)) / 2**n)


def paired(pairs):
    w = sum(a and not b for a, b in pairs)
    l = sum(b and not a for a, b in pairs)
    return dict(n=len(pairs), full=sum(a for a, b in pairs), top32=sum(b for a, b in pairs),
                wins=w, losses=l, ties=len(pairs)-w-l, net=w-l, descriptive_p=exact(w, l))


def archive(root):
    data = root / "archive-replay"
    rows = [r for r in table(data / "paired.tsv") if r["arm"] == "SdivScale"]
    index = key_rows(rows, lambda r: (r["pool"], int(r["seed"])))
    ids = [base+i for base in (2026127201, 2026128201) for i in range(20)]
    check(set(index) == {(p, i) for p in ("0", "32") for i in ids}, "archive ID set")
    hits = {}
    for k, r in index.items():
        hits[k] = max(error(r["training"]), error(r["interpolation"])) <= EPS
        check(hits[k] == int(r["joint"]), f"archive label {k}")
    with (data / "witnesses.jsonl").open() as stream:
        witnesses = key_rows(map(json.loads, stream), lambda r: r["id"])
    check(set(witnesses) == {f"{p}/{i}" for p, i in index}, "archive witness IDs")
    return dict(primary=paired([(hits["0", i], hits["32", i]) for i in ids]),
                recorded_disproofs={label: sum(witnesses[f"{p}/{i}"]["status"] == "disproved"
                                               for i in ids)
                                     for label, p in zip(POOLS, ("0", "32"))})


def summarize(rows, n):
    hits, wider = {}, {}
    result = {}
    missing = n - len(rows)
    check(missing >= 0, "too many observations")
    for p in POOLS:
        scores = [[error(r[f"{p}_{split}_mse"]) for r in rows]
                  for split in ("training", "interpolation", "wider")]
        train, interp, wider[p] = scores
        hits[p] = [max(a, b) <= EPS for a, b in zip(train, interp)]
        check(hits[p] == [int(r[p + "_hit"]) for r in rows], f"{p} label mismatch")
        result[p] = dict(all_three=sum(h and x <= EPS for h, x in zip(hits[p], wider[p])),
                         invalid_interpolation=sum(map(math.isinf, interp)),
                         invalid_wider=sum(map(math.isinf, wider[p])), median_wider=median(wider[p]))
    stats = paired(list(zip(hits["full"], hits["top32"])))
    worst = max(exact(stats["wins"]+a, stats["losses"]+b)
                for a in range(missing+1) for b in range(missing-a+1))
    result.update(observed=stats, missing=missing, min_net=stats["net"]-missing,
                  max_net=stats["net"]+missing, max_hypothetical_p=worst,
                  max_wider_ratio=median(wider["full"] + [math.inf]*missing)
                  / max(EPS, median(wider["top32"] + [0.]*missing)))
    return result


def expected_jobs(seed):
    if seed != FIRST and seed != PAUSED and seed not in DONE:
        return []
    names = [f"trace-{seed}", f"pairs-{seed}"]
    if seed == PAUSED:
        return names
    if seed == FIRST:
        return names + [f"refit-{seed}-full-fixed"]
    for p in (POOLS if seed % 2 else POOLS[::-1]):
        for mode in ("fixed" if p == "full" else "fixed-primary", "cpu-primary"):
            names.append(f"refit-{seed}-{p}-{mode}")
    return names


def audit(root):
    base = root / "fresh-confirmation"
    jobs = key_rows(table(base / "process-accounting.tsv"), lambda r: r["name"])
    check(list(jobs) == [j for i in SCHEDULE for j in expected_jobs(i)], "child schedule/order")
    for name, row in jobs.items():
        check(int(row["exit"]) == int(name == f"refit-{FIRST}-full-fixed"), name)
        for k in ("cpu_s", "wall_s"):
            check(math.isfinite(error(row[k])), name)
    records = key_rows(table(base / "completed-primary.tsv"), lambda r: int(r["seed"]))
    datasets = key_rows(table(base / "datasets.tsv"), lambda r: int(r["seed"]))
    arms = key_rows(table(base / "arms.tsv"), lambda r: (int(r["seed"]), r["pool"]))
    check(set(records) == set(datasets) == DONE, "dataset IDs")
    check(set(arms) == {(i, p) for i in DONE for p in POOLS}, "arm IDs")
    gross = []
    for (i, p), r in arms.items():
        check(all(x["family"] == SCHEDULE[i] for x in (records[i], datasets[i], r)), f"family {i}")
        trace, screen, refit = [Decimal(jobs[k]["cpu_s"]) for k in
                                (f"trace-{i}", f"pairs-{i}", f"refit-{i}-{p}-cpu-primary")]
        part = Decimal(r["screen_and_shared_cpu_s"])
        total = trace + part + refit
        check(trace == Decimal(r["trace_cpu_s"]) == Decimal(datasets[i]["trace_cpu_s"])
              and screen == Decimal(datasets[i]["pair_process_cpu_s"])
              and 0 <= part == Decimal(datasets[i][p+"_screen_cpu_s"]) <= screen
              and refit == Decimal(r["refit_process_cpu_s"])
              and total == Decimal(r["total_cpu_s"]) <= Decimal(r["ceiling_s"]) == 6
              and r["within_ceiling"] == "1", f"accounting {i}/{p}")
        gross.append(trace + screen + refit)
    stats = {f: summarize([records[i] for i in ids if i in DONE], len(ids))
             for f, ids in FAMILIES.items()}
    stats["pooled"] = summarize(list(records.values()), len(SCHEDULE))
    return dict(archive=archive(root), fresh=stats, child_count=len(jobs),
                child_cpu_s=str(sum(Decimal(r["cpu_s"]) for r in jobs.values())),
                summed_wall_s=str(sum(Decimal(r["wall_s"]) for r in jobs.values())),
                max_arm_cpu_s=str(max(Decimal(r["total_cpu_s"]) for r in arms.values())),
                max_arm_including_both_screens_s=str(max(gross)),
                failed_no_retry=FIRST, stopped_before_refits=PAUSED,
                untouched=sorted(set(SCHEDULE)-DONE-{FIRST, PAUSED}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="directory containing the pinned PLAN.md")
    print(json.dumps(audit(parser.parse_args().input), indent=2, allow_nan=False))
