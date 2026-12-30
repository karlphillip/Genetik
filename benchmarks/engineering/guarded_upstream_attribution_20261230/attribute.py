"""Reproduce the upstream refusal audit from archived Git blobs, without any fitting."""

import argparse
import ast
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LABELS = ("outside_library", "missed_shortlist", "not_fitted", "at_cap", "below_cap")


def read_inputs(cache):
    manifest = json.loads((HERE / "inputs.json").read_bytes())
    raw = {}
    for name, spec in manifest["files"].items():
        src = manifest["sources"][spec["source"]]
        obj = f"{src['rev']}:{src['dir']}/{spec['path']}"
        data = (
            (cache / name).read_bytes()
            if cache
            else subprocess.check_output(["git", "cat-file", "blob", obj], cwd=HERE)
        )
        if hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise ValueError(f"Digest mismatch for {obj}")
        raw[name] = data
    return raw


def dictionary(raw, algebra):
    lib = raw["library.tsv"]
    for policy in ("T", "N"):
        assert gzip.decompress(raw[policy + "lib.gz"]) == lib
    terms = defaultdict(list)
    for line in lib.decode().splitlines():
        key, value = line.split("\t")
        terms[key].append(algebra.shape(value))
    assert len(terms["main"]) == 1152 and len(terms["side"]) == 45
    assert all(len(s) == 1 for s in terms["main"] + terms["side"])
    universe = defaultdict(set)
    # screen.cpp numbers the 45 side terms followed by one null side.
    for j, main in enumerate(terms["main"]):
        for k, side in enumerate(terms["side"] + [()]):
            universe[tuple(sorted(main + side))].add(46 * j + k)
    return universe


def load_panel(raw, panel):
    keys = json.loads(raw[panel + ".json"])
    scores = list(csv.DictReader(io.StringIO(raw[panel + ".csv"].decode())))
    assert [int(r["case"]) for r in scores] == [k["case"] for k in keys]
    by_case = {k["case"]: (k, r) for k, r in zip(keys, scores, strict=True)}
    assert len(by_case) == (513 if panel == "audit" else 256)
    return by_case


def rows(raw, panel, indexed):
    sources = ("N", "T") if panel == "audit" else ("confirmation",)
    seen = set()
    for source in sources:
        name = source + ".gz"
        if panel == "audit":
            tag = {"T": "transfer", "N": "ninth"}[source]
            digest = json.loads(raw["origin.json"])[tag]["runs.jsonl.gz"]
            assert hashlib.sha256(raw[name]).hexdigest() == digest
        for line in gzip.decompress(raw[name]).splitlines():
            record = json.loads(line)
            case = record["case"]
            if case not in indexed:
                assert source == "N"  # only the historical slice is in this panel
                continue
            assert case not in seen
            seen.add(case)
            key, score = indexed[case]
            assert record["sha"] == key["sha"][0]
            assert score["family"] == key["name"]
            if panel == "audit":
                assert key["target"] == record["target"]
                assert key["source"] == score["route"]
                assert source == ("N" if key["panel"] == "ninth" else "T")
            else:
                assert record["source"] == score["route"] == "N"
            assert (
                (score["G"] == "refused")
                == (score["O"] == "")
                == (not score["expression"])
            )
            if score["route"] in ("T", "N"):
                winner = (
                    record["runs"][score["route"]]["raw"]
                    .splitlines()[-1]
                    .split("\t")[5]
                )
                expected = (
                    (key["base"] or {}).get("expression", ".")
                    if panel == "audit"
                    else record["expression"]
                )
                assert winner == expected and (winner == ".") == (
                    score["G"] == "refused"
                )
            yield key, score, record
    assert seen == set(indexed)


def parse(record, policy):
    fields = [line.split("\t") for line in record["runs"][policy]["raw"].splitlines()]
    pools, trials, final = fields[:2], fields[2:-1], fields[-1]
    assert [len(row) for row in pools] == [33, 129]
    assert all(row[0] == "pool" for row in pools)
    shortlist = {int(i) for row in pools for i in row[1:]}
    assert len(shortlist) == 160 and min(shortlist) >= 0 and max(shortlist) < 52992
    assert len(trials) == 8 or (policy == "N" and len(trials) == 9)
    assert final[:2] == ["final", "52992"]
    assert sum(int(t[5]) for t in trials) == int(final[3])
    for i, t in enumerate(trials):
        rank = int(t[2])
        group = pools[int(i >= 2)][1:]
        assert 0 <= rank < len(group) and group[rank] == t[1]
        assert t[0] == "trial" and int(t[1]) in shortlist and 1 <= int(t[5]) <= 128
    assert len({t[1] for t in trials[:8]}) == 8
    if len(trials) == 9:
        first = next(t for t in trials[2:7] if int(t[5]) == 128)
        assert trials[8][1] == first[1]
    return shortlist, trials, final


