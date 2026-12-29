"""Compare decisions separately from training search diagnostics and evaluation details."""

import gzip
import json
import sys
from pathlib import Path

from score import ARMS, read_closed

from dataset import HERE, check


def decode(folder, stem):
    with gzip.open(folder / (stem + ".jsonl.gz")) as stream:
        return list(map(json.loads, stream))


def difference(a, b):
    if isinstance(a, dict) and isinstance(b, dict) and set(a) == set(b):
        return sum(difference(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return sum(difference(x, y) for x, y in zip(a, b, strict=True))
    return int(a != b)


def compare(ref, training, results):
    lhs = read_closed(ref)
    rhs = read_closed(training)
    before, after = decode(ref, "scores"), decode(results, "scores")
    differences = {
        k: [] for k in ("selection", "trace", "assessment", "proof", "strict", "mse", "bits")
    }
    for (x, p, a), (y, q, b), s, t in zip(lhs, rhs, before, after, strict=True):
        case = x["case"]
        check(x == y and s["case"] == t["case"] == case, "alignment")
        if a != b:
            differences["selection"].append(case)
        if p != q:
            differences["trace"].append(case)
        if s != t:
            differences["assessment"].append(case)
        for k in ("proof", "strict", "mse", "bits"):
            if any(s["arms"].get(arm, {}).get(k) != t["arms"].get(arm, {}).get(k) for arm in ARMS):
                differences[k].append(case)
    files = {}
    for name in ("witnesses",):
        files[name] = difference(decode(ref, name), decode(results, name))
    for name in ("summary", "scan", "guard_scan", "detail"):

        def doc(path, name=name):
            obj = json.loads((path / (name + ".json")).read_text())
            if name == "detail":
                del obj["cpu"]
            return obj

        files[name] = difference(doc(ref), doc(results))
    files["cases_csv_changed"] = (ref / "cases.csv").read_bytes() != (
        results / "cases.csv"
    ).read_bytes()
    return {
        "same": not any(differences.values()) and not any(files.values()),
        "cases": len(lhs),
        "differing_cases": differences,
        "file_differences": files,
    }


if __name__ == "__main__":
    data = compare(HERE / "evidence", Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(data, sort_keys=True, indent=2))
    sys.exit(0 if data["same"] else 1)
