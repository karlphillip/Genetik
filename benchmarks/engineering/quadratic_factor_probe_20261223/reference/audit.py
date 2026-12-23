"""Independent recount of the published Jetson screen plus a separate x86/offline probe."""
import csv
import hashlib
import importlib.util
import math
from collections import Counter
from pathlib import Path
from statistics import median
import subprocess
import sys

QUAD = {"poly2", "poly3_correlated", "poly3_sparse", "poly5_sparse", "poly5_interactions", "sparsepoly8"}
DIGESTS = {
    "confirmation_schedule.tsv": "733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68",
    "results/confirmation_runs.tsv": "f3ce3cd7ea33a98e60f83a600b10808c807b7521fbe5297ba337a67c9acaf09b",
    "results/independent_score_replay.tsv": "7469a13bb1b1bbec5d5666320681172bcfa5091ea6859b75d2426b7a880dbeb6",
    "source/polynomial_refit_audit_20261223/polynomial_identity.py":
        "1cae45edc9e6c17de414bb03b34da35632ce6bd7ee7ce2281a278fa469971f9b",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def joint(row, t):
    return float(row["selected_train_mse"]) <= t and float(row["interpolation_mse"]) <= t


def main(root, binary, output):
    for name, digest in DIGESTS.items():
        check(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name)
    checker = root / "source/polynomial_refit_audit_20261223/polynomial_identity.py"
    spec = importlib.util.spec_from_file_location("identity", checker)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def poly(s):
        return mod.parse_polynomial(s, 8)

    plan = read(root / "confirmation_schedule.tsv")
    raw = root / "results/confirmation_runs.tsv"
    # The schedule and executable each emit workload and arm. Verify both before DictReader.
    with raw.open(newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        header = next(reader)
        for i, fields in enumerate(reader):
            check(len(header) == len(fields) and fields[2:3] == fields[12:13] and fields[4] == fields[13], i)
    runs = read(raw)
    check(len(runs) == len(plan) == 1120, "row counts")
    blocks = {}
    for i, (run, slot) in enumerate(zip(runs, plan)):
        check(int(run["schedule_index"]) == i and all(run[k] == v for k, v in slot.items()), i)
        check(run["execution_status"] == "complete" and run["execution_returncode"] == "0", i)
        check(0 < float(run["process_cpu_s"]) <= 10 and int(run["total_loss_attempts"]) <= 600000, i)
        check(int(run["estimated_workspace_bytes"]) <= 64 * 1024**2, i)
        work = int(run["combined_initializer_work"])
        if run["arm"] in "QR":
            work += int(run["proposal_work"]) + int(run["refit_work"])
            score = float(run["proposal_train_mse"])
            take = score <= 1e-12 and score < float(run["baseline_final_train_mse"])
            check((run["selection"] == "refit") == take, i)
            check(run["selected_expression"] == run["refitted_expression" if take else "baseline_final_expression"], i)
        check(work <= 100000000, i)
        block = blocks.setdefault((run["workload"], run["dataset_seed"]), {})
        check(run["arm"] not in block, i)
        block[run["arm"]] = run
    check(len(blocks) == 280, "pair count")
    for key, block in blocks.items():
        check(set(block) == set("BPQR"), key)
        for field in ("target_equation", "search_seed"):
            check(len({r[field] for r in block.values()}) == 1, (key, field))
    primary = {k: b for k, b in blocks.items() if k[0] in QUAD}
    check(len(primary) == 120, "primary denominator")
    targets = {k: poly(b["B"]["target_equation"]) for k, b in primary.items()}
    check(all(targets.values()), "invalid target")
    exact = {}
    print("total CPU", sum(float(r["process_cpu_s"]) for r in runs))
    for arm in "BPQR":
        a = [b[arm] for b in blocks.values()]
        exact[arm] = {k for k, b in primary.items() if poly(b[arm]["selected_expression"]) == targets[k]}
        extra = {k for k, b in primary.items()
                 if poly(b[arm]["selected_expression"].replace("sqrt(1.0)", "1.0")) == targets[k]}
        print(arm, "joint", [sum(joint(r, t) for r in a) for t in (1e-4, 1e-6, 1e-12)],
              "primary exact", len(exact[arm]), "supplemental only", sorted(extra - exact[arm]),
              "median nodes", median(int(r["selected_nodes"]) for r in a))
    pvalues = []
    for arm in "BR":
        w, l = len(exact["Q"] - exact[arm]), len(exact[arm] - exact["Q"])
        p = min(1., 2 * sum(math.comb(w+l, i) for i in range(min(w,l)+1)) / 2**(w+l))
        pvalues.append((p, arm))
        print("Q vs", arm, w, l, "net", w-l)
        check(w-l >= 24 and sum(joint(b["Q"], 1e-12) - joint(b[arm], 1e-12)
                               for b in blocks.values()) > 0, arm)
    adjusted = 0.
    for j, (p, arm) in enumerate(sorted(pvalues)):
        adjusted = max(adjusted, (2-j)*p)
        print("Holm vs", arm, adjusted)
        check(adjusted < .05, arm)
    check(median(int(b["Q"]["selected_nodes"]) for b in blocks.values()) <=
          1.1 * median(int(b["B"]["selected_nodes"]) for b in blocks.values()), "nodes")
    for work in sorted({k[0] for k in blocks}):
        rows = [b for k, b in blocks.items() if k[0] == work]
        check(len(rows) == 20 and sum(joint(b["Q"], 1e-4)-joint(b["B"], 1e-4) for b in rows) >= 0, work)
        for col in ("interpolation_mse", "wider_domain_mse"):
            q, b = [max(1e-12, median(float(r[a][col]) for r in rows)) for a in "QB"]
            check(q <= 1.10*b, (work, col))
    print("guardrails passed on recorded fields")
    scores = {(s["schedule_index"], s["model"]): s
              for s in read(root / "results/independent_score_replay.tsv")}
    qrows = [b["Q"] for b in blocks.values()]
    eligible = [r for r in qrows if float(scores[r["schedule_index"], "refit"]["train_nmse"]) <= 1e-12]
    print("scaled by training variance", len(eligible), Counter(r["workload"] for r in eligible))
    print("public CPU on eligible inputs", sum(float(r["public_search_cpu_s"]) for r in eligible))
    print("Q total CPU", sum(float(r["process_cpu_s"]) for r in qrows))
    print("all Q post-search CPU", sum(float(r["process_cpu_s"])-float(r["public_search_cpu_s"]) for r in qrows))
    for exp in (0, -10, -20):
        chosen = [r for r in qrows if float(r["proposal_train_mse"]) < float(r["baseline_final_train_mse"])
                  and math.ldexp(float(r["proposal_train_mse"]), 2*exp) <= 1e-12]
        worse = sum(float(scores[r["schedule_index"], "refit"]["wider_mse"]) >
                    float(scores[r["schedule_index"], "baseline"]["wider_mse"]) for r in chosen)
        print("rescale fixed errors", exp, "accepted", len(chosen), "worse wider", worse)

    # The probe receives input IDs only. Neither archived scores nor target expressions are inputs.
    cases = "".join(f"{w} {seed}\n" for w, seed in blocks)
    data = subprocess.run([binary.resolve()], input=cases, text=True, capture_output=True, check=True)
    records = list(csv.reader(data.stdout.splitlines(), delimiter="\t"))
    check(len(records) == 2*len(blocks), "offline coverage")
    changed = []
    for arm in (0, 1):
        counts = Counter()
        for key, a, b in zip(blocks, records[::2], records[1::2]):
            row = (a, b)[arm]
            check(len(row) == 10 and tuple(row[:2]) == key and int(row[2]) == arm, key)
            check(int(row[7]) <= 31 and int(row[8]) <= 6, key)
            if arm and a[3:] != b[3:]:
                check(b[3] == "factored", key)
                changed.append(key)
            if key in primary:
                m = poly(row[9])
                counts["support"] += m.keys() == targets[key].keys()
                counts["exact"] += m == targets[key]
                counts["three-way strict"] += max(map(float, row[4:7])) <= 1e-12
            elif max(map(float, row[4:7])) <= 1e-12:
                counts["outside"] += 1
        print("factor enabled", arm, counts)
    print("changed", changed)
    with output.open("x", newline="") as stream:
        w = csv.writer(stream, delimiter="\t", lineterminator="\n")
        w.writerow("workload seed enabled status train interpolation wider nodes depth expression".split())
        for row in records:
            if tuple(row[:2]) in changed:
                w.writerow(row)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
