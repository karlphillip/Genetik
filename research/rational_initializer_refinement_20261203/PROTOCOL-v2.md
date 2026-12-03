# Additive frozen execution protocol v2

This version preserves the original frozen protocol and its first runner receipt. That process exited before calling `rationalInitialExpressionProvider` or `symbolicRegression`: its adapter parser expected compact JSON but the runner supplied valid pretty-printed JSON. It is recorded as a pre-search adapter failure and is not one of the four public searches.

The corrected adapter only changes JSON whitespace handling. The tasks, input CSVs, mode settings, budgets, seeds, run order, score rule, compiler flags, and bounded per-run limits are unchanged from `PROTOCOL.md`. The four actual public searches are dispatched in this order: A/refine-off, A/refine-on, B/refine-off, B/refine-on, each once. They use the v2 immutable protocol and distinct run IDs. No retries or additional fit calls are made. The corrected source and executable are pinned in `SOURCE-SHA256SUMS-v2` and `frozen-v2/PROGRAM.sha256` before the first actual search.
