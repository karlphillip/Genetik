# Native reconstruction recovered 128 of 144 primary identities

The frozen x86-64 study passed. On every primary case where
`fitNonlinearPair()` supplied an expression, training-only reconstruction
recovered a proved real-function identity. The other 16 cases ended at the
upstream residual gate. The experiment supports further review of a separate
opt-in postprocessor. It does not evaluate arbitrary symbolic regression.

[Protocol](PROTOCOL.md) · [Prototype](CoefficientReconstruction.hpp) ·
[Build and replay](README.md) · [ARM64 assignment](JETSON_TASK.md) ·
[Full scorecard](evidence/summary.json) · [Raw records](evidence/records.json.gz)

## What was tested

The [pre-outcome commit](https://github.com/karlphillip/Genetik/commit/54c704f1097e51c169a3abf3c61776d7139f07db)
froze the source, schedule, thresholds and reference implementation. The
Genetik production revision is `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`.
All changes are confined to this benchmark directory. The study reused the
six known family shapes and drew new coefficients and inputs. It did not
test unseen operator families, noisy measurements or competitors.

The scheduled IDs were 116000000–116000239, each run once. Each of six
families had eight datasets per coefficient regime. The first three
regimes were primary. Each ID shared one live fit across all five arms.
There were 204 fitted incumbents and 36 legitimate residual refusals.
All 240 IDs count. Zero fits were retried, replaced or omitted.

A retains the original fit. R tries small-denominator rationals. D tries
hundredths. The reference controller U independently generates R and D
from A in that order. N implements the same policy in a standalone C++20
header using Genetik expression nodes. Each trial is checked against the
grammar, expression limits, finite training values, boundary probes and a
relative L2 threshold of 1e-12. Strictly lower training L2 wins. Earlier
candidates win ties. Only the scorer receives the target law and held-out
observations after training decisions are frozen.

## Identity outcomes

Each cell below counts proofs under the restricted grammar. The denominator
includes fit refusals. The five regime rows partition the entire schedule.

| Regime | IDs | Returned | A | R | D | U | N |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dyadic | 48 | 42 | 0 | 42 | 0 | 42 | 42 |
| Simple fraction | 48 | 44 | 0 | 44 | 0 | 44 | 44 |
| Hundredths | 48 | 42 | 0 | 1 | 42 | 42 | 42 |
| Continuous | 48 | 39 | 0 | 0 | 0 | 0 | 0 |
| Near grid | 48 | 37 | 0 | 3 | 0 | 3 | 3 |
| **Primary** | **144** | **128** | **0** | **87** | **42** | **128** | **128** |
| **Overall** | **240** | **204** | **0** | **90** | **42** | **131** | **131** |

| Frozen primary comparison | Wins | Losses | Ties | Holm-adjusted exact paired p |
|---|---:|---:|---:|---:|
| U vs A | 128 | 0 | 16 | 1.76e-38 |
| U vs R | 41 | 0 | 103 | 9.09e-13 |
| U vs D | 86 | 0 | 58 | 5.17e-26 |

The tests compare training policies on this synthetic panel. The C++ port
is a paired implementation check on the same fits. It does not provide
additional independent observations. Each comparison exceeds the preregistered
16 net wins and meets the Holm-adjusted 0.05 threshold.

Across all IDs, U and N recovered exactly the union of the R and D proof
sets, with one overlap at 116000020. The combined policy kept A on 69 fits,
chose R on 94 and chose D on 41. The primary refusals occurred on sine
product (7), nested (4), log/radical (2), cosine product (2) and exponential
sum (1). The postprocessor can only act when an incumbent exists.

| Family | Returned / 40 | Proved by N / 40 |
|---|---:|---:|
| Log/radical | 36 | 22 |
| Exponential product | 40 | 24 |
| Sine product | 25 | 17 |
| Cosine product | 36 | 24 |
| Exponential sum | 37 | 24 |
| Nested | 30 | 20 |

The independent algebraic recount recovered 113 of U's proofs using
associativity and commutativity alone. Odd symmetry of sine explained the
other 18. The count interprets each parsed binary64 literal as its exact
rational value and establishes real-function equality on the common domain.
It does not establish a unique generating model. For the other 73 returned
N outputs, disjoint interval enclosures supplied counterexamples. There
were no unresolved returned outputs. Only 64 of the 131 proved outputs
matched every training output bit. Only 45 matched every bit on all splits.

## Error and wrong-law controls

The three-split endpoint requires the MSE bound separately on 128 training,
256 interpolation and 256 outside-box observations. A had 204 hits at
1e-12 and 202 at 1e-24. N had 204 and 203 respectively. N lost no A hit
at either threshold and introduced no invalid sample, failing probe or
increase in exterior MSE. Its median expression had 15 nodes and depth 6.
All 39 returned continuous-coefficient fits reached 1e-24, yet none was
a proved identity. The exact gains depend on the coefficient distribution.

Of 48 near-grid cases, 11 upstream refusals produced no trial. The other
37 each produced the corresponding wrong unperturbed proposal. The
residual gate rejected 36. On **116000159**, the wrong candidate's relative
residual was 8.28e-13, below the threshold, but training L2 increased from
5.44e-13 to 6.28e-12. A remained selected. No wrong unperturbed proposal
won. The three near-grid identities at 116000154, 116000157 and 116000197
retained the perturbed coefficient. This control covers only the scheduled
perturbations. It cannot rule out a wrong law on unobserved inputs.

## Native fidelity and costs

Before confirmation, the [archived differential](evidence/prior_differential.json)
matched all 590 trials on 206 incumbents from the earlier 240-case panel
without refitting. On the disjoint panel, all 554 native and reference
trials agreed in order, typed expression, signed literal bits, source,
radius, verdict, L2, MSE and relative residual. Of those, 496 passed
admission and 58 failed the residual gate. All selected trees, sources,
scores and independently assessed outputs agreed, including identity
disposition and the 36 no-candidate outcomes. The second verification
reproduced the scoring files from the original records without refitting.

| Arm | Standalone process CPU, seconds | Overhead vs A |
|---|---:|---:|
| A | 25.895 | reference |
| R | 26.841 | 3.65% |
| D | 26.464 | 2.20% |
| U | 27.341 | 5.58% |
| N | 26.175 | 1.08% |

These estimates include the same 25.318 CPU seconds of upstream fit and
each arm's separately measured live controller and children. Both U and N
cleared the 15% overhead ceiling. Summing the table would charge the fit
five times. N uses one child per returned fit and the reference uses a
different process layout. These numbers cannot predict an in-process speedup.
The internal C++ clock summed to 0.023395 seconds but read zero on 193 of
204 calls. Its resolution makes per-call latency estimates unreliable.

Training, scoring and verification together took 51.217 process-tree CPU
seconds and 50.883 elapsed seconds. This covers those three stages only.
Compilation, contract tests, archived calibration, offline audits and
publication are excluded. The maximum measured fit-child CPU was 0.266231
seconds against the six-second limit. See [environment and timings](evidence/environment.json)
for binaries, flags, training hash and individual stage measurements.

The largest observed N work count was 1,638 row and probe evaluations
combined. The largest named scratch count was 1,784 bytes. The counter
covers fixed scratch and two logical postfix buffers. Parser and evaluation
allocations, retained expressions and allocator overhead are outside it.
No hard total memory or RSS ceiling was demonstrated. Cancellation is
cooperative and a native loss pass can complete before it is observed.
Finite probes alone do not ensure continuous-domain validity.

## Verification and next decision

The strict Release contract executable linked two translation units.
All 24 Python tests, focused ASan/UBSan and separate TSan contracts passed.
LeakSanitizer could not operate under process tracing on this host and
leak detection was disabled for the successful ASan/UBSan run. The checks
are local. No full installed-package or hosted CI qualification is claimed.

The [offline audit](evidence/audit.json) can be reproduced without launching
a fitter, from this directory.

```bash
set -euo pipefail
sha256sum --strict -c SHA256SUMS --quiet
sha256sum --strict -c EVIDENCE.sha256 --quiet
python3 -B audit_results.py | diff -u evidence/audit.json -
```

The [raw archive](evidence/records.json.gz) contains requests, receipts,
training decisions and costs, per-ID scored expressions and witnesses,
and the frozen ledger digest. The audit checks bindings and recounts the
results. Rebuilding the binaries and running the independent scoring
stage is a separate check.

Next, replay on ARM64 and review the public contract, especially total
memory, work on interrupted fits, grammar restrictions, cancellation,
and signed-zero handling. Keep production search and solver defaults unchanged.
No production PR was opened.
