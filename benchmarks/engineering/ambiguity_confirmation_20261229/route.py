"""Audit the recorded B/N policy and actual retry budget independently of the trainer."""

import math

from bindings import Library
from dataset import check, digest


def library(folder, meta):
    data = (folder / "library.tsv").read_bytes()
    check(digest(data) == meta["library_hash"], "basis binding")
    obj = {"main": [], "side": []}
    for line in data.decode().splitlines():
        key, s = line.split("\t")
        obj[key].append(s)
    check((len(obj["main"]), len(obj["side"])) == (1152, 45), "basis dimensions")
    return Library(obj, [])


def verify_route(rec, code):
    runs = rec["runs"]
    check(all(0 < x["cpu"] <= 3 and 0 < x["elapsed"] <= 10 for x in runs.values()), "native cost")
    base = runs["B"]["raw"].strip().split("\t")
    check(
        len(base) == 8
        and base[0] == "base"
        and base[1] in ("accepted", "residual")
        and 0 <= int(base[2]) <= 599352
        and 0 <= int(base[3]) <= 12
        and 0 <= int(base[4]) <= 1536,
        "B",
    )
    n = base[1] == "residual"
    check(
        n == (base[-2] == ".")
        and set(runs) == ({"B", "N"} if n else {"B"})
        and rec["source"] == ("N" if n else "B"),
        "route",
    )
    s = rec["expression"]
    if s != ".":
        w = rec["worker"]
        check(
            0 < w["cpu"] <= 8
            and 0 < w["elapsed"] <= 15
            and w["cpu"] + sum(x["cpu"] for x in runs.values()) <= 10,
            "worker cost",
        )
    if not n:
        check(s == base[-2], "B selection")
        return
    parts = [v.split("\t") for v in runs["N"]["raw"].splitlines()]
    trials = parts[2:-1]
    check(
        len(trials) in (8, 9)
        and [r[0] for r in parts] == ["pool", "pool"] + ["trial"] * len(trials) + ["final"],
        "starts",
    )
    groups = [list(map(int, p[1:])) for p in parts[:2]]
    check(
        [len(p) for p in groups] == [len(set(p)) for p in groups] == [32, 128]
        and all(
            0 <= idx < 52992 and (idx % 46 == 45) == (i == 0)
            for i, g in enumerate(groups)
            for idx in g
        ),
        "pool",
    )
    for group in [trials[:2], trials[2:8]]:
        order = [(float(t[4]), int(t[2])) for t in group]
        check(order == sorted(order), "rank")
    admissible = []
    for i, t in enumerate(trials):
        idx, rank = int(t[1]), int(t[2])
        check(0 <= rank < len(groups[i >= 2]) and groups[i >= 2][rank] == idx, "rank binding")
        code.bind(idx, t[10], i == 8)
        check(
            len(t) == 15 and 0 < int(t[5]) <= int(t[13]) == 128 and 0 < int(t[9]) <= 100000,
            "trial cost",
        )
        check(all(math.isfinite(float(t[k])) for k in (3, 4, 6, 7, 8)), "trial score")
        if float(t[7]) <= 1.0e-12:
            admissible.append((float(t[8]), i))
    eligible = [t for t in trials[2:7] if int(t[5]) == 128]
    retry = bool(eligible) and not any(i < 8 for _, i in admissible)
    check(len({t[1] for t in trials[:8]}) == 8 and retry == (len(trials) == 9), "retry")
    if retry:
        check(trials[8][1] == eligible[0][1], "retry source")
    end = parts[-1]
    check(int(end[1]) == 52992 and sum(int(t[5]) for t in trials) == int(end[3]) <= 1152, "N work")
    winner = min(admissible)[1] if admissible else -1
    check(
        winner == int(end[4]) and s == end[-3] == (trials[winner][12] if winner >= 0 else "."),
        "winner",
    )
