# Frozen continuation addendum

This addendum is committed before the first resumed numerical command. It does not change the original 80-ID plan or any endpoint.

## Exact launch list

- Never retry `2026129401`. Keep both primary outcomes missing/failure in the scheduled denominator; retain its saved trace for its existing control.
- For `2026129527`, first validate exactly the two saved successful process records (`trace-2026129527`, `pairs-2026129527`), the 20-generation/46-offspring trace, both 20-row pair-work files, and both eight-slot-per-generation files. If all checks pass, launch only these four refits, once each, in the frozen alternating arm order: full `fixed`, full `cpu-primary`, top32 `fixed-primary`, top32 `cpu-primary`. Reuse the saved trace and pair files. Otherwise launch nothing for this ID and count it missing.
- For each of `2026129528` through `2026129540`, launch once in ID order: one ordinary trajectory, one dual pair screen, then full and top32 fixed and CPU-primary refits in the original odd/even arm order. No other ID or retry is permitted.
- After all attempted winners are frozen, run one independent scoring pass over the helper's candidate set plus the separately extracted ordinary evolutionary winner for each available trace. Generate and score the family-specific wrong-law control for all 80 original traces using the helper. Run the interval checker once on the frozen candidate inputs. Partial valid rows are retained; malformed/missing outputs are failures, never retried.

## Accounting and stopping

One prospective meter covers validation, every resumed child, wrapper/orchestrator CPU, scoring, controls and interval witnesses. Compilation is separately accounted. Use `CLOCK_MONOTONIC` for the 360-second elapsed ceiling and process plus waited-child CPU for the 180-second ceiling. Record every child before interpreting exit status. Stop starting work at 150 CPU seconds or 300 elapsed seconds, preserving a 30-second/60-second margin for scoring and final accounting. Also stop immediately at the hard ceilings. Child limits remain the frozen limits: trace/pair children 12 CPU seconds and 45 elapsed seconds, refit children at the frozen derived allowance and 60 elapsed seconds; each total primary arm must remain at or below 6 seconds. No unused time is converted to additional searches.

For `2026129527`, primary total is original trace CPU + that arm's sum of saved per-generation pair CPU + new refit process-tree CPU. For new IDs use the same sum from their single saved trace and pair files. Both arms include their own shared trace and screening cost; the global meter charges an actually executed trace or dual screen once. Refits are charged to the arm they execute. Preserve process-level CPU and elapsed records and report both actual process CPU and the conservative prospective meter.

The scheduled denominator remains 40 per family and 80 pooled. Missing records are never removed from the denominator or imputed as numerical invalidity. Report observed-only paired inference separately from exact worst-case completion bounds; the final fixed-work acceptance may be evaluated only if coverage is complete. For paired recovery, use two-sided exact binomial discordance on wins/losses. Provide a paired 95% interval by exact enumeration/inversion for the matched risk difference (and identify any small-sample limitation). For outside-error sensitivity, publish observed medians and the preregistered missing-as-infinity full / zero top32 bound. Keep all six original gates unchanged.

## Validation and integrity rules

Use the pinned binary build and original output schemas. A nonzero child exit, missing expected row, non-finite invalid prediction, integrity mismatch or malformed expression is retained and cannot be retried. Never infer identity from low MSE. Interval separation is a counterexample (disproved); no separation or unsupported domains is unresolved; this checker cannot prove equivalence. Score controls and candidates independently on training, interpolation and the frozen wider rows. Candidate selection remains training-only. Report ordinary evolutionary trace winners separately from assembled pair candidates and never merge their provenance categories.

Before fresh work, the wrapper must pass mock-layout tests for: failed ID skip, paused-ID saved-input reuse, untouched-ID trace/pair/refit schedule, alternating order, duplicate prevention, budget stop, partial output preservation and cap calculation. No settings or outcomes may determine which IDs run.
