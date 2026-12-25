# Fresh deterministic-first comparison

## Scope and preflight

Use this source commit unchanged in an isolated worktree. Fetch investigation/nonlinear-dictionary-results-20261225 and verify its pinned SHA from REPRODUCE.md. Review the code and run the archived reproduction first. Inspect any numerical or operator-tree differences and document them. Stop before fresh execution on binding, route, or endpoint discrepancies. Retain the old study and its failed acceptance decision.

This is an unprivileged CLI synthetic engineering benchmark. No competitive comparison, sealed data, new infrastructure, algorithm default changes, PR or merge is requested.

## Decisions fixed before running fresh IDs

The main question is whether the deterministic path S improves over H and X within the same six-second process-CPU ceiling. The secondary question is how much additional numerical recovery the H fallback buys for its CPU. The per-call ceiling is shared across all stages within a given call. Report actual time, starts and attempts. The study does not enforce equal realized work.

| Arm | Policy |
|---|---|
| X | Previous deterministic product dictionary |
| H | Previous 20-generation public symbolicRegression search, protected primary and isolated product reserve |
| S | X then Z then I, stopping once best training MSE is at most 1e-28 |
| C | S plus the entire H path on abstention at the same threshold |

Z and I differ in whether they allow an intercept. They retain the same 768-feature bound and four starts of up to 128 attempts each. At every transition keep the best training-probe-valid result, replacing only on a strict training MSE improvement. No family ID, target, assessment values or timing decisions enter candidate selection. Validate the shared stages, H RNG and public return against their stand-alone counterparts. No H calls on accepted S cases.

The fixed schedule contains 18 independent draws per law, 162 datasets and 648 policy calls. Primary sample = 108 new datasets of the six previously examined families. The 54 additional cases are a separate transfer screen. Keep all families in the report. Input modes and variable locations rotate. Coefficients remain in [0.3,0.9]. Use 128 training rows, 256 interpolation rows and 256 outside-box rows. The new families are

* cosine difference with exponential, a cos(b (xi - xj)) + c exp(d xk)
* three-variable argument, a exp(b (xi xj + xk)) + c cos(d xi)
* multiplicative terms, a sin(b xi) cos(c xj) + d xk

The first is covered by the expanded dictionary. The latter two test omitted structures. Do not claim general nonlinear discovery based on in-dictionary improvements.

## Numerical screen

A strict hit requires MSE at most 1e-24 on each of the three splits and finite axis and joint-corner probes. Also report 1e-12. Invalid, missing, failed and over-limit results count as misses. Any execution failure, authorization overrun, incomplete panel or shared-path discrepancy prevents a pass.

Advance S only to wider validation if all of these conditions hold on the primary sample.

* At least 12 net additional strict hits over each of H and X, both exact two-sided paired sign tests significant at 0.05 after Holm adjustment for those two tests.
* Positive net strict improvements over H on both cosine products and nested composition. No family loses more than two strict hits relative to H.
* No increase over H in total invalid candidates. Aggregate S CPU at most 50% of aggregate H CPU.

Report C against S and H separately on both samples. To justify further investment in fallback, require at least three net additional strict hits over S across all 162, no lost S strict hits, no added invalid outcomes, and total C CPU at most 75% of H. This is a practical screening decision. Do not infer an independently confirmed fallback advantage from it. Show every discordance, family-level wider-domain errors, actual fallback frequency and cost per additional hit. Report interval counterexamples and unresolved candidates separately. Do not equate any MSE threshold with exact identity.

## Running after authorization

Use the environment from REPRODUCE.md. Verify the schedule before execution. Use the existing runner allowance of 2,400 CPU seconds and 3,300 wall seconds within the separately approved total. Meter other work separately. The runner checks headroom before each dataset. Worst-case six-second calls across all policies would exceed the runner allowance. Stop on exhaustion and report partial results. No retry or substitution of scheduled cases.

```bash
(cd "$d" && python3 -B - <<'PY'
import csv
from panel import fresh, require
with open('schedule.tsv') as f:
    rows = list(csv.reader(f, delimiter='\t'))
require([tuple(r) for r in rows[1:]] == list(fresh()), 'schedule mismatch')
PY
)
python3 -B "$d/panel.py" fit fresh "$OUT/bin" "$OUT/fresh"
python3 -B "$d/panel.py" score fresh "$OUT/bin" "$OUT/fresh"
python3 -B "$d/summarize.py" "$OUT/fresh" > "$OUT/fresh/summary.json"
```

Record hashes, toolchain, charges and limitations. Publish the sanitized evidence and report on a separate investigation branch. Preserve all prior worktrees and do not modify the source branch.
