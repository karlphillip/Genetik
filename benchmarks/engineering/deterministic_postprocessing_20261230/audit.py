"""Cross-check archived C++ results without trusting a floating-point equality test."""

import ast
import csv
import json
import operator
import struct
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import median

from inputs import check, panel

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
MODES = ["original", "exact", "binary64"]


def number(node):
    if isinstance(node, ast.Constant):
        return float(node.value)
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, ast.USub)
        and isinstance(node.operand, ast.Constant)
    ):
        return -float(node.operand.value)
    return None


def fraction(root, bindings=None):
    """Interpret parsed binary64 literals as rationals. Never approximate a call."""
    pending = [(root, False)]
    values = []
    while pending:
        node, ready = pending.pop()
        val = number(node)
        if val is not None:
            values.append(Fraction.from_float(val))
        elif isinstance(node, ast.Name):
            check(bindings is not None, "collapsed a variable")
            values.append(bindings[node.id])
        elif isinstance(node, ast.Call):
            check(len(node.args) == 1, "unexpected arity")
            if ready:
                values[-1] = None
            else:
                pending.extend([(node, True), (node.args[0], False)])
        else:
            check(isinstance(node, ast.BinOp), "unsupported term")
            if ready:
                b, a = values.pop(), values.pop()
                if a is None or b is None or (isinstance(node.op, ast.Div) and not b):
                    values.append(None)
                else:
                    values.append(OPS[type(node.op)](a, b))
            else:
                pending.extend([(node, True), (node.right, False), (node.left, False)])
    check(len(values) == 1, "stack error")
    return values[0]


def compare(original, rewritten, labels):
    pending = [(original, rewritten)]
    while pending:
        a, b = pending.pop()
        va, vb = number(a), number(b)
        if va is not None:
            check(
                vb is not None and struct.pack("d", va) == struct.pack("d", vb),
                "literal changed",
            )
        elif vb is not None:
            value = fraction(a)
            key = (
                "unclassified"
                if value is None
                else ("equal" if value == Fraction.from_float(vb) else "different")
            )
            labels[key] += 1
        elif isinstance(a, ast.BinOp):
            check(
                isinstance(b, ast.BinOp) and type(a.op) == type(b.op),
                "operator mismatch",
            )
            pending.extend([(a.left, b.left), (a.right, b.right)])
        elif isinstance(a, ast.Call):
            check(
                isinstance(b, ast.Call)
                and b.func.id == a.func.id
                and len(a.args) == len(b.args) == 1,
                "call mismatch",
            )
            pending.append((a.args[0], b.args[0]))
        else:
            check(
                isinstance(a, ast.Name) and isinstance(b, ast.Name) and a.id == b.id,
                "variable changed",
            )


def rational_witnesses(rows):
    # Supplemental, after examining the timings. All probe coordinates are
    # inside every training box. Agreement at these points proves nothing.
    model = {}
    witnesses = []
    eligible = 0
    for row in rows:
        key = row["workload"], row["seed"], row["arm"]
        model[key, row["policy"]] = parse(row["expression"])
    for (key, mode), a in model.items():
        if mode != "original" or any(isinstance(n, ast.Call) for n in ast.walk(a)):
            continue
        eligible += 1
        for offset in range(5):
            x = {f"x{i}": Fraction(1 + (offset + i) % 5, 8) for i in range(5)}
            old = fraction(a, x)
            check(old == fraction(model[key, "exact"], x), "exact equation witness")
            new = fraction(model[key, "binary64"], x)
            if old is not None and new is not None and old != new:
                witnesses.append(
                    {
                        "record": key,
                        "offset": offset,
                        "original": str(old),
                        "binary64": str(new),
                        "delta": str(new - old),
                    }
                )
                break
    return {"eligible": eligible, "disproved": len(witnesses), "records": witnesses}


def parse(text):
    return ast.parse(text, mode="eval").body


