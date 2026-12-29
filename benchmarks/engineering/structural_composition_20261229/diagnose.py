"""Post-panel diagnostics on the saved choices only. Never invoke a fit."""

import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from analyze import decode, identity, shape
from fixtures import FAMILIES, rows
from run import final, result


def cosine_offset(rows_, start):
    # For a direct cos(0.625*xj) partner compare a unit intercept with the
    # amplitude and slope columns of that cosine. No target values are used.
    import re

    hits = re.findall(r"cos\(\(0\.625 \* x([012])\)\)", start)
    if len(hits) != 1:
        return None
    j = int(hits[0])
    x = [float(row.split()[j]) for row in rows_.splitlines()]
    a = [math.cos(0.625 * t) for t in x]
    b = [-t * math.sin(0.625 * t) for t in x]
    aa, bb, ab = sum(t * t for t in a), sum(t * t for t in b), sum(t * u for t, u in zip(a, b))
    det = aa * bb - ab * ab
    c = (sum(a) * bb - sum(b) * ab) / det
    d = (sum(b) * aa - sum(a) * ab) / det
    return math.sqrt(sum((1 - c * t - d * u) ** 2 for t, u in zip(a, b)) / len(x))


def inspect(directory):
    def read(name):
        return gzip.decompress((directory / (name + ".gz")).read_bytes())

    library = decode(read("library.tsv").decode())
    data = [json.loads(line) for line in read("runs.jsonl").splitlines()]
    misses, gains, rescued, slots, signed = {}, {}, [], Counter(), Counter()
    work, cost, screen = Counter(), Counter(), Counter()
    offset = {"returned": [], "miss": []}
    for r in data:
        if r["name"] not in FAMILIES[:6]:
            continue
        model = r["target"]
        records = r["runs"]

        def proven(a):
            f = final(records[a])
            return f != "." and identity(f, model)

        for arm in "ATR":
            raw = records[arm]
            screen[arm] += float(result(raw)[-2])
            cost[arm] += raw["cpu"]
            work[arm] += int(result(raw)[3])
        t = records["T"]
        trials = [s.split("\t") for s in t["raw"].splitlines()[2:-1]]
        matches = [s for s in trials if library[int(s[1])] == shape(model)]
        if proven("T") and not proven("A"):
            k = int(result(t)[4])
            win = trials[k]
            gains[r["case"]] = dict(
                family=r["name"],
                slot=k,
                affine_rank=int(win[2]),
                id=int(win[1]),
                target=model,
                refit=win[11],
                selected=win[12],
            )
        if final(t) == ".":
            misses[r["case"]] = dict(
                family=r["name"],
                compatible=len(matches),
                attempts=[int(x[5]) for x in matches],
                best_ratio=min((float(x[7]) for x in matches), default=None),
            )
        if r["name"] in ("triple_exp", "nonlinear_product"):
            train = rows(r["case"], model, "train")
            for x in matches:
                value = cosine_offset(train, x[10])
                if value is not None:
                    offset["miss" if final(t) == "." else "returned"].append(value)
        if proven("T"):
            selected = trials[int(result(t)[4])]
            if not identity(selected[11], model):
                rescued.append(r["case"])
        for a in ("T", "A"):
            trial_set = [s.split("\t") for s in records[a]["raw"].splitlines()[2:-1]]
            slots[a] += any(library[int(s[1])] == shape(model) for s in trial_set)
            signed[a] += any(
                library[int(s[1])] == shape(model) and float(s[7]) <= 1.0e-12 for s in trial_set
            )
    eligible = [v for v in misses.values() if v["compatible"]]
    return dict(
        gains=gains,
        misses=misses,
        without_slot=len(misses) - len(eligible),
        cap_on_all_compatible_starts=sum(all(n == 128 for n in v["attempts"]) for v in eligible),
        offset_rms={k: dict(n=len(v), median=median(v) if v else None) for k, v in offset.items()},
        compatible=slots,
        compatible_and_admitted=signed,
        after_reconstruction=len(rescued),
        extra_cpu=cost,
        screen_cpu=screen,
        attempts=work,
    )


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))
