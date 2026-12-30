"""Disposable route checks on the archived fixture generator's 18 test IDs."""

import importlib.util
import subprocess
import sys
from collections import Counter
from pathlib import Path


def run(worker, arm, seed, rows):
    proc = subprocess.run(
        [str(worker), arm, str(seed)],
        input=rows,
        timeout=10,
        capture_output=True,
        check=True,
    )
    parsed = [line.split("\t") for line in proc.stdout.decode().splitlines()]
    trials = [t for t in parsed if t[0] == "trial"]
    (final,) = [t for t in parsed if t[0] == "final"]
    routes = [t for t in parsed if t[0] == "route"]
    assert sum(int(t[5]) for t in trials) == int(final[3]) <= 1152
    assert all(1 <= int(t[5]) <= int(t[13]) == 128 for t in trials)
    ok = [(float(t[8]), i) for i, t in enumerate(trials) if float(t[7]) <= 1e-12]
    winner = min(ok)[1] if ok else -1
    assert winner == int(final[4])
    assert final[5] == (trials[winner][12] if winner >= 0 else ".")
    return trials, final, routes


def main(build):
    spec = importlib.util.spec_from_file_location(
        "test_fixtures", build / "fixtures.py"
    )
    assert spec and spec.loader
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    counts = Counter()
    schedule = fixtures.schedule(test=True)
    assert [r[0] for r in schedule] == list(range(72000, 72018))
    for case, name, grid in schedule:
        train = fixtures.rows(case, fixtures.law(case, name, grid), "train")
        seed = fixtures.seed_for(case, "smoke") % 840
        worker = build / "worker"
        n, nf, _ = run(worker, "N", seed % 60, train)
        p, _, _ = run(worker, "P", seed % 60, train)
        eligible = [i for i, t in enumerate(n[:8]) if int(t[5]) == 128]
        for arm in "SU":
            t, f, records = run(worker, arm, seed, train)
            (route,) = records
            assert int(route[1]) == len(n) and int(route[2]) == int(nf[3])
            assert t[: len(n)] == n
            skip = nf[5] != "." or not eligible or int(nf[3]) > 1024
            if skip:
                assert int(route[3]) == -1 and t == n and nf[:6] == f[:6]
                counts["keep" if nf[5] != "." else "no_retry"] += 1
                continue
            j = (
                min(eligible, key=lambda j: float(n[j][7]))
                if arm == "S"
                else eligible[seed % len(eligible)]
            )
            assert int(route[3]) == j and len(t) == len(n) + 1 <= 10 and t[-1] == p[j]
            counts["retried"] += 1
    assert counts["retried"] and counts["keep"]
    print("18 disposable cases, 72 calls", dict(counts))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Required integrity assertions disabled")
    main(Path(sys.argv[1]).resolve())
