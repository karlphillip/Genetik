"""Join the published V2 schedule to the corrected C replay. No fitting."""

import csv
import hashlib
import sys
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[1] / "constructive_resource_qualification_20261221"
)
FILES = {
    "qualification_driver.cpp": "b4f9ad0c8f7376b03af1d72495895997d1939e38d4b12e6ca78bf397c3c85425",
    "results/fresh_confirmation_10cpu_v2.tsv": "5f46d8a823a33816b7a2c274941818f8c75561a456894686aa79c834d724c5c4",
    "results/corrected_c_public_replay.tsv": "30ba834d016aa45a505f9ed05315ca8b5824d12aa7e9d860e5f7271597ee0e83",
}


def check(ok, context):
    if not ok:
        raise ValueError(context)


def records(name):
    result = {}
    with (ROOT / name).open() as f:
        for record in csv.DictReader(f, delimiter="\t"):
            key = tuple(record[k] for k in ("workload_index", "dataset_seed", "arm"))
            r = record["result_row"].split("\t")
            check(record["error"] == "-" and key not in result and len(r) == 34, key)
            check(
                (r[0], r[3], r[1], r[4])
                == (record["workload"], key[1], key[2], record["search_seed"]),
                key,
            )
            result[key] = (record["initializer_seed"], r)
    return result


def panel():
    for path, digest in FILES.items():
        check(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path)
    main = records(list(FILES)[1])
    revised = records(list(FILES)[2])
    check(len(main) == 510 and len(revised) == 170, "schedule")
    check(set(revised) == {k for k in main if k[2] == "C"}, "C coverage")
    for key, (init, r) in revised.items():
        check((init, r[4]) == (main[key][0], main[key][1][4]), key)
    main.update(revised)
    keys = {(w, seed) for w, seed, _ in main}
    check(
        len(keys) == 170
        and all((w, seed, a) in main for w, seed in keys for a in "ABC"),
        "pairing",
    )
    return main


if __name__ == "__main__":
    with Path(sys.argv[1]).open("w") as out:
        for key, (_, r) in sorted(panel().items()):
            print(*key, r[26], r[27], r[22], r[23], r[33], sep="\t", file=out)
