"""Audit every worker trace, rescore with Genetik and recheck each identity."""

import csv
import gzip
import json
import struct
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from panel import HERE, check_source, packet, require


def bits(x):
    return struct.pack(">d", x)


def signature(text):
    from polish import parse

    tree, values = parse(text)
    return tree, [bits(x) for x in values]


def worker(out, mode, body, ids):
    folder = out / mode
    meta = json.loads((folder / "meta.json").read_text())
    raw = gzip.decompress((folder / "out.jsonl.gz").read_bytes())
    require(
        meta["log"] == sha256(raw).hexdigest() and meta["sha"] == sha256(body).hexdigest(),
        "worker binding",
    )
    require(
        meta["mode"] == mode
        and meta["panel"] == out.name
        and meta["exit"] == 0
        and meta["calls"] == len(ids),
        "worker identity",
    )
    records = list(map(json.loads, raw.splitlines()))
    require(
        len(records) == len(ids)
        and 0 < meta["cpu"] <= (180 if mode == "native" else 300)
        and 0 < meta["elapsed"] <= (300 if mode == "native" else 450),
        "worker costs",
    )
    require(sum(v["cpu"] for v in records) == meta["inner_cpu"], "record CPU")
    if mode == "reference":
        require(
            meta["worker"] == sha256((HERE / "reference.py").read_bytes()).hexdigest(),
            "reference worker",
        )
    return dict(zip(ids, records, strict=True)), meta


def audit(panel, folder, scorer, out, dest):
    check_source(panel, folder)
    from compare import decode
    from score import SIZES, identity, native, read_closed, rows, witness

    src = folder / "evidence"
    body, ids = packet(folder)
    engine, time = worker(out, "native", body, ids)
    reference, base = worker(out, "reference", body, ids)
    verified = read_closed(src)
    keys = json.loads((folder / "data/keys.json").read_text())
    scores = decode(src, "scores")
    changes = defaultdict(list)
    totals = Counter()
    vetoes = []
    statuses = Counter()
    events = []
    witness_count = 0
    for i, ((item, p, choices), k, z) in enumerate(zip(verified, keys, scores, strict=True)):
        case = item["case"]
        require(k["case"] == case == z["case"] and k["sha"][0] == item["sha"], "case binding")

        def compare(a, b, label, case=case):
            if a != b:
                changes[label].append(case)

        row = {"case": case, "family": k["name"], "route": z["source"]}
        events.append(row)
        if not choices:
            require(item["expression"] == "." and case not in engine and not z["arms"], "refusal")
            statuses["upstream_refusal"] += 1
            row["G"] = "refused"
            continue
        r = engine[case]
        ref = reference[case]
        guard = p["guard"] or {}
        for label in ("checks", "trials"):
            n = guard.get("single_" + label, 0)
            compare((r[label], ref[label]), (n, n), label)
            totals["guard_" + label] += r[label]
        expected = [x["indices"][0] for x in guard.get("collisions", []) if x["single"]]
        compare(r["collisions"], expected, "collisions")
        compare(ref["collisions"], expected, "reference_collisions")
        if r["collisions"]:
            vetoes.append(case)
        compare(r["validation"], 128 if choices["U"][1] == "matched" else 0, "revalidation")
        for label in ("exact", "layouts", "pruned"):
            compare(r[label], p.get(label, 0), label)
        for tag in ("ind", "tied"):
            a = r[tag]
            e = p.get(tag, {})
            for label in ("candidates", "checks"):
                compare(a[label], e.get(label, 0), tag + "_" + label)
                totals[label] += a[label]
            compare(
                [bits(v) for v in a["center"]],
                [bits(v) for v in e.get("center", [])],
                tag + "_center",
            )
            compare(
                [(j, list(map(bits, v))) for j, v in a["hits"]],
                [(v["order"], list(map(bits, v["p"]))) for v in e.get("hits", [])],
                tag + "_hits",
            )
            totals["hits"] += len(a["hits"])
            totals["QR_rows"] += a["rows"]
            compare(
                (a["iterations"], a["rows"]),
                (3, 384) if e.get("candidates") else (0, 0),
                tag + "_QR",
            )
        pts = [
            point
            for part, digest in zip(SIZES, k["sha"], strict=True)
            for point in rows(i, case, part, digest)
        ]
        names = list(dict.fromkeys([r[t][0] for t in "UG"] + [item["expression"]]))
        measured = native(scorer, pts, names)
        statuses[r["G"][1]] += 1
        for arm in "OUG":
            expr, state = (item["expression"], "incumbent") if arm == "O" else r[arm]
            old = z["arms"][arm]
            require((old["expression"], old["status"]) == tuple(choices[arm]), "archive decision")
            compare(state, old["status"], arm + "_decision")
            compare(signature(expr), signature(old["expression"]), arm + "_tree")
            if arm != "O":
                compare(ref[arm], list(choices[arm]), arm + "_timed_python")
            result = measured[expr]
            for label in ("bits", "strict", "depth", "nodes"):
                compare(result[label], old[label], arm + "_" + label)
            compare(list(map(bits, result["mse"])), list(map(bits, old["mse"])), arm + "_MSE")
            proof = identity(expr, k["target"])
            compare(proof, old["proof"], arm + "_identity")
            row[arm] = state
            row[arm + "_proof"] = int(proof)
            row[arm + "_strict"] = int(result["strict"])
            totals[arm + "_proofs"] += proof
            totals[arm + "_strict"] += result["strict"]
            if arm == "G":
                if not proof:
                    w = witness.check(
                        {
                            "id": str(case),
                            "target": k["target"],
                            "expression": expr,
                            "box": [[-0.9, 0.9]] * 3,
                        }
                    )
                    compare(w["status"], old["disposition"], "G_witness")
                    witness_count += w["status"] == "disproved"
                totals["G_lost_proofs"] += row["O_proof"] and not proof
                totals["G_lost_strict"] += row["O_strict"] and not result["strict"]
                totals["G_wrong_changes"] += state == "matched" and not proof
                totals["G_all_bits"] += result["bits"] == [128, 256, 256, 27]
                row["G_bits"] = " ".join(map(str, result["bits"]))
                row["expression"] = expr
                row["G_mse"] = " ".join(map(repr, result["mse"]))
    summary = {
        "cases": len(events),
        "calls": len(engine),
        "totals": totals,
        "vetoes": sorted(vetoes),
        "G_disproved": witness_count,
        "decisions": statuses,
        "differences": changes,
        "native_cpu": time["cpu"],
        "reference_cpu": base["cpu"],
        "cpu_ratio": base["cpu"] / time["cpu"],
        "input": time["sha"],
        "passed": not changes,
    }
    dest.mkdir(parents=True, exist_ok=False)
    with (dest / "cases.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(dict.fromkeys(k for r in events for k in r)),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(events)
    (dest / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    print(json.dumps(summary)[:1350])
    require(not changes, "differential mismatch")


if __name__ == "__main__":
    _, name, src, scorer, records, dest = sys.argv
    audit(
        name, Path(src).resolve(), Path(scorer).resolve(), Path(records) / name, Path(dest) / name
    )
