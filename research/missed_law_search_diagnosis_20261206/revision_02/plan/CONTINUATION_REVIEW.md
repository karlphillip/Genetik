# Continuation admission review

## Proposed research continuation

Retain the original #109 plan and run exactly the six target slots in its frozen order: I.13.12 followed by I.12.11, with seeds 202612061, 202612062, and 202612063 for each task. Preserve the existing one-core configuration, splits, capture and assessment rules, and 120-second startup-inclusive limit. No additional target search is requested by this document.

The synthetic adapter and complete runner/verifier/scorer/aggregator path passed in `../outputs/synthetic-qualification-02/`. The prior failed package and its accounting remain immutable.

## Historical ledger identity and charge

- Program ID: `missed-law-search-diagnosis-20261206-v1`
- Frozen predecessor protocol SHA256: `91d653d29f70fb38e276f5d2ba247d10bc2b459083b4d7d399131644d764eb59`
- Ledger head after the failed call: `af96ca87081e5831c054eb24c8788d2eb441d1ac912331cb806b6fab5f65bbc1`
- Reservations/completions: 1 / 1; pending: none
- Outcome: `preflight-runner`, `nonzero_exit`
- Preserved charge: 3.270748 CPU-seconds and 3.457821400021203 wall-seconds
- Qualification remains `preflight_pending`

The protocol source and exact failed receipt remain under the parent revision's `plan/` and `outputs/qualification/failed-admission/` paths.

## Current supported-gate finding

The existing `successor-program` implementation requires a ledger event prefix containing only `created`, with zero reserved invocations and zero CPU/wall charges (`scripts/research_execution.py`, `_ensure_unstarted_ledger`). The predecessor ledger has a completed charged invocation, so append-only software succession cannot admit a replacement protocol.

The existing `continuation_plan` implementation imports historical activity only for the repository's finite-domain continuation contract. It requires a fixed 49-invocation allowance, 333 CPU-seconds, 426 wall-seconds, four named coordinator phases, and its own authorization/history schema (`scripts/research_execution.py`, `validate_bounded_program_continuation`). Those fixed terms do not encode this campaign's six 120-second target slots and requested adapter qualification, verifier, scorer, and aggregator sequence.

Starting a new bounded-program ID would establish a separate lifetime ledger without importing the predecessor's charge. That would not preserve the requested cumulative accounting. This review package therefore does not freeze a new ID, edit the old ledger, or launch a target slot.

## Gate decision needed

Before target execution, repository policy needs a reviewed, supported way to create a successor bounded-program ledger from the exact predecessor head while importing its known charge and preserving unknowns. The amended protocol must bind the successful synthetic qualification from this revision, the six target slots, all assessment stages, exact source/runtime hashes, and an explicit cumulative budget. Until that mechanism is implemented and admitted, the target authorization remains conditional and unused.
