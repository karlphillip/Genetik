"""Counterfactual selection from pre-existing training logs. Runs no fits."""

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import subprocess
import tempfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "96f52b6b03299b4dd7035abe90a74f471785b77e"
DIR = "benchmarks/engineering/guarded_intercept_20261230/"
KEYS = "75a1887baa50634879120dc8383cfa5177c00b47"
KEY_PATH = "benchmarks/engineering/coefficient_ambiguity_20261229/data/keys.json"
DATA = {
    "keys.json": "adf4351e821c1f1911aaf3a8fdc4f7f352d09f0023a52a1231aea622de357c13",
    "schedule.json": "4b776fdf2f8fd040e75dfb15fdcacacc1ddc047b103bcee809bc37401a209880",
    "algebra.py": "f764c2d00feb20432003ba4acafc960bf7762bf5bd194b1b8bf76113de29f55b",
    "runs.jsonl": "f2f6d7523cb8056b2093219a8dde546f6d09ebb1ae77ebf52aca51ea3986d7b3",
    "scores.jsonl": "1d79337bf089f5f89137fd0480c7f3e92bcf7df152b882eec617ba2c4ae460f2",
    "witnesses.jsonl": "ced9c16f545060da7839ccd5625e00f188a9b4c7bc3ba75b3624dc37c91ef255",
}


def read(cache):
    raw = {}
    for name, digest in DATA.items():
        path = ("evidence/arm64/" if name.endswith(".jsonl") else "") + name
        obj = f"{KEYS}:{KEY_PATH}" if name == "keys.json" else f"{SOURCE}:{DIR}{path}"
        b = (
            (cache / name).read_bytes()
            if cache
            else subprocess.check_output(["git", "cat-file", "blob", obj], cwd=HERE)
        )
        if hashlib.sha256(b).hexdigest() != digest:
            raise ValueError(f"mismatched source {obj}")
        raw[name] = b
    return raw


def parse(worker):
    assert worker["returncode"] == 0 and not worker.get("failure")
    fields = [line.split("\t") for line in worker["raw"].splitlines()]
    trials = [r for r in fields if r[0] == "trial"]
    (final,) = [r for r in fields if r[0] == "final"]
    assert len(trials) in (8, 9)
    assert all(
        len(t) == 15
        and 0 < int(t[5]) <= int(t[13]) == 128
        and math.isfinite(float(t[7]))
        and float(t[7]) >= 0
        for t in trials
    )
    assert sum(int(t[5]) for t in trials) == int(final[3]) <= 1152
    valid = [
        (float(t[8]), i)
        for i, t in enumerate(trials)
        if float(t[7]) <= 1e-12 and math.isfinite(float(t[8]))
    ]
    winner = min(valid)[1] if valid else -1
    assert winner == int(final[4])
    assert final[5] == ("." if winner < 0 else trials[winner][12])
    capped = [t for t in trials[2:7] if int(t[5]) == 128]
    assert (len(trials) == 9) == (bool(capped) and not any(i < 8 for _, i in valid))
    if len(trials) == 9:
        assert trials[8][1] == capped[0][1]
    return trials, final, valid


def route(n, spent, admitted):
    # This function gets only the original N training record.
    if admitted:
        return "keep", []
    if spent > 1024:
        return "short_budget", []
    eligible = [i for i in range(8) if int(n[i][5]) == 128]
    eligible.sort(key=lambda i: (float(n[i][7]), i))
    return ("try" if eligible else "none"), eligible


def check_selection(expr, score, key, witness, algebra):
    if expr == ".":
        assert score["status"] == "refused" and witness is None
        return (0, 0, 0)
    assert score["status"] == "scored" and score["expression"] == expr
    mse = score["mse"]
    assert len(mse) == 4 and all(math.isfinite(x) and x >= 0 for x in mse)
    proof = int(algebra.identity(expr, key["target"]))
    assert witness["status"] == ("unresolved" if proof else "disproved")
    return (1, int(max(mse[:3]) <= 1e-24), proof)


