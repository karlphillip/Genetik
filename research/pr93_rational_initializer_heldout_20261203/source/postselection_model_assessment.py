#!/usr/bin/env python3
"""Score captured initializer equations after all search winners are frozen."""
import hashlib
import json
from pathlib import Path

from assessor import assess
from retrospective_domain_check import classify

ROOT = Path(__file__).resolve().parents[1]


def main():
    rows = []
    runs = ROOT / "frozen/runs"
    for task in ("A", "B"):
        heldout = (ROOT / f"inputs/task-{task}-heldout.csv").read_bytes()
        train = ROOT / f"inputs/task-{task}-training.csv"
        score = json.loads((runs / f"score-task-{task}/stdout.bin").read_bytes())
        for winner in score["rows"]:
            output = json.loads((runs / winner["run_id"] / "stdout.bin").read_bytes())
            equation = output.get("initializer_equation")
            if equation is None:
                initial = None
            else:
                initial = assess(equation, train, heldout)
                initial["domain"] = classify(equation)
            rows.append({"run_id": winner["run_id"], "task": task,
                         "arm": winner["arm"], "seed": winner["seed"],
                         "initializer_offered": output.get("initializer_offered"),
                         "initializer_admitted": output.get("admitted"),
                         "initializer_equation": equation,
                         "initializer_heldout": initial,
                         "winner_equation": winner["equation"],
                         "winner_normalized_rmse": winner["normalized_rmse"],
                         "winner_recovered": winner["recovered"],
                         "winner_domain": classify(winner["equation"])})
    result = {"kind": "offline_postselection_scoring_of_initializer_and_winner",
              "no_new_search_or_fit": True,
              "scoring_rule": "held-out RMSE / max(1, training-target RMS); recovery <=1e-6",
              "heldout_read_after_winner_freeze": True, "rows": rows}
    out = ROOT / "results/postselection-model-assessment.json"
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"rows": len(rows), "initializer_models_scored": sum(r["initializer_heldout"] is not None for r in rows),
                      "assessor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, sort_keys=True))


if __name__ == "__main__": main()
