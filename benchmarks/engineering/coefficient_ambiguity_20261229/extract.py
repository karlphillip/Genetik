"""Assemble the non-development inputs from two published investigations."""

import gzip
import json
import sys
from pathlib import Path

from dataset import SIZES, check, digest


def extract(ninth, transfer, discovery, dest):
    dest.mkdir(exist_ok=False)
    used = json.loads((discovery / "data/inputs.json").read_text())
    check(len(used) == 256, "development panel")
    ids = {v["case"] for v in used}
    bindings = {v["sha"] for v in used}
    provenance = {}
    inputs, keys = [], []
    for name, folder, total in [("ninth", ninth, 497), ("transfer", transfer, 272)]:
        path = folder / "evidence"
        provenance[name] = {}

        def data(f, path=path, name=name):
            buf = (path / f).read_bytes()
            provenance[name][f] = digest(buf)
            return buf

        def read(file, data=data):
            return list(map(json.loads, gzip.decompress(data(file)).splitlines()))

        runs = read("runs.jsonl.gz")
        scores = read("scores.jsonl.gz")
        check(len(runs) == len(scores) == total, "length")
        block = []
        for i, (r, s) in enumerate(zip(runs, scores, strict=True)):
            check(r["case"] == s["case"] and r["sha"] == s["sha"][0], "pairing")
            if name == "ninth" and 137900000 <= r["case"] < 137901000:
                check(r["case"] in ids and r["sha"] in bindings, "excluded")
                continue
            check(r["case"] not in ids and r["sha"] not in bindings, "overlap")
            ids.add(r["case"])
            bindings.add(r["sha"])
            arm = "N" if name == "ninth" else ("B" if len(r["runs"]) == 1 else "T")
            raw = r["runs"][arm]["raw"].splitlines()[-1].split("\t")
            expression = raw[-2 if arm == "B" else -3]
            check(
                expression == s["scores"].get(arm, {}).get("expression", "."), "source expression"
            )
            block.append(i)
            inputs.append({"case": r["case"], "sha": r["sha"], "expression": expression})
            keys.append(
                {
                    **{f: r[f] for f in ("case", "name", "grid", "target")},
                    "source": arm,
                    "panel": name,
                    "sha": s["sha"],
                    "base": s["scores"].get(arm),
                }
            )
        check(len(block) == (241 if name == "ninth" else 272), "panel length")
        for split, n in SIZES.items():
            raw = data("targets/" + split + ".f64")
            width = n * 8
            check(len(raw) == total * width, "shape")
            (dest / (name + "-" + split + ".f64")).write_bytes(
                b"".join(raw[i * width : (i + 1) * width] for i in block)
            )
    for file, obj in [("inputs", inputs), ("keys", keys), ("origin", provenance)]:
        (dest / (file + ".json")).write_text(
            json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
        )


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
