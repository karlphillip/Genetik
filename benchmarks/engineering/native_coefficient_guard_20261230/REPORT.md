# Native reconstruction matched the guarded reference on both archived panels

**Decision.** Advance to an ARM64 differential replay. The standard C++20 postprocessor
reproduced every recorded G selection on x86-64. Its worker used 2.032 CPU seconds
across 610 returned models, compared with 107.457 for the Python reference.
The 52.9× ratio applies only to coefficient postprocessing in this comparison.
No evolution, initializer, upstream nonlinear fit or public API changed.

[Reproduce](README.md) · [Plan](PLAN.md) · [Jetson assignment](JETSON_TASK.md) ·
[Native implementation](Guard.hpp) · [Audit cases](evidence/audit/cases.csv) ·
[Confirmation cases](evidence/confirmation/cases.csv)

## What was measured

The inputs are the incumbents and their 128 training rows from the
[earlier audit](https://github.com/karlphillip/Genetik/commit/75a1887baa50634879120dc8383cfa5177c00b47)
and the [prospective confirmation](https://github.com/karlphillip/Genetik/commit/46551de34d3826f9142d9febd0e41a01f8c483fa).
The two data panels were already known before this port. Keep their results separate
for scientific interpretation. They supply engineering fixtures, without new
statistical evidence. The plan was written locally before the port and is published
with the results.

I also checked the [ARM64 bundle](https://github.com/karlphillip/Genetik/commit/2bcfd652f284e0e51aefe454ea13e83fc3761483)
against the 256-case reference. All 19 manifest entries verified. The archived
comparison found no differences in selection, proposal traces, derived scores,
proofs or witnesses. Fitter diagnostics and the work count for 138900013 differ
upstream. The new native postprocessor consumes saved incumbents directly.

O is the original model, U the unguarded proposal and G the policy that vetoes
a replacement when one adjacent binary64 literal in the same expression layout
would also reproduce all training bits. Only expression text and the rows reach
each worker. A missing model bypasses both workers. The assessment phase checks
all rows including refusals. It compares exact trees and constant bits after parsing,
so different decimal spellings are permitted.

| Panel | Scheduled | Calls | Refusals | O / U / G proofs | O / G strict | G vetoes |
|---|---:|---:|---:|---:|---:|---:|
| Historical audit | 513 | 363 | 150 | 226 / 300 / 301 | 363 / 363 | 10 |
| Confirmation | 256 | 247 | 9 | 62 / 163 / 162 | 244 / 246 | 3 |

The native implementation and the Python implementation agreed on every individual
decision. These gains over O belong to the previously tested coefficient policy.
The C++ port's contribution here is the lower execution cost.

| Differential check | Historical audit | Confirmation |
|---|---:|---:|
| Coefficient candidates including product layouts | 7,273,545 | 3,062,855 |
| Row comparisons in the scans | 12,200,475 | 4,936,623 |
| Training hits before deduplication | 448 | 323 |
| Single-literal trials / row comparisons | 2,146 / 19,750 | 1,386 / 10,416 |
| Matched G changes / vetoes | 223 / 10 | 144 / 3 |
| G decisions with a differing proof, MSE or bit count | 0 | 0 |
| G changes lacking a restricted proof | 0 | 0 |
| G incumbents disproved after retention | 62 | 85 |

All binary64 QR centers, candidate counts, ordered hits, early-out row counts,
collision indices and vetoes matched. The Genetik scorer re-evaluated O, U and G
across training, interpolation, outside and boundary splits. It reproduced every
stored MSE bit pattern and prediction agreement count. The restricted checker
recomputed real-function equality using the parsed binary64 literals as exact
rationals. The interval checker found counterexamples for all 147 remaining G
outputs. A strict hit needs finite results and MSE ≤ 1e-24 on each of the first
three splits. Only 239 and 140 G outputs respectively reproduced every prediction
bit. Mathematical identity, identical execution and strict numerical accuracy are
different endpoints.

## What the veto changed

The two panels happen to total 463 proofs for U and also 463 for G. Those totals
hide four differences in which equations were recovered.

- G preserved two correct incumbents where U introduced an incorrect expression,
  at 134900138 and 135900102.
- G vetoed correct gains at 130900329 and 138900206.
- At 135900003 and 138900012 both O and U were wrong. G abstained and retained O.
- At the other seven vetoes both O and U were already proved.

The three adjacent-grid controls 138900024, 138900027 and 138900528 still have
incorrect incumbents. The known wrong grid law in generator order matches all 128
training bits on each. A local collision check cannot decide which of two
indistinguishable laws generated those rows. This policy supplies no general
certificate that an accepted or retained expression is true.

## Implementation and cost

[Guard.hpp](Guard.hpp) converts Genetik's validated postfix expression to a
bounded working representation, prunes tiny additive contributions, enumerates
the reference product layouts, then uses three Gauss-Newton updates per
independent or tied mode. The fit uses forward derivatives and unpivoted
Householder QR. [Precision.hpp](Precision.hpp) uses a pair of doubles,
`std::fma`, range reduction and finite Taylor expansions during fitting. Guard
comparisons and candidate evaluation use ordinary strict binary64 operations.
Every eligible candidate must also match all 128 labels through Genetik's public
evaluator before the veto. This implementation computes only the G neighborhood.
H is outside this experiment.

| Panel | C++ worker CPU | Python worker CPU | Python / C++ | C++ time per model |
|---|---:|---:|---:|---:|
| Historical audit | 1.310 s | 66.143 s | 50.48× | 3.61 ms |
| Confirmation | 0.722 s | 41.314 s | 57.22× | 2.92 ms |
| Both batches | 2.032 s | 107.457 s | 52.88× | 3.33 ms |

Linux x86-64, GCC 14.2, C++20 with `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math`,
Python 3.12.16, mpmath 1.3.0 and SymPy 1.14.0. CPU is child user plus system time
for one single-threaded worker per panel and method, including startup, parsing and
output. Each pair used byte-identical input. The Python worker calls the original
40-digit `solve` plus the single-literal guard without paying for H. Native logs
additional diagnostics and validates the materialized tree. Input preparation,
builds and independent assessment are excluded. The two workers could overlap
on the host. This is one measured batch per implementation and panel, with no
dedicated CPU isolation, confidence interval or end-to-end throughput estimate.
Maximum recorded child RSS was 16,940 KiB for C++ and 16,812 KiB for Python.
This includes launcher effects and is not an allocation measurement.

An initial development pass used 1.512 / 0.627 CPU seconds for C++ and 65.009 /
40.594 for Python. The Python wrapper was reformatted during that pass, making
its end-of-run file hash insufficient for provenance. The published measurement
checks its worker hash before and after each run. All non-timing outputs from
the two passes agreed. Neither pass repeated the upstream solver or generated
a dataset.

## Boundaries and verification

- The research entry point accepts three variables, 128 rows, up to 31 nodes,
  depth eight, one to six constant occurrences of magnitude at most two and a
  narrow grammar. Fits decline unsupported expressions, large unary arguments,
  small pivots, cancellations and exhausted budgets. Each scan has at most
  five million row checks. G has at most twelve neighbors and 1,536 row checks.
- Cancellation is cooperative. These counters do not bound all allocations or
  runtime. The two-double arithmetic approximates the reference and lacks a
  general correct-rounding guarantee. The QR pivot cutoff is a local safeguard.
  Trials here do not cover arbitrary expression grammars, scales or noisy data.
- The Release contracts check exact preservation, recovery of a known linear
  law, limits on both sides of the work boundary, singular inputs, nonfinite
  data, signed zero, concurrent calls, cancellation and ambiguity. Both source
  suites (17 and 21 tests), six witness tests and six record checks passed.
  The two archive suites include shared tests.
- LeakSanitizer initially stopped with a process-tracing error. With leak
  detection disabled, ASan/UBSan contracts passed and every one of the 610
  instrumented traces matched the Release trace after deleting CPU time.
  Leak detection remains unverified. A rebuild reproduced the Release binary.
- The packaged offline replay reproduced both per-case tables and summaries.
  No production PR, installed package, deployment or new framework comparison
  was part of this work.

Before any API discussion, repeat on ARM64. In particular look for rounding
changes to a center even if the final tree remains equal, and preserve the
diagnostics of every declined proposal. The more general scientific problem
of choosing among observably indistinguishable equations remains open.
