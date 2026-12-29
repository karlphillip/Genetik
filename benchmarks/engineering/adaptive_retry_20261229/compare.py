"""Compare two complete replays, distinguishing data, screening and fitting changes."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from fixtures import schedule
from run import check, final, result


def panel(d):
    def read(name):
        return [
            json.loads(line)
            for line in gzip.decompress((d / (name + ".jsonl.gz")).read_bytes()).splitlines()
        ]

    runs = read("runs")
    scores = read("scores")
    check(
        len(runs) == len(scores) == len(schedule())
        and len({r["case"] for r in runs}) == len(schedule()),
        "incomplete panel",
    )
    check([r["case"] for r in runs] == [s["case"] for s in scores], "score order")
    return runs, scores


def signatures(r):
    if r["raw"].startswith("base\t"):
        status, visits, starts, attempts, before = result(r)[1:6]
        return {
            "status": status,
            "work": [visits, starts, attempts],
            "initial_fit": before,
            "selection": final(r),
        }
    parts = [s.split("\t") for s in r["raw"].splitlines()]
    trials = parts[2:-1]
    return {
        "pool": parts[:2],
        "starts": [t[1] for t in trials],
        "work": [t[5] for t in trials],
        "caps": [t[13] for t in trials],
        "stops": [t[14] for t in trials],
        "seeds": [t[10] for t in trials],
        "fits": [t[11] for t in trials],
        "reconstructed": [t[12] for t in trials],
        "winner": parts[-1][4],
        "selection": final(r),
    }


def compare(left, right):
    a, b = panel(left)
    c, d = panel(right)
    delta = {}
    counts = Counter()
    for x, s, y, t in zip(a, b, c, d, strict=True):
        check((x["case"], x["target"]) == (y["case"], y["target"]), "different plan")
        flags = []
        if x["sha"] != y["sha"]:
            flags.append("training")
        if s["sha"][1:] != t["sha"][1:]:
            flags.append("assessment")
        if x["order"] != y["order"]:
            flags.append("routing")
        for k in sorted(x["runs"].keys() & y["runs"].keys()):
            f = signatures(x["runs"][k])
            g = signatures(y["runs"][k])
            flags += [k + "/" + key for key, v in f.items() if v != g[key]]
            if s["scores"].get(k) != t["scores"].get(k):
                flags.append(k + "/assessment_record")
            if (
                x["runs"][k]["raw"].rsplit("\t", 1 if k == "B" else 2)[0]
                != y["runs"][k]["raw"].rsplit("\t", 1 if k == "B" else 2)[0]
            ):
                flags.append(k + "/any_non_timing_field")
        if flags:
            counts.update(flags)
            delta[x["case"]] = flags
    return {
        "panel": len(schedule()),
        "cases_changed": len(delta),
        "counts": counts,
        "details": delta,
    }


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, indent=2))
