# ARM64 portability qualification: conditional full ninth start

## Outcome

The fixed ARM64 replay qualified against the frozen x86-64 evidence and
passed every gate encoded by the published decision audit. This is a
portability check of the same 256 synthetic draws plus retained controls,
not a new independent statistical sample and not evidence for a production
default change.

Pinned inputs: evidence commit `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`,
implementation parent `bdb6b9bbff73a5045335d53aa5bb522c5649a7d6`, production
base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The fresh schedule contains
256 cases; 241 earlier cases are replayed separately (192 archive, 32 stress,
13 regression, and four legacy controls). There were 497 unique cases and
1,774 fitting-policy calls, with no missing, duplicate, or failed case.

## Principal fresh-panel results

Each value is exact restricted real-identity proofs / strict numerical hits /
returned models. A strict hit requires all three MSE checks at or below
`1e-24` and finite boundary evaluation. Refusals count as misses.

| Family | n | T | J | N | R |
|---|---:|---:|---:|---:|---:|
| Nonlinear product | 48 | 17 / 22 / 22 | 31 / 38 / 39 | 31 / 39 / 40 | 23 / 29 / 29 |
| Sine-cosine product | 96 | 25 / 36 / 36 | 60 / 81 / 82 | 66 / 89 / 90 | 34 / 50 / 50 |
| Cosine contrast | 16 | 9 / 13 / 13 | 12 / 16 / 16 | 12 / 16 / 16 | 10 / 14 / 14 |
| Biased product | 16 | 4 / 6 / 6 | 4 / 6 / 6 | 4 / 6 / 6 | 4 / 6 / 6 |
| Sine offset | 16 | 2 / 2 / 2 | 2 / 2 / 2 | 2 / 2 / 2 | 2 / 2 / 2 |
| Triple sine | 16 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Mixed argument | 16 | 12 / 16 / 16 | 12 / 16 / 16 | 12 / 16 / 16 | 12 / 16 / 16 |
| Single term | 16 | 5 / 9 / 9 | 5 / 9 / 9 | 5 / 9 / 9 | 5 / 9 / 9 |
| Trigonometric-times-linear | 16 | 12 / 16 / 16 | 12 / 16 / 16 | 12 / 16 / 16 | 12 / 16 / 16 |
| **Total** | **256** | **86 / 120 / 120** | **138 / 184 / 186** | **144 / 193 / 195** | **102 / 142 / 142** |

N versus J exact-proof pairs: 6 wins, 0 losses, 250 ties; two-sided exact
paired `p = 0.03125`, Holm-adjusted `p = 0.03125`. N versus R: 45 wins,
3 losses, 208 ties; `p = 1.312585595769633e-10`, Holm-adjusted
`p = 2.625171191539266e-10`. The correction is over the two planned primary
comparisons. The six additional proofs over J are all grid-coefficient
sine-cosine products: `137900114`, `137900121`, `137900157`, `137900182`,
`137900189`, and `137900194`. There are no N losses of J proofs or strict
hits. N retains every T proof and strict hit.

Per-family counts and all discordant IDs are in `evidence/summary.json` and
`evidence/decision.json`. The result is concentrated in the sine-cosine
family; the triple-sine family remains unrecovered by every policy.

## Historical preservation and the two displacement cases

The 192 ordinary archive cases produced the same live N prediction as the
frozen T-first retrospective: 139,391 alternative loss attempts, exactly
1,434 more than J; 18 cases exceeded 1,024 attempts and the maximum was
1,152. N proved 98 and made 135 strict hits there. The 32 enriched stress
cases retained all 15 T proofs, including `136900285`, where the useful
second single was the only ordinary successful start. The 13 regression
controls retained all 13 proofs, including `133900028` (the incident that
exposed displacement of the sixth ordinary pair) and the twelve sine-cosine
controls. Thus both previously observed displacement modes are protected:
the policy completes the eight ordinary starts before it can issue a ninth.

The four legacy controls retained the three partial-budget proofs
`131900332`, `131900430`, and `131900440`. On zero-slack `131901113`, J made
no ninth call. N performed an eligible full retry, used 21 attempts, and
still refused; this is a measured unsuccessful incremental cost.
The retained historical trial comparison matched 1,928 ordinary starts and
131 additional starts, with no differences (`evidence/historical-match.json`).

## Incremental fitting cost and coefficient draws

