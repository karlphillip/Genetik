"""Audit one pinned development screen. No new searches or changes to its records."""
import csv
import hashlib
import importlib.util
import math
from pathlib import Path
import statistics
import subprocess
import sys
from collections import defaultdict

HASHES = {
    "results/development_10s.tsv": "c9c2ff9fb2a106b082cfdca942a3c38531806ede8217b1fe41c87a3c3db95380",
    "results/pilot_3s.tsv": "e9ea3d73f3ab504679bcd2b39a5fec6becc2afba3434e1d7b67891af2028b68a",
    "results/archived_confirmation_metrics.tsv": "713ca23c6aa7041f9ff8e341da4184a981e47006f5e9c22b50579cdd4494df5e",
    "compact_api_probe_reference.cpp": "88b16117c09c6b3dcd4760c015ca6af78f24bf899a40cc2933502e0c64fbfeef",
    "polynomial_challenger_probe.cpp": "fcad3796e677718e38e2429db3f7b474fd04abc53009819bb24cc9bfeec1a0b5",
    "polynomial_identity.py": "1cae45edc9e6c17de414bb03b34da35632ce6bd7ee7ce2281a278fa469971f9b",
}
METRICS = ("final_train_mse", "interpolation_mse", "extrapolation_mse")
POLYS = {"poly2", "poly3_sparse", "poly3_correlated", "sparsepoly8", "poly5_sparse",
         "poly3_cubic", "poly5_interactions"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, name):
    with (root / "results" / name).open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def groups(rows, budget, repeats):
    blocks = defaultdict(dict)
    for r in rows:
        key = (r["workload"], r["dataset_seed"])
        arm = r["arm"]
        require(arm not in blocks[key] and float(r["budget_cpu_s"]) == budget, key)
        blocks[key][arm] = r
    workloads = {key[0] for key in blocks}
    require(len(workloads) == 14 and all(sum(k[0] == w for k in blocks) == repeats
                                       for w in workloads), "coverage")
    for key, block in blocks.items():
        require(set(block) == set("ABCPR"), key)
        for col in ("search_seed", "target_equation"):
            require(len({r[col] for r in block.values()}) == 1, (key, col))
    fields = ("initializer_status", "initializer_work", "provided_expressions",
              "generation0_best", "generation0_rng_hash")
    matches = sum(all(b["B"][k] == b["C"][k] for k in fields) for b in blocks.values())
    refined = sum(int(r["final_refinement_attempts"]) > 0 for r in rows)
    print(f"{budget}s B/C matches {matches}/{len(blocks)}, any refinement {refined}/{len(rows)}")
    return blocks


def model(r):
    return (*[float(r[k]) for k in METRICS], int(r["nodes"]), r["final_expression"])


def joint(m, threshold):
    return m[0] <= threshold and m[1] <= threshold


def replay(blocks, exe):
    inputs = []
    order = []
    for key, block in sorted(blocks.items()):
        for arm in "PR":
            r = block[arm]
            require("challenger=success" in r["initializer_detail"], key)
            # If present, the released candidate comes first. Only the last is new.
            raw = r["provided_expressions"].split(" || ")[-1]
            inputs.append("\t".join((*key, block["B"]["final_expression"], raw, r["target_equation"])))
            order.append((key, arm))
    process = subprocess.run([exe], input="\n".join(inputs) + "\n", text=True,
                             stdout=subprocess.PIPE, check=True)
    lines = process.stdout.splitlines()
    require(len(lines) == len(order), "record count")
    models = {k: {a: model(r) for a, r in b.items()} for k, b in blocks.items()}
    for (key, arm), line in zip(order, lines):
        choice, *fields = line.split("\t")
        require(len(fields) == 8, key)
        b = models[key]["B"]
        for v, saved in zip(map(float, fields[:3]), b[:3]):
            require(math.isclose(v, saved, rel_tol=1e-10, abs_tol=1e-24), (key, v, saved))
        fit = (*map(float, fields[3:6]), int(fields[6]), fields[7])
        require(choice == ("fit" if fit[0] < float(fields[0]) else "B"), "training rule")
        models[key][arm + "fit"] = fit
        models[key][arm + "pick"] = fit if choice == "fit" else b
        # Post-hoc diagnostic on this suite only. No test metric enters either rule.
        models[key][arm + "strict"] = fit if choice == "fit" and fit[0] <= 1e-12 else b
    return models


def report(blocks, models, identity, stream):
    write = csv.writer(stream, delimiter="\t", lineterminator="\n").writerow
    write(("workload", "dataset_seed", "arm", "source", "train", "interpolation",
           "extrapolation", "nodes", "polynomial_class", "expression"))
    for arm in ("B", "C", "P", "R", "Pfit", "Rfit", "Ppick", "Rpick", "Pstrict", "Rstrict"):
        values = []
        exact = 0
        for key, group in models.items():
            m = group[arm]
            values.append(m)
            label = "outside_polynomial_set"
            if key[0] in POLYS:
                # The largest ambient dimension is eight. A target can omit variables.
                target = identity.parse_polynomial(blocks[key]["B"]["target_equation"], 8)
                require(target is not None, key)
                label = ("declined" if m[3] == 0 else
                         identity.classify(target, identity.parse_polynomial(m[-1], 8)))
                exact += label == "proved_exact_real_polynomial_equality"
            if arm.endswith(("fit", "pick", "strict")):
                source = "B" if m is group["B"] else ("declined" if not m[3] else "refit")
                write((*key, arm, source, *m[:4], label, m[-1]))
        counts = [sum(joint(m, t) for m in values) for t in (1e-4, 1e-6, 1e-12)]
        print(arm, "joint", counts, "exact", exact, "nodes among returned",
              statistics.median(m[3] for m in values if m[3]))
    for w in sorted({k[0] for k in models}):
        rows = [v for k, v in models.items() if k[0] == w]
        print(w, "joint 1e-4 B/P/R/Ppick/Rpick",
              *(sum(joint(v[a], 1e-4) for v in rows) for a in ("B", "P", "R", "Ppick", "Rpick")),
              "median interpolation B/Ppick", *(statistics.median(v[a][1] for v in rows)
                                                  for a in ("B", "Ppick")))


def main(root, exe, path):
    for name, digest in HASHES.items():
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name)
    spec = importlib.util.spec_from_file_location("identity", root / "polynomial_identity.py")
    identity = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(identity)
    archived = read(root, "archived_confirmation_metrics.tsv")
    print("earlier compact study, any refinement",
          sum(int(r["final_refinement_loss_attempts"]) > 0 for r in archived), "/", len(archived))
    groups(read(root, "pilot_3s.tsv"), 3, 1)
    blocks = groups(read(root, "development_10s.tsv"), 10, 5)
    models = replay(blocks, exe.resolve())
    with path.open("x", newline="") as stream:
        report(blocks, models, identity, stream)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: audit.py EVIDENCE_DIR REFIT_EXECUTABLE NEW_OUTPUT_TSV")
    main(*map(Path, sys.argv[1:]))
