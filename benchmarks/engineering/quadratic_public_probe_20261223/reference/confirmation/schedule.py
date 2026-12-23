"""Write the frozen 1,120-run design. Does not launch anything."""
import csv
import hashlib
import sys
from pathlib import Path

NAMES = ("poly2", "lograd2", "poly3_sparse", "poly3_correlated", "nested3", "exp_product3",
         "rational3", "trig3", "feynman5", "sparsepoly8", "outclass3", "poly5_sparse",
         "poly3_cubic", "poly5_interactions")


def number(label):
    return int.from_bytes(hashlib.sha256(("Genetik-Q-confirm-v1/" + label).encode()).digest()[:8], "big")


def design():
    groups = []
    used = set()
    for wi, name in enumerate(NAMES):
        for rep in range(20):
            label = f"{name}/{rep}"
            ds = 1100000000 + number("data/" + label) % 400000000
            ss = 2600000000 + number("search/" + label) % 400000000
            ids = {ds, ds + 100000, ds + 200000, ss}
            if len(ids) != 4 or ids & used:
                raise ValueError("seed collision")
            used.update(ids)
            offset = (wi + rep) % 4
            order = "BPQR"[offset:] + "BPQR"[:offset]
            groups.append((number("order/" + label), wi, rep, name, ds, ss, order))
    for _, wi, rep, name, ds, ss, order in sorted(groups):
        for arm in order:
            yield wi, name, rep, arm, ds, ss, 10


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["workload_index", "workload", "replicate", "arm", "dataset_seed",
                         "search_seed", "budget_cpu_s"])
        writer.writerows(design())
