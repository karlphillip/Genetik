"""Export fixed prior bindings. Reconstruct the prediction without using assessment outcomes to choose starts."""

import gzip
import json
import sys
from pathlib import Path

LEGACY = {131900332, 131900430, 131900440, 131901113}


def create(old, prior):
    controls = {}
    for folder in (old, prior):

        def read(name, path=folder):
            return map(
                json.loads, gzip.decompress((path / (name + ".jsonl.gz")).read_bytes()).splitlines()
            )

        for row, score in zip(read("runs"), read("scores"), strict=True):
            i = row["case"]
            if folder == prior and i not in LEGACY:
                continue
            if i != score["case"] or str(i) in controls:
                raise ValueError(i)
            r = row["runs"]

            def fields(a, records=r):
                return records[a]["raw"].splitlines()[-1].split("\t")

            def trace(a, records=r):
                return [z.split("\t") for z in records[a]["raw"].splitlines()[2:-1]]

            prefix = trace("T")
            wanted = prefix.copy()
            chosen = "T"
            if fields("T")[5] == "." and any(int(z[5]) == 128 for z in prefix[2:7]):
                donor = "D" if folder == old else "F"
                src = next(k for k in range(2, 7) if prefix[k][5] == "128")
                extra = trace(donor)[-1]
                if (
                    extra[:5] != prefix[src][:5]
                    or extra[10] == prefix[src][10]
                    or int(extra[13]) != 128
                ):
                    raise ValueError("donor")
                wanted.append(extra)
                chosen = donor
            group = (
                "legacy"
                if folder == prior
                else "stress"
                if row["name"] == "challenge"
                else "regression"
                if i < 135900000
                else "archive"
            )
            controls[str(i)] = {
                **{k: row[k] for k in ("name", "target", "seed", "grid")},
                "group": group,
                "sha": score["sha"],
                "expression": fields(chosen)[5],
                "loss": sum(int(x[5]) for x in wanted),
                "choices": [int(x[1]) for x in wanted],
                "work": [int(x[5]) for x in wanted],
                "score": score["scores"].get(chosen),
                "B_work": int(fields("B")[4]),
                "T": fields("T")[5],
                "J": fields("J")[5],
                "J_work": int(fields("J")[3]),
            }
    if len(controls) != 241:
        raise ValueError("count")
    return json.dumps(controls, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


if __name__ == "__main__":
    print(create(*map(Path, sys.argv[1:])), end="")