def paired_control(record, original):
    """Match saved T pair starts to the independently fitted bias-free Z arm."""
    _, without, _ = parse(record, "Z")
    for t, z in zip(original[2:], without[2:], strict=True):
        assert t[1:5] == z[1:5]
        prefix = ast.parse(t[10], mode="eval").body
        assert isinstance(prefix, ast.BinOp) and isinstance(prefix.op, ast.Add)
        assert ast.dump(prefix.left) == ast.dump(ast.parse(z[10], mode="eval").body)
    stalled = [i for i in range(2, 7) if int(original[i][5]) == 128]
    if not stalled:
        return "ineligible"
    return "passes" if float(without[stalled[0]][7]) <= 1e-12 else "misses"


def attribute(key, record, route, universe, algebra):
    pool, trials, final = parse(record, route)
    assert final[4:6] == ["-1", "."]
    assert all(float(t[7]) > 1e-12 for t in trials)
    target = algebra.shape(key["target"])
    assert target  # no unsupported target or constant-only law
    compatible = universe.get(target, set())
    positions = [i for i, t in enumerate(trials) if int(t[1]) in compatible]
    assert positions == [
        i for i, t in enumerate(trials) if algebra.shape(t[10]) == target
    ]
    used = [int(trials[i][5]) for i in positions]
    if not compatible:
        label = "outside_library"
    elif not compatible.intersection(pool):
        label = "missed_shortlist"
    elif not positions:
        label = "not_fitted"
    elif max(used) == 128:
        label = "at_cap"
    else:
        label = "below_cap"
    offset = int(bool(dict(algebra.canonical(key["target"])).get(())))
    return {
        "case": key["case"],
        "stratum": key["panel"],
        "route": route,
        "family": key["name"],
        "target_offset": offset,
        "category": label,
        "library_matches": len(compatible),
        "shortlist_matches": len(compatible.intersection(pool)),
        "starts": len(trials),
        "matched_slots": " ".join(str(i + 1) for i in positions),
        "matched_attempts": " ".join(map(str, used)),
        "z_first_stalled": paired_control(record, trials) if route == "T" else "",
    }


def summarize(rows):
    counts = Counter(r["category"] for r in rows)
    compatible = [r for r in rows if r["matched_slots"]]
    return {
        "refused": len(rows),
        **{k: counts[k] for k in LABELS},
        "matching_start": len(compatible),
        "matching_start_with_target_offset": sum(
            r["target_offset"] for r in compatible
        ),
    }


def run(raw, out):
    # Execute only the hash-verified archived canonicalizer. No input directory on sys.path.
    with TemporaryDirectory() as temp:
        path = Path(temp) / "algebra.py"
        path.write_bytes(raw["algebra.py"])
        spec = importlib.util.spec_from_file_location("archived_algebra", path)
        assert spec and spec.loader
        algebra = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(algebra)
    universe = dictionary(raw, algebra)
    refused, ids, hashes = [], set(), set()
    counts, control = Counter(), Counter()
    for panel in ("audit", "confirmation"):
        for key, score, record in rows(raw, panel, load_panel(raw, panel)):
            ids.add(key["case"])
            hashes.add(key["sha"][0])
            route = score["route"]
            counts[panel + "_" + route] += 1
            if panel == "audit" and route == "N":
                control["cases"] += 1
                control["returned"] += int(bool(score["O"]))
                control["proofs"] += int(score["O_proof"] or 0)
                control["strict_hits"] += int(score["O_strict"] or 0)
            if score["G"] == "refused":
                assert route in ("N", "T")
                refused.append(
                    {"panel": panel, **attribute(key, record, route, universe, algebra)}
                )
    assert len(ids) == len(hashes) == 769
    assert len(refused) == 159
    refused.sort(key=lambda r: (r["panel"], r["case"]))
    summary = {
        "scheduled": dict(counts),
        "historical_N_incumbents": dict(control),
        "total": summarize(refused),
        "by_panel_route": {
            k: summarize([r for r in refused if r["panel"] + "_" + r["route"] == k])
            for k in counts
        },
        "N_combined": summarize([r for r in refused if r["route"] == "N"]),
        "T_paired_control": dict(
            Counter(r["z_first_stalled"] for r in refused if r["route"] == "T")
        ),
        "T_control_pass_with_target_offset": sum(
            r["target_offset"] for r in refused if r["z_first_stalled"] == "passes"
        ),
    }
    out.mkdir(exist_ok=False, parents=True)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    with (out / "refusals.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=refused[0].keys(), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(refused)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so integrity checks are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for the two output files")
    parser.add_argument(
        "--cache",
        type=Path,
        help="optional directory of pinned blobs named as in inputs.json",
    )
    args = parser.parse_args()
    run(read_inputs(args.cache), args.out)