def table(path):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def audit(rows):
    source = {(s[1][0], k[1], k[2]): s[1] for k, s in panel().items()}
    keys = set()
    totals = {}
    for row in rows:
        mode = row["policy"]
        key = (row["workload"], row["seed"], row["arm"])
        check(mode in MODES and (key, mode) not in keys, "duplicate or unknown policy")
        keys.add((key, mode))
        r = source[key]
        check(
            float(row["train_mse"]) == float(r[22])
            and float(row["test_mse"]) == float(r[23]),
            "archived MSE",
        )
        check(row["train_drift"] == row["test_drift"] == "0", "training or test drift")
        labels = Counter()
        compare(parse(r[33]), parse(row["expression"]), labels)
        if mode == "original":
            check(not labels and int(r[26]) == int(row["nodes"]), "source mismatch")
        if mode == "exact":
            check(set(labels) <= {"equal"}, "unsupported exact collapse")
        check(
            bool(labels) == (int(row["nodes"]) < int(r[26])), "unexpected size change"
        )
        for group in ("all", key[0]):
            c = totals.setdefault(group, {}).setdefault(mode, Counter())
            c.update(labels)
            c["changed"] += int(bool(labels))
            c["records"] += 1
            c["with_different"] += int(labels["different"] > 0)
            c["with_unclassified"] += int(labels["unclassified"] > 0)
            c["with_uncertified"] += int(
                labels["different"] + labels["unclassified"] > 0
            )
            for name in (
                "nodes",
                "operations",
                "valid",
                "invalid",
                "probe_valid",
                "probe_invalid",
            ):
                c[name] += int(row[name])
    check(len(keys) == 1530, "case count")
    for group, g in totals.items():
        for variant in ("exact", "binary64"):
            for name in ("nodes", "operations"):
                g[variant][name + "_reduction"] = (
                    1 - g[variant][name] / g["original"][name]
                )
    return totals


def profile(records):
    check(len(records) == 50, "timing rows including warmup")
    times = {}
    sums = {}
    for r in records:
        op, k, roundno = r["operation"], r["policy"], int(r["round"])
        if roundno < 0:
            continue
        n = int(r["passes"])
        check(n == (32 if op == "fold" else 8), "passes")
        v = float(r["process_seconds"]) / n
        check(v > 0 and (op, k, roundno) not in times, "timing")
        times[op, k, roundno] = v
        sig = (op, "common" if op == "batch" else k)
        check(sums.setdefault(sig, r["checksum"]) == r["checksum"], "unstable checksum")
    result = {}
    orig = [times["batch", "original", i] for i in range(9)]
    for k in MODES:
        t = [times["batch", k, i] for i in range(9)]
        s = [a / b for a, b in zip(orig, t)]
        report = {
            "panel_ms": median(t) * 1e3,
            "speedup_median": median(s),
            "speedup_range": [min(s), max(s)],
        }
        if k != "original":
            prep = [times["fold", k, i] for i in range(9)]
            saved = median(a - b for a, b in zip(orig, t))
            report.update(
                fold_us_per_output=median(prep) * 1e6 / 510,
                break_even_rows=512 * median(prep) / saved if saved > 0 else None,
            )
        result[k] = report
    return result


def oracle(stream):
    def decode(text):
        return Fraction.from_float(
            struct.unpack(">d", bytes.fromhex(text.zfill(16)))[0]
        )

    ops = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv,
    }
    count = 0
    for line in stream:
        a, b, v, op, flag = line.split()
        check((ops[op](decode(a), decode(b)) == decode(v)) == bool(int(flag)), line)
        count += 1
    check(count > 30000, "too few finite checks")
    print("rational arithmetic checks", count)


if __name__ == "__main__":
    if sys.argv[1] == "oracle":
        oracle(sys.stdin)
    else:
        rows = table(Path(sys.argv[1]))
        result = {
            "supplementary": rational_witnesses(rows),
            "panels": audit(rows),
            "cost": profile(table(Path(sys.argv[2]))),
        }
        print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))
