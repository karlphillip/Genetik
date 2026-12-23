"""Independent recount of the published Jetson screen plus an offline QR comparison."""
import csv
import hashlib
import importlib.util
import statistics
import subprocess
import sys
from pathlib import Path

DIGESTS = {
    "results/polynomial_refit_10s.tsv": "24c65bbb74bf76ce7d7b3a1aa8b53bb2f6195906faa2c9f5e336dfdc6dbb3817",
    "results/stage_scores.tsv": "844902e00db38f2cc17f42bb36091cc309599b6a0d2cac3590ecba08de2266a2",
    "polynomial_identity.py": "1cae45edc9e6c17de414bb03b34da35632ce6bd7ee7ce2281a278fa469971f9b",
    "compact_api_probe_reference.cpp": "88b16117c09c6b3dcd4760c015ca6af78f24bf899a40cc2933502e0c64fbfeef",
}
QUAD = {"poly2", "poly3_sparse", "poly3_correlated", "sparsepoly8", "poly5_sparse", "poly5_interactions"}
POLY = QUAD | {"poly3_cubic"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def key(r):
    return r["workload"], r["dataset_seed"], r["arm"]


def joint(r, t):
    return float(r["selected_train_mse"]) <= t and float(r["interpolation_mse"]) <= t


def main(root, binary, output):
    for name, digest in DIGESTS.items():
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name)
    spec = importlib.util.spec_from_file_location("poly", root / "polynomial_identity.py")
    poly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(poly)

    def exact(row, expr):
        if row["workload"] not in POLY:
            return False
        target = poly.parse_polynomial(row["target_equation"], 8)
        require(target is not None, "unresolved polynomial target")
        return target == poly.parse_polynomial(expr, 8)

    rows = read(root / "results/polynomial_refit_10s.tsv")
    raw = {key(r): r for r in rows}
    stages = {key(r): r for r in read(root / "results/stage_scores.tsv")}
    cases = sorted({k[:2] for k in raw})
    require(len(raw) == len(rows) == 280 and len(cases) == 70 and raw.keys() == stages.keys(), "matrix")
    for case in cases:
        block = [raw[case + (a,)] for a in "BPQR"]
        for col in ("search_seed", "target_equation"):
            require(len({r[col] for r in block}) == 1, (case, col))
        require(block[1]["proposal_expression"] == block[2]["proposal_expression"], case)
        for r in block:
            require(0 < float(r["process_cpu_s"]) <= 10, key(r))
            require(int(r["total_loss_attempts"]) <= 600000, key(r))
            # P's batch already includes its proposal. Q/R run after B.
            work = int(r["combined_initializer_work"])
            if r["arm"] in ("Q", "R"):
                work += int(r["proposal_work"]) + int(r["refit_work"])
                candidate = float(r["proposal_train_mse"])
                take = candidate <= 1e-12 and candidate < float(r["baseline_final_train_mse"])
                require(take == (r["selection"] == "refit"), key(r))
                source = "refitted_expression" if take else "baseline_final_expression"
                require(r["selected_expression"] == r[source], key(r))
            require(work <= 100000000, key(r))
    print("seconds", sum(float(r["process_cpu_s"]) for r in rows))
    for arm in "BPQR":
        a = [r for r in rows if r["arm"] == arm]
        print(arm, "joint", [sum(joint(r, t) for r in a) for t in (1e-4, 1e-6, 1e-12)],
              "exact", sum(exact(r, r["selected_expression"]) for r in a),
              "nodes", statistics.median(int(r["selected_nodes"]) for r in a))
    q = [r for r in rows if r["arm"] == "Q"]
    for workload in sorted({k[0] for k in cases}):
        arm_rows = [[r for r in rows if r["workload"] == workload and r["arm"] == a] for a in "BQ"]
        require(all(len(group) == 5 for group in arm_rows), workload)
        counts = [sum(joint(r, 1e-4) for r in group) for group in arm_rows]
        ratios = []
        for field in ("interpolation_mse", "wider_domain_mse", "selected_nodes"):
            b, v = [max(1e-12, statistics.median(float(r[field]) for r in group)) for group in arm_rows]
            ratios.append(v / b)
        print(workload, "1e-4 B and Q", counts, "Q/B interp wider nodes", ratios)
    for arm in "QR":
        chosen = [r for r in rows if r["arm"] == arm and r["selection"] == "refit"]
        print(arm, "accepted", len(chosen), "replaced exact",
              sum(exact(r, r["baseline_final_expression"]) for r in chosen))
        for part in ("interpolation", "wider"):
            print(part, "worse than own incumbent",
                  sum(float(stages[key(r)]["selected_"+part]) >
                      float(stages[key(r)]["baseline_final_"+part]) for r in chosen))
    for power in (0, -20):
        # Pure change of response units applied to fixed errors, no refitting.
        eligible = [r for r in q if float(r["proposal_train_mse"]) * 2.0**(2*power) <= 1e-12]
        chosen = [r for r in eligible if float(r["proposal_train_mse"]) < float(r["baseline_final_train_mse"])]
        print("unit exponent", power, "eligible", len(eligible), "selected", len(chosen),
              "wider worse", sum(float(stages[key(r)]["refit_wider"]) >
                                 float(stages[key(r)]["baseline_final_wider"]) for r in chosen))
        if power == 0:
            print("eligible public search CPU", sum(float(r["public_search_cpu_s"]) for r in eligible))
            print("total Q CPU", sum(float(r["process_cpu_s"]) for r in q))
    inputs = "".join("\t".join((r["workload"], r["dataset_seed"], r["proposal_expression"])) + "\n"
                     for r in q)
    result = subprocess.run([binary.resolve()], input=inputs, text=True, stdout=subprocess.PIPE, check=True)
    records = list(csv.reader(result.stdout.splitlines(), delimiter="\t"))
    require(len(records) == len(q), "offline coverage")
    wins = losses = 0
    with output.open("x", newline="") as stream:
        write = csv.writer(stream, delimiter="\t", lineterminator="\n").writerow
        write(["workload", "dataset_seed"] +
              [a + "_" + col for a in ("direct", "refit") for col in ("train", "interp", "wider", "expression")] +
              ["direct_exact", "refit_exact"])
        for r, rec in zip(q, records):
            require(len(rec) == 10 and tuple(rec[:2]) == key(r)[:2], key(r))
            first, second = [int(exact(r, rec[i])) for i in (5, 9)]
            wins += second > first
            losses += first > second
            write(rec + ([first, second] if r["workload"] in POLY else ["NA", "NA"]))
    for col in (2, 6):
        print("direct" if col == 2 else "refit",
              "exact", sum(exact(r, rec[col + 3]) for r, rec in zip(q, records)),
              "joint", [sum(float(v[col]) <= t and float(v[col+1]) <= t for v in records)
                        for t in (1e-4, 1e-12)])
    print("refit exact gains and losses", wins, losses)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
