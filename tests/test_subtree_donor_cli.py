#!/usr/bin/env python3
"""Exercise the normal regression-search executable's bounded lineage export."""
import json
import os
import pathlib
import subprocess
import tempfile


def main() -> None:
    executable = pathlib.Path(os.environ["GENETIK_SUBTREE_DONOR_SEARCH"]).resolve()
    fixture = pathlib.Path(os.environ["GENETIK_SUBTREE_DONOR_FIXTURE"]).resolve()
    heldout = fixture.with_name("qualification-heldout.csv")
    with tempfile.TemporaryDirectory(prefix="genetik-subtree-donor-") as temporary:
        root = pathlib.Path(temporary)
        lineage = root / "lineage.jsonl"
        result = subprocess.run(
            [str(executable), str(fixture), "--inputs", "x0", "--target", "y",
             "--seed", "1", "--loss-budget", "4000", "--population", "8",
             "--nodes", "31", "--depth", "6", "--operators", "add,mul",
             "--evaluate", str(heldout), "--subtree-donor-archive", "--lineage-jsonl", str(lineage)],
            check=True, text=True, capture_output=True, timeout=180,
        )
        records = [json.loads(line) for line in lineage.read_text().splitlines()]
        proposed = {r["candidate_id"] for r in records if r["stage"] == "donor_child_proposed"}
        scored = {r["candidate_id"] for r in records
                  if r["stage"] == "scored" and r["fitness_state"] == "valid"}
        committed = {r["candidate_id"] for r in records if r["stage"] == "committed"}
        selected = {r["candidate_id"] for r in records if r["stage"] == "final_selected"}
        archived = [r for r in records if r["stage"] == "donor_archived"]
        if not (proposed & scored & committed):
            raise RuntimeError("no donor child is linked through ordinary score and population commit")
        if not selected or not archived:
            raise RuntimeError("donor provenance or final selection lineage is missing")
        if any(r["fitness_state"] != "source_parent_training_mse" or
               not r["source_parent_expression"] or r["training_mse"] is None for r in archived):
            raise RuntimeError("archive record mislabeled standalone subtree fitness")
        if "lineage_dropped=0" not in result.stdout:
            raise RuntimeError("synthetic search trace dropped records")
        if "training_mse" not in result.stdout and "training_mse=" not in result.stdout:
            raise RuntimeError("normal search did not report its selected training score")
        if "selection_finalized evaluation_files=1" not in result.stdout or "evaluation_file=" not in result.stdout:
            raise RuntimeError("independent held-out scoring did not occur after winner freeze")
        print(f"donor children={len(proposed)} scored={len(proposed & scored)} "
              f"committed={len(proposed & committed)} archive records={len(archived)} "
              f"selected IDs={len(selected)}")


if __name__ == "__main__":
    main()
