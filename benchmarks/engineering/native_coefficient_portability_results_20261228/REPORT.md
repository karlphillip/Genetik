# ARM64 portability qualification: native coefficient reconstruction

## Decision

The frozen ARM64 portability qualification passed its same-host contract:
the native C++ implementation matched the Python U reference on the same
training data for all 240 scheduled cases, including all 554 native/reference
trials and all assessments. The fixed acceptance gates also passed. This is
portability evidence for the prototype, not another independent statistical
confirmation and not evidence for arbitrary equation discovery.

The public API proposal is **not ready to integrate as a generally
resource-bounded public API**. A separate read-only review found that the
prototype's scratch counter is not a total-memory bound, its evaluation
counter is not a total-work bound, and `maxProposals > 8` can throw from the
fixed result array. These are straightforward to scope and test, but must be
resolved or represented honestly in a production contract. No production
source was changed in this investigation.

## Pinned inputs and qualification

- Prototype: `bda31ad0357468ffa5529dd1e2f1eff5be47a441`
- Frozen pre-outcome parent: `54c704f1097e51c169a3abf3c61776d7139f07db`
- Production reference: `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`
- Schedule: IDs `116000000` through `116000239`, each executed once
- Host/toolchain: ARM64 Linux, GCC 13.3.0, Python 3.12.3, glibc 2.39
- Flags: C++20, `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math`

Both published checksum manifests passed. The published offline audit
reproduced byte-for-byte. The strict Release build and linked contracts
passed. All 24 Python tests passed. ASan/UBSan and TSan contract runs passed;
ASan ran with leak detection disabled, so this is not a LeakSanitizer result.

The separate archived x86-64 native regression exited 1 as expected for an
exact cross-host score comparison: 590/590 trial counts and 206 returned
incumbents matched, but 203 IDs had last-bit `l2` and/or relative-residual
differences; 81 IDs also differed in selected score. There were zero
assessment mismatches. The comparison is preserved at
[`archived-x86-native-check.json`](evidence/archived-x86-native-check.json)
with exit code 1. This failed exact cross-host score comparison did not stop
the new disjoint schedule; same-host comparison remains exact.

## ARM64 scheduled result

The schedule returned 204 fitted incumbents and 36 upstream residual
refusals. It had 554 native trials. All 554 native trials matched the Python
U policy in order, typed expression, literal bits, source, radius, verdict,
L2, MSE and relative residual. All selected expressions, scores, fallback
decisions and assessment outputs matched; assessment mismatches were zero.
The second verification replayed scoring from the frozen fit receipts and
passed. No fit was retried or replaced.

The primary identity result is 128/144 for U/N, with 0/144 for A, 87/144 for
R and 42/144 for D. U/N had 128 wins, 0 losses and 16 ties against A; 41/0/103
against R; and 86/0/58 against D. The two-sided exact paired McNemar p-values
after Holm correction were respectively `1.7632415262334313e-38`,
`9.094947017729282e-13`, and `5.169878828456423e-26`. Those inferential
results belong to the frozen x86-64 study; ARM64 repeats the same panel and
does not add independent observations.

Across all 240 cases U/N proved 131 restricted real-function identities.
It retained every proved identity from A, R and D, added no sampled or
boundary-invalid output versus A, lost no A hit at either the per-split
`1e-12` or `1e-24` MSE threshold, and introduced no increase in outside-box
MSE. The identity checker’s result is restricted canonical identity or a
disjoint interval counterexample; low MSE is not treated as proof. Exact
identity and binary64 bit agreement remain distinct.

The corrected near-grid subset produced 37 returned fits. All 37 contained
the corresponding unperturbed proposal, one passed the residual threshold,
and none selected that wrong-law proposal. The 11 remaining cases were
legitimate upstream refusals. This matches the frozen gate (at least 32
returns/proposals and zero wrong selections).

### Cross-platform differences versus the published x86-64 archive

The `compare_hosts.py` result is preserved in
[`arm64-vs-x86.json`](evidence/arm64-vs-x86.json). Training hashes, targets,
fit status, proposal order, proposal trees, admission verdicts, selected U/N
expressions, identity classifications, assessment predictions/errors and
bit counts were unchanged. Both whole-panel decisions were `pass`.

Differences were confined to floating-point scores and three upstream fit
work counters, plus one tiny upstream fit literal:

| Compared field | Changed IDs |
|---|---:|
| R trial score tuples | 165 |
| D trial score tuples | 151 |
| U trial score tuples | 176 |
| N trial score tuples | 176 |
| A returned text/tree, D returned text/tree, and fit tree | 1 each, ID `116000086` |
| Upstream fit work counters | 3 (`116000098`, `116000215`, `116000231`) |

At `116000086`, the fitted intercept differed only in its last digits:
`-4.1248887521262555e-15` (x86-64) versus
`-4.124780331909007e-15` (ARM64). The full fit work counts at the three
refusal IDs are retained in the raw archives. This is an upstream native
fit portability difference, not a reconstruction-policy disagreement: R,
U and N still selected the same reconstructed tree on both hosts. Maximum
absolute score deltas were at most `1.04e-24` for L2 and `1.04e-25` for
relative residual; observed relative score deltas were about `1.5e-15` or
less. No selection, proof, or held-out result changed.

## Resource and runtime accounting

| Stage | Process CPU | Child CPU | Total process-tree CPU | Elapsed |
|---|---:|---:|---:|---:|
| Train | 6.771 s | 73.865 s | 80.636 s | 80.982 s |
| Score | 9.169 s | 12.532 s | 21.701 s | 21.120 s |
| Verify | 9.177 s | 12.525 s | 21.702 s | 21.110 s |
| **Total** | **25.117 s** | **98.922 s** | **124.040 s** | **123.213 s** |

