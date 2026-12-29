"""Run in the new checkout with the prior x86-64 directory as argument 1."""

import gzip
import json
import sys
from hashlib import sha256
from pathlib import Path


def extract(source, dest):
    evidence = source / "evidence"
    dest.mkdir(exist_ok=False)

    def load(name):
        return list(
            map(
                json.loads,
                gzip.decompress((evidence / (name + ".jsonl.gz")).read_bytes()).splitlines(),
            )
        )

    runs = load("runs")
    scores = load("scores")
    ids = [k for k, r in enumerate(runs) if 137900000 <= r["case"] < 137901000]
    if len(runs) != 497 or len(ids) != 256:
        raise ValueError("archive size")
    inputs = []
    keys = []
    for k in ids:
        r, s = runs[k], scores[k]
        a = r["runs"]["N"]["raw"].splitlines()[-1].split("\t")[-3]
        if (s["case"], s["sha"][0], s["scores"].get("N", {}).get("expression", ".")) != (
            r["case"],
            r["sha"],
            a,
        ):
            raise ValueError("binding")
        inputs.append({"case": r["case"], "sha": r["sha"], "expression": a})
        keys.append(
            {
                **{x: r[x] for x in ["case", "target", "grid", "name"]},
                "sha": s["sha"],
                "N": s["scores"].get("N"),
            }
        )
    for name, obj in [("inputs", inputs), ("audit_keys", keys)]:
        (dest / (name + ".json")).write_text(
            json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
        )
    for split, n in [("train", 128), ("interpolation", 256), ("outside", 256), ("boundary", 27)]:
        data = (evidence / "targets" / (split + ".f64")).read_bytes()
        if len(data) != len(runs) * n * 8:
            raise ValueError("length")
        (dest / (split + ".f64")).write_bytes(
            b"".join(data[k * n * 8 : (k + 1) * n * 8] for k in ids)
        )
    sources = [
        "runs.jsonl.gz",
        "scores.jsonl.gz",
        *["targets/" + f + ".f64" for f in ["train", "interpolation", "outside", "boundary"]],
    ]
    (dest / "origin.json").write_text(
        json.dumps(
            {key: sha256((evidence / key).read_bytes()).hexdigest() for key in sources},
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
