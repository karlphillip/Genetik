"""Run the production public-API runner and scorer on one unscheduled fixture.

This qualification ID (117) is not part of schedule.tsv and is never included
in the fresh confirmation results. It exists to test the complete execution,
binding, protected-path, independent scoring, and output-join path before the
scheduled datasets are generated.
"""
import csv
import math
from pathlib import Path
import sys

import runner
import analysis


def main(binary: Path, out: Path, scores: Path) -> None:
    # Keep the actual runner functions unchanged; substitute only a disposable
    # one-ID schedule so no prospective study identifier is consumed.
    runner.schedule = lambda: iter([(117, "exp_product3", "01", 0, "BDPR")])
    if not out.exists():
        runner.run(binary.resolve(), out, allow_cpu=120.0, allow_wall=180.0)
    runner.score(binary.resolve(), out, scores)

    with scores.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if [row["arm"] for row in rows] != list("BDPR"):
        raise ValueError("qualified scorer did not preserve all four arm identities")
    for row in rows:
        if row["status"] != "success" or row["stage"] in (".", "none"):
            raise ValueError(f"missing public result: {row}")
        if row["axis"] not in ("0", "1") or row["corners"] not in ("0", "1"):
            raise ValueError(f"invalid boundary result schema: {row}")
        if not math.isfinite(float(row["train"])):
            raise ValueError(f"nonfinite training score: {row}")

    b = runner.records(out / "117" / "B.tsv")
    search = runner.one(b, "SEARCH")
    if int(search[4]) <= 0 or int(search[5]) <= 0:
        raise ValueError("ordinary B comparator did not enter final refinement")

    # Exercise the independent scorer's invalid-prediction path without making
    # it a search candidate or allowing the search process to see the expression.
    bad = __import__("subprocess").check_output(
        [binary / "fixtures", "score", "117"],
        input="exp(exp(exp(2)))\n", text=True
    ).strip().split("\t")
    if len(bad) != 6 or not any(value == "inf" for value in bad[2:5]):
        raise ValueError(f"nonfinite-prediction control was not detected: {bad}")
    bad_row = {"status": "success", "stage": "primary", "train": bad[2],
               "interpolation": bad[3], "wide": bad[4], "axis": bad[0],
               "corners": bad[1]}
    if analysis.finite(bad_row):
        raise ValueError("nonfinite independent predictions were accepted")
    print("PUBLIC_PIPELINE_QUALIFIED\tfixture_id=117\tarms=BDPR\trows=4\tB_final_refinement=entered\tnonfinite_control=invalidated")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: qualify_pipeline.py BIN OUT SCORES")
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
