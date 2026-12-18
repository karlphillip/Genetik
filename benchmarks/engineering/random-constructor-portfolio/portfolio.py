#!/usr/bin/env python3
"""Serial, public-API benchmark for conventional/constructive search portfolios."""
import argparse
import csv
import os
import pathlib
import resource
import subprocess
import time

CAPS_1X = {0: .004061, 1: .249313, 2: .308893, 3: .281367,
           4: .288249, 5: .327125, 6: .236260, 7: .247664,
           8: .234699, 9: .2480965, 10: .2436405}
SPLITS = {"D": (.75, .25), "E": (.50, .50), "F": (.25, .75)}

def mix(x):
    x = (x + 0x9E3779B97F4A7C15) & ((1 << 64) - 1)
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & ((1 << 64) - 1)
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & ((1 << 64) - 1)
    return x ^ (x >> 31)

def parse_child(text):
    sets = [line.split('\t') for line in text.splitlines() if line.startswith('SET\t')]
    restarts = [line.split('\t') for line in text.splitlines() if line.startswith('RESTART\t')]
    if len(sets) != 1 or len(restarts) != 1:
        raise RuntimeError(f"expected one SET and RESTART record, saw {len(sets)}/{len(restarts)}")
    s, r = sets[0], restarts[0]
    return {
        "training": float(s[17]), "test": float(s[18]), "nodes": int(s[19]),
        "train_hit": int(s[20]), "test_hit": int(s[21]),
        "cpu": float(s[25]), "wall": float(s[26]), "cap": float(s[27]),
        "unused": float(s[28]), "overshoot": float(s[29]),
        "loss": int(s[6]), "final_loss": int(s[8]), "candidates": int(s[9]),
        "published": int(s[11]), "unpublished": int(s[12]), "unique": int(s[15]),
        "first_train_cpu": float(s[23]), "expression": s[33],
        "initial_train": float(r[6]), "initial_test": float(r[7]),
        "evolution_train": float(r[9]), "evolution_test": float(r[10]),
        "initial_batch_test_hit": int(r[17]), "generated_test_hit": int(r[18]),
        "initializer_cpu": float(r[30]), "initializer_work": int(r[31]),
        "final_expression": r[38], "stop": r[34], "rng": r[35],
    }

def better(a, b):
    return (a["training"], a["nodes"], a["expression"]) < \
           (b["training"], b["nodes"], b["expression"])

def run_one(exe, workload, group_seed, data_seed, arm, loss, generations, reserve, cap, slots,
            constructor_fraction=0.30, feature_nodes=5):
    seed = mix(group_seed)
    cmd = [str(exe), str(workload), str(seed), arm, "1", str(loss), str(generations),
           str(reserve), f"{cap:.9f}", str(data_seed)]
    env = os.environ.copy()
    if arm == "F":
        env.update(GENETIK_CONSTRUCTOR_FEATURE_NODES=str(feature_nodes), GENETIK_RANDOM_PAIR_FRACTION="0.25",
                   GENETIK_CONSTRUCTOR_SLOTS=str(slots),
                   GENETIK_CONSTRUCTOR_CPU_FRACTION=f"{constructor_fraction:.2f}")
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    parent0 = time.process_time()
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=600, env=env)
    parent_cpu = time.process_time() - parent0
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    if p.returncode:
        raise RuntimeError(f"child failed ({p.returncode}): {p.stderr[-1200:]}")
    rec = parse_child(p.stdout)
    rec["rss_kb"] = usage1.ru_maxrss  # Linux RUSAGE_CHILDREN high-water mark.
    rec["wrapper_cpu"] = max(0.0, (usage1.ru_utime + usage1.ru_stime) -
                             (usage0.ru_utime + usage0.ru_stime) - rec["cpu"]) + parent_cpu
    return rec

