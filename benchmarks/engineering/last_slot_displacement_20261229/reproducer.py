"""Audit one offset counterexample offline, or repeat it on a given binary."""

import gzip
import json
import struct
import sys
import time
from pathlib import Path

from analyze import arms_match, audit_run, identity, shape
from compare import signatures
from counterexample import law, read_codes
from fixtures import rows
from run import HERE, call, check, cpu, digest, encoded, final, result

ROOT = HERE / "evidence/incident"
CASE = 133900028
ORIGINAL = "e900cb642cac6fd6294ad38be80c43d155a1057f594f923bb20ebffe515fa3bd"


def split(name):
    offset, count = {
        "train": (0, 128),
        "interpolation": (128, 256),
        "outside": (384, 256),
        "boundary": (640, 27),
    }[name]
    # Only training labels are read before all model decisions are recorded.
    with (ROOT / "targets.f64").open("rb") as f:
        f.seek(8 * offset)
        y = struct.unpack(f"<{count}d", f.read(8 * count))
    x = rows(CASE, law(CASE), name).splitlines()
    return b"".join(
        a.rsplit(b" ", 1)[0] + b" " + repr(b).encode() + b"\n" for a, b in zip(x, y, strict=True)
    )


def run(binary=None, output=None, original=False):
    st = time.monotonic()
    raw = gzip.decompress((ROOT / "scan.jsonl.gz").read_bytes())
    check(digest(raw) == json.loads((ROOT / "meta.json").read_text())["sha"], "archive")
    example = json.loads(raw.splitlines()[-1])
    check(example["case"] == CASE and example["target"] == law(CASE), "incident")
    train = split("train")
    check(digest(train) == example["sha"], "training")
    saved = example["runs"]
    arms = "BTCRF" if original else "BTCRFG"
    key = example["seed"]
    recorded = {}
    if binary:
        output.mkdir(exist_ok=False)
        if original:
            check(digest(binary.read_bytes()) == ORIGINAL, "original binary")
        with (output / "trials.jsonl").open("xb") as file:
            for a in arms:
                r = call(binary, [a, key], train)
                recorded[a] = r
                file.write(encoded({"arm": a, **r}))
    else:
        recorded = saved
    splits = [train] + [split(k) for k in ("interpolation", "outside", "boundary")]
    archived = json.loads(gzip.decompress((ROOT / "scores.jsonl.gz").read_bytes()))
    check(archived["case"] == CASE and archived["sha"] == list(map(digest, splits)), "assessments")
    codes = read_codes()
    values = {}
    for arm, r in recorded.items():
        delta = {k for k, v in signatures(r).items() if v != signatures(saved[arm])[k]}
        expr = final(r)
        metrics = audit_run(r, shape(law(CASE)), codes, arm, law(CASE))
        mse = None
        if expr != ".":
            if binary:
                fields = call(binary, ["score"], expr.encode() + b"\n" + b"".join(splits))[
                    "raw"
                ].split()
                mse = list(map(float, fields[2:]))
            else:
                mse = archived["scores"][arm]["mse"]
        values[arm] = {
            "output": expr,
            "proof": expr != "." and identity(expr, law(CASE)),
            "attempts": metrics["losses"],
            "changed_fields": sorted(delta),
            "mse": mse,
            "mse_matches": mse == archived["scores"].get(arm, {}).get("mse"),
        }
    if not original:
        arms_match(recorded, int(key))
    check(result(recorded["B"])[1] == "residual", "upstream changed")
    reproduced = (
        result(recorded["T"])[4] == "7"
        and values["T"]["proof"]
        and all(final(recorded[k]) == "." for k in "CRF")
        and (original or final(recorded["G"]) == final(recorded["T"]))
    )
    report = {"case": CASE, "target": law(CASE), "arms": values, "reproduced": reproduced}
    if binary:
        report.update(
            binary_sha=digest(binary.read_bytes()),
            cpu=cpu() + time.process_time(),
            elapsed=time.monotonic() - st,
        )
        (output / "result.json").write_bytes(encoded(report))
    print(json.dumps(report, indent=2, sort_keys=True))
    check(reproduced, "different result")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif len(sys.argv) in (3, 4):
        check(len(sys.argv) == 3 or sys.argv[3] == "original", "arguments")
        run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), len(sys.argv) == 4)
    else:
        raise SystemExit("reproducer.py [BINARY NEW_DIRECTORY [original]]")