def run(raw, selector, out):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "algebra.py"
        path.write_bytes(raw["algebra.py"])
        spec = importlib.util.spec_from_file_location("pinned_algebra", path)
        assert spec and spec.loader
        algebra = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(algebra)
    schedule = json.loads(raw["schedule.json"])["training_only_schedule"]
    keys = {r["case"]: r for r in json.loads(raw["keys.json"]) if r["panel"] == "ninth"}

    def records(name):
        return list(map(json.loads, raw[name + ".jsonl"].splitlines()))

    witnesses = {r["key"]: r for r in records("witnesses")}
    assert len(schedule) == len(keys) == len({r["case"] for r in schedule}) == 241
    result = []
    native_input = []
    expected = []
    uniform = [Fraction(), Fraction(), Fraction()]
    for plan, runlog, scored in zip(
        schedule, records("runs"), records("scores"), strict=True
    ):
        case = plan["case"]
        assert case == runlog["case"] == scored["case"]
        assert runlog["train_sha256"] == plan["train_sha256"] == keys[case]["sha"][0]
        n, nf, _ = parse(runlog["runs"]["N"])
        spent = int(nf[3])
        keep = nf[5] != "."
        action, eligible = route(n, spent, keep)
        pick = eligible[0] if eligible else -1
        native_input.append(
            f"{spent} {int(keep)} " + " ".join(f"{t[5]} {t[7]}" for t in n[:8])
        )
        expected.append(pick)
        # Bind the profiled trials only after deciding which one to reuse.
        p, pf, admitted = parse(runlog["runs"]["P"])
        for x, y in zip(n[:8], p[:8], strict=True):
            assert x[1:5] == y[1:5] and x[10] == y[10]
        # Score only archived winners. Reject any hypothetical decision for which
        # an admitted alternative would need an unpublished assessment.
        for _, i in admitted:
            if i in eligible:
                assert p[i][12] == pf[5]
        for split, sha in zip(
            ("train", "interpolation", "outside", "boundary"),
            keys[case]["sha"],
            strict=True,
        ):
            assert scored["sha256"][split] == sha
        truth = keys[case]
        offset = int(bool(dict(algebra.canonical(truth["target"])).get(())))
        by_arm = {}
        for arm, expr in (("N", nf[5]), ("P", pf[5])):
            by_arm[arm] = check_selection(
                expr,
                scored["scores"][arm]["final"],
                truth,
                witnesses.get(f"{case}_{arm}_final"),
                algebra,
            )

        def trial(i, by_arm=by_arm, admitted=admitted):
            return by_arm["P"] if any(j == i for _, j in admitted) else (0, 0, 0)

        by_arm["S"] = trial(pick) if eligible else by_arm["N"]
        for i in eligible:
            for j, value in enumerate(trial(i)):
                uniform[j] += Fraction(value, len(eligible))
        extra = int(p[pick][5]) if eligible else 0
        assert spent + extra <= 1152
        if keep:
            assert by_arm["S"] == by_arm["N"]
        row = {
            "case": case,
            "group": plan["group"],
            "family": plan["name"],
            "offset": offset,
            "action": action,
            "eligible": len(eligible),
            "source_slot": pick + 1 if eligible else "",
            "N_attempts": spent,
            "P_attempts": int(pf[3]),
            "S_extra": extra,
            "S_attempts": spent + extra,
            "N_starts": len(n),
            "S_starts": len(n) + int(bool(eligible)),
        }
        for arm, outcomes in by_arm.items():
            for metric, value in zip(
                ("returned", "strict", "proof"), outcomes, strict=True
            ):
                row[arm + "_" + metric] = value
        result.append(row)
    choices = subprocess.check_output(
        [str(selector.resolve()), "replay"],
        input="\n".join(native_input) + "\n",
        text=True,
    )
    assert list(map(int, choices.splitlines())) == expected

    def totals(rows):
        return {
            k: sum(r[k] for r in rows)
            for k in rows[0]
            if k.startswith(("N_", "P_", "S_"))
        }

    def group(group_name):
        return [r for r in result if r["group"] == group_name]

    summary = {
        "counts": totals(result),
        "by_group": {
            name: totals(group(name)) for name in sorted({r["group"] for r in result})
        },
        "ordinary_offset": totals([r for r in group("ordinary") if r["offset"]]),
        "routing": dict(Counter(r["action"] for r in result)),
        "new_strict": [r["case"] for r in result if r["S_strict"] > r["N_strict"]],
        "new_proofs": [r["case"] for r in result if r["S_proof"] > r["N_proof"]],
        "P_lost_strict": [r["case"] for r in result if r["P_strict"] < r["N_strict"]],
        "P_lost_proofs": [r["case"] for r in result if r["P_proof"] < r["N_proof"]],
        "full_P_after_N_refusal_over_cap": sum(
            not r["N_returned"] and r["N_attempts"] + r["P_attempts"] > 1152
            for r in result
        ),
        "uniform_expected_additional": dict(
            zip(("returned", "strict", "proof"), map(str, uniform), strict=True)
        ),
        "max_S_attempts": max(r["S_attempts"] for r in result),
        "max_S_starts": max(r["S_starts"] for r in result),
        "ten_starts": sum(r["S_starts"] == 10 for r in result),
    }
    out.mkdir(parents=True, exist_ok=False)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    with (out / "cases.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=result[0].keys(), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(result)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Required integrity assertions disabled")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("selector", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cache", type=Path)
    args = cli.parse_args()
    run(read(args.cache), args.selector, args.output)
