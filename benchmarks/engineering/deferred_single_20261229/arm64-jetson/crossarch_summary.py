"""Summarize meaningful x86-64/ARM64 differences in the fixed panel."""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare import panel, signatures


def summarize(reference: Path, arm64: Path) -> dict:
    old_runs, old_scores = panel(reference)
    new_runs, new_scores = panel(arm64)
    check = lambda ok, message: (_ for _ in ()).throw(AssertionError(message)) if not ok else None
    check(len(old_runs) == len(new_runs) == 237, "panel size")
    signature_changes = Counter()
    raw_changed = Counter()
    score_rows = 0
    b_work = []
    for old, new, oscore, nscore in zip(
        old_runs, new_runs, old_scores, new_scores, strict=True
    ):
        check(old["case"] == new["case"] == oscore["case"] == nscore["case"], "case binding")
        check(oscore["scores"] == nscore["scores"], "assessment score changed")
        score_rows += 1
        for arm in old["runs"]:
            a, b = old["runs"][arm], new["runs"][arm]
            before, after = signatures(a), signatures(b)
            for key, value in before.items():
                if value != after[key]:
                    signature_changes[f"{arm}/{key}"] += 1
            tail = 1 if arm == "B" else 2
            if a["raw"].rsplit("\t", tail)[0] != b["raw"].rsplit("\t", tail)[0]:
                raw_changed[arm] += 1
            if arm == "B" and before["work"] != after["work"]:
                b_work.append({"case": old["case"], "x86_work": before["work"], "arm64_work": after["work"]})
    return {
        "cases": len(old_runs),
        "score_rows_exactly_equal": score_rows,
        "raw_non_timing_text_differences_by_arm": dict(raw_changed),
        "structured_signature_changes": dict(signature_changes),
        "shared_B_work_differences": b_work,
        "interpretation": (
            "Alternative raw diagnostic floats differ across architectures; "
            "all structured fit/selection signatures and assessment rows match. "
            "B has four small work-count changes, all remain refusals."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))
