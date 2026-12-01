#!/usr/bin/env python3
"""Offline endpoint sign and zero check for the saved A/77203 winner."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
run_id = "task_A-77203-proposal_lm"
winner_path = ROOT / "outputs/frozen-winners" / f"{run_id}.json"
assessor_path = ROOT / "results/assessment-retrospective.json"
winner = json.loads(winner_path.read_text())
assessor = json.loads(assessor_path.read_text())
row = next(r for r in assessor["scores"] if r["task"] == "task_A" and r["seed"] == 77203 and r["arm"] == "proposal_lm")
assert winner["equation"] in winner_path.read_text()
assert row["winner_sha256"] == hashlib.sha256(winner_path.read_bytes()).hexdigest()
assert row["whole_domain_divisor_validity"]["status"] == "not_certified_divisor_may_vanish"

# This is the source-level denominator displayed in the frozen winner.
def divisor(x):
    return -0.044072770749377134 * math.sin(-6.509961660533512 - x) + 0.0096787551016760138

left, right = -1.0, 1.0
fleft, fright = divisor(left), divisor(right)
assert fleft * fright < 0
lo, hi = left, right
for _ in range(100):
    mid = (lo + hi) / 2
    if divisor(lo) * divisor(mid) <= 0:
        hi = mid
    else:
        lo = mid
zero = (lo + hi) / 2
assert abs(divisor(zero)) < 1e-15
out = {
    "kind": "offline_saved_winner_divisor_check",
    "run_id": run_id,
    "winner_sha256": hashlib.sha256(winner_path.read_bytes()).hexdigest(),
    "historical_assessor_label": row["whole_domain_divisor_validity"]["status"],
    "heldout_normalized_rmse": row["normalized_heldout_rmse"],
    "divisor": "-0.044072770749377134*sin(-6.509961660533512-x0) + 0.0096787551016760138",
    "endpoint_values": {"-1": fleft, "1": fright},
    "sign_change": True,
    "zero_bracket": [lo, hi],
    "bisected_zero": zero,
    "consequence": "The original source-level nested division is undefined at this interior divisor zero, although algebraic cancellation may admit a finite continuation.",
    "frozen_assessor_output_preserved": True,
}
out_path = ROOT / "results/task_A-77203-divisor-offline.json"
out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(json.dumps({"status": "verified", "zero": zero, "output": str(out_path.relative_to(ROOT))}, sort_keys=True))