On the 256 fresh cases, N used 189,644 alternative LM loss attempts versus
188,200 for J (+1,444, or 0.77%). N's maximum aggregate attempts on one case
was 1,141, below its 1,152 policy ceiling; 25 cases exceeded J's original
1,024 ceiling. N used 7,123 retry attempts over 132 ninth starts. Its
inclusive process CPU was 186.516 s versus 186.071 s for J (+0.24%). Each
policy's total includes the shared B call for that case; do not sum policy
CPU rows as if B were physically rerun for each arm. The largest measured
B-plus-one-alternative pair was 0.925 CPU seconds, under the six-second
pair limit. No invalid candidate was selected.

The descriptive coefficient split is sharply different by draw type:

| Coefficient draw | n | J proof / strict | N proof / strict | N returned |
|---|---:|---:|---:|---:|
| Grid | 192 | 138 / 139 | 144 / 145 | 145 |
| Continuous | 64 | 0 / 45 | 0 / 48 | 50 |

All six additional exact proofs are grid cases. No policy proved a
continuous-coefficient case. This split is descriptive: coefficient draw
also changes the target values and is not a controlled causal test of
quantization. Strict numerical agreement is not a mathematical identity.

## Cross-architecture comparison

The independent arithmetic/witness crosscheck covered 812 physical returns
and 3,248 score values. ARM64 and the archived x86-64 scores agree exactly
(maximum difference 0); both yield 602 restricted proofs and no additional
expanded proofs. The installed SymPy was 1.12 rather than archived 1.14,
but the proof and score results are unchanged.

The structured comparison found no differences for T/J/N/R in candidate
pool ordering, chosen starts, work/caps/stopping decisions, seeds, fitted
expressions, reconstructed expressions, winner, final selection, or score
records. The raw comparison reports diagnostic text differences because
intermediate floating residual/diagnostic fields have platform-specific
last-bit differences. These do not change any structured result or score.

Five B work records differ slightly: `135900117` 1210→1218,
`135900129` 1132→1135, `135900500` 1041→1045, `136900129` 1257→1255, and
`137900170` 947→953. All remain B residual refusals. Four of these are
also the prior control drift listed by the frozen decision script. No N
selection or mathematical classification changes result from this work
drift.

## Resource and qualification record

- Fixed panel: 569.449 process-CPU seconds, 568.984 elapsed seconds,
  largest child RSS 30,904 KiB (limits: 800 CPU / 1,200 elapsed; 3 CPU /
  10 elapsed per child; 512 MiB address space; six CPU seconds per B+arm).
- A timed deterministic scoring audit: 34.516 process-CPU seconds and
  34.697 elapsed seconds. Two extra validation-only audit replays were used
  to verify determinism; they did not rerun fitting. Decision, comparison,
  and witness crosschecks also operate only on saved outputs.
- Strict Release harness build: 30.703 s wall. Protected-prefix contracts,
  18-case rehearsal, 21 harness tests, 128×3 (384) budget checks, both
  multi-translation-unit API contracts, coefficient reconstruction and
  nonlinear-pair tests passed.
- ASan/UBSan smoke passed T/J/N/R with leak detection disabled, no sanitizer
  diagnostics, preserving the partial and full allowance checks. Wall time
  was 10m08.5s; individual T/J/N/R children took 133.678/134.290/149.828/
  149.779 s. The smoke's per-child timeout was 300 seconds.
- `decision.py` reports all frozen gates true. No scheduled fitting case was
  retried. Compilation, tests and offline analysis are separately recorded
  from the fixed panel.

Environment: Ubuntu 24.04.4, Linux 6.8.12-1021-tegra, aarch64 Cortex-A78AE,
GCC 13.3.0, Python 3.12.3, SymPy 1.12. Strict flags were
`-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread
-Wall -Wextra -Wpedantic -Werror`.

## Disposition and limitations

The portability criteria pass. N preserves the ordinary start set, adds
six restricted-identity proofs over J on this fixed panel, and beats R by
42 net proofs while staying close in CPU and below the explicit 1,152
attempt ceiling. This is bounded evidence on three-variable noiseless
synthetic laws, with 96/256 new cases in the sine-cosine family. It is not
a generalization claim, an independent confirmation, or authorization to
raise a production budget. Continuous coefficients remain a clear
mathematical-identity limitation.
