# Public-API nonlinear reserved-starts results

## Decision

The frozen numerical acceptance criteria pass on the fresh confirmation
panel. The P policy adds 17 strict numerical hits over D on 96 exponential
product datasets, loses none, preserves all of D's loose hits, matches the
log/radical guardrail, and costs 8.99% more process CPU than D. P also
outperforms the matched random control R by 14 paired hits with no losses.
The paired tests remain significant after the specified Holm correction.

This is evidence for the bounded training-guided reserve policy on these two
synthetic equation families, not evidence that the benchmark recovered the
generating equations exactly. The interval checker found a real-function
counterexample for **all 480 selected expressions**, including all 96 strict
numerical hits. Strict hit below means the frozen three-set MSE threshold and
domain probes, not symbolic identity. No production changes are proposed.

## Reproducibility and qualification

- Reference assignment: `80e686a5945d6442ed2713326a00859f48af23eb`.
- Genetik headers: current `origin/main`, `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Earlier evidence: `429d8b5f339577f6634e24c33730a7810e1e97a4`.
- Jetson ARM64 Cortex-A78AE, GCC 13.3.0; strict Release flags are recorded in
  `PREEXECUTION.md`.
- `SOURCE_SHA256SUMS.txt`, `BINARY_SHA256SUMS.txt`, and
  `results/SHA256SUMS.txt` bind sources, binaries and retained outputs.
- Reproduction commands are in `REPRODUCE.md`. The schedule replay is exact;
  all 120 IDs are new relative to the prior schedule. The three product
  locations have 32 datasets each, all 24 arm orders occur five times, and
  there are 40 datasets in each input sampling mode.

The production `runner.run` and `runner.score` functions were qualified with
disposable fixture 117 before any scheduled run. The test covered all four
arms, public `symbolicRegression()` execution, B's final-refinement path,
protected D/P/R trajectory equality, training-score rescoring, malformed
input rejection, an in-bound nonfinite prediction, and a row over the six
second limit. The final clean Release build passed `CONTRACTS_PASSED`, fixed
interface checks, five runner tests and the added postprocessor JSON test.
The output contains all 480 expected identities and no failed or over-limit
scheduled process. The initial `/usr/bin/time` launch failed before starting
Python and created no study ID; it is retained and documented in
`FAILURES.md`. The successful invocation used Bash's `time -p` without
changing the runner or search policy.

## Frozen workload and policy

There are 96 three-variable targets
`a*exp(b*x_i*x_j)+c*sin(d*x_k)` (32 for each pair) and 24 two-variable
targets `a*log(x0+1.1)+b*sqrt(x1+1.2)+c`. Coefficients are independently
drawn per dataset from the fixed `[0.3,0.9]` distribution. Each search sees
128 training rows only. Scoring recomputes training MSE on those same 128
rows, then uses separate 256-row interpolation and 256-row domain-valid
wider-range sets. The three deterministic input modes
are uniform, average-of-two-uniform draws, and clipped normal draws. The
exponential training box is `[-0.8,0.8]^3`, wider assessment is
`[-1.44,1.44]^3`; log/radical training is `[0.15,1.6]^2`, wider assessment
`[0.02,2.5]^2`.

Each call is a separate public-API process with a six CPU-second limit and
balanced order. B is the released public search with final refinement and
evolution allowed to run to about 5.55 CPU seconds. D/P/R use the frozen
20-generation public-search wrapper, the same released final refinement,
public committed-population snapshots, and training-only candidate scoring.
They receive no target string, family label, product location or assessment
rows. D fits the primary pair; P preserves that choice and can fit two
additional starts when its training guard triggers; R uses the matched
random-pair control. The wrapper and its QR helper are benchmark-local, not
a supported Genetik API. P/R's reserve decisions use training loss only.

This is a configured-policy comparison under an equal six-second ceiling,
not equal realized CPU. Realized CPU and screening work are charged and
reported below. Assessment occurs only after each choice is frozen.

## Fresh results

“Strict” is finite MSE `<=1e-24` on training, interpolation and wider-domain
sets plus valid axis and joint-corner probes. “Loose” uses `<=1e-12` with the
same validity requirements.

| Workload, n | B strict / loose | D strict / loose | P strict / loose | R strict / loose |
|---|---:|---:|---:|---:|
| Exponential product, 96 | 0 / 0 | 56 / 58 | **73 / 76** | 59 / 62 |
| Log/radical, 24 | 0 / 0 | 23 / 23 | **23 / 23** | 23 / 23 |

Every exp-product pair location had positive gains for P: `01` 6 wins,
`02` 4, `12` 7, with zero losses in each. P-versus-R wins were 4, 4 and 6
respectively, again with zero losses. Across all 96 product datasets:

| Pair | Wins | Losses | Ties | Exact two-sided p | Holm p | Mean paired hit gain | Paired dataset bootstrap 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|
| P vs B | 73 | 0 | 23 | 2.118e-22 | 6.353e-22 | 0.7604 | [0.6771, 0.8438] |
| P vs D | 17 | 0 | 79 | 1.526e-05 | 3.052e-05 | 0.1771 | [0.1042, 0.2604] |
| P vs R | 14 | 0 | 82 | 1.221e-04 | 1.221e-04 | 0.1458 | [0.0729, 0.2188] |

Holm correction covers these three planned primary tests. Bootstrap resamples
whole paired dataset outcomes (20,000 percentile replicates, fixed seed
20261225). The bootstrap interval is descriptive; the exact paired sign test
is the inferential test.

Median train/interpolation/wide MSE for exp-product was B
`4.21e-4/3.92e-4/2.08e-2`, D `5.60e-29/1.06e-28/4.64e-26`, P
`3.08e-30/5.14e-30/9.19e-28`, R `2.81e-29/3.67e-29/2.66e-26`. For
log/radical, the same medians were B
`4.99e-5/4.75e-5/1.33e-3`, and D/P/R each
`1.01e-30/1.60e-30/2.44e-29`. Medians are descriptive and do not replace
the paired dataset results. Three B product outputs and one D/P/R product
output had nonfinite wide MSE. The scorer records these as invalid, not as
zero error. Across selected expressions, B had 10 axis-invalid and 3
joint-corner-invalid outputs (one overlaps); D/P/R each had one
joint-corner-invalid output and no axis-invalid output. P introduced no
invalid winner relative to D.

All 120 intentionally wrong-law controls (replace `sin(arg)` or `sqrt(arg)`
with `arg`) missed the strict criterion. Median train/interpolation/wide
MSE was `5.89e-6/4.46e-6/3.64e-4` for exp-product and
`1.64e-1/1.62e-1/4.79e-1` for log/radical. These controls demonstrate that
the numerical gate rejects these specific approximations; they do not prove
global discrimination.

## Where the gains appeared

The independent rescoring of each unmodified public-search return found zero
strict hits for B, D, P or R. D's primary post-search fit of snapshot-derived
pairs yielded 79 hits (56 product and 23 log/radical). P's primary path also
yielded 79. Its reserve path supplied 17 additional product hits; no
log/radical hit was first reached in reserve. R's reserve path supplied 3
additional product hits. Thus the 17-hit P-over-D change is attributable to
the reserve starts on this panel, not to different public-search trajectories
or the primary candidate. The same 20-generation public trajectory is
verified across D/P/R for every ID. These candidates derive from committed
population snapshots after generation zero; the experiment does not show
what generation-zero candidates would have produced.

P made 78 reserve starts (76 product, 2 log/radical); 17 of those reserve
results were first strict hits. R made the same 78 starts and produced 3
first strict hits. D made no reserves. All three used 240 primary starts
across the 120 datasets. P's reserve fits consumed 4,539 loss attempts; R's
consumed 5,260. The fixed 128-attempt per-start ceiling was not exceeded.
The public engine-return and ordinary final-refinement work remains recorded
separately in every raw TSV.

For one representative reserve hit, dataset `52618011` has target
`0.83249895862773382*exp(0.61474782721898102*x0*x2)+0.33811648921218779*sin(0.86607730992530385*x1)`.
P selected
`8.6754860553257761e-13 + 0.33811648921211601*sin(x1*0.86607730992549914) + 0.83249895862686341*exp((x0*x2)*0.61474782721960863)`
up to the emitted tree's parenthesization. Its MSEs were
`3.80e-29/1.73e-29/5.42e-26`. The interval checker nevertheless disproves
identity; notably the small fitted additive bias is nonzero. This is a
concrete example of why the `1e-24` numerical threshold is not an exact
equation-discovery claim.

## Cost and work

| Workload, n | Arm | Process CPU total / median (s) | Median elapsed (s) | Median screening CPU (s) | Candidate evaluations | Published generations | Search loss attempts | Public final-fit attempts | Wrapper fit starts / loss attempts | Median nodes / depth |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Product, 96 | B | 547.08 / 5.697 | 5.734 | 0 | 376,992 | 7,758 | 10,379,351 | 113,529 | 0 / 0 | 27.5 / 8 |
| Product, 96 | D | 192.30 / 1.852 | 1.897 | 1.398 | 96,768 | 1,920 | 1,425,514 | 88,637 | 192 / 11,320 | 17 / 6 |
| Product, 96 | P | 213.72 / 2.071 | 2.098 | 1.606 | 96,768 | 1,920 | 1,425,514 | 88,637 | 268 / 15,713 | 17 / 6 |
| Product, 96 | R | 211.84 / 2.037 | 2.053 | 1.554 | 96,768 | 1,920 | 1,425,514 | 88,637 | 268 / 16,434 | 17 / 6 |
| Log/radical, 24 | B | 136.11 / 5.668 | 5.710 | 0 | 108,336 | 2,233 | 2,753,698 | 28,785 | 0 / 0 | 24.5 / 8 |
| Log/radical, 24 | D | 47.38 / 1.849 | 1.873 | 1.540 | 24,192 | 480 | 331,168 | 22,944 | 48 / 1,177 | 15 / 6 |
| Log/radical, 24 | P | 47.50 / 1.851 | 1.874 | 1.542 | 24,192 | 480 | 331,168 | 22,944 | 50 / 1,323 | 15 / 6 |
| Log/radical, 24 | R | 47.54 / 1.853 | 1.873 | 1.544 | 24,192 | 480 | 331,168 | 22,944 | 50 / 1,323 | 15 / 6 |

Across both families, P used 261.22 process CPU seconds versus 239.68 for D
(ratio 1.0899, below the frozen 1.15 ceiling). R used 259.39 seconds and B
683.18 seconds. The paired score rate was 96/261.22 = 0.368 strict hits per
CPU-second for P, 79/239.68 = 0.330 for D, 82/259.39 = 0.316 for R and
0/683.18 for B. These are policy-level rates for this workload mix, not
matched-compute estimates. Screening accounted for most D/P/R per-run CPU;
P's median screening CPU exceeded D by about 0.21 seconds on product cases.

The study runner reports 1,447.912 process CPU seconds and 1,460.240 seconds
elapsed across the 480 calls. The outer Bash timer reports 1,447.93 user plus
system CPU seconds and 1,460.33 seconds real. A separate exact score and
analysis replay plus postprocessing used 14.09 CPU / 13.90 elapsed seconds;
the fixture-117 qualification used about 9 CPU / 9 elapsed seconds, and a
final contract replay used 25.93 CPU / 26.13 elapsed seconds. Together these
timed phases are about 1,498 CPU / 1,509 elapsed seconds, below the authorized
3,200 / 4,500 seconds. Compilation is separate. The earlier un-timed clean
build/test also passed; no scheduled searches were retried.

## Random-control and witness checks

The fresh random operator map contains all three operators for all three
variable pairs for each of the 96 product datasets (288 draws). Grouping the
strict outcomes by the random operation for the same target pair gives:

| Product pair | Random operation | n | R hits | P hits | P wins / losses vs R |
|---|---|---:|---:|---:|---:|
| 01 | add | 5 | 3 | 4 | 1 / 0 |
| 01 | multiply | 13 | 12 | 12 | 0 / 0 |
| 01 | subtract | 14 | 5 | 8 | 3 / 0 |
| 02 | add | 8 | 4 | 7 | 3 / 0 |
| 02 | multiply | 11 | 7 | 7 | 0 / 0 |
| 02 | subtract | 13 | 8 | 9 | 1 / 0 |
| 12 | add | 13 | 9 | 11 | 2 / 0 |
| 12 | multiply | 4 | 4 | 4 | 0 / 0 |
| 12 | subtract | 15 | 7 | 11 | 4 / 0 |

This post-hoc grouping is descriptive; it is not proof that operator choice
caused a result. The seed-to-operation mapping is reconstructed from the
exact pinned generator and is not passed to search or selection. The archived
draw replay and archived corner audit match their retained expected files.
The copied interval checker is one-sided: a disjoint interval enclosure at a
finite in-box point disproves real-function identity, but no candidate is
proved equivalent. It reports 480 disproved and zero unresolved selected
expressions. It is not a proof of strict binary64 evaluation equivalence.

## Limitations and recommendation

The primary result is a strong, paired numeric benefit of two reserve fits
over the identical primary route and over the matched random operator control
on this panel. Every numerical hit is still a nonidentical real function by
the available witnesses. Inputs and coefficient ranges cover only these two
synthetic families; the wrapper is benchmark-local, and its snapshot pool
contains committed post-generation-zero populations. The evidence does not
establish benefit on unrelated nonlinear laws, noisy observations, domain
shifts, or the general GA API. It also does not isolate a universal benefit
from reserve fitting versus the chosen full-population ranking beyond the
specific D/P/R controls.

The next step should be a separately frozen public-API confirmation on
structurally varied nonlinear families, including an independently designed
law where a simple near-identity bias is insufficient, broader valid domains,
noise and a matched-CPU control. Preserve the same training-only selection,
strict/loose numerical thresholds, exact witness disposition, and per-call
budget. Only if the reserve advantage repeats while mathematical identity or
generalization also improves should this wrapper be considered for an
optional production API. No production algorithm or default was changed in
this investigation.
