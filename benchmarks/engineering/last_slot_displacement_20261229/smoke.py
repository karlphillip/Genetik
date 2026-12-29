"""Run a minimal diagnostic on disposable inputs, away from measured panels."""

import subprocess
import sys
import time
from pathlib import Path

from fixtures import law, rows, schedule
from run import check

binary = Path(sys.argv[1]).resolve()


def probe(args, payload=b""):
    start = time.monotonic()
    p = subprocess.run(
        [binary, *args], input=payload, stdout=subprocess.PIPE, timeout=120, check=True
    )
    print(args[0], round(time.monotonic() - start, 3), flush=True)
    return p.stdout


if __name__ == "__main__":
    probe(["contracts"])
    case, name, grid = schedule(True)[0]
    data = rows(case, law(case, name, grid), "train")
    outputs = {k: probe([k, "0"], data).splitlines() for k in "TGF"}
    check(len(outputs["G"]) == 12, "exercise extra trial")
    check(outputs["T"][:-1] == outputs["G"][:-2], "T prefix")
    check(outputs["F"][-2] == outputs["G"][-2], "extra trial")
    target = outputs["G"][-1].split(b"\t")[-3]
    if target != b".":
        probe(
            ["score"],
            target
            + b"\n"
            + b"".join(
                rows(case, law(case, name, grid), s)
                for s in ("train", "interpolation", "outside", "boundary")
            ),
        )
