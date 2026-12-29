# A second chance for a stalled nonlinear fit

**The conditional eighth slot passed the fixed criteria.** On 336 fresh
primary cases, reusing a stalled structure without its intercept yielded
154 restricted proofs, up from 137 for the original schedule. A matched
random choice yielded 143. All 17 gains over the original schedule were
paired wins, with no losses. All 72 genuine-offset control decisions
were unchanged.

The simpler choice of the first stalled pair produced 155 proofs.
We have evidence for reusing a fitting slot, but no demonstrated
advantage for comparing residuals over taking the first eligible pair.
Keep both policies under consideration for ARM64 replication. This
investigation makes no production changes and tests no evolutionary or
competitive workload.

[Fixed plan](PLAN.md) · [Per-case table](evidence/per_case.csv) ·
[Summary](evidence/summary.json) · [Slot decisions](evidence/diag.json) ·
[Reproduction](README.md) · [Jetson instructions](JETSON_TASK.md)

## What changes in the eighth slot

The released pair fitter B runs first, followed by coefficient reconstruction
on acceptance. Only a residual refusal triggers the four extensions. Each
uses the same screen of 52,992 combinations and the same two single-term
and five paired fits with free intercepts. The eighth fit normally takes
the next pair in tangent rank order. Ranking estimates how well a structure
could fit after a small change in its slopes.

If none of the seven starts reaches the training admission threshold and
at least one paired start consumes all 128 loss attempts, the extensions
make different decisions.

- T keeps its ordinary eighth fit, with the extra intercept.
- C takes the eligible pair with the smallest training relative residual
  after reconstruction. Earlier slots break ties.
- R draws uniformly from the same eligible pairs.
- F takes the first eligible pair in the original tangent ordering.

C, R and F restart from the original seed expression with only the final
intercept addition removed. They never use the fitted constants as their
new start. Each extension runs eight fits with at most 128 loss attempts
apiece. The native fitter receives no target formula, family or test
information. The driver saves all choices before assessment.

## Primary results

A proof uses the fixed rational and function rewrite rules on the exact
values of parsed binary64 literals. Strict numerical hits require finite
probe results and MSE ≤ 1e-24 on training, independent interpolation and
outside-box samples separately. A refusal earns neither. CPU includes
startup and the shared B call. Do not sum those policy costs as physical
execution time.

| Policy | Proofs / 336 | Strict hits / 336 | Returned | Primary CPU seconds | Extra fitting loss attempts |
|---|---:|---:|---:|---:|---:|
| B released fitter | 0 | 0 | 0 | 82.75 | 0 |
| T original tangent order | 137 | 268 | 272 | 127.13 | 188,796 |
| C smallest residual | 154 | 301 | 305 | 126.85 | 184,674 |
| R random capped pair | 143 | 283 | 287 | 125.96 | 184,789 |
| F first capped pair | 155 | 303 | 308 | 126.65 | 184,448 |

B declined all primary cases. The extension adds a larger, deliberately
targeted grammar at about 1.53 times B's primary CPU cost. The C/T
ratio was 0.998 and C/R was 1.007. These differences are small. A single
timing pass cannot establish a speed advantage.

| Restricted identity comparison | Wins | Losses | Ties | Net | Two-sided exact p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| C vs T | 17 | 0 | 319 | +17 | 0.0000153 | 0.0000305 |
| C vs R | 12 | 1 | 323 | +11 | 0.00342 | 0.00342 |
| C vs F, descriptive | 3 | 4 | 329 | −1 | 1.00 | — |

The first two rows are the fixed primary tests. Supplementary 95%
stratified paired bootstrap intervals for the net proof counts were
[10, 24] against T, [5, 18] against R and [−6, 4] against F. The
intervals are descriptive and unadjusted. For strict numerical hits,
C vs T was 33 wins and zero losses, C vs R was 22 wins and four losses,
and C vs F was seven wins and nine losses.

| Primary family, 56 each | T proofs | C proofs | R proofs | F proofs | T → C strict hits |
|---|---:|---:|---:|---:|---:|
| Triple exponential | 16 | 18 | 17 | 19 | 33 → 38 |
| Trigonometric product | 28 | 28 | 28 | 28 | 56 → 56 |
| Mixed argument | 28 | 28 | 28 | 28 | 55 → 55 |
| Cosine contrast | 24 | 28 | 25 | 28 | 46 → 53 |
| Nonlinear product | 13 | 24 | 17 | 24 | 22 → 43 |
| Square exponential | 28 | 28 | 28 | 28 | 56 → 56 |

**The coefficient distribution matters.** Every primary proof came from
the 168 simple dyadic cases. C proved 154 of those. Among the other 168,
drawn continuously and recorded as binary64, C reached strict accuracy on
147 but proved zero. All 151 returned C models in the continuous stratum
had interval counterexamples. For all 154 primary C proofs the chosen LM
fit first became provable after coefficient reconstruction. These findings
do not establish exact recovery of arbitrary coefficients.

## What the logs show

On 272 primary cases the first seven starts already supplied an eligible
fit. On the other 64, two to five pairs were capped. T's final start
returned no models on those 64. C supplied 33, R supplied 15 and F
supplied 36. Median attempts in the final slot on these cases were 128
for T, 19 for C, 29 for R and 21.5 for F.

