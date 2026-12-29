"""Generate stress pairs by basis rank only. No LM, baseline or test scoring."""

import json
import sys
import time
from pathlib import Path

from analyze import decode, shape
from fixtures import FIRST, LIMIT, QUOTA, law, rows
from run import call, check, cpu, digest, encoded


def classify(item, codes, index):
    case = FIRST + 2 * index
    target = law(case + 1, "offset_exp_sum", True)
    check(
        item["case"] == case + 1 and item["sha"] == digest(rows(case + 1, target, "train")),
        "training rows",
    )
    ids = item["ids"]
    check(
        len(set(ids)) == len(ids) == 8
        and all(0 <= idx < 52992 and (idx % 46 == 45) == (n < 2) for n, idx in enumerate(ids)),
        "basis IDs",
    )
    return [i for i, k in enumerate(ids) if codes[k] == shape(target)] == [7]


def replay(records, raw):
    codes = decode(raw)
    chosen = []
    check(0 < len(records) <= LIMIT, "count")
    for idx, record in enumerate(records):
        check(len(chosen) < QUOTA, "overshoot")
        if classify(record, codes, idx):
            chosen.append(record["case"] - 1)
    check(len(chosen) == QUOTA or len(records) == LIMIT, "incomplete scan")
    return chosen


def scan(binary, dest):
    st = time.monotonic()

    def usage():
        return {"cpu": cpu() + time.process_time(), "elapsed": time.monotonic() - st}

    records = []
    selected = []
    for i in range(LIMIT):
        check(usage()["cpu"] < 140 and usage()["elapsed"] < 220, "reserve")
        case = FIRST + 2 * i + 1
        data = rows(case, law(case, "offset_exp_sum", True), "train")
        if i == 0:
            library = call(binary, ["L", "0"], data)["raw"]
            codes = decode(library)
        k = call(binary, ["K", "0"], data)
        item = {"case": case, "sha": digest(data), "ids": list(map(int, k["raw"].split()))}
        records.append(item)
        if classify(item, codes, i):
            selected.append(case - 1)
            if len(selected) == QUOTA:
                break
    check(selected == replay(records, library), "selection")
    meta = dict(
        binary_sha=digest(binary.read_bytes()), records=records, selected=selected, **usage()
    )
    check(meta["cpu"] <= 150 and meta["elapsed"] <= 240, "scan limits")
    with dest.open("xb") as f:
        f.write(encoded(meta))
    print(len(selected), len(records), usage())


if __name__ == "__main__":
    if sys.argv[1] == "verify":
        import gzip

        root = Path(__file__).parent
        obj = json.loads((root / "selection.json").read_text())
        library = gzip.decompress((root / "evidence/library.tsv.gz").read_bytes()).decode()
        check(replay(obj["records"], library) == obj["selected"], "rank list")
        print(len(obj["selected"]), len(obj["records"]))
    else:
        scan(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
