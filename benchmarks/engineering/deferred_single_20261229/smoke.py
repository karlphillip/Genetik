"""Smoke-test an actual partial start outside the measured schedule."""

import subprocess
import sys
import time
from pathlib import Path

from fixtures import law, rows, schedule
from run import check


def probe(binary, args, data):
    start = time.monotonic()
    p = subprocess.run([binary, *args], input=data, stdout=subprocess.PIPE, timeout=300, check=True)
    print(binary.name, *args, round(time.monotonic() - start, 3), flush=True)
    return p.stdout


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve()
    case, name, grid = schedule(True)[5]
    check(case == 72005, "disposable only")
    training = rows(case, law(case, name, grid), "train")
    probe(binary, ["contracts"], b"")
    outputs = {k: probe(binary, [k, "0"], training).splitlines() for k in "TFJDW"}
    t = outputs["T"]
    check(t[:-1] == outputs["J"][:-2], "full T prefix")
    last = outputs["J"][-2].split(b"\t")
    f = outputs["F"][-2].split(b"\t")
    for k in "DW":
        check(outputs[k][2:9] == [t[2], *t[4:10]], "protected six pairs")
        check(outputs[k][9] == outputs["F"][9], "first eligible, zero draw")
    spent = int(t[-1].split(b"\t")[3])
    check(
        last[10] == f[10] and 0 < int(last[5]) <= int(last[13]) == 1024 - spent < 128, "partial cap"
    )
    print("first eight", spent, "retry allowance", int(last[13]), "used", int(last[5]))
    if len(sys.argv) > 2:
        print(probe(Path(sys.argv[2]).resolve(), [], last[10] + b"\n" + training).decode().strip())
