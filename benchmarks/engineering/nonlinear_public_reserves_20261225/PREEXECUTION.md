# Frozen public-API execution plan

Frozen on the Jetson before any scheduled training rows or searches were
generated. The disposable fixture ID `117` used for qualification is not in
the frozen schedule and is excluded from all study results.

## Pins and build

- Assignment reference: `80e686a5945d6442ed2713326a00859f48af23eb`.
- Production search checkout: `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Earlier evidence: `429d8b5f339577f6634e24c33730a7810e1e97a4`.
- Jetson: ARM64 Cortex-A78AE, GCC 13.3.0.
- Flags: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`.
- Header hashes, harness hashes and schedule hash are frozen in
  `SOURCE_SHA256SUMS.txt`; pre-run binary hashes are in
  `BINARY_SHA256SUMS.txt`.

## Fixed schedule

Use the committed `schedule.tsv`, 120 dataset IDs, and four process-isolated
arms per ID in that order. This is 96 three-variable exponential-product
datasets balanced 32/32/32 across variable pairs, and 24 log/radical guardrail
datasets. There are 40 IDs in each input mode and all 24 arm orders occur five
times. The generated IDs do not overlap any ID in the prior 120-dataset study.
Schedule replay and the assertions are retained in `schedule-check.txt`.

The trial process receives only the 128 training rows and its seed. It does
not receive target text, family labels, variable-pair location, or assessment
rows. Scoring happens only after a selected output is frozen. No arm is reused
between policies.

## Arms and resource policy

- `B`: public `symbolicRegression()` with the released final refinement;
  evolution ends at approximately 5.55 process CPU seconds.
- `D`: 20-generation public search, primary screened pair, released final
  refinement; no reserve fitting.
- `P`: same public search and primary path as D, with up to two reserve fits
  only if the protected training-selected result is absent or worse than
  `1e-12` training MSE.
- `R`: same as P but using the matched random product-operator control.

Each scheduled arm runs in its own child process with `RLIMIT_CPU=6` seconds,
and the runner records process user-plus-system CPU and elapsed seconds. The
runner is bounded at 3,000 CPU seconds and 4,100 elapsed seconds. This stays
inside the 3,200/4,500 authorization while leaving at least 200 CPU and 400
elapsed seconds for scoring, analysis, and supervisor overhead. No retries.
Any failed, timed-out, or over-limit scheduled run remains in the denominator.

## Frozen selection and scoring

Use the supplied training-only snapshot screening, exact expression keys,
paired ranking code, primary pair fitting, protected public incumbent, and
the P/R-only reserve rule. Do not change settings in response to fresh output.
The independent scorer computes training, interpolation, wider-domain error,
axes and all joint-corner validity. The one-sided interval checker is applied
after selection; it can disprove an identity but cannot prove one.

A strict hit is finite training/interpolation/wider MSE `<= 1e-24`, valid axis
and joint-corner probes, and completion within six process CPU seconds. Also
report `1e-12` hits. On exponential-product IDs, compare P to B, D, and R with
two-sided exact sign tests, Holm adjustment over those three tests, and
20,000-resample paired dataset bootstrap intervals. The frozen acceptance
conditions are: all 480 scheduled executions complete; P has positive net
paired gains over B, D, and R with adjusted `p < .05`; at least eight net wins
over D; P preserves every D strict `1e-12` hit; P creates no new invalid
winner relative to D; log/radical P recovery is at least each comparator;
and aggregate P attributed CPU is at most 1.15 times D. Invalid values never
count as zero error.

For each paired P-minus-comparator strict-hit difference, use a percentile
bootstrap over the 96 independent exponential-product datasets (20,000
resamples, Python `random.Random(20261225)`, resample whole paired dataset
outcomes). The interval is descriptive alongside the exact paired sign test.
Report product-location and the R control's independently reconstructed
operator for that same variable pair; the operator mapping is never passed to
the search or selection code.

Report matched per-run outcomes, time, fitting work, reserve rates, expressions,
complexity, invalid outputs, pair location, and random-control operator.
Separate the ordinary B comparator from the D/P/R postprocessing results.
Include wrong-law controls and mathematical witness dispositions without
describing low MSE as identity.

## Qualification corrections

The published fixture generator rejected all non-scheduled IDs, preventing a
complete disposable run through the production runner and scorer before the
schedule. A dedicated deterministic fixture ID `117` was added; schedule
generation itself is unchanged, and an exact schedule replay is tested. The
fixture is used only for preflight. An explicit analysis regression rejects a
nominally successful row over the six-second limit. A nonfinite candidate
control uses only grammar-valid constants (`exp(exp(exp(2)))`) and is
classified as nonfinite by the independent scorer. The earlier failed
`exp(1000)` control was rejected by the parser's constant bound before scoring;
it was not used as a result.

Preflight passed: public arm execution and protected-path equality, B final
refinement entry, MSE equality with native rescoring, exact scorer identity
join, malformed input rejection, over-limit rejection, nonfinite control,
five runner contracts, and the fixed interface tests. Search settings and
acceptance criteria were not tuned.
