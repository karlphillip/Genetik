"""Separate, post-panel bug search. Stops at the first restricted proof lost.
All search results are descriptive. No case enters the paired panel.
"""

import gzip
import json
import random
import sys
import time
from pathlib import Path

from analyze import arms_match, audit_run, decode, identity, outcome, shape
from fixtures import rows, seed_for
from run import call, check, cpu, digest, encoded, final, result

FIRST = 133900000
LIMIT = 1600
MAX_FITS = 24


def law(case):
    g = random.Random(seed_for(case, "extra"))
    x, y, z = (f"x{i}" for i in g.sample(range(3), 3))
    u, v = g.choice(((x, y), (x + "*" + y, z), (x + "*" + x, y), (x + "*" + y, z + "*" + z)))
    s = g.choice([x, y, z, x + "*" + y])
    a, b, c, d, e, bias = [
        g.choice((0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0, 1.125)) for _ in range(6)
    ]
    bias *= g.choice([-1, 1])
    term = g.choice(
        [
            f"sin({b}*{u})*cos({c}*{v})",
            f"sin({b}*{u})*exp({c}*{v})",
            f"cos({b}*{u})*cos({c}*{v})",
            f"cos({b}*{u})*exp({c}*{v})",
            f"sin({b}*{u}+{c}*{v})",
            f"cos({b}*{u}-{c}*{v})",
        ]
    )
    side = g.choice(["cos", "sin", "exp"])
    return f"{a}*{term}+{d}*{side}({e}*{s})+{bias}"


def read_codes():
    raw = gzip.decompress((Path(__file__).parent / "evidence/library.tsv.gz").read_bytes()).decode()
    return decode(raw)


def eligible(ids, target, codes):
    return [k for k, i in enumerate(ids) if codes[i] == shape(target)] == [7]


def lost(r):
    if "T" not in r.get("runs", {}):
        return False
    a = r["runs"]
    return (
        final(a["T"]) != "."
        and final(a["C"]) == final(a["F"]) == "."
        and identity(final(a["T"]), r["target"])
    )


def collect(binary, dest):
    st = time.monotonic()
    dest.mkdir(exist_ok=False)
    codes = read_codes()

    def usage():
        return {"cpu": cpu() + time.process_time(), "elapsed": time.monotonic() - st}

    def guard():
        v = usage()
        check(v["cpu"] < 132 and v["elapsed"] < 240, "reserve")

    fits = 0
    selected = []
    with (dest / "scan.jsonl").open("xb") as f:
        for i in range(LIMIT):
            guard()
            case = FIRST + 2 * i
            target = law(case)
            data = rows(case, target, "train")
            ids = list(map(int, call(binary, ["K", "0"], data)["raw"].split()))
            r = {"case": case, "target": target, "sha": digest(data), "ids": ids}
            if eligible(ids, target, codes):
                fits += 1
                seed = str(random.Random(seed_for(case, "control")).randrange(60))
                r.update(runs={}, seed=seed)
                for k in "BTCRFG":
                    run = call(binary, [k, seed], data)
                    r["runs"][k] = run
                    if k == "B" and result(run)[1] != "residual":
                        break
                selected.append(r)
            f.write(encoded(r))
            f.flush()
            if lost(r) or fits == MAX_FITS:
                break
    frozen = digest((dest / "scan.jsonl").read_bytes())
    with (dest / "scores.jsonl").open("xb") as file:
        for r in selected:
            guard()
            inputs = [
                rows(r["case"], r["target"], k)
                for k in ("train", "interpolation", "outside", "boundary")
            ]
            scores = {}
            for arm, run in r["runs"].items():
                expr = final(run)
                if expr == ".":
                    continue
                values = call(binary, ["score"], expr.encode() + b"\n" + b"".join(inputs))[
                    "raw"
                ].split()
                scores[arm] = {
                    "expression": expr,
                    "nodes": int(values[0]),
                    "depth": int(values[1]),
                    "mse": list(map(float, values[2:])),
                }
            file.write(
                encoded({"case": r["case"], "scores": scores, "sha": list(map(digest, inputs))})
            )
    for name in ("scan", "scores"):
        data = (dest / (name + ".jsonl")).read_bytes()
        (dest / (name + ".jsonl.gz")).write_bytes(gzip.compress(data, mtime=0))
    stats = usage()
    check(stats["cpu"] <= 160 and stats["elapsed"] <= 300, "totals")
    (dest / "meta.json").write_bytes(
        encoded(
            dict(
                **stats,
                sha=frozen,
                script=digest(Path(__file__).read_bytes()),
                binary=digest(binary.read_bytes()),
            )
        )
    )
    print("screens", i + 1, "panels", fits, "loss", lost(r), stats)


def audit(root):
    meta = json.loads((root / "meta.json").read_text())
    check(meta["script"] == digest(Path(__file__).read_bytes()), "script")
    raw = gzip.decompress((root / "scan.jsonl.gz").read_bytes())
    check(digest(raw) == meta["sha"], "training log")
    records = list(map(json.loads, raw.splitlines()))
    scores = list(
        map(json.loads, gzip.decompress((root / "scores.jsonl.gz").read_bytes()).splitlines())
    )
    report = []
    codes = read_codes()
    witnesses = {}
    check(0 < len(records) <= LIMIT, "count")
    for j, r in enumerate(records):
        case = r["case"]
        target = r["target"]
        check(case == FIRST + 2 * j and target == law(case), "case")
        check(digest(rows(case, target, "train")) == r["sha"], "rows")
        check(eligible(r["ids"], target, codes) == ("runs" in r), "rank")
        if "runs" not in r:
            continue
        row = scores[len(report)]
        check(
            row["case"] == case
            and row["sha"]
            == [
                digest(rows(case, target, k))
                for k in ("train", "interpolation", "outside", "boundary")
            ],
            "splits",
        )
        a = r["runs"]
        check(set(a) == (set("BTCRFG") if result(a["B"])[1] == "residual" else {"B"}), "arms")
        check(set(row["scores"]) == {k for k, v in a.items() if final(v) != "."}, "scores")
        check(int(r["seed"]) == random.Random(seed_for(case, "control")).randrange(60), "draw")
        if "T" in a:
            arms_match(a, int(r["seed"]))
            check(
                r["ids"] == [int(k.split("\t")[1]) for k in a["T"]["raw"].splitlines()[2:-1]],
                "slots",
            )
        stats = {}
        for arm, record in a.items():
            audit_run(record, shape(target), codes, arm, target)
            stats[arm] = outcome(
                final(record), target, row["scores"].get(arm), case, arm, witnesses
            )
        report.append({"case": case, "lost": lost(r), "results": stats})
        if lost(r) or len(report) == MAX_FITS:
            check(j == len(records) - 1, "stop missed")
    check(
        len(report) == len(scores) <= MAX_FITS
        and (len(records) == LIMIT or len(report) == MAX_FITS or lost(records[-1])),
        "schedule",
    )
    print(
        json.dumps(
            {"screens": len(records), "cases": report, "witnesses": witnesses},
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "audit":
        audit(Path(sys.argv[2]))
    else:
        collect(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
