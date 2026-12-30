"""Join the native verifier's per-case scores to exact API selections."""

import csv
import gzip
import json
import sys
from pathlib import Path

from panel_check import SIZES, require


def audit(source, scores):
    with scores.open() as stream:
        cases = list(csv.DictReader(stream))
    eligible = [r for r in cases if r["G"] != "refused"]
    stats = {
        tag: 0
        for tag in (
            "incumbent_proofs",
            "selected_proofs",
            "replacements",
            "replacements_proved",
            "replacements_all_bits",
            "gains",
            "losses",
            "strict_losses",
        )
    }
    vetoes = []
    with gzip.open(source) as stream:
        for line, row in zip(stream, eligible, strict=True):
            case, record = json.loads(line)
            require(
                int(row["case"]) == case and row["expression"] == record[1],
                "case selection",
            )
            original, candidate, replacement = (
                int(row["O_proof"]),
                int(row["G_proof"]),
                record[-1],
            )
            require(replacement == int(row["G"] == "matched"), "replacement status")
            stats["incumbent_proofs"] += original
            stats["selected_proofs"] += candidate
            stats["replacements"] += replacement
            stats["replacements_proved"] += replacement * candidate
            stats["replacements_all_bits"] += replacement * int(
                row["G_bits"] == "128 256 256 27"
            )
            stats["gains"] += candidate > original
            stats["losses"] += original > candidate
            stats["strict_losses"] += int(row["O_strict"]) > int(row["G_strict"])
            if record[0] == "neighborCollision":
                require(row["G"] == "veto" and candidate == original, "veto")
                vetoes.append(
                    {
                        "case": case,
                        "retained_proof": candidate,
                        "unguarded_proof": int(row["U_proof"]),
                    }
                )
    return {"cases": len(cases), "calls": len(eligible), **stats, "vetoes": vetoes}


def main():
    root, scores = map(Path, sys.argv[1:])
    summaries = {}
    for panel, expected in SIZES.items():
        score = scores / panel / "cases.csv"

        def records(mode, panel=panel):
            return root / mode / panel / "records.jsonl.gz"

        a = audit(records("release"), score)
        require(a == audit(records("sanitize"), score), "instrumented proofs")
        require(
            (a["cases"], a["calls"], a["selected_proofs"], len(a["vetoes"]))
            == expected,
            panel,
        )
        summaries[panel] = a
    print(json.dumps(summaries, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
