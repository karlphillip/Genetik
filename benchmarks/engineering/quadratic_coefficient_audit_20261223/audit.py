"""Reconcile the pinned public screen. Generate a separate coefficient diagnostic."""
import csv
import math
import re
import struct
import statistics
import sys
from collections import Counter
from pathlib import Path

root, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(root / "reference/factor/reference"))
from polynomial_identity import parse_polynomial


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(name):
    with (root / "results" / name).open(newline="") as src:
        rows = list(csv.DictReader(src, delimiter="\t"))
    data = {(int(r["workload_index"]), int(r["replicate"]), r["arm"]): r for r in rows}
    keys = {(w, i, a) for w in range(14) for i in range(5) for a in "BQF"}
    require(len(rows) == 210 and set(data) == keys, name)
    return data


def poly(s):
    return parse_polynomial(s, 8)


def bits(x):
    return struct.unpack(">Q", struct.pack(">d", abs(float(x))))[0]


def oracle(candidate, target):
    # For the simple expanded supports here, remove one literal at a time to
    # identify its monomial. Only the diagnostic oracle can see target coefficients.
    before = poly(candidate)
    require(before is not None and before.keys() == target.keys(), "support")
    deltas = []
    def substitute(m):
        removed = poly(candidate[:m.start()] + "0.0" + candidate[m.end():])
        diff = set(before) - set(removed)
        require(len(diff) == 1, "ambiguous mapping")
        key = diff.pop()
        require(float(before[key]) == float(m.group()) and before[key] * target[key] > 0, "sign")
        deltas.append(abs(bits(before[key]) - bits(target[key])))
        return repr(float(target[key]))
    control = re.sub(r"(?<![\w.])-?\d+\.\d+(?:[Ee][+-]?\d+)?", substitute, candidate)
    require(poly(control) == target and len(deltas) == len(target), "oracle")
    return control, deltas


def flags(values):
    return [int(max(values) <= limit) for limit in (1e-4, 1e-6, 1e-12)]


raw, sup, scores, factors = map(table, [
    "screen.raw.tsv", "screen.supervisor.tsv", "analysis/rescored.tsv", "factor-ablation.tsv"])
input_rows = table("analysis/score-input.tsv")
arms = {a: Counter() for a in "BQF"}
truth = {}
distances = Counter()
with (out / "input.tsv").open("w") as inputs, (out / "reconciliation.tsv").open("w") as log:
    print("workload", "rep", "arm", "seed", "raw_train", "selected_train", "rescored_train",
          "choice", "exact", "ulp_distances", sep="\t", file=log)
    for k in sorted(raw):
        w, rep, arm = k
        seed = 30300001 + 100*w + rep
        a, b, s, h = (t[k] for t in (raw, sup, scores, factors))
        require(all(int(r["dataset_seed"]) == seed for r in (a, b, s, h)), "seed")
        require(int(a["search_seed"]) == int(b["search_seed"]) == 40400001+100*w+rep, "search seed")
        x = a["run_output"].split("\t")
        require(len(x) == 48 and x[:3] == ["RUN", b["workload"], arm], "driver output")
        require(b["return_code"] == b["signal"] == b["wall_timeout"] == "0" and
                0 < float(b["child_process_cpu_seconds"]) <= 10, "CPU or exit")
        require(h["on_expression"] == h["off_expression"] and h["on_status"] == h["off_status"], "factor")
        require(s["status"] == "valid" and s["final_expression"] == x[45], "rescore")
        require(x[39] == raw[w, rep, "B"]["run_output"].split("\t")[39], "target")
        bound = input_rows[k]
        require(int(bound["dataset_seed"]) == seed and bound["final_expression"] == x[45],
                "score input binding")
        require(x[33] in ("baseline", "fit", "refit", "baseline_threshold_or_loss"), "choice")
        selected = x[33] in ("fit", "refit")
        require(x[45] == x[{"fit":43, "refit":44}.get(x[33], 42)], "stage expression")
        final = float(x[26 if selected else 25])
        actual = [float(s[f]) for f in ("train_mse", "interpolation_mse", "wider_mse")]
        require([final, float(x[28]), float(x[29])] == actual and
                all(math.isfinite(z) and z >= 0 for z in actual), "stage score")
        require(not selected or final < float(x[25]) and final <= 1e-12, "selection")
        totals = arms[arm]
        totals["cpu"] += float(b["child_process_cpu_seconds"])
        totals["selected"] += selected
        if arm == "F":
            require(int(x[9]) >= int(x[11]) and float(x[14]) == float(x[15]), "F inclusive fields")
            require((h["on_status"] == "success") == selected, "standalone disposition")
            if selected:
                require(h["on_expression"] == x[45] and float(h["on_train"]) == final, "standalone")
            elif float(x[27]) != final:
                raise ValueError("unexpected baseline mismatch")
        if float(x[27]) != final:
            require(arm == "F" and selected and float(x[27]) == float(x[25]), "stale train")
        work = int(x[9]) + (int(x[11]) if arm == "Q" else 0)
        require(int(x[7]) + work <= 100000000, "work")
        totals["fit_units"] += work
        totals["fit_cpu"] += float(x[14]) + (float(x[15]) if arm == "Q" else 0)
        totals["stale_train"] += float(x[27]) != final
        for label, values in [("raw", list(map(float, x[27:30]))), ("resolved", actual)]:
            for n, flag in zip((4, 6, 12), flags(values)):
                totals[label+str(n)] += flag
        target = poly(x[39])
        exact = w in (0, 2, 3, 9, 11, 13) and target is not None and target == poly(x[45])
        totals["exact_quadratic"] += exact
        delta = []
        if arm == "F" and selected:
            require(w in (0,2,3,9,11,13), "unexpected family")
            control, delta = oracle(x[45], target)
            distances.update(delta)
            truth[str(seed)] = target
            print(w, seed, x[45], control, sep="\t", file=inputs)
        print(x[1], rep, arm, seed, x[27], final, s["train_mse"], x[33], int(exact),
              ",".join(map(str, delta)) or "-", sep="\t", file=log)