Maximum fit-child CPU was `0.559027 s` against the frozen six-second limit.
Combined-policy standalone overhead was 5.82% versus A; native N overhead
was 1.06%, both below the 15% gate. Reported native row/probe/loss-row
evaluation count peaked at 1,638. `scratchBytes` peaked at 1,784 bytes.
That last figure is a named scratch estimate only, not RSS or a hard total
allocation bound. Peak RSS was not measured. The full train/score/verify
sequence stayed far below the authorized 1,200 process-tree CPU-second and
1,800 elapsed-second limits. Compilation, tests and audits were performed
as separate engineering work and were not charged as scheduled fit work.

## Independent source review and API limitations

A fresh read-only review found the frozen policy’s R-then-D ordering,
strict-less winner replacement, typed reparse check, and study-case
determinism sound. It identified these production-hardening items:

1. `Config::maxProposals` is not checked against the fixed eight-element
   `Result::trials` array. A caller value above eight can reach
   `out.trials.at(index)` and throw `std::out_of_range`.
2. `maxScratchBytes` counts the fixed scratch object and two logical postfix
   payloads only. It excludes the node copy, candidate vector capacity,
   parse/serialize and `Expression` allocations, retained trial expressions,
   evaluator/fitness storage and allocator overhead. It is not a total-memory
   ceiling. The report and source currently disclose this, but a public API
   must not imply a stronger guarantee.
3. `maxEvaluations` charges prediction rows, probes, and rows in
   `RegressionProblem::measure()`. It excludes the input-range scan, proposal
   generation, comparison, expression construction and parsing. It is an
   evaluation cap, not a total mathematical-work cap.
4. Cancellation is checked between explicit evaluations and before/after a
   bounded `measure()` pass, not inside that pass. Up to 4,096 rows may finish
   before cancellation is observed; those rows are counted after return.
5. Config synchronously borrows the grammar and optional cancellation
   context. This is safe for the call but must be explicit in API docs.
6. Zero-offset cleanup preserves real-function values, not necessarily every
   binary64 signed-zero behavior. The API must clearly distinguish those
   semantics; finite observations and corners also do not prove global domain
   safety.

These points are not hidden by the passing benchmark. The current component
is appropriate as an opt-in experimental postprocessor but needs capacity
validation, explicit accounting contracts, stronger refusal/cancellation
tests, and either a real total-memory mechanism or removal of a total-memory
claim before production integration.

## Minimal API proposal

Use a separate header-only C++20 facility, initially not wired into
`symbolicRegression()` and never enabled by default:

```cpp
CoefficientReconstructionResult reconstructCoefficients(
    const RegressionProblem& training,
    const Expression& incumbent,
    const CoefficientReconstructionConfig& config);
```

Mathematical contract: for an explicitly supported exact unweighted MSE
problem and operator grammar, generate a fixed ordered set of rational and/or
decimal coefficient-snapped candidates from the immutable incumbent. Reparse
and validate each against grammar and expression limits, require finite
training/probe evaluations, relative training L2 residual at or below the
configured threshold, and strictly lower training L2 than the incumbent.
Choose the first candidate attaining the strict minimum in the documented
source/radius order. Never use held-out rows. Return the incumbent unchanged
on refusal, unsupported input, exhaustion, or cancellation. State explicitly
that approved algebraic zero-offset cleanup may alter signed-zero behavior
under binary64 even where the real function is unchanged.

Resource contract: expose validated fixed caps for supported variables,
rows, nodes/depth, candidate count and prediction evaluations; reject
`maxCandidates` above result capacity before any work. For a real hard byte
ceiling, all owned temporary/result allocations must use a budgeted allocator
or a checked fixed-capacity representation. Otherwise name the counter
`estimatedScratchBytes` and make no total-memory guarantee. Make evaluation
and total-operation budgets separate and checked, with work charged before
each operation. Cancellation checkpoints should be documented and tested
around each bounded pass.

Integration points: follow the existing standalone `fitQuadraticPolynomial`
header conventions, accept the public regression problem and `Expression`,
reuse `RegressionProblem::measure`, grammar validation and existing
`ExecutionContext` cancellation contract, and return owned trials plus
explicit work/refusal metadata. Keep it separate from constant fitting and
automatic evolutionary fallback until a later experiment demonstrates safe
integration.

Recommended regressions: R/D/U order and exact ties; candidate-cap values
0, 8, and 9; exhausted evaluation and total-operation budgets; cancellation
before and during native loss measurement with partial accounting; exact
grammar/limits and unsupported subclasses/objectives; constants at bounds;
invalid domains and finite-probe limitations; signed `+0`/`-0`; zero and
subnormal targets with zero residual threshold; nonfinite/overflow scores;
strict improvement and incumbent expression/fitness pairing; deterministic
repeat and concurrent independent calls; standalone header, multi-TU, and
installed-consumer builds.

## Evidence and reproduction

The sanitized full ARM64 archive is
[`arm64-records.json.gz`](evidence/arm64-records.json.gz). It contains no
local filesystem paths. Audit output, cross-host field comparison, archived
x86 native comparison, environment and stage timings are in `evidence/`.
The frozen source/protocol and generator remain at the prototype commit.
Reproduce the qualification from that commit with the command sequence in
[`REPRODUCE.md`](REPRODUCE.md).
