# Frozen replay plan

This plan was committed before the five-arm comparison. It is an offline replay of the 72 existing datasets and archived proposal traces, not a new evolutionary search.

## Inputs and eligibility

- Gradient confirmation branch: `investigation/nonlinear-gradient-confirmation-results-20261225`, `5dee970c27ec0b82751a8c4c743ec1e52aca0c78`.
- Full-pool implementation source: `investigation/nonlinear-full-pool-continuation-results-20261224`, `518dbb1853c9598e67c26af2b73f223f7b995955`.
- Tolerance replay inputs: `investigation/nonlinear-coefficient-tolerance-results-20261225`, `eacb10ba445b04a2463d6d200517d5722959c8cb`.
- Assignment and staged variants: `investigation/nonlinear-domain-selection-20261225`, `c39c6ef3c55e4dac373b4edcd33fbf45e5fef691`.
- Production headers are from `origin/main` at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Input schedule is the exact 72-row `schedule.tsv` from the gradient confirmation archive. The source trace files and target inputs are not changed.

The exact archived audit is replayed once before the comparison. The run is invalid if the audit, source hashes, schedule, baseline A pair slots, fit starts or non-timing outputs drift. All candidate choice uses the screener's training MSE. Boundary probes, assessment values, family recognition, target coefficients and identity witnesses are downstream diagnostics only.

## Arms

Each of the 72 datasets is processed serially in the following five arms:

- A: archived full-pool pair screen, SdivScale gradient refit at gradient tolerance `1e-14`.
- D: same pair screen as A, training-only zero-coordinate validity guard before ranking and after each fit.
- T: D with a second-fit diversity key over both argument trees and variable indices (constants omitted from that key).
- P: append `sin`, `cos`, and `exp` of every distinct unordered product of input columns, then apply the same guard.
- R: append the same number of independently randomized add/subtract/multiply wrapped terms, then apply the same guard.

All arms use 20 generations of 46 recorded offspring, full-pool training screening, at most eight retained pairs per generation, two SdivScale starts, 128 loss attempts per fit, gradient tolerance `1e-14`, original step tolerance and the pinned expression/fitting limits. A/D/T share one A screen. P and R each get their own screen. Their shared work is charged to each corresponding arm for per-arm cost, and once for actual total execution.

Screen order cycles over all six A/P/R permutations by schedule index modulo six. A/D/T fit order cycles over all six permutations by floor(schedule index / 6) modulo six. P then R follow. All subprocesses are serial with strict FP and per-process CPU/wall watchdogs.

## Frozen outcomes

Primary hit: training, interpolation and wide-domain MSE each `<= 1e-24`, plus every configured boundary probe valid. Also report raw and boundary-qualified all-three `1e-12` hits. Pairwise outcomes are wins/losses/ties for D/A, T/D, P/D, R/D and P/R, separately for both families and pooled. Distinguish invalid-domain candidates, no candidate, and valid but inaccurate output.

Exploratory P feasibility criteria (not a post-hoc production acceptance rule): A must reproduce; all 72 screen/refit pairs complete inside resource limits; P preserves all 60 A boundary-qualified `1e-12` hits; P produces valid winners for the four A boundary-invalid cases without introducing new invalid outputs; P gains at least four net primary hits over A and has more net primary hits than D and R. D/T results remain reported if P fails. No combined arms or post-confirmation tuning.

## Resource ceilings and accounting

Numerical replay, validation, scoring and witness work: at most 720 process CPU seconds and 1,200 elapsed seconds. Keep 20 seconds of reserve before starting each child. Screen child CPU limit 12 seconds / wall 35 seconds; fit child CPU limit 8 seconds / wall 24 seconds. Stop if a command fails or remaining budget cannot safely complete the frozen schedule. Count the initial archived audit and every failed/rejected post-processing attempt. Compilation and source preparation are separate. Report the archived trace CPU plus each arm's complete screen and fit CPU; charge shared A-screen and trace work to A/D/T individually, while count actual execution only once.

## Analysis constraints

Reuse original native `--score`, boundary probe and interval-witness mechanisms on frozen returned expressions. Preserve original witness records and replay them on the wider assessment boxes. Score the original shifted log/radical control and separately score the specified unshifted `a*x0+b*x1+c` control. Neither is used in winner selection. Mathematical identity claims require a proof or interval counterexample; sampled numerical fit is not identity. Retain all invalid, failed, unresolved and non-winning fit records.
