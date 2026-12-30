# Guarded refinement through the installed C++20 API

[Reproduce](README.md) · [Jetson qualification](JETSON_TASK.md) · [API](../../../docs/GUARDED_COEFFICIENT_REFINEMENT.md) · [Attribution](attribution.json) · [Worker records](records)

**Decision.** The opt-in proposal is ready for an ARM64 API check and
independent review. The installed header reproduced all 610 model decisions
on x86-64, including every veto. This is an engineering check using two
existing panels. No new upstream search or statistical confirmation occurred.

The [proposal](https://github.com/karlphillip/Genetik/commit/2bb577fb32ebff4652c3c8640079bbd1d220b03c)
is a direct child of production `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
It adds `refineCoefficientsWithGuard` and leaves ordinary regression, search
defaults and `reconstructCoefficients` unchanged. The public result owns only
an accepted replacement. A refusal leaves the caller's incumbent available.

## What changed on the two panels

| Outcome | Historical audit | Confirmation |
| --- | ---: | ---: |
| Scheduled / upstream refusals | 513 / 150 | 256 / 9 |
| Models processed | 363 | 247 |
| Refined | 223 | 144 |
| Incumbent already matches all training bits | 29 | 14 |
| No matching vector | 89 | 77 |
| Multiple matching vectors | 12 | 9 |
| One-step neighbor veto | 10 | 3 |
| Restricted proofs before → after | 226 → 301 | 62 → 162 |
| Newly proved / lost proofs | 75 / 0 | 100 / 0 |
| Strict numerical hits before → after | 363 → 363 | 244 → 246 |
| Replacements agreeing on all sampled prediction bits | 216 / 223 | 132 / 144 |

All 367 accepted replacements had restricted identity proofs. Of these, 192
incumbents already had proofs. A successful replacement therefore does not
necessarily add an equation discovery. In 19 of the 367 replacements, a
mathematical proof and a complete training-bit match coexisted with at least
one differing prediction bit elsewhere. Across all selected expressions,
62 and 85 respectively were disproved by interval witnesses. Each such
expression was an unchanged incumbent.

A proof here uses the restricted real-function rules with the parsed binary64
literals interpreted as rational values. Strict hits require finite outputs
and MSE at most 1e-24 on each of three splits. The separate bit count covers
128 training, 256 interpolation, 256 wider and 27 boundary observations.
These tests answer different questions.

**Cost of abstaining.** The guard vetoed four unguarded proposals lacking
proof across both panels. At 134900138 and 135900102 it protected proved
incumbents. At 135900003 and 138900012 the incumbent was itself incorrect.
It also blocked correct gains at 130900329 and 138900206. The remaining seven
vetoes retained proved incumbents in place of other proved expressions. The
[case-by-case comparison](attribution.json) preserves these outcomes. A
single-literal neighborhood check cannot establish uniqueness.

## Verification chain

I checked all 14 entries in the [ARM64 native evidence](https://github.com/karlphillip/Genetik/commit/8f162218903ccec9062de789a45b9e9005ce2667)
and the [native reference](https://github.com/karlphillip/Genetik/commit/660d10cf9b0ae5ae13bdf96be51a497364f29597)
manifest, then reran the offline score, restricted identity and witness audits.
The Jetson and x86-64 per-case CSVs matched byte for byte. The original
ARM64 full-panel sanitizer timeout remains recorded against that prototype.

The new adapter includes the installed public header. It consumes only the
incumbent and the 128 training rows, verifies incumbent preservation and
round-trips the selection. The harness binds the ordered input packet to the
reference and checks the public reason, selected string, replacement presence,
exact training count, layouts, pruned literals, each mode's trials, checks,
iterations, derivative rows and number of hits, native validation rows,
neighbor comparisons, collision count and total work. It separately expects
27 new finite probes per provisional candidate. Internal QR centers, full
hit vectors and rejected expressions remain private in the API.
[The proof audit](proof_audit.py) joins the already scored expressions
by ID and exact text and checks both build modes. Refusals bypass refinement.

## Execution and limitations

GCC 14.2.0, x86-64 Linux, CMake 4.5.2, Python 3.12.16, C++20,
`-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread` for the Release
worker. Initial worker measurements include startup, parsing, problem
construction, API calls and output. They exclude builds, preparation, independent
scoring and upstream fits.

| Panel | Release CPU s | Release elapsed s | Maximum child RSS KiB | Charged rows | Largest call |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical | 1.547 | 1.582 | 20,928 | 12,523,604 | 452,343 |
| Confirmation | 0.817 | 0.868 | 20,564 | 5,146,976 | 162,284 |

The initial sanitizer workers used 6.165 and 3.343 CPU seconds. I subsequently
tightened the harness's metadata checks and remaining-CPU handling and ran the
full instructions from a new scratch build. That [second run](reproduction.json)
used 1.572 and 0.869 Release CPU seconds, and 5.677 and 2.964 CPU seconds
with ASan/UBSan. All decompressed public observations matched the initial
records exactly. These repeated calls validate the harness. They add no new
observations to the panels. The earlier Jetson 66.9× Python/native ratio
applies only to its prototype benchmark. Neither run measures whole-search speed.

- Nine focused Release CTests passed, including the new contract, its quickstart,
  fitting, coefficient reconstruction, nonlinear pair, quadratic, symbolic,
  refinement and concurrency. The portable manifest listed 166 intended tests.
  Only the nine focused tests were run in that build.
- The moved prefix built and ran the multi-translation-unit installed consumer
  and both coefficient quickstarts. The broader package matrix, full regression
  suite and hosted workflow results are outside this check.
- ASan/UBSan contracts passed with leak detection disabled. All 23 historical
  and 16 confirmation sanitizer slices completed and matched Release. TSan
  contracts passed at `-O0`. An earlier `-O1` TSan build with warnings as errors
  stopped at GCC's `maybe-uninitialized` diagnostic in the existing ternary
  path of `Expression.hpp`. That optimization level remains unqualified.
- Four harness checks cover missing blocks, work limits, substituted modes,
  vetoes and altered records. During contract development, an exponential
  fixture first hit the input depth restriction. The test now explicitly
  permits depth eight so it reaches the intended numerical bound.
- The input envelope is intentionally narrow. Row limits count attempts,
  including partial work. They provide no hard byte ceiling or latency
  guarantee. The finite probes cover only the training-derived grid. The API
  has yet to complete ARM64 qualification and independent source review.
