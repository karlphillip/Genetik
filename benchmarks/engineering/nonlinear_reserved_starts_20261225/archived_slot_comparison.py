"""Compare current same-toolchain screens with the prior Jetson raw lists."""
import argparse
import csv
import itertools
import json
from pathlib import Path

SEEDS = ("31417018", "31418012", "31418016", "31418032")
ROLES = (("separate-original", "A", "full", "full"),
         ("separate-product", "P", "full", "full"),
         ("separate-random", "R", "full", "full"),
         ("shared-product", "A", "original", "full"),
         ("shared-product", "P", "full", "full"),
         ("shared-random", "A", "original", "full"),
         ("shared-random", "R", "full", "full"))
PAIR_FIELDS = ("seed", "generation", "rank", "left", "right", "status")


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def compare(current, archive):
    details = []
    for seed, (cdir, arm, cview, aview) in itertools.product(SEEDS, ROLES):
        cp = current / seed / cdir / cview / f"pair-slots-{seed}.tsv"
        ap = archive / arm / seed / aview / f"pair-slots-{seed}.tsv"
        x, y = read(cp), read(ap)
        if len(x) != 160 or len(y) != 160:
            raise ValueError(f"slot rows {cp} {ap}")
        pair_mismatch = sum(any(a[k] != b[k] for k in PAIR_FIELDS) for a, b in zip(x, y, strict=True))
        byte_mismatch = sum(a != b for a, b in zip(x, y, strict=True))
        details.append({"seed": seed, "current": f"{cdir}/{cview}", "archived_arm": arm,
                        "rows": 160, "pair_or_status_mismatches": pair_mismatch,
                        "any_field_mismatches": byte_mismatch})
    total = {"file_pairs": len(details), "rows": sum(x["rows"] for x in details),
             "pair_or_status_mismatches": sum(x["pair_or_status_mismatches"] for x in details),
             "any_field_mismatches": sum(x["any_field_mismatches"] for x in details),
             "files_with_any_mismatch": sum(x["any_field_mismatches"] > 0 for x in details)}
    return total, details


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("current", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    total, details = compare(a.current, a.archive,)
    a.out.mkdir(parents=True, exist_ok=False)
    (a.out / "summary.json").write_text(json.dumps(total, indent=2, sort_keys=True) + "\n")
    with (a.out / "details.tsv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=details[0].keys(), delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(details)
    print(json.dumps(total, sort_keys=True))