Forty-nine triggered cases had a capped structure matching the target
after erasing coefficients. C chose a compatible structure in 33 cases,
F in 35 and R in 11. Compatibility ignores the offset and coefficients,
so it is only a diagnostic. In 31 of 64 cases C and F picked the same
source slot. Their near tie in total proofs hides different choices.

Two examples from [the training records](evidence/runs.jsonl.gz)
illustrate why the choice remains open.

- On ID 131900444, four pairs exhausted their allowance. C chose pair
  10127 with relative residual 2.04e-5. Its no-intercept fit used 19
  attempts and reconstruction recovered
  `-0.75 sin(0.5 x2 x1) exp(-0.875 x0) + 0.75 cos(0.5 x1)`.
  F chose pair 10154 and declined.
- On ID 131900416, pair 17174 had a smaller residual than 17160. C
  selected 17174 and declined. F selected 17160, used 82 attempts and
  recovered the exact law after reconstruction. A lower fitted residual
  in the original parameterization can select the wrong structure.

## Controls and transfer

| Separate stratum | Cases | T proofs / strict | C proofs / strict | R proofs / strict | F proofs / strict |
|---|---:|---:|---:|---:|---:|
| Genuine nonzero offsets | 72 | 20 / 42 | 20 / 42 | 20 / 42 | 20 / 42 |
| Earlier supported shapes | 16 | 7 / 15 | 8 / 16 | 7 / 15 | 8 / 16 |
| Excluded shapes | 16 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Two new covered compositions | 40 | 9 / 21 | 14 / 29 | 9 / 23 | 15 / 31 |

All 42 offset successes occurred before slot eight. The other 30 triggered
a substitution and remained refusals. The control demonstrates preservation
on this sample. It cannot establish that a useful eighth-slot offset fit
would never be displaced. No policy accepted an excluded case and C
introduced no invalid output. The transfer families were deliberately
chosen to include a cosine partner. Both fit the grammar. Their results
do not imply unrestricted nonlinear discovery.

## Verification and provenance

- The [pre-run commit](https://github.com/karlphillip/Genetik/commit/d57bf28bbdd3cdceedeff1c7532a9eeec5040ad0)
  pins the plan, native implementation, generator and primary analysis.
  All 480 new IDs ran once. Their training hashes and restricted canonical
  target laws were distinct and disjoint from the earlier 128 and 272
  cases. No prior observation enters the tests. The families themselves
  were largely known.
- Training ran 480 B calls and 465 calls per alternative, totaling 2,340.
  B's 15 successes were shared. All 14,880 extension trials were checked,
  including exact first-seven agreement, the eligible set, seed tree,
  removed addition, work, final choice and identical-action consistency.
  The auditor expanded decisions to 2,400 policy rows.
- [Runner metadata](evidence/meta.json) records 400.69 process CPU and
  399.14 elapsed seconds on x86-64 with strict GCC 14.2. The maximum policy
  cost was 0.622 CPU seconds against a six-second cap. Maximum child RSS
  was 32,964 KiB under the separate 512 MiB address-space limit. The timed
  panel includes scoring. Compilation, disposable qualification,
  independent offline checks and packaging are separate.
- A [second algebra and scoring implementation](evidence/cross.json)
  reproduced all 5,848 saved MSE values exactly. It agreed on restricted
  identities for all 1,462 actual returns. The fixed checker proved 725.
  Full exponential expansion proved five more. The primary tests retain
  the narrower rule. Equality here is over the reals and does not imply
  binary64 evaluation equality.
- Offline replay reproduced the per-case analysis, witnesses, summary and
  diagnostic records byte-for-byte. The archived [ARM64 panel](https://github.com/karlphillip/Genetik/tree/179c5810cce7c021a0cbae6f4c0b7ad674f5089d/benchmarks/engineering/structural_confirmation_20261229/arm64-jetson)
  passed its checksums and offline decision replay. The supplementary
  [development calculation](evidence/development.json) agrees on both
  hosts. Of 41 earlier eligible cases C proved nine, F proved eleven and
  13 had some eligible pair that could yield a proof. This retrospective
  calculation is outside the fresh comparison.
- Native policy contracts, 14 Python development checks, six interval tests
  and the focused Release nonlinear-pair and reconstruction contracts
  passed. The first disposable run exposed a stale schedule assertion
  expecting 272 cases. It was corrected before the plan commit, with
  added size checks per family and stratum. On the new disposable cases,
  all 15 B and 13 T non-timing outputs matched the prior published
  executable. ASan/UBSan smoke checks passed on two triggered disposable
  cases and the policy contracts with leak detection disabled. These
  focused checks do not qualify a production implementation or the full
  repository test suite.

## Recommendation

Replicate the exact scheduled inputs on ARM64. Preserve T, C, R and F.
If the decisions transfer, compare C and F prospectively on workloads
where a real offset is hard to discover before the last slot. The main
remaining risk is giving up a useful sixth-ranked pair. The simpler F
rule deserves equal consideration. This is a benchmark-local extension
to an explicit specialist. It does not modify symbolicRegression(),
the released API or defaults.
