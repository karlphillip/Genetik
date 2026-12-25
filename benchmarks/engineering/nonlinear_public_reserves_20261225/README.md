# Can the reserve policy work on public search results?

The previous [offline study](https://github.com/karlphillip/Genetik/tree/429d8b5f339577f6634e24c33730a7810e1e97a4/benchmarks/engineering/nonlinear_reserved_starts_20261225) passed its numerical criteria. This investigation independently audited those tables and ran the frozen public-API schedule. The [fresh results](REPORT.md) contain 480 completed policy calls on 120 new datasets. No production code changes are proposed.

## Archive audit

The [reconciliation](audit.json) joins the corrected selection table to 360 scored rows. It verifies trigger and selection decisions by training loss, computes strict and loose hits from the three losses and probe results, and repeats both primary paired tests. It uses recorded scores and witness labels. It does not recompute the full interval analysis, regenerate searches or independently replay the original timing ledger.

| Exponential product, 96 datasets | D | P | R |
|---|---:|---:|---:|
| Hits at 1e-24 | 56 | 76 | 63 |
| Hits at 1e-12 | 59 | 79 | 66 |

P gained 20 over D and 13 over R, with no paired losses. The adjusted two-sided p-values are 0.000003815 and 0.0002441. Log/radical was tied at 20/24. All 360 expressions have recorded mathematical counterexamples.

### What the random arm tells us

I regenerated the random control's first operator draw using the pinned proposal implementation. For the archived exponential family the first pair is x0,x1. The table counts strict hits, including ordinary hits shared by every policy.

| Replayed random operation on x0,x1 | Cases | D | P | R |
|---|---:|---:|---:|---:|
| Multiply | 30 | 18 | 25 | 25 |
| Add | 38 | 23 | 31 | 23 |
| Subtract | 28 | 15 | 20 | 15 |

All seven additional R hits coincided with drawing multiplication for the relevant pair. All 13 P wins over R occurred in the other two groups. This is post hoc evidence for covering the relevant product. It does not show generalization to other laws. These are replayed draws from the seeded standard-library distribution, not direct observations of the term-source logs. Check the replay on the Jetson and compare to those logs if library behavior differs. The new schedule balances three possible product locations, 32 datasets each. The model receives training rows and a seed only.

### What the old validity checks missed

The published axis probes passed on all 360 winners. [Rechecking all joint corners](corner-failures.tsv) also found nine failures across three IDs. All policies selected the same failing expression on each ID. Their wider MSE was already infinite and they were already misses. No previous hit count changes.

| Seed | Square-root argument, rounded | At x0 = x1 = 1.44 |
|---|---|---:|
| 42518040 | 0.8065442 − x0·x1 | −1.2671 |
| 42518064 | 1.1496825 − x1·x0 | −0.9239 |
| 42518072 | 1.1430504 − x0·x1 | −0.9305 |

Probing one coordinate at a time around zero kept the product at zero. The new scorer checks all joint corners as well as the old axes and finite split losses. Neither test establishes global domain validity. The scorer stays separate from selection.

## Public API design

The earlier screen used 46 pre-fit offspring per generation from instrumented headers. The new wrapper calls the unmodified public symbolicRegression() once per arm. It uses the public generationSnapshot callback for 48 committed members per generation, including elites, after search preparation. It excludes generation zero. This change in available features could alter the result substantially.

All four policies use the released 1,200-attempt final refinement. B gives the released search most of the six-second process allowance. D, P and R use 20 generations and pay for training-only screening and refinement in their own processes. The selected public search incumbent is protected if it passes the training-only guard. The original pair fitter may replace it on strictly lower training MSE. When this protected winner is absent or worse than 1e-12, P and R may fit two further starts. There is no sharing of outputs or CPU between policies. A common ceiling does not imply identical CPU consumption.

The executable, shared rankings, native fit calls, generator, separate scorer, runner and analysis are benchmark-local. This is a wrapper around a real public search. The wrapper's QR screening still uses an internal Genetik least-squares helper and exact expression keys. It does not add a supported API or change the search engine. The selected result must be evaluated against the stronger B comparator as well as D and R.

## Reproduce the checks

Set W to this branch's checkout, D to this directory, B to an absent output directory, and E to benchmarks/engineering/nonlinear_reserved_starts_20261225 inside the pinned results checkout at 429d8b5f339577f6634e24c33730a7810e1e97a4.

~~~bash
set -euo pipefail
bash "$D/build.sh" "$W" "$B"
"$B/draws" > "$B/draws.tsv"
python3 -B "$D/audit.py" "$E/results" "$B/draws.tsv" | cmp - "$D/audit.json"
python3 -B "$D/corners.py" "$E/results" "$B/fixtures" | cmp - "$D/corner-failures.tsv"
~~~

The frozen directory is included for a self-contained build. It contains the reused QR, ranking, guarded gradient refit and feature-generation kernels with in-memory input and without the old main functions. To regenerate it, use the previous study's build_runtime.sh as documented there, then run stage.py with that build directory and a new destination. It checks seven hashes before slicing the exact sources. Compare the output against frozen with diff -ru.

Local verification on GCC 14.2 x86-64 included the archived analyses, compilation, native guard and selection contracts, snapshot neutrality on a small fixture, the fixed CLI fixture and five runner tests. They exercise a short fixed workload, including the time-limited B path. No new scheduled IDs were evaluated. Jetson timing, fresh end-to-end coverage and independent review remain outstanding. See the [Jetson assignment](JETSON_TASK.md).
