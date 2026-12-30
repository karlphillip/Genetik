"""Score immutable training records. Never call the fitting entry point."""

import argparse
import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

from decision import check_records, require
from prepare import DIGEST, PRIOR


def cpu():
    usage = [
        resource.getrusage(who)
        for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)
    ]
    return sum(u.ru_utime + u.ru_stime for u in usage)


def main():
    start, wall = cpu(), time.monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", type=Path)
    cli.add_argument("build", type=Path)
    cli.add_argument("results", type=Path)
    cli.add_argument("--disposable", action="store_true")
    args = cli.parse_args()
    stage, build, out = args.stage, args.build, args.results
    training = out / "training.jsonl"
    scores = out / "scores.jsonl"
    plan = stage / ("disposable.json" if args.disposable else "schedule.json")
    flag = ["--disposable"] if args.disposable else []
    digest = (
        "fb001729828edd38bfca6a497252e33049713e054ddf6908f4f4af5cda50268f"
        if flag
        else DIGEST
    )
    records = [json.loads(r) for r in training.read_bytes().splitlines()]
    (meta,) = (r for r in records if r["type"] == "metadata")
    require(
        meta["disposable"] == args.disposable and not meta["incomplete"],
        "training status",
    )
    require(
        hashlib.sha256(plan.read_bytes()).hexdigest()
        == meta["schedule_sha256"]
        == digest,
        "schedule mismatch",
    )
    prior = (stage / "prior_training_hashes.txt").read_bytes()
    require(hashlib.sha256(prior).hexdigest() == PRIOR, "prior data")
    for name, field in [("worker", "worker_sha256"), ("fixtures.py", "fixture_sha256")]:
        require(
            hashlib.sha256((build / name).read_bytes()).hexdigest() == meta[field], name
        )
    for name in (
        "scores.jsonl",
        "summary.json",
        "cases.csv",
        "verification.json",
        "postprocess.json",
        "decision.json",
    ):
        require(not (out / name).exists(), f"existing {name}")

    def run(script, *argv):
        remaining = 540 - (time.monotonic() - wall)
        require(cpu() - start < 360 and remaining > 0, "postprocessing allowance")
        subprocess.run(
            [sys.executable, "-B", stage / script, *argv], check=True, timeout=remaining
        )

    try:
        run(
            "score.py",
            build / "worker",
            build / "fixtures.py",
            plan,
            training,
            scores,
            *flag,
        )
        run(
            "analyze.py",
            training,
            scores,
            out / "summary.json",
            out / "cases.csv",
            *flag,
        )
        if args.disposable:
            print(
                check_records(
                    records,
                    [json.loads(r) for r in scores.read_bytes().splitlines()],
                    json.loads(plan.read_bytes()),
                    set(prior.decode().splitlines()),
                )
            )
        else:
            run("audit_results.py", plan, training, scores, out / "verification.json")
    finally:
        cost = {
            "cpu_seconds": cpu() - start,
            "elapsed_seconds": time.monotonic() - wall,
        }
        with (out / "postprocess.json").open("x") as f:
            f.write(json.dumps(cost, sort_keys=True) + "\n")
    require(
        cost["cpu_seconds"] <= 360 and cost["elapsed_seconds"] <= 540, "over budget"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Required integrity assertions disabled")
    main()
