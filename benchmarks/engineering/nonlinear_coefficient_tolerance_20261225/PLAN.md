# Frozen nonlinear coefficient tolerance replay plan

Frozen before any new tolerance-arm outcome was collected. This is a fixed-primary, post hoc engineering replay of the exact 79 observed primary cases; it does not change the prior inconclusive acceptance decision.

## Inputs and bindings

- Main / unchanged production source: `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Frozen replay implementation: `investigation/nonlinear-full-pool-results-20261224` at `518dbb1853c9598e67c26af2b73f223f7b995955`.
- This diagnosis/probe source: `investigation/nonlinear-coefficient-diagnosis-20261225` at `03b91f41fd88319efba2c16632713a75d593f75e`.
- Fresh input archive SHA-256: `4832471acb3ca66f155b90ec1ad765a4126b12244635bcd1640fc7de464d9cfb`.
- Continuation input archive SHA-256: `ecf4e3491de540712295c951fac9df4ea9cf5c636f7352baeaa3ea82fae50355`.
- Refit source, targets, sample rows, topology pairs, scales, solver, objective limits and fitting cap come only from the retained archives and pinned probe. No data are regenerated. 2026129401 is excluded and never run.
- Scheduled/observed distinction: 79 observed primary cases, 20 unique slot ranks per case, 8 eligible generation/rank pair records per case; missing scheduled 9401 remains absent and is not imputed.

## Arms

One `fixed-primary` call per arm and ID, 316 maximum calls. Each driver invocation gets a fresh working directory and exactly one archived full-pool pair-slot file, one-ID seed file, matching one-ID positive cap file, and fixed-primary mode. The CPU cap is the archived full-pool allowance (the fixed arm remains work bounded); archived shared costs remain separately recorded.

| Arm | gradient tolerance | step tolerance |
|---|---:|---:|
| base | `1e-10` | `1e-12` |
| gradient | `1e-14` | `1e-12` |
| step | `1e-10` | `1e-15` |
| both | `1e-14` | `1e-15` |

Use `stage_probes.py` without modification. Keep both archived starts, ordering, masks, scales, Householder solver, 128 loss attempts per fit, training rows and training-only selected winner unchanged. No retries, extra starts, case filtering, outcome replacement, or tuning.

For IDs in ascending numeric order, rotate arm execution order left by `case_index mod 4` from `[base, gradient, step, both]`. Runs are serial. Record wrapper child process CPU and elapsed times for all calls; fixed budget outputs are not represented as an end-to-end equal-CPU comparison.

## Scoring and diagnostics

Keep selected native expressions. Retain every per-start record, stop, expression, attempts/Jacobians/linear solves, and winning row. Independently rescore selected expressions with the pinned unchanged scorer on train, interpolation and 256 conditioned wider rows. Validate archived baseline winners against the archived full fixed SdivScale result and corresponding starts before making comparisons.

Primary endpoint: all-three-split worst MSE `<= 1e-24`, both versus base, paired over the 79 observed cases. Also report all-three-split thresholds `1e-12`, `1e-18`, `1e-24`, `1e-28`, family-specific and pooled distributions, missing/invalid counts, paired worst-split MSE deltas, and every loss of a previous hit. Run the exact pinned interval checker, both pinned wrong-law controls, pinned parameter recognizer, and domain checks at origin, both signed zeros, and center/box faces. Preserve unsupported classifications. Template fit, low training score, or unresolved interval witness is not equation identity.

## Decision rule

A separate fresh engineering check is allowed only if both vs base: (1) adds at least 10 net all-three-split `1e-24` hits across 79; (2) loses zero existing `1e-12` hits; (3) adds zero invalid sampled/boundary predictions; (4) retains/improves median worst-split MSE per family; and (5) aggregate baseline refit CPU ratio is `<=1.5`. Other arms are exploratory regardless of outcome. Failing any gate stops this study. These post-hoc triage gates cannot revise previous study acceptance or establish production readiness.

## Resource and reproducibility

Maximum new numerical allowance: 180 process-CPU seconds and 360 elapsed seconds, inclusive of verification, replay calls, scoring, witnesses and analysis; compilation is separate. Stop with margin, preserve partial records and do not retry failed calls. Archive extraction accepts regular files only and rejects links, traversal, duplicates and unexpected identities. Existing evidence and prior charges stay untouched.
