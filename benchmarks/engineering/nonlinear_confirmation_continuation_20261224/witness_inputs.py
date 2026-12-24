"""Bind the frozen winners and wrong-law controls after candidate selection."""
import argparse
import json
import re
from pathlib import Path

from audit import DONE, FIRST, PAUSED, POOLS, SCHEDULE, check, key_rows, table

NUM = r"([0-9.eE+-]+)"


def control(seed, target):
    family = SCHEDULE[seed]
    if family == "log_radical":
        pattern = rf"{NUM}\*log\(x0 \+ 1\.1\) \+ {NUM}\*sqrt\(x1 \+ 1\.2\) \+ {NUM}"
        template = "{}*log(x0 + 1.1) + {}*(x1 + 1.2) + {}"
        box = [[.02, 2.5]]*2
    else:
        pattern = rf"{NUM}\*exp\({NUM}\*x0\*x1\) \+ {NUM}\*sin\({NUM}\*x2\)"
        template = "{}*(1 + {}*x0*x1) + {}*sin({}*x2)"
        box = [[-1.44, 1.44]]*3
    match = re.fullmatch(pattern, target)
    check(match and all(.3 <= float(x) <= .9 for x in match.groups()), f"target {seed}")
    return template.format(*match.groups()), box


def run_target(path, seed):
    with path.open() as stream:
        runs = [line.rstrip("\n").split("\t") for line in stream if line.startswith("RUN\t")]
    check(len(runs) == 1 and len(runs[0]) >= 6 and runs[0][1] == SCHEDULE[seed]
          and runs[0][2] == "A" and runs[0][4] == str(seed), f"RUN record {seed}")
    return runs[0][5]


def records(original, extra=None):
    """Inputs are original and optional new work/ directories, each keyed by seed."""
    for seed in SCHEDULE:
        old = original / str(seed)
        new = extra / str(seed) if extra else None
        check(not (new and new.exists() and seed < PAUSED), f"repeat {seed}")
        check(not (seed > PAUSED and old.exists()), f"unexpected original {seed}")
        trace = old if seed <= PAUSED else new
        if not trace or not (trace / "trace.txt").is_file():
            check(seed > PAUSED and not (trace and trace.exists()), f"missing trace {seed}")
            continue
        target = run_target(trace / "trace.txt", seed)
        wrong, box = control(seed, target)
        yield dict(id=f"{seed}/wrong", target=target, expression=wrong, box=box)
        src = old if seed < PAUSED else new
        if seed == FIRST or not src:
            continue
        for pool in POOLS:
            for mode in ("fixed" if pool == "full" else "fixed-primary", "cpu-primary"):
                path = src / f"refit-{pool}" / mode / "stdout.tsv"
                if seed not in DONE and not path.exists():
                    continue
                rows = key_rows(table(path), lambda r: r["arm"])
                expected = {"SdivScale", "A"}
                if mode == "fixed":
                    expected.update(("S1", "S2scale", "Sdiv", "LMdivScale", "SrandDivScale"))
                check(set(rows) == expected, str(path))
                for arm, row in sorted(rows.items()):
                    check(int(row["seed"]) == seed and row["mode"] == mode.split("-")[0]
                          and row["expression"].strip(), f"bad binding {path}")
                    yield dict(id=f"{seed}/{pool}/{mode}/{arm}", target=target,
                               expression=row["expression"], box=box)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--extra", type=Path)
    args = parser.parse_args()
    items = list(records(args.original, args.extra))
    check(len({r["id"] for r in items}) == len(items), "duplicate witness ID")
    args.destination.mkdir(parents=True, exist_ok=False)
    with (args.destination / "inputs.jsonl").open("x") as w, \
         (args.destination / "score.tsv").open("x") as s:
        for item in items:
            print(json.dumps(item, allow_nan=False), file=w)
            print(item["id"].split("/")[0], item["expression"], sep="\t", file=s)


if __name__ == "__main__":
    main()
