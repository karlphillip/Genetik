# Nonlinear assembly replay across all eligible terms

## Frozen fresh screen

`PLAN.md` freezes the 80-dataset confirmation IDs, sampling streams,
acceptance criteria, and the 6-process-CPU-second arm ceiling before any
fresh data are generated. `run_fresh.py` supervises one trace per dataset,
one shared full/top-32 term-and-pair pass, then fixed-work and primary
equal-CPU refits. It records each child CPU/elapsed/RSS, preserves each
child's stdout/stderr, alternates the primary arm order, and refuses an
automatic restart once its append-only execution ledger exists. The script
uses the recorded archived-stage debit of 1,040 CPU seconds and a conservative
1,200-second elapsed debit; it stops before the authorized 1,200/2,400 totals.
No failed invocation is retried.

During the first fresh dataset, qualification caught a wrapper-only filename
mismatch before any refit: the tool emits `pair-slots-<seed>.tsv`. That seed's
trajectory and pair screening are retained and charged; both refit arms are
classified missing. The wrapper was corrected to bind the actual filename.
`--continue-unstarted` is permitted only to skip the entire already-attempted
seed and continue untouched frozen IDs; it never retries a process or seed.

Build with `build.sh`, run the contract tests, then execute
`python3 benchmarks/engineering/nonlinear_full_pool_replay_20261224/run_fresh.py`
from the repository root. Generated outputs live under the untracked
`fresh-confirmation/` directory until sanitized and reviewed. Full/top-32
shared feature work is charged to both standalone arm budgets, while actual
global process CPU is charged only once. The fixed-work side arms are
exploratory and do not replace the primary CPU-capped comparison.

## Decision

