# ARM64 portability qualification: structural composition screen

**Result:** the frozen ARM64 replay completed and met the fixed panel and
portability checks. This is a replay of the same 128 synthetic inputs, not an
independent statistical confirmation. No production source, default, fitting
budget, candidate policy, or original evidence was changed.

## Revisions and environment

- Published investigation: `3dcf618a14a98b9589346dd99109b710bba39f1c`.
- Frozen implementation / plan: `c9f0ab11bcad75e490ecf3e6579c866cda9f2bcf`.
- Production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- ARM64 host: `aarch64`, Linux `6.8.12-1021-tegra`.
- Compiler: GCC 13.3.0; Python 3.12.3.
- Flags: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror`.
- The original x86-64 result used GCC 14.2 and Python 3.12.16.

All entries in the source directory's `SHA256SUMS` passed before the replay.
The offline portable audit regenerated `per_case.csv`, `summary.json`, and
`witnesses.json` byte-for-byte, and `diagnose.py` regenerated `diag.json`
byte-for-byte. The archived proof tests (5) and interval-witness tests (6)
passed. The disposable build/rehearsal passed all nine tests, including replay,
binding, extra-column rejection and tamper rejection.

## ARM64 panel and resource use

The fixed portable panel completed exactly once: exit status 0, 122.95 seconds
elapsed, 122.76 process-CPU seconds including training, independent scoring,
and compression. Training calls accounted for 119.64 CPU seconds. Maximum
reported child RSS was 15,908 KiB under the per-child 512 MiB address-space
limit. No scheduled case failed or was retried.

All 464 scheduled physical calls (128 B and 112 each of A, T, and R) completed.
The largest individual call was 0.608 CPU seconds / 0.611 seconds elapsed; the
largest combined B-plus-alternative policy was 0.939 CPU seconds. Every
per-fit and per-policy allowance therefore had substantial headroom. These
are observed values, not revised limits.

## Equation-discovery outcomes

The primary endpoint is restricted exact real-function identity, with
binary64 printed literals interpreted as exact rationals. On the 96 covered
cases, ARM64 reproduced the x86-64 counts exactly:

| Policy | Proved identities | Strict numerical hits |
|---|---:|---:|
| B — released pair fitter | 0/96 | 0/96 |
| A — affine-ranked starts | 32/96 | 67/96 |
| T — tangent-ranked starts | **40/96** | **77/96** |
| R — random starts from the same affine-screened pools | 7/96 | 11/96 |

A strict numerical hit requires finite boundary probes and MSE at most
`1e-24` on training, interpolation, and strictly outside-domain splits. It is
not a symbolic-equivalence claim. The 48 continuous-coefficient cases had
zero proofs for every policy; T produced 37 strict numerical approximations,
and all 37 were independently disproved. The 48 dyadic-coefficient cases
account for all 40 T proofs.

Among returned covered expressions, median training / interpolation / outside
MSE was A `2.28e-33 / 4.23e-33 / 5.38e-32` (67 returns), T
`2.26e-33 / 3.27e-33 / 1.89e-32` (77 returns), and R
`1.54e-33 / 1.02e-33 / 2.55e-33` (12 returns). B returned no model on the
covered panel. These tiny errors do not establish identity; the witness
checker disproved 37 of T's 77 covered outputs.

Across all 128 cases, the proof / strict-hit counts were B 9/16, A 41/83,
T 49/93, and R 16/27. The nine B proofs and all 16 B strict hits were in the
supported guardrails. No T candidate was returned on any of the 16
out-of-grammar negative controls; no invalid assessment prediction was found.

| Covered family (16 each) | B proof / strict | A proof / strict | T proof / strict | R proof / strict |
|---|---:|---:|---:|---:|
| triple exponential composition | 0 / 0 | 5 / 8 | 5 / 7 | 0 / 0 |
| sine times cosine | 0 / 0 | 4 / 9 | 8 / 16 | 2 / 2 |
| sine of mixed argument | 0 / 0 | 8 / 16 | 8 / 16 | 2 / 4 |
| cosine contrast | 0 / 0 | 6 / 14 | 7 / 15 | 3 / 4 |
| nonlinear product | 0 / 0 | 2 / 5 | 4 / 7 | 0 / 0 |
| exponential of square plus variable | 0 / 0 | 7 / 15 | 8 / 16 | 0 / 0 |

For exact identity, T versus B was 40 wins, 0 losses, 56 ties (two-sided exact
p `1.82e-12`, Holm `5.46e-12`); T versus A was 8/0/88 (p and Holm `0.0078125`);
T versus R was 34/1/61 (p `2.10e-9`, Holm `4.19e-9`). T had no net identity
loss against A in any covered family. These are paired host-replay results on
the fixed panel and do not provide new population-level evidence.

## x86-64 comparison and numerical portability

The training and all four assessment split hashes match for every case. The
128 fitted/selected expression decisions and the 112 executed alternative-arm
shortlists, selected slots, fit starts, fitted expression strings,
reconstructed expression strings, winners, and returned expressions match the
x86-64 archive. Identity classifications and interval witness records are
unchanged; `witnesses.json` is byte-identical. All saved per-case proof,
strict-hit, invalidity, structure, return, and complexity outcomes are the
same. The independent scorer's saved MSE records also match exactly across
hosts.

Raw intermediate affine/tangent/fit residual values differ at low binary64
bits for many cases, and timing values differ as expected. The comparison
utility therefore reports raw non-timing-field differences for 112 cases;
inspection shows these are numerical diagnostic fields, not changes to the
shortlist or selected model. Two B calls have a small work-count difference:
case `129700011` used 1,191 loss attempts on x86-64 and 1,189 on ARM64; case
`129700415` used 885 and 881. Both retained the same `residual` status and
returned no model. No other candidate, slot, winner, proof, or assessment
changed.

The full numerical cross-check evaluated 172 physical returned expressions
across 688 split scores and found zero differences (largest difference 0).
This includes training, interpolation, outside-domain, and boundary values.
It is independent score validation on the same saved panel, not evidence of
bitwise equality for arbitrary inputs.

The prescribed identity checker gives R 7 covered proofs. The supplementary
SymPy check, run here with SymPy 1.12 (the original report used 1.14), again
expands one extra R identity: case `129700006`, using
`exp(a) * exp(b) = exp(a+b)`. Thus the supplementary count is 8 for R; the
frozen primary canonicalizer and its acceptance table remain unchanged.

## The 15 compatible capped fitting failures

The retained ARM64 traces reproduce the 19 T refusals on covered cases. Four
had no compatible shape in the eight scheduled fit slots (`129700000`,
`129700007`, `129700011`, `129700300`). The other 15 had one compatible start
and that start consumed the full 128-loss-attempt allowance:

- Six `triple_exp` cases: `129700001`, `129700002`, `129700005`,
  `129700012`, `129700013`, `129700015`.
- Nine `nonlinear_product` cases: `129700403`, `129700404`, `129700405`,
  `129700408`, `129700409`, `129700410`, `129700411`, `129700413`,
  `129700414`.

Their best retained relative training residuals span approximately
`4.42e-9` to `1.24e-4`. The evidence establishes exhaustion, not that extra
iterations would succeed. The fitting budget was not increased and the
algorithm was not changed.

For the 96 covered cases, policy CPU (including the shared B call) was:

| Policy | x86-64 CPU seconds | ARM64 CPU seconds |
|---|---:|---:|
| B | 23.935 | 42.971 |
| A | 35.674 | 58.480 |
| T | 37.604 | 61.008 |
| R | 37.944 | 61.403 |

T used 1.043 times A's ARM64 CPU and 0.994 times R's. For all 128 cases,
including guardrails and negative controls, x86-64 to ARM64 policy CPU was B
30.264 to 55.039, A 44.503 to 73.836, T 46.951 to 77.288, and R 47.002 to
77.171 seconds. The portability run passed the frozen 1.20x cost criterion
on the covered panel, while ARM64 took more process CPU overall.

## Scope and interpretation

The portable panel substituted the published binary64 target labels while
reconstructing coordinates from the deterministic fixture generator; hashes
were verified for all 128 training and assessment bindings. Fit subprocesses
received training rows only. Assessment processes ran only after all fit
records were closed. Target/family knowledge did not enter candidate
selection.

The grammar and screen are intentionally narrow: three input variables,
quadratic atoms, sine/cosine/exponential transformations, selected inner or
outer compositions, and at most one side feature plus intercept. The tangent
projection is a training-only ranking heuristic; derivative columns are never
materialized into returned expressions. Starts are admitted by the ordinary
training objective and coefficient reconstruction. Random R uses the same
affine-screened shortlists and limits as A and T. These results qualify this
specific synthetic panel and implementation across ARM64 and x86-64; they do
not establish performance on unseen formula families or noisy data, nor do
they justify production integration.
