# Synthetic rational pipeline qualification

## Scope and provenance

This is synthetic engineering qualification only. No target benchmark or production default was changed. The temporary trace instrumentation was applied only to a disposable copy of tracked `genetik/` headers.

The current replay started from freshly fetched `origin/main` at `d70ae0c04dca6fe7506cc2b01b8b574ba745c87f`, the merge commit for evidence PR #85. The engineering branch incorporates that main tip. The new output directory was created empty and selected by the caller; fixtures were created before any program read the CSVs. The checked-in recipe copies tracked headers, applies the saved patch, builds, creates fixtures, runs the focused executable checks, then runs the outer bounded package.

The new synthetic controls are deliberately distinct from #85's rational targets:

- A: `(0.7 + 1.1*x) / (1.6 + 0.3*x)`
- B: `(1.3 - 0.6*x) / (1.4 + 0.5*x*x)`

The earlier four staged qualification cases in the first #86 version reused the #85 equations `(1+2*x)/(2+x)` and `(1+2*x)/(2+x*x)` with a different grid and seed. Those first receipts and package outputs are preserved. The present replay uses the equations above and a fresh output directory.

## Trace transparency

A fixed-work ordinary search (seed 121, population 12, 48 candidate evaluations) was run with `GENETIK_TRACE_SEARCH` absent and enabled. The off process emitted zero `TRACE_` records to stderr. The on process emitted 144 trace records, including five invalid-fitness records, then published the next population and returned a winner. Both processes exited successfully.

| Result | Trace off | Trace on |
|---|---:|---:|
| Returned equation | `(x0 - (-0.3889328364204504))` | same |
| Training MSE | 0.061515747711857971 | same |
| Candidate evaluations | 48 | 48 |
| Training loss attempts | 225 | 225 |
| Fitting loss attempts | 225 | 225 |
| LM objective evaluations | 209 | 209 |
| LM Jacobian evaluations | 110 | 110 |
| LM arithmetic | 18548 | 18548 |
| Stop reason | `evaluation_budget` | same |
| Process status | completed (exit 0) | completed (exit 0) |
| Trace records on stderr | 0 | 144 (5 invalid-fitness records) |

Thus trace output is off when the variable is absent, invalid fitness is reported without terminating search, and tracing did not change the winner, score, or search-work counters.

## Live trace capture boundaries

The runner's live Popen/selector collector was exercised with deterministic stderr payloads and a 512-byte cap:

| Emitted | Observed | Retained | Complete | Byte-for-byte |
|---:|---:|---:|:---:|:---:|
| 500 | 500 | 500 | yes | yes |
| 512 | 512 | 512 | yes | yes |
| 513 | 513 | 512 | no; explicit `TRACE_CAPTURE_TRUNCATED` marker | no, as expected |

The existing winner-survives-truncation check also completed: the search returned its equation while reporting 18,022 trace bytes observed, 512 retained, and incomplete coverage.

## Rational-control export

The real rational-control executable ran on both synthetic training CSVs. It exports the complete `Model::expression` exactly once; the denominator remains an auxiliary diagnostic field. For A, exported-equation predictions matched the public model and recomputed training MSE was `1.48e-33`. For B, predictions matched and recomputed MSE was `1.71e-33`. The former double-division expression `(expression)/(denominatorExpression)` fails the MSE comparison on these nonconstant-denominator controls.

## Bounded campaign stages and package verification

On the fresh fixtures, both `ordinary_lm` and `rational_control` ran through the real bounded package runner, verifier, scorer, and aggregator. Four candidates were emitted, all four verified and scored, and the aggregate reported complete.

The disposable outer package was frozen, executed, and checked by `scripts/research_execution.py` `verify-program`. Final status: `valid`. Protocol SHA256: `16738eec1cae721ae81a4e3e68dba51e6d9a4cc49711a650da4b03767262db5e`. One invocation charged 8.803041 CPU seconds and 3.8715151110081933 wall seconds including supervisor allowance; it completed without timeout, CPU, memory, or output limit. Output directory used for this replay: `/tmp/genetik-synthetic-rational-replay-final-coLNYo`.

The independent package verification applies to this new synthetic package. The historical #85 freeze-time assessor source SHA256 remains `879045e611ad532cda29f8ba56177c96f79c129680a0680370d859551066b6da`; those exact bytes remain unavailable in the retained worktree and Git objects, so the historical package still cannot be reverified against its pinned assessor bytes. This synthetic replay does not alter or replace the closed #85 package, ledger, or receipts.

## Recommendation

The observed engineering defect was trace handling: invalid-fitness formatting could abort a run, and bounded live capture did not preserve all bytes at or below its cap. The qualified changes address those failures and fix rational-control serialization. Keep production defaults unchanged. No target search is authorized by this qualification.
# Focused stage qualification correction

The stage check now derives the expected matrix independently of the input
manifest: ordinary_lm and rational_control on each of synthetic tasks A and B.
Candidate, verification, and score outputs must each contain exactly one row
for every pair. Stub, missing, duplicate, and unexpected rows are rejected.

Ordinary rows must report a completed real process, all 48 configured
candidate evaluations, and captured search trace bytes. Rational-control rows
retain the public model predictions, which are checked against independent
evaluation of the exported quotient on the training inputs. Recovery quality
is not part of the ordinary-search acceptance rule.

The genuine four-row staged run passed. Replacing A/ordinary_lm with
preflight_stub failed because the expected pair was absent and an unexpected
stub pair appeared. Replacing A/rational_control with preflight_stub failed
for the same pair-set reason.

Replay from a newly created empty output directory completed the real search
and rational-control stage commands, verifier, scorer, aggregator, and final
bounded package verification. The verifier returned `valid` with protocol
SHA256 `00821be10ab976c7190504cd816c6690e6aa359567187463b2d8f7df94426854`.
The synthetic off/on trace, byte-boundary, truncation-survival, and exporter
regressions also passed. This correction ran synthetic inputs only; it did not
run target searches or modify the earlier #85 package or ledger.