def run_config(exe, w, dataset_seed, group_seed, config, budget, slots):
    cap = CAPS_1X[w] * budget
    loss_total = 12000 * budget
    gen_total = 30 * budget
    reserve_total = 1200
    if config in ("A", "B", "C"):
        arm = "A" if config == "A" else "F"
        nslots = slots if config == "C" else 8
        feature_nodes = 6 if config == "C" else 5
        child = run_one(exe, w, group_seed, dataset_seed, arm, loss_total,
                        gen_total, reserve_total, cap, nslots,
                        feature_nodes=feature_nodes)
        child["cpu_offset"] = 0.0
        return [child]
    if config in ("B2", "C8"):
        # Post hoc causal ablation only: separate feature-node availability
        # from the number of constructed initial-population slots.
        feature_nodes, nslots = (5, 2) if config == "B2" else (6, 8)
        child = run_one(exe, w, group_seed, dataset_seed, "F", loss_total,
                        gen_total, reserve_total, cap, nslots,
                        feature_nodes=feature_nodes)
        child["cpu_offset"] = 0.0
        return [child]
    if config == "CTRL":
        shares, strategy = (.75, .25), "A"
    else:
        shares, strategy = SPLITS[config], None
    out = []
    for i, share in enumerate(shares):
        arm = "A" if config == "CTRL" or i == 0 else "F"
        derived = mix(group_seed ^ (0x9E3779B97F4A7C15 * (i + 1)))
        child = run_one(exe, w, derived, dataset_seed, arm,
                           max(2, round(loss_total * share)),
                           max(1, round(gen_total * share)),
                           round(reserve_total * share), cap * share,
                           (8 if config in SPLITS else slots) if arm == "F" else 0,
                           .70 if config in SPLITS and arm == "F" else .30,
                           5 if arm == "F" else 0)
        child["cpu_offset"] = sum(c["cpu"] + c["wrapper_cpu"] for c in out)
        out.append(child)
    return out

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe", type=pathlib.Path, required=True)
    p.add_argument("--out", type=pathlib.Path, required=True)
    p.add_argument("--workloads", default="4,5,8")
    p.add_argument("--first-data-seed", type=int, default=93001)
    p.add_argument("--datasets", type=int, default=20)
    p.add_argument("--first-search-seed", type=int, default=94001)
    p.add_argument("--seeds-per-dataset", type=int, default=2)
    p.add_argument("--budget", type=int, choices=(1, 5, 17), default=17)
    p.add_argument("--configs", default="A,B,C,D,E,F,CTRL")
    p.add_argument("--slots", type=int, default=2)
    args = p.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    configs = args.configs.split(",")
    with args.out.open("w", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["workload", "dataset_seed", "group_seed", "budget_x", "config",
                         "selected_training_mse", "selected_test_mse", "recovery",
                         "any_restart_test_recovery_diagnostic", "selection_retained_test_hit_diagnostic",
                         "winner", "expression", "nodes", "cpu_seconds", "elapsed_seconds",
                         "component_cpu", "cpu_cap", "unused_cpu", "overshoot_cpu",
                         "loss_attempts", "final_loss_attempts", "candidate_evaluations",
                         "published_generations", "unpublished_loss", "unique_structures",
                         "initializer_cpu", "cumulative_peak_rss_kb", "initial_test_mse", "evolution_test_mse",
                         "first_train_recovery_cpu", "component_stops"])
        for w in map(int, args.workloads.split(",")):
            for d in range(args.datasets):
                dataset = args.first_data_seed + d
                for seed_index in range(args.seeds_per_dataset):
                    group = args.first_search_seed + d * args.seeds_per_dataset + seed_index
                    for config in configs:
                        start_wall = time.monotonic()
                        children = run_config(args.exe, w, dataset, group, config,
                                              args.budget, args.slots)
                        winner_i = min(range(len(children)), key=lambda i:
                            (children[i]["training"], children[i]["nodes"], children[i]["expression"]))
                        best = children[winner_i]
                        any_test = any(c["training"] <= 1e-4 and c["test"] <= 1e-4 for c in children)
                        recovery = best["training"] <= 1e-4 and best["test"] <= 1e-4
                        writer.writerow([w, dataset, group, args.budget, config,
                            best["training"], best["test"], int(recovery), int(any_test),
                            int(recovery and any_test), winner_i,
                            best["expression"], best["nodes"],
                            sum(c["cpu"] + c["wrapper_cpu"] for c in children),
                            time.monotonic() - start_wall, sum(c["cpu"] for c in children),
                            CAPS_1X[w] * args.budget,
                            sum(c["unused"] for c in children), sum(c["overshoot"] for c in children),
                            sum(c["loss"] for c in children), sum(c["final_loss"] for c in children),
                            sum(c["candidates"] for c in children), sum(c["published"] for c in children),
                            sum(c["unpublished"] for c in children), sum(c["unique"] for c in children),
                            sum(c["initializer_cpu"] for c in children), max(c["rss_kb"] for c in children),
                            min(c["initial_test"] for c in children),
                            min(c["evolution_test"] for c in children),
                            min((c["cpu_offset"] + c["first_train_cpu"] for c in children
                                 if c["first_train_cpu"] >= 0), default=-1),
                            ",".join(c["stop"] for c in children)])
                        f.flush()

if __name__ == "__main__":
    main()
