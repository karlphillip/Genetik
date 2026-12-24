# Nonlinear full-pool replay and partial fresh confirmation

## Decision

The archived feasibility criteria passed. The frozen fresh screen was started,
but it did **not** finish within the authorized CPU allowance. Treat its 65
completed pairs as exploratory partial evidence, not as the planned 80-dataset
confirmation. No production code, defaults, or public APIs were changed. No
production PR is proposed.

## Reproduction environment and source

The experiment is on current `origin/main` (`28e9be6b5f930e6ea876e6fa4800df934cc769fb`)
in a separate worktree. The reference worktree is detached and unchanged at
`a5a4e1c2fb8013cc141fb14acf927de717edcd28`. Diagnostic source and trace
instrumentation use the supplied pinned predecessor where identified in
`build.sh`; all executable optimization builds use GCC 13, ARM64, C++20,
`-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`. Compilation is
separate from the numerical allowance.

The confirmation settings and seeds are frozen in [`PLAN.md`](PLAN.md),
committed before fresh observations. The one failed fresh dataset was retained
as missing, never retried. A runner filename binding was then fixed; its only
effect was to enable refit commands to find the already-produced slot file.
The incomplete run was continued only on untouched frozen IDs.

## Archived reproduction

The local ARM replay independently reproduced the central reference result:

| Pool | `SdivScale` joint train + interpolation MSE <= 1e-12 |
|---|---:|
| Top 32 | 10/40 |
| All eligible terms | 31/40 |

The difference is 21 net hits. Paired outcomes were 22 wins, 1 loss, and 17
ties; exact two-sided discordant-pair `p = 5.7220458984375e-6`. Twenty-seven
of the 31 full-pool hits used a component ranked below 32 by individual-term
score. This supports the proposed cutoff mechanism on those archived data; it
does not establish generalization or mathematical identity.

The cached full-pool arm exactly matched the reference full-pool candidate,
fit-history, rank and score records on the archived inputs. It retained 31/40
hits. Cached top-32 changed nine ranked slots relative to the reference
calculation (eight invalid entries and one valid entry) because binary64
projection changed a tie; fit outcomes and hit labels remained identical.
This is a numerical ranking difference, not a claim that the implementations
are universally equivalent.

Archived screening time was 115.449719 s cached full versus 113.947312 s
cached top-32 (ratio 1.013185), against the frozen 1.5x limit. The full pool
had 6,872,441 pair opportunities versus 396,556 top-32 opportunities. The
archived full result therefore passed all three feasibility gates.

The interval witness checker independently disproved all 80 archived
full-pool `SdivScale` outputs as real-function identities on its searched
domains. The 1e-12 threshold described numerical fitting, not equation
discovery. The witness tool is one-sided: a counterexample disproves; absence
of a counterexample is unresolved, never proof. Strict binary64 scoring and
real-function identity remain distinct.

## Fresh execution and result

The runner completed 65 of 80 paired datasets: 39/40 log/radical and 26/40
exponential-product. It recorded 40 log/radical trajectories and 27
exponential-product trajectories. Dataset `2026129401` has a valid trajectory
and pair outputs but missing refit results because the first wrapper looked
for `slots.tsv` while the tool wrote `pair-slots-2026129401.tsv`. That
engineering failure is retained, and the seed was not retried. Dataset
`2026129527` has its trajectory and pair pass, but no refit arms after the
conservative cumulative-CPU guard stopped. `2026129528..2026129540` were not
started. Missing datasets are not removed from the planned denominator.

Among the 65 completed primary CPU-capped pairs:

| Family | n | Full-pool hits | Top-32 hits | Wins / losses / ties | Invalid interpolation full / top-32 | Invalid wider full / top-32 | Median wider MSE full / top-32 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Log/radical | 39 | 38 | 8 | 30 / 0 / 9 | 0 / 0 | 0 / 0 | 4.01e-22 / 1.74e-4 |
| Exponential product | 26 | 15 | 4 | 11 / 0 / 15 | 0 / 2 | 0 / 4 | 8.76e-20 / 3.06e-2 |
| Total observed only | 65 | 53 | 12 | 41 / 0 / 24 | — | — | — |

The full-pool arm's median charged total CPU was 1.93 s (log/radical) and
2.03 s (exponential product); top-32 medians were 1.87 s and 2.01 s. Median
final expression sizes were 15 and 17 nodes respectively in both arms. No
completed arm exceeded its calculated 6-second ceiling. The largest sampled
child RSS was 11,648 KiB. Largest allocated pair-vector estimate was
1,728,240 bytes, with up to 380 eligible terms.

These partial pairs are strongly favorable to full-pool screening, but they
do not satisfy the preregistered confirmation requirement: the complete 80
paired datasets, family-specific wider-error guard, fresh negative-law
controls, interval witnesses, and full missing/invalid accounting were not
completed. No acceptance claim or confidence interval is made from this
partial stop. The observed one-sided pattern is descriptive only. In
particular, no claim of mathematical identity is made.

## Resource accounting and stop

Measured archived stage timers sum to 983.399622 CPU s for the four pair
passes and 16.051190 CPU s for their refits. Additional independently
measured diagnostic work includes 5.241687 s for the term-cache probe and
approximately 2.616644 s for the two-family dual-pool probe. The supplied
replay also lost a capped reference process while regenerating a seed; its
25-second process allowance was conservatively included. Python analysis,
small contract checks, and uninstrumented wrapper overhead were covered by a
40-second reserve. Thus the archived replay was conservatively debited at
1,040 CPU seconds; this is a safety debit, not an asserted exact process-CPU
measurement.

Fresh supervised children consumed 160.288636 CPU seconds and 163.354662
summed elapsed seconds. The conservative cumulative gate reached 1,200.288636
CPU seconds and stopped before the next refit. Because archived wrapper
overhead was not captured exactly, the exact campaign total cannot be
reconstructed more tightly than the stage measurements plus reserve. No
further numerical scoring, witness execution, or repeat was run after the
guard. The process ledger, including the final partial seed, is retained.
The upper-bound reserve was intentionally conservative; it is not an exact
measurement of all earlier shell, Python, and C++ process overhead. Once the
reserve was reached, no further dataset, score, or witness process was started.

The fresh screen is therefore incomplete and cannot be used to pass the
predeclared criteria. Completing the remaining 15 paired outcomes would
require a separately authorized allowance or a newly budgeted confirmation;
those outcomes must not be inferred from this report.

## Reproduction

From the experimental branch worktree:

```sh
benchmarks/engineering/nonlinear_full_pool_replay_20261224/build.sh
build/nonlinear-full-pool/refit_contract_tests
python3 benchmarks/engineering/nonlinear_full_pool_replay_20261224/analyze_partial.py
```

The archived replay and raw output are preserved under `archive-replay/` and
`local-replay/`. Fresh child stdout/stderr, traces, terms, pair slots, fit
histories and process records are in
[`fresh-confirmation-raw.tar.gz`](fresh-confirmation-raw.tar.gz). Compact
ledgers and paired outcomes are under `fresh-confirmation/`. To reproduce the
partial summary from a checkout, extract the archive at the benchmark
directory, then run `analyze_partial.py`. All rows are synthetic and contain
no sealed data.
