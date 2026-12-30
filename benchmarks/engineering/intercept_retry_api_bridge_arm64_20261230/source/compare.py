"""Differential contracts only. No assessment rows, score selection or archived panel replay."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected(parsed):
    result = []
    ordinary_ids = [t[1] for t in parsed.trials[:8]]
    for i, t in enumerate(parsed.trials):
        # The two kinds of retry can both be start number nine.
        if parsed.pwork and i == int(parsed.pwork[0][1]):
            kind, source = 2, int(parsed.routes[0][3])
        elif i == 8:
            kind, source = 1, ordinary_ids.index(t[1])
        else:
            kind, source = 0, i
        result.append(
            ["start", str(kind), str(source), t[1], t[2], t[5], t[7], t[8], t[9]]
        )
    if parsed.pwork:
        result.append(["profile", *parsed.pwork[0][2:14]])
    result.append(list(parsed.final[:6]))
    return result


def compare(candidate, parsed):
    rows = [s.split("\t") for s in candidate.splitlines()]
    check(rows and rows[-1][0] == "peakrss_kib" and int(rows[-1][1]) > 0, "missing RSS")
    want = expected(parsed)
    check(len(rows) == len(want) + 1, "record count")
    for n, (got, original) in enumerate(zip(rows[:-1], want, strict=True)):
        check(got == original, f"row {n}: {got!r} differs from {original!r}")
    return int(rows[-1][1])


def cases(fixtures, extra):
    if not extra:
        return fixtures.schedule(test=True)
    names = (
        "nonlinear_product",
        "biased_product",
        "sine_offset",
        "mixed_argument",
        "sine_cosine_product",
        "cos_contrast",
        "solo",
        "triple_sin",
    )
    return [
        (141900000 + i * 100 + j, name, j < 4)
        for i, name in enumerate(names)
        for j in range(8)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument(
        "reference", type=Path, help="directory produced by build_frozen.sh"
    )
    parser.add_argument("candidate", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--extra", action="store_true", help="64 separate engineering inputs"
    )
    args = parser.parse_args()
    stage, ref = args.stage.resolve(), args.reference.resolve()
    for path, sha in (
        (
            stage / "contracts.py",
            "60c8a1f99c3c829c7cc57ec8d4cf16369f2a88da50870af9430513205bb0898a",
        ),
        (
            stage / "run_training.py",
            "390b4c475004bfc16668ddb9eae6426247d208712cddb3aec019b6410b6947d3",
        ),
        (
            ref / "screen.cpp",
            "58d5b2416551cf07f99ef68f353cce127f71e6e66cb9d0fc34d68f3bfeafcf00",
        ),
        (
            ref / "fixtures.py",
            "62d8aeebaa5bd1cd23e8284400c5f4ef8eb5aba76f36126c45091ca8c5b0f7cb",
        ),
        (
            ref / "controls.json",
            "3a2f798ac33ba3b07d5074f23675f519d6c60456415dfad2fbdcd2469b621912",
        ),
    ):
        check(digest(path) == sha, f"wrong source {path.name}")
    sys.path.insert(0, str(stage))
    import contracts
    import run_training as runner

    start, wall = runner.process_tree_cpu(), time.monotonic()
    reference, candidate = ref / "worker", args.candidate.resolve()
    check(not reference.samefile(candidate), "expected independent executables")
    fixtures = runner.load_module(ref / "fixtures.py")
    plan = cases(fixtures, args.extra)
    check(len(plan) == (64 if args.extra else 18), "case count")
    args.out.mkdir(parents=True, exist_ok=False)
    totals = {
        "cases": 0,
        "calls": 0,
        "matched": 0,
        "retries": 0,
        "admitted_retries": 0,
        "candidate_max_rss_kib": 0,
        "reference_sha256": digest(reference),
        "candidate_sha256": digest(candidate),
        "extra": args.extra,
    }
    with (args.out / "records.jsonl").open("x") as f:
        for i, (case, family, grid) in enumerate(plan):
            check(str(case) not in fixtures.CONTROL, "control collision")
            rows = fixtures.rows(case, fixtures.law(case, family, grid), "train")
            binding = hashlib.sha256(rows).hexdigest()
            draw = fixtures.seed_for(case, "smoke") % 840
            originals = {}
            for policy in "NS":
                commands = [
                    (
                        "reference",
                        reference,
                        [policy, str(draw % 60 if policy == "N" else draw)],
                    ),
                    ("candidate", candidate, [policy]),
                ]
                outputs = {}
                for name, binary, argv in (
                    commands if i % 2 == 0 else reversed(commands)
                ):
                    check(
                        runner.process_tree_cpu() - start < 177
                        and time.monotonic() - wall < 290,
                        "time",
                    )
                    result = runner.invoke(binary, argv, rows, 10)
                    record = dict(
                        case=case,
                        family=family,
                        grid=grid,
                        policy=policy,
                        build=name,
                        draw=draw,
                        training_sha256=binding,
                        **result,
                    )
                    f.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
                    f.flush()
                    check(
                        result["failure"] is None and result["returncode"] == 0,
                        f"{case} {policy} {name}: {result['stderr']}",
                    )
                    check(
                        result["process_cpu_seconds"] <= 3
                        and result["elapsed_seconds"] <= 10,
                        "worker limit",
                    )
                    outputs[name] = result["stdout"]
                    totals["calls"] += 1
                parsed = contracts.parse_output(outputs["reference"], policy)
                contracts.validate_winner(parsed)
                originals[policy] = parsed
                rss = compare(outputs["candidate"], parsed)
                totals["candidate_max_rss_kib"] = max(
                    totals["candidate_max_rss_kib"], rss
                )
                totals["matched"] += 1
            route = contracts.validate_hybrid(originals["N"], originals["S"], draw)
            if route["selected_slot_zero_based"] >= 0:
                totals["retries"] += 1
                totals["admitted_retries"] += originals["S"].final[5] != "."
            totals["cases"] += 1
    totals.update(
        cpu_seconds=runner.process_tree_cpu() - start,
        elapsed_seconds=time.monotonic() - wall,
    )
    check(
        totals["cpu_seconds"] <= 180 and totals["elapsed_seconds"] <= 300, "panel limit"
    )
    check(
        totals["matched"] == 2 * len(plan) and totals["calls"] == 4 * len(plan),
        "coverage",
    )
    check(totals["retries"] > 0, "no retry route exercised")
    (args.out / "summary.json").write_text(
        json.dumps(totals, sort_keys=True, indent=2) + "\n"
    )
    print(json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Required assertions disabled")
    main()
