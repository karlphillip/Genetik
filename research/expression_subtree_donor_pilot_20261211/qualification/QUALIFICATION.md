# Synthetic qualification record

This is synthetic implementation qualification only. No target task, target
split, live ledger, or bounded target-search slot was used.

## Normal CLI run

The Release `genetik_regression_search` executable was run on the fixed
nonconstant fixture using seed 1, population 8, 31 nodes, depth 6, `add,mul`,
a 10,000 training-loss-attempt cap, the opt-in archive, JSONL lineage, and the
separate held-out fixture. The command is reproducible from the repository
root:

```sh
build/release/genetik_regression_search \
  research/expression_subtree_donor_pilot_20261211/fixtures/qualification.csv \
  --inputs x0 --target y --seed 1 --loss-budget 10000 --population 8 \
  --nodes 31 --depth 6 --operators add,mul --subtree-donor-archive \
  --lineage-jsonl /tmp/subtree-lineage.jsonl \
  --evaluate research/expression_subtree_donor_pilot_20261211/fixtures/qualification-heldout.csv
```

The run inserted 212 archive records, deduplicated 26 repeated subtrees, and
performed 84 FIFO evictions. It made 8 donor draws and 8 proposals; all 8 were
structurally legal. The full search used 49 candidate evaluations and reached
its 10,000 training-loss-attempt limit. Its selected equation had training MSE
`3.2572090704671479e-10`. All 366 lineage events were recorded and zero were
dropped.

Eight donor child identities were proposed; six had valid scored events and
six were committed to a published population. The event IDs connect proposal,
before-fit expression, post-fit score, and commit. Final training selection was
candidate 21. The selected equation was then evaluated on the eight separate
synthetic held-out rows. The CLI MSE was `3.0411677981970741e-10`; the
independent Python AST evaluator recomputed `3.0411677981970736e-10` from the
saved equation and CSV. Using training-target RMS `4.16082924427331`, its
held-out normalized RMSE was `4.191218461468222e-06`.

`cli-run.log`, `cli-lineage.jsonl`, and `independent-assessment.json` preserve
the command output, candidate transitions, and independent score. The
independent assessor also checks that a donor ID is present in proposal,
valid-score, and commit stages and that a final selected ID exists.

## Public API and policy contracts

Release CTest passed `genetik_symbolic_contracts` and
`genetik_subtree_donor_cli_contracts`. The public-API deterministic fixture
qualification selected seed 1 from a bounded search of seeds 1 through 64. It
observed 32 candidate evaluations, 45 archive insertions, 11 duplicates, one
donor draw/proposal, one legal donor child, and 143 lineage events with zero
drops; the donor child was fitted, scored, and committed, and the final winner
was linked by stable ID.

The unit contract separately exercised capacity and FIFO eviction, exact-text
deduplication without refresh, source-parent score attribution (without
standalone subtree scoring), complete destination structural rejection, and
ordinary full-model scoring of legal offspring. Default-off fixed-work parity
compared equations, scores, evaluation and loss work, and RNG engine state with
and without lineage observation. Empty-archive fallback was also compared
against ordinary crossover and consumed no donor-specific RNG draw.

## Cost interpretation

These runs were short synthetic correctness checks; the target campaign has not
run. The frozen target budget reserves one full-window synthetic qualification
at up to 104 worker CPU seconds plus an 8-second supervisor CPU allowance and
117 worker elapsed seconds plus the fixed 3-second supervisor wall allowance.
That is 112 CPU seconds and 120 elapsed seconds reserved by the normal gate,
counted once. This reservation is included in the requested 17-invocation,
1,791 CPU-second / 2,010 elapsed-second maximum. It is a ceiling, not an
estimate of the observed synthetic test cost.