Test the term cutoff directly on fresh data. The [previous assignment](https://github.com/karlphillip/Genetik/blob/72a1650556a26669bc206caf434d2781ef5ec3fa/benchmarks/engineering/nonlinear_refit_budget_20261224/JETSON_TASK.md) specified unrestricted ranking. The [Jetson plan](https://github.com/karlphillip/Genetik/blob/38fa9372c116c5ec075289b4bb9b19150631d618/benchmarks/engineering/nonlinear_refit_budget_20261224/PLAN.md) explicitly restored the 32-term cutoff and [pair_screen.cpp](https://github.com/karlphillip/Genetik/blob/38fa9372c116c5ec075289b4bb9b19150631d618/benchmarks/engineering/nonlinear_refit_budget_20261224/fresh/pair_screen.cpp) enforces it. The published 10/40 applies to that restricted pool. It met the screen's original overlapping wider-domain criterion. The separate outside-box comparison flagged a log/radical regression.

I replayed both versions locally on exactly those 40 previously examined datasets and 800 saved proposal batches. There was no new evolution, fresh sampling, assessment-driven selection or production change. I knew the published results when choosing this comparison. The following counts are exploratory, under fixed refit limits.

## Numerical outcomes

Both training and interpolation MSE must be at most 1e-12. The denominator is 20 datasets per family, 40 total.

| Policy | Top 32 log / exp | Full log / exp | Full total |
|---|---:|---:|---:|
| Unrefined A | 0 / 0 | 0 / 0 | 0 |
| S1, one selective LM start | 3 / 0 | 17 / 1 | 18 |
| Sdiv, two operator signatures | 5 / 0 | 19 / 1 | 20 |
| S2scale, first two ranked starts with scales | 5 / 3 | 19 / 8 | 27 |
| LMdivScale, all coefficients adjustable | 5 / 5 | 12 / 12 | 24 |
| SrandDivScale, random different signature | 3 / 3 | 18 / 8 | 26 |
| SdivScale, best different signature | 5 / 5 | 19 / 12 | 31 |

For SdivScale the full pool gained 22 hits, lost seed 2026128217 and tied 17. The unadjusted two-sided exact discordant-pair p-value is 5.72e-6. All 19 log/radical and eight of the 12 exponential-product hits used a winning start containing a term whose individual rank exceeded 32. That specific trial was ineligible under the original cutoff. Other trials can lead to the same numerical outcome. The full pool produced 6,222 valid slots versus 5,125 of 6,400. It changed which candidates reached QR, including the number that passed. Each batch still had eight trial slots without replacement for invalid proposals.

The full pool also helped the random control. SdivScale against that control recorded six wins, one loss, 33 ties (p=0.125). Against S2scale it recorded five wins and one loss (p=0.21875). These are sparse, post hoc comparisons. The control samples entries, so repeated representations may have extra weight.

### Generalization and equation identity

| SdivScale outside-box metric | Top 32 | Full |
|---|---:|---:|
| Log/radical median MSE | 3.037e-4 | 1.833e-21 |
| Exponential-product median MSE | 2.216e-2 | 9.974e-19 |
| Nonfinite outside-box scores | 1/40 | 2/40 |

All 31 full-pool hits also passed 1e-12 on the outside-box subset of the original wider-range rows. These are reused rows, with different subset sizes. The two full-pool failures with infinite wider-domain error were seeds 2026128202 and 2026128204. The former contains a square root of approximately 0.9171 minus x0*x1 and the latter a logarithm of approximately 1.7307 minus x1*x0. Both can leave their domains on the wider box. The earlier top-32 seed 2026128202 had infinite interpolation error as well. Keep domain failures explicit even when medians look good.

I reran the archived interval checker on all 200 original witness inputs and on the 80 local SdivScale outputs across both pool sizes. Every record produced a real-function counterexample. These counts include repeated expressions. No exact equation discovery is established.

## Computation

Both reference modes use the Jetson source's centered long-double calculation, determinant cutoff, 14-decimal rounding and pair-index tie order. Partial sorting keeps the same first eight under the total order. All eligible terms means every term that survived the original single-term validity, fitting, coefficient and expression checks. Maximum observed pool size was 325. This diagnostic still materializes a quadratic vector of pairs.

The separate [cached scorer](centered.hpp) computes means, centered columns, squared norms and response cross-products once. Only one new dot product is needed per pair. Its ranking uses binary64, which can move ties relative to long double. Bounded pivoted QR, materialization, ordinary public rescoring and the fitter remain unchanged.

| Mode | Pair opportunities | Screen CPU seconds, first local pass |
|---|---:|---:|
| Top 32, reference | 396,556 | 10.546 |
| All eligible, reference | 6,872,441 | 22.421 |
| Top 32, cached | 396,556 | 10.041 |
| All eligible, cached | 6,872,441 | 10.684 |

These are single-pass totals of in-batch timers on x86-64 Linux, GCC 14.2 -O3, strict FP, Python 3.12.16. They include term construction, evaluation, single fits, screening and pair materialization. They exclude upstream evolution, parsing the saved traces, refitting, post-selection assessment and some I/O. Fixed run order and coarse process-clock resolution limit precision. No equal-total-CPU or Jetson speedup claim follows. Compare the cached arms to estimate the marginal cost of removing the cutoff.

On this host the two full-pool implementations agreed byte-for-byte on slot files, ranks, fit histories and score rows. On top 32 the cached method changed nine slots on seed 2026128216, including eight invalid entries and one valid entry. Fitted histories and assessment scores were unchanged. This is a separate ranking variant with no general equivalence guarantee.

## Reproduction checks and limitations

Local reference top-32 term pairs and validity statuses matched the Jetson records on all 6,400 slots. Expression text differed in 250 and score text in 144, consistent with numerical portability limits. All seven policies matched the archived joint-hit labels per seed. The archived and new timing scopes must stay separate. The original four-trajectory [ARM timing table](https://github.com/karlphillip/Genetik/blob/38fa9372c116c5ec075289b4bb9b19150631d618/benchmarks/engineering/nonlinear_refit_budget_20261224/archive-replay/timing.tsv) gives median aggregate C20 and SdivScale CPU of 375.273 and 67.669 ms over rotations. The 232 and 40 ms quoted in the prior report match the earlier x86-64 reference. Both comparisons favor SdivScale.

The earlier CPU-mode driver checks time before starting a fit and can include a completed fit beyond the cap. I counted 19 C20 and 30 LM20 records above 91.8385 ms. None of the three highlighted arms S1, SdivScale or SrandDivScale exceeded it. The fresh budget totals include a discretionary 100-second debit for unmetered work. That portion cannot be independently verified from timings.

### Run locally

From the repository root on Linux with Git, Bash, Python 3 and GCC, run

```sh
git fetch origin investigation/nonlinear-refit-budget-results-20261224
bash benchmarks/engineering/nonlinear_full_pool_replay_20261224/replay.sh
```

The wrapper uses an isolated build directory. It extracts the header tree and benchmark sources from the pinned 38fa9372c116c5ec075289b4bb9b19150631d618 revision, based directly on 28e9be6b5f930e6ea876e6fa4800df934cc769fb. It checks hashes for all 40 traces and the input files. The numerical driver generates scratch copies with reviewed text substitutions, retains six refit policies and the unrefined arm and executes only the fixed-work mode. Each selected fit keeps the original 128-attempt maximum. The diagnostic uses the pinned benchmark's existing exception and invalid-candidate handling. It assumes complete inputs on these seeds. Do not silently drop empty or failed cases in future tests.

The analysis checks non-timing results against the reference and stops on material replay differences. If ARM ranking differs, retain the raw files and quantify drift before interpretation. Local testing used GitHub-exported inputs and verified header blobs. The Git extraction wrapper was syntax checked. No Jetson run was made here.

[Summary](results/summary.txt) · [Per-seed results](results/paired.tsv) · [Costs](results/costs.tsv) · [Witnesses and expressions](results/witnesses.jsonl) · [Jetson task](JETSON_TASK.md)

The pool labels 32 and 0 mean top 32 and all eligible. The cached and fast32 labels mean the corresponding cached full and restricted arms. Per-seed metrics use the reference calculation. The witness IDs contain the pool label and seed.

A [second run](results/repeat.txt) of the complete numerical driver reproduced the paired table and interval records byte-for-byte. Cached full screening took 10.96 CPU seconds versus 9.79 for cached top 32 on this pass. The original source includes broad exception handling in term and pair construction. Revisit failure reporting and quadratic workspace bounds before considering library use.
