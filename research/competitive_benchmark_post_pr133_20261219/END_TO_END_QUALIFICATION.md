# Synthetic adapter integration qualification

This is engineering qualification on synthetic data only. It is not a competitive result and does not qualify execution under the frozen per-run reservations.

## Pipeline and adapter checks

The production runner, independent verifier, scorer, and aggregator processed all 255 deterministic synthetic preflight bindings. The training and synthetic assessment datasets were distinct, and all 255 independently recomputed scores exactly matched their fixtures. A separate miniature ran real searches through the production adapters for Genetik A/B/C, PySR, and PyOperon under historical (1 variable), recent (2 variables), and Feynman (5 variables) input schemas. All 15 exports passed independent verification and scoring. Three known-equation controls produced exact assessment predictions.

| Schema | A | B | C | PySR | PyOperon |
|---|---|---|---|---|---|
| Historical, 1 variable | pass | pass | pass (2 constructed) | pass | pass |
| Recent, 2 variables | pass | pass | explicit resource-limit fallback | pass | pass |
| Feynman, 5 variables | pass | pass | explicit resource-limit fallback | pass | pass |

C's resource-limit fallback is a documented outcome, not a successful construction. The dispatcher preflight now uses the same validator and accepts only either a successful nonempty construction or the explicit zero-result fallback.

## Frozen-reservation test failed

The actual PySR and PyOperon adapters were tested with the frozen 52-second search and 55-second process deadline. Both were terminated without candidate exports. With an expanded 160-second wrapper, the same synthetic adapters completed, but PySR used 104.7–108.9 CPU seconds and 150.6–157.7 elapsed seconds; PyOperon used 44.9–45.6 CPU seconds and 63.8–64.1 elapsed seconds. The broader wrapper run is diagnostic only and does not qualify the existing protocol.

The current plan reserves 56 CPU seconds per search. Scaling the observed PySR CPU cost across its 53 scheduled searches adds approximately 2.6–2.8k CPU seconds to the plan, taking it beyond the authorized 18,000 CPU-second ceiling. No framework parameters, workload definitions, or resource ceilings were changed to work around this result.

## Preservation and status

The exact persistent snapshot of the active successor matches the live `/tmp/dry-recovery-check` package. The live package and canonical ledger were not modified. The ledger remains preflight-pending, with 9 lifetime reservations, 29.462596 CPU seconds, and 31.128899 elapsed seconds charged. No overall monotonic deadline is recorded; per-run deadlines still apply.

A durable destination helper now requires an explicit absolute `GENETIK_RESEARCH_DATA_ROOT` ending in the `Genetik-data/research-runs` tree and places future frozen packages below that root. This verifies a path convention, not the physical durability of a mount.

Engineering records and commands are retained locally under `Genetik-data/research-runs/competitive-benchmark-post-pr133-20261219/engineering-qualification-*`. Do not use these synthetic measurements as competitive evidence or tune the scientific search settings from them.
