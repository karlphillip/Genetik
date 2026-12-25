# Jetson qualification of the opt-in pair fitter

## Scope

Qualify the isolated prototype, make no production or default changes and keep fallback under caller control. Use the reference checkout containing this plan and a second read-only checkout of investigation/nonlinear-cascade-results-20261225 at 72f0093f930646fbf8d9ead9246f2bc936b2eaa4. Keep existing branches and evidence intact. Run Linux CLI commands without installing services. No competitive, private or sealed workloads.

Review the extracted API and its limits, training-only routing, pivoted QR verification, underflow behavior, exception paths, strict floating point and work accounting. Check the three-variable, 128-row worst case with allocation or peak resident memory measurements in a separate disposable test. Include a near-dependent predictor test, a poorly conditioned nonlinear shortlist and at least one invalid domain case. Distinguish invalid inputs from an unidentifiable model. Try to exercise a rejected expanded projection. Report untested paths honestly.

## Replay

From the repository root in Bash, set ARCHIVE_ROOT to the evidence checkout and OUT to a new absolute scratch directory. The old S binary takes a seed and training rows. No target data source is linked into either fitting executable.

```bash
set -euo pipefail
d="$PWD/benchmarks/engineering/nonlinear_solver_contract_20261225"
a="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_cascade_20261225"
p="$a/results/jetson-20261225/fresh"
test "$(git -C "$ARCHIVE_ROOT" rev-parse HEAD)" = 72f0093f930646fbf8d9ead9246f2bc936b2eaa4
(cd "$d" && sha256sum --strict -c SHA256SUMS)
(cd "$p" && sha256sum --strict -c "$d/ARCHIVE.sha256")
mkdir "$OUT"
bash "$d/build.sh" "$PWD" "$OUT/api"
bash "$a/implementation/build.sh" "$PWD" "$OUT/reference"
ref="$OUT/reference/expanded"
python3 -B "$d/audit.py" "$p" "$OUT/api/fixtures" > "$OUT/audit.json"
python3 -B "$d/replay.py" fit "$p" "$OUT/api" "$OUT/replay"
python3 -B "$d/replay.py" score "$p" "$OUT/api" "$OUT/replay" > "$OUT/summary.json"
diff -u "$d/results/scores.tsv" "$OUT/replay/scores.tsv" || echo 'Review cross-host scores'
python3 -B "$d/qualify.py" smoke "$OUT/api" "$ref"
```

Reconcile per-ID decisions and CPU-independent scores with the published results. The x86 audit had one low-order MSE discrepancy, which may be absent on ARM64. Preserve discrepancies. Do not silently adjust the policy or criteria. Stop before fresh IDs on input drift, unresolved correctness issues, changed strict outcomes or unexplained refusal changes. Exercise the contracts with ASan/UBSan and TSan separately if available. Report all sanitizer failures and platform restrictions.

## Fresh schedule and decision

Only after explicit authorization, run the supplied fresh schedule once. It uses 12 cases in each of 12 families, 144 independent datasets and 288 calls. The generator is separate from the solvers. Within each family the call order is balanced. A is the opt-in fitter with default tolerance. S is the previous deterministic pipeline. The comparison tests API extraction and abstention rather than a general optimization over S.

The first nine families reuse the previous coefficient and sampling distributions with new seeds. The three transfer families are sine difference minus cosine, exponential of a scaled sine of a product plus a sine, and sine of a linear term plus a product inside the argument with an outer offset. The first two lie inside the dictionary. The last lies outside it. Report the two prior omitted compositions and this new omission separately, with no post-hoc substitutions.

Training, interpolation and outside-box splits contain 128, 256 and 256 observations. A strict hit requires MSE at most 1e-24 on every split and valid independent axis and corner probes. Loose uses 1e-12. Preserve every refusal as a miss for overall numerical recovery and report it separately from a returned inaccurate expression. Recompute the relative training residual and boundary checks independently for accepted outputs. Do not let test values affect selection.

Advance only to a separate opt-in production proposal if the following engineering checks pass.

* No failed or missing calls, no budget violations, no discarded or repeated IDs, no unresolved material numerical, sanitizer or integrity failures.
* No strict S hit lost anywhere. Every returned A expression must satisfy the loose threshold and independent finite probes. A must return at least 60 expressions overall to avoid a vacuous pass.
* No accepted expression on the three omitted families unless it independently satisfies the strict endpoint. Investigate every unexpected acceptance and every accepted literal difference against S.
* Aggregate A process CPU at most 1.25 times S. Report peak RSS, maximum pair visits, features, fit starts, attempts, QR checks and rejections. Pair and fit caps do not bound every operation or memory byte.

Report all per-family outcomes and counterexamples. A numerical hit never certifies equation identity. Passing this screen does not imply robustness to noise, scale changes, larger input dimensions or unspecified caller grammars. The default 1e-12 relative-residual cutoff is a clean-data policy.

```bash
(cd "$d" && python3 -B - <<'PY'
import csv
from qualify import plan, check
with open('schedule.tsv') as f:
    rows=list(csv.reader(f,delimiter='\t'))
check([tuple(r) for r in rows[1:]]==plan(), 'schedule mismatch')
PY
)
python3 -B "$d/qualify.py" fit "$OUT/api" "$ref" "$OUT/fresh"
python3 -B "$d/qualify.py" score "$OUT/api" "$ref" "$OUT/fresh"
```

The fresh runner allows 600 CPU-seconds and 900 elapsed seconds with six CPU-seconds per call. It may stop early if the remaining budget cannot accommodate a pair. The archive replay has a separate 300 CPU-second and 450 elapsed-second allowance. Count all preparation, testing, scoring and reporting within the aggregate authorization. Preserve partial records and report inconclusive results on an incomplete panel. No retries of scheduled IDs. Publish a sanitized results branch with the exact code, commands, environment, review, records and checksums. No PR or merge.
