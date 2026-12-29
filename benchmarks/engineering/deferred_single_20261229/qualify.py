"""Enrich a separate stress set by basis rank alone, without any LM fits."""

import sys
import time
from pathlib import Path

from analyze import decode, shape
from fixtures import law, rows
from run import call, check, cpu, digest, encoded

START = 136900000
MAX = 2500
GOAL = 32


def kept(ids, target, lib):
    check(
        len(set(ids)) == len(ids) == 8
        and all(0 <= idx < len(lib) and (idx % 46 == 45) == (i < 2) for i, idx in enumerate(ids)),
        "rank set",
    )
    return lib[ids[0]] != shape(target) == lib[ids[1]]


def validate(records, lib):
    count = 0
    check(0 < len(records) <= MAX, "rank count")
    for case, r in enumerate(records, START):
        target = law(case, "challenge", True)
        check(
            case == r["case"] and count < GOAL and kept(r["ids"], target, lib) is r["keep"],
            "rank decision",
        )
        count += r["keep"]
    check(count == GOAL or len(records) == MAX, "rank end")


def select(binary, out, start=START, limit=MAX, goal=GOAL):
    init = time.monotonic()
    evidence = []
    n = 0
    for case in range(start, start + limit):
        check(
            cpu() + time.process_time() < 146 and time.monotonic() - init < 220, "rank screen limit"
        )
        target = law(case, "challenge", True)
        data = rows(case, target, "train")
        if not evidence:
            lib = decode(call(binary, ["L", "0"], data)["raw"])
        ids = list(map(int, call(binary, ["K", "0"], data)["raw"].split()))
        keep = kept(ids, target, lib)
        evidence.append({"case": case, "sha": digest(data), "ids": ids, "keep": keep})
        n += keep
        if n == goal:
            break
    if start == START:
        validate(evidence, lib)
    with out.open("xb") as f:
        f.write(encoded(evidence))
    print(
        "screens/retained",
        len(evidence),
        n,
        "CPU/wall",
        cpu() + time.process_time(),
        time.monotonic() - init,
    )


if __name__ == "__main__":
    select(sys.argv[1], Path(sys.argv[2]))
