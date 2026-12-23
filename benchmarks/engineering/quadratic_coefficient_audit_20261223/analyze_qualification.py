#!/usr/bin/env python3
"""Analyze fresh direct-fit qualification without reading targets during fitting."""
import csv
import math
import statistics
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "reference" / "factor" / "reference"))
from polynomial_identity import parse_polynomial


def bits(v):
    return struct.unpack(">Q", struct.pack(">d", abs(float(v))))[0]


def exact_p(w, l):
    # Exact two-sided McNemar/sign test for paired binary outcomes.
    n = w + l
    if not n:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(w, l) + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def wilson(k, n, z=1.959963984540054):
    if not n:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return mid - rad, mid + rad


def disposition(t, c):
    if c is None:
        return "missing_candidate"
    if t is None:
        return "unresolved_nonpolynomial"
    if t == c:
        return "proved_exact_real_polynomial_identity"
    if set(t) == set(c):
        return "correct_support_coefficient_difference"
    if set(t).issubset(c):
        return "target_support_plus_extra_terms"
    if set(c).issubset(t):
        return "target_support_missing_terms"
    return "different_polynomial_support"


def main(source, per_case_path, report_path):
    with open(source, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    grid = {}
    targets = {}
    for r in rows:
        key = (int(r["case"]), r["method"])
        if key in grid:
            raise ValueError(f"duplicate record {key}")
        grid[key] = r
        if key[0] not in targets:
            dims = int(r["dimensions"])
            # The exact checker itself decides whether the generating expression
            # is polynomial; the harness's family label is not an oracle gate.
            targets[key[0]] = parse_polynomial(r["target_expression"], dims)
    expected = {(i, m) for i in range(240) for m in ("Q", "F", "F_factor")}
    if set(grid) != expected or len(rows) != 720:
        raise ValueError(f"incomplete run matrix: {len(rows)} rows, {len(set(grid))} unique")

    per_case_path.parent.mkdir(parents=True, exist_ok=True)
    with per_case_path.open("w", newline="", encoding="utf-8") as out:
        cols = list(rows[0].keys()) + ["mathematical_disposition", "correct_support", "max_coefficient_ulp_distance"]
        writer = csv.DictWriter(out, fieldnames=cols, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        dispositions = {}
        for key in sorted(grid):
            r = dict(grid[key])
            t = targets[key[0]]
            c = parse_polynomial(r["candidate_expression"], int(r["dimensions"])) if r["candidate_expression"] else None
            disp = disposition(t, c)
            dispositions[key] = disp
            r["mathematical_disposition"] = disp
            r["correct_support"] = int(t is not None and c is not None and set(t) == set(c))
            distances = ([abs(bits(float(t[k])) - bits(float(c[k]))) for k in t]
                         if t is not None and c is not None and set(t) == set(c) else [])
            r["max_coefficient_ulp_distance"] = max(distances, default="")
            writer.writerow(r)

    methods = ("Q", "F", "F_factor")
    text = []
    text.append(f"records={len(rows)} cases=240 positive=160 challenging=80 variants=3")
    for method in methods:
        rs = [grid[i, method] for i in range(160)]
        accepted = [r for r in rs if r["status"] == "success"]
        correct = []
        exact = 0
        joint = []
        for r in rs:
            t = targets[int(r["case"])]
            c = parse_polynomial(r["candidate_expression"], int(r["dimensions"])) if r["candidate_expression"] else None
            good = t is not None and c is not None and set(t) == set(c)
            if good and r["status"] == "success": correct.append(r)
            if disposition(t, c) == "proved_exact_real_polynomial_identity": exact += 1
            if good and r["status"] == "success" and float(r["max_normalized_mse"]) <= 1e-12: joint.append(r)
        times = [float(r["fit_plus_score_cpu_seconds"]) for r in accepted]
        text.append(f"positive {method}: accepted={len(accepted)}/160 ({wilson(len(accepted),160)[0]:.3f},{wilson(len(accepted),160)[1]:.3f}) correct_support={len(correct)}/160 joint_norm_le_1e-12={len(joint)}/160 exact_identity={exact}/160 median_fit_plus_score_cpu={statistics.median(times) if times else float('nan'):.6f}s")
        text.append("  declines=" + str(dict(sorted(Counter(r["status"] for r in rs).items()))))
        distances = Counter()
        for r in rs:
            t = targets[int(r["case"])]
            c = parse_polynomial(r["candidate_expression"], int(r["dimensions"])) if r["candidate_expression"] else None
            if t is not None and c is not None and set(t) == set(c):
                for key in t:
                    distances[abs(bits(float(t[key])) - bits(float(c[key])))] += 1
        text.append("  coefficient_ulp_distances=" + str(dict(sorted(distances.items()))))
        errors = [float(r["max_normalized_mse"]) for r in rs if math.isfinite(float(r["max_normalized_mse"]))]
        if errors:
            text.append(f"  max_normalized_mse_median={statistics.median(errors):.6g} max={max(errors):.6g} nodes_median={statistics.median(int(r['nodes']) for r in accepted):.1f}")
    for a, b in (("Q", "F"), ("F", "F_factor")):
        mismatches = sum(grid[i, a]["candidate_expression"] != grid[i, b]["candidate_expression"] or
                         grid[i, a]["status"] != grid[i, b]["status"] for i in range(160))
        text.append(f"positive expression/status mismatches {a} vs {b}: {mismatches}/160")
    for a, b in (("Q", "F"), ("Q", "F_factor"), ("F", "F_factor")):
        for outcome in ("correct_support", "joint_accuracy", "exact_identity"):
            w = l = tcount = 0
            for i in range(160):
                ta = targets[i]
                def get(m):
                    r = grid[i, m]
                    c = parse_polynomial(r["candidate_expression"], int(r["dimensions"])) if r["candidate_expression"] else None
                    if outcome == "correct_support": return r["status"] == "success" and ta is not None and c is not None and set(ta) == set(c)
                    if outcome == "exact_identity": return disposition(ta, c) == "proved_exact_real_polynomial_identity"
                    return r["status"] == "success" and ta is not None and c is not None and set(ta) == set(c) and float(r["max_normalized_mse"]) <= 1e-12
                x, y = get(a), get(b)
                if x == y: tcount += 1
                elif y: w += 1
                else: l += 1
            text.append(f"paired {b} vs {a} {outcome}: wins={w} losses={l} ties={tcount} exact_two_sided_p={exact_p(w,l):.8g}")

    text.append("challenge outcomes (candidate acceptance, by family):")
    families = sorted({grid[i, "Q"]["family"] for i in range(160, 240)})
    for family in families:
        ids = [i for i in range(160, 240) if grid[i, "Q"]["family"] == family]
        parts = []
        for method in methods:
            rs = [grid[i, method] for i in ids]
            accepted = sum(r["status"] == "success" for r in rs)
            invalid = sum(not all(math.isfinite(float(r[f])) for f in ("train_mse", "interpolation_mse", "extrapolation_mse")) for r in rs if r["status"] == "success")
            harmful = sum(r["status"] == "success" and float(r["max_normalized_mse"]) > 1e-4 for r in rs)
            parts.append(f"{method}:{accepted}/{len(rs)} invalid_assess={invalid} norm_gt_1e-4={harmful}")
        text.append(f"  {family}: " + " ".join(parts))
    for method in methods:
        rs = [grid[i, method] for i in range(240)]
        breaches = sum(int(r["work_units"]) > 100_000_000 or int(r["estimated_workspace_bytes"]) > 64*1024*1024 for r in rs)
        text.append(f"resources {method}: work_or_estimate_breaches={breaches} max_work={max(int(r['work_units']) for r in rs)} max_estimated_workspace={max(int(r['estimated_workspace_bytes']) for r in rs)} max_measured_live_new={max(int(r['peak_live_new_bytes']) for r in rs)}")
    report_path.write_text("\n".join(text) + "\n", encoding="utf-8")
    print("\n".join(text))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: analyze_qualification.py RAW.tsv PER_CASE.tsv REPORT.txt")
    main(*map(Path, sys.argv[1:]))