for arm, counts in arms.items():
    print(arm, dict(counts))
print("Absolute binary64 step counts", dict(sorted(distances.items())))
times = [float(r["on_cpu"]) for k, r in factors.items() if k[2] == "F"]
accepted = [float(r["on_cpu"]) for k,r in factors.items() if k[2] == "F" and r["on_status"] == "success"]
print("Standalone successful, count, median, max", len(accepted), statistics.median(accepted), max(accepted))
print("Standalone, one record per dataset, total, median, max", sum(times), statistics.median(times), max(times))
for i, j in [(0, 1), (0, 2), (1, 2)]:
    first, other = "BQF"[i], "BQF"[j]
    comparison = Counter()
    for w in range(14):
        for rep in range(5):
            pair = [scores[w, rep, arm] for arm in (first, other)]
            comparison["same_expression"] += pair[0]["final_expression"] == pair[1]["final_expression"]
            gates = [flags([float(r[f]) for f in ("train_mse", "interpolation_mse", "wider_mse")]) for r in pair]
            if gates[0] != gates[1]:
                comparison["quadratic_changed" if w in (0, 2, 3, 9, 11, 13) else "other_changed"] += 1
    print(first, other, dict(comparison))
if len(sys.argv) > 3:
    with Path(sys.argv[3]).open(newline="") as src:
        rows = list(csv.DictReader(src, delimiter="\t"))
    grid = {(r["seed"], r["variant"]): r for r in rows}
    require(len(rows) == len(grid) == 4 * len(truth), "incomplete grid")
    for mode in ("original", "one", "eight", "oracle"):
        stats = Counter()
        for seed, t in truth.items():
            r, base = grid[seed, mode], grid[seed, "original"]
            was, now = poly(base["expression"]) == t, poly(r["expression"]) == t
            stats["identities"] += now
            stats["wins"] += now and not was
            stats["losses"] += was and not now
            stats["zero_training"] += float(r["train"]) == 0
            stats["objective_calls"] += int(r["objective_calls"])
            stats["changes"] += r["expression"] != base["expression"]
            for field in ("train", "interpolation", "wider"):
                stats[field+"_lower"] += float(r[field]) < float(base[field])
                stats[field+"_higher"] += float(r[field]) > float(base[field])
            if mode in ("one", "eight"):
                require(float(r["train"]) <= float(base["train"]), "training regression")
        print(mode, dict(stats))
