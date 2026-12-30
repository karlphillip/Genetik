#!/usr/bin/env python3
"""Replay the public API on the retained 82-case/164-policy engineering panel."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import resource
from pathlib import Path
import subprocess
import time


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_module(path):
    spec = importlib.util.spec_from_file_location("composition_fixtures", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


def suites(root, fixtures):
    smoke_cases = fixtures.schedule(test=True)
    names = ("nonlinear_product", "biased_product", "sine_offset", "mixed_argument",
             "sine_cosine_product", "cos_contrast", "solo", "triple_sin")
    extra_cases = [(141900000 + i * 100 + j, name, j < 4)
                   for i, name in enumerate(names) for j in range(8)]
    for suite, cases in (("smoke", smoke_cases), ("extra", extra_cases)):
        path = root / "reference" / suite / "records.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as source:
            records = [json.loads(line) for line in source]
        indexed = {(int(row["case"]), row["policy"], row["build"]): row for row in records}
        require(len(indexed) == len(records), f"duplicate archived record in {suite}")
        require(len(cases) == (18 if suite == "smoke" else 64), f"case count in {suite}")
        yield suite, cases, indexed


def without_rss(text):
    lines = text.splitlines()
    require(lines and lines[-1].startswith("peakrss_kib\t"), "worker omitted RSS record")
    require(int(lines[-1].split("\t", 1)[1]) > 0, "invalid RSS")
    return "\n".join(lines[:-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    fixtures = load_module(root / "fixtures" / "fixtures.py")
    require(not args.output.exists(), "output path must be fresh")
    args.output.mkdir(parents=True)
    started_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    started_wall = time.monotonic()
    calls = 0
    rows_out = []
    for suite, cases, records in suites(root, fixtures):
        for case, family, grid in cases:
            require(str(case) not in fixtures.CONTROL, "archived test ID is a target control")
            training = fixtures.rows(case, fixtures.law(case, family, grid), "train")
            training_sha = digest(training)
            for policy in "NS":
                archive_rows = [records[(case, policy, build)] for build in ("reference", "candidate")]
                require(all(row["failure"] is None and row["returncode"] == 0 for row in archive_rows),
                        f"failed retained worker for {case} {policy}")
                require(len({row["training_sha256"] for row in archive_rows}) == 1 and
                        archive_rows[0]["training_sha256"] == training_sha,
                        f"training digest mismatch for {case} {policy}")
                # The reference executable emits its raw pool/trial diagnostics;
                # the extracted worker emits the normalized trace derived from
                # those diagnostics. The pinned bridge qualification compared
                # the latter with compare.py::expected(parse_output(reference)).
                # They are not byte-identical. Use the already qualified
                # extracted output as the differential oracle for this API replay.
                require(archive_rows[0]["stdout"].startswith("pool\t") and
                        archive_rows[1]["stdout"].startswith("start\t"),
                        f"unexpected archived output formats: {case} {policy}")
                run = subprocess.run([str(args.worker.resolve()), policy], input=training,
                                     capture_output=True, timeout=30)
                require(run.returncode == 0 and not run.stderr,
                        f"public worker failed: {case} {policy}: {run.stderr.decode(errors='replace')}")
                actual = run.stdout.decode("ascii")
                require(without_rss(actual) == without_rss(archive_rows[1]["stdout"]),
                        f"public API trace changed for {case} {policy}")
                rows_out.append({"case": case, "family": family, "grid": grid, "policy": policy,
                                 "training_sha256": training_sha, "stdout": actual})
                calls += 1
    (args.output / "calls.jsonl").write_text("".join(json.dumps(row, sort_keys=True) + "\n"
                                                                  for row in rows_out))
    ended_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = ((ended_children.ru_utime + ended_children.ru_stime) -
                 (started_children.ru_utime + started_children.ru_stime))
    summary = {"calls": calls, "cases": calls // 2, "matched_outputs": calls,
               "process_tree_cpu_seconds": child_cpu,
               "harness_cpu_seconds": time.process_time(),
               "elapsed_seconds": time.monotonic() - started_wall}
    require(calls == 164, f"expected 164 calls, got {calls}")
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
