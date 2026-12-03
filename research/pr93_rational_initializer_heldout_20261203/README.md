# PR #93 fixed-budget held-out benchmark

This evidence-only study compares the PR #93 rational initializer behavior
against its exact parent revision. It makes no production changes and preserves
the existing #91 benchmark.

- [Study report](results/REPORT.md)
- [Per-seed scorecard](results/SCORECARD.md)
- [CSV scorecard](results/scorecard.csv)
- [Frozen protocol and run order](plan/frozen-study-plan.json)
- [Bounded execution package](frozen/)
- [Frozen winners](results/frozen-winners/)
- [Synthetic qualification](rehearsal/qualification-v2/)
- [Offline verification](results/offline-verification.json)
- [Evidence checksums](results/EVIDENCE-SHA256SUMS)

The final synthetic rehearsal ran the actual baseline and candidate binaries
and independent scorer through `research_execution.py`. Both initializers
returned `resource_limit` with 248 identical work units; only the candidate
offered and admitted the completed model. Both scorer prediction checks matched
31 training rows exactly. The earlier rehearsal package is preserved as
`rehearsal/qualification/`; the `qualification-v2` package includes the final
adapter build after the CPU reporting correction.

The target protocol allows exactly 16 search invocations. Each run receives
training rows only; held-out rows enter the bounded scoring phase after all
winner outputs have been copied and hash-frozen. Both the original scorer output
and the additive retrospective divisor assessment are retained separately.

To rebuild the search executables from the exact revisions, see
[BUILD-RECIPE.md](BUILD-RECIPE.md). The offline verifier checks frozen outputs,
receipts, scores, pair decisions, rendered rows, and checksums; it does not fit
or search.
