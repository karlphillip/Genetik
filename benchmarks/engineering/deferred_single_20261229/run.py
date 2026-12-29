"""Collect every fit before permitting assessment. Python standard library only."""

import gzip
import json
import os
import platform
import random
import resource
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path

from fixtures import law, rows, schedule, seed_for

HERE = Path(__file__).resolve().parent
BASE = "7f9e845780d1c9442822dccf1d1a2b0dedd38aab"
FLAGS = "-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik"


def check(ok, what):
    if not ok:
        raise RuntimeError(what)


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def bound():
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)


def encoded(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode() + b"\n"


def digest(data):
    return sha256(data).hexdigest()


def call(binary, args, data):
    start, tick = cpu(), time.monotonic()
    p = subprocess.run(
        [binary, *args], input=data, capture_output=True, timeout=10, preexec_fn=bound, check=False
    )
    elapsed, cost = time.monotonic() - tick, cpu() - start
    check(p.returncode == 0, (args, p.returncode, p.stderr.decode()[-800:]))
    check(0 < cost <= 3 and elapsed <= 10, "process limit")
    return {"raw": p.stdout.decode(), "cpu": cost, "elapsed": elapsed}


def result(run):
    return run["raw"].splitlines()[-1].split("\t")


def final(run):
    return result(run)[-2 if run["raw"].startswith("base\t") else -3]


def train(binary, directory, panel, guard):
    with (directory / "runs.jsonl").open("xb") as log:
        for i, (case, name, grid) in enumerate(panel):
            guard()
            target = law(case, name, grid)
            data = rows(case, target, "train")
            seed = str(random.Random(seed_for(case, "control")).randrange(60))
            if not i:
                lib = call(binary, ["L", seed], data)
                (directory / "library.tsv").write_text(lib["raw"])
            arms = list("TFJDW")
            random.Random(seed_for(case, "order")).shuffle(arms)
            record = {
                "case": case,
                "name": name,
                "grid": grid,
                "target": target,
                "sha": digest(data),
                "seed": seed,
                "order": [],
                "runs": {},
            }
            try:
                for arm in ["B", *arms]:
                    record["order"].append(arm)
                    run = call(binary, [arm, seed], data)
                    record["runs"][arm] = run
                    if arm == "B" and result(run)[1] != "residual":
                        break
                check(
                    all(
                        record["runs"]["B"]["cpu"] + record["runs"].get(a, {"cpu": 0})["cpu"] <= 6
                        for a in arms
                    ),
                    "policy limit",
                )
            except BaseException as e:
                record["failure"] = str(e)
                raise
            finally:
                log.write(encoded(record))
                log.flush()
            if (i + 1) % 16 == 0:
                print("completed training", i + 1, flush=True)


def score(binary, directory, panel, guard):
    items = [json.loads(line) for line in (directory / "runs.jsonl").read_text().splitlines()]
    check([o["case"] for o in items] == [s[0] for s in panel], "incomplete schedule")
    with (directory / "scores.jsonl").open("xb") as log:
        for obj in items:
            guard()
            case, target = obj["case"], obj["target"]
            splits = [
                rows(case, target, s) for s in ("train", "interpolation", "outside", "boundary")
            ]
            check(digest(splits[0]) == obj["sha"], "input changed")
            scores = {}
            for arm, run in obj["runs"].items():
                expr = final(run)
                if expr != ".":
                    numbers = call(binary, ["score"], expr.encode() + b"\n" + b"".join(splits))[
                        "raw"
                    ].split()
                    check(len(numbers) == 6, "score fields")
                    scores[arm] = {
                        "expression": expr,
                        "nodes": int(numbers[0]),
                        "depth": int(numbers[1]),
                        "mse": [float(v) if v != "inf" else None for v in numbers[2:]],
                    }
            log.write(encoded({"case": case, "sha": list(map(digest, splits)), "scores": scores}))


def execute(binary, directory, test):
    directory.mkdir(parents=True, exist_ok=False)
    t0, c0 = time.monotonic(), cpu() + time.process_time()

    def usage():
        return {
            "cpu": cpu() + time.process_time() - c0,
            "elapsed": time.monotonic() - t0,
            "largest_child_rss_KiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        }

    def guard():
        v = usage()
        check(v["elapsed"] < 1130 and v["cpu"] < 744, "panel reserve")

    inputs = [
        "screen.cpp",
        "fixtures.py",
        "build.sh",
        "run.py",
        "analyze.py",
        "bindings.py",
        "PLAN.md",
        "controls.json",
    ]
    if not test:
        inputs.extend(["selection.json", "qualify.py"])
    meta = {
        "base": BASE,
        "test": test,
        "flags": FLAGS,
        "arch": platform.machine(),
        "compiler": subprocess.check_output([os.getenv("CXX", "g++"), "--version"])
        .decode()
        .splitlines()[0],
        "python": platform.python_version(),
        "binary_sha": digest(binary.read_bytes()),
        "source": {x: digest((HERE / x).read_bytes()) for x in inputs},
    }
    try:
        cases = schedule(test)
        train(binary, directory, cases, guard)
        meta["after_train"] = usage()
        meta["training_sha"] = digest((directory / "runs.jsonl").read_bytes())
        score(binary, directory, cases, guard)
        for file in ("library.tsv", "runs.jsonl", "scores.jsonl"):
            payload = (directory / file).read_bytes()
            (directory / (file + ".gz")).write_bytes(
                gzip.compress(payload, compresslevel=9, mtime=0)
            )
        meta["complete"] = True
    except BaseException as e:
        meta["failure"] = str(e)
        raise
    finally:
        meta["resources"] = usage()
        (directory / "meta.json").write_bytes(encoded(meta))
        print(meta["resources"])
    check(meta["resources"]["cpu"] <= 800 and meta["resources"]["elapsed"] <= 1200, "panel total")


if __name__ == "__main__":
    check(
        len(sys.argv) == 4 and sys.argv[3] in ("test", "panel"),
        "BINARY EMPTY_OUTPUT_PATH test|panel",
    )
    execute(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3] == "test")
