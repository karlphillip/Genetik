#!/usr/bin/env python3
"""Verify rendered search node counts against the additive frozen assessment."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    (task, framework, seed)
    for task in ("rational", "mixed")
    for framework in ("Genetik", "PySR", "PyOperon")
    for seed in (98231, 98232, 98233)
}


def key(row):
    return row["task"], row["framework"], int(row["seed"])


def main():
    assessments = [
        json.loads(line)
        for line in (ROOT / "outputs/assessment-corrected-v1.jsonl").read_text().splitlines()
        if line
    ]
    by_key = {}
    for row in assessments:
        if row.get("method") != "ordinary_search":
            continue
        item = key(row)
        if item in by_key:
            raise AssertionError(f"duplicate assessment for {item}")
        by_key[item] = row
    if set(by_key) != EXPECTED:
        raise AssertionError(
            f"assessment key mismatch: missing={sorted(EXPECTED-set(by_key))}, "
            f"unexpected={sorted(set(by_key)-EXPECTED)}"
        )

    scorecard = (ROOT / "results/SCORECARD.md").read_text()
    section = scorecard.split("## Search outcomes\n", 1)[1].split("\n## ", 1)[0]
    rendered = {}
    for line in section.splitlines():
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| Task "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 9 or cells[0] not in ("rational", "mixed"):
            continue
        item = cells[0], cells[1], int(cells[2])
        if item in rendered:
            raise AssertionError(f"duplicate rendered search row for {item}")
        if item not in EXPECTED:
            raise AssertionError(f"unexpected rendered row for {item}")
        if not re.fullmatch(r"\d+", cells[7]):
            raise AssertionError(f"invalid displayed node count for {item}: {cells[7]!r}")
        rendered[item] = int(cells[7])
    if set(rendered) != EXPECTED:
        raise AssertionError(
            f"rendered key mismatch: missing={sorted(EXPECTED-set(rendered))}, "
            f"unexpected={sorted(set(rendered)-EXPECTED)}"
        )

    for item in sorted(EXPECTED):
        expected_nodes = by_key[item]["corrected_assessment"][
            "common_expression_nodes_signed_numeric_literal_is_one_terminal"
        ]
        if rendered[item] != expected_nodes:
            raise AssertionError(
                f"node count mismatch for {item}: table={rendered[item]}, assessment={expected_nodes}"
            )
    for framework, expected_nodes in (("Genetik", 21), ("PySR", 17), ("PyOperon", 27)):
        actual = rendered[("rational", framework, 98231)]
        if actual != expected_nodes:
            raise AssertionError(
                f"rational seed 98231 {framework}: expected {expected_nodes}, got {actual}"
            )
    print(f"verified {len(rendered)} search rows against corrected assessments")


if __name__ == "__main__":
    main()
