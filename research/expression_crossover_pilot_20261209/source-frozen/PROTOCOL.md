# Expression crossover retention pilot (frozen protocol)

Status: qualification only. The 72 target searches are not authorized and have
not run. Base source is `9cba0d74a18eded7599e56dc99b18b286f50527b`.

## Question and arms

Test whether current all-or-nothing subtree crossover discards a useful legal
child when its sibling violates structural limits.

* **Baseline:** current behavior. A proposal is accepted only when both
  directions pass the complete expression limits and extended grammar. A
  rejected pair retries up to `proposalLimit`; exhaustion returns both parents.
* **Opt-in:** same proposal draws and validation. If both children are legal,
  accept both. If exactly one is legal, insert that child and retain the original
  parent in the invalid direction, then stop proposing. If neither is legal,
  retry; exhaustion returns both parents. This does not retry just one direction.
* `retainSingleLegalCrossoverChild` defaults to `false`; all ordinary callers
  retain the baseline behavior.

## Frozen tasks and seeds

Six generated, fresh synthetic development laws, with anonymous inputs and no
source-formula information supplied to search:

1. `t01`: `x0 + 2*x1`
2. `t02`: `x0*x1 + x2`
3. `t03`: `(x0 - x1)*x2`
4. `t04`: `x0*x1 + x2*x3`
5. `t05`: `(x0 + x1)*(x2 - x3)`
6. `t06`: `x0*x1*x2 + x3`

Each task has 512 training and 2,048 disjoint held-out rows. The committed
`generate_fixtures.py` is the generator: Python `random.Random(202612100 +
task_index)`, uniform binary64 inputs in `[-2,2]`, five input columns, rejection
of duplicate five-tuples across all 2,560 generated rows, first 512 rows as
training and the remaining 2,048 as held-out. CSV uses ordered columns
`x0`…`x4,y`, `.17g` formatting, ASCII, and LF. The generator SHA-256 and the
12 CSV SHA-256 values are pinned in `FIXTURES.SHA256` before target execution.
Held-out rows are sealed from both arms until their winner is frozen.

Paired seeds for every task: `202612101` through `202612106`. Run order is
task order `t01`…`t06`; within each task, seed order ascending; within each
pair run baseline then opt-in. This is 36 paired comparisons / 72 searches.

## Shared search and resource settings

One CPU core, `SymbolicRegressionConfig` otherwise identical between arms:
population 64, elites 2, crossover rate 0.9, mutation rate 0.35, maximum
2,000 generation attempts, maximum 16,000 candidate evaluations, maximum
16,000 training-loss attempts, node/depth/operation limits 31/6/8, default
grammar operators/constants/depths/proposal limit, continuous probability 0.5
on `[-8,8)`, no fitting, training-loss threshold `1e-14`, and prediction-loss
selection. Per-run hard caps: 45 seconds outer wall time including startup,
45 CPU-seconds, 16,000 candidate evaluations, and 16,000 training-loss attempts. Timeout, invalid export,
and missing export remain scheduled outcomes; no retries or substitutions.

Both arms enable `recordCrossoverAttribution`; the opt-in arm additionally sets
`retainSingleLegalCrossoverChild`. The runner emits aggregate attribution in a
JSON line only when enabled. The paired arms receive the same seed and data. Within the six tasks, the
configuration uses that task's active dimensions (the remaining anonymous
columns are present in the CSV but excluded from the grammar), the explicitly
listed node/depth/operation limits of 31/6/8, the default grammar, no
initializers, no fitting, and serial execution. This is the single frozen
configuration for every task and seed. A larger realized proposal count in
baseline is allowed and reported: the variant can stop earlier after
retaining one child. Both arms are still bounded by the same evaluation, loss,
CPU, wall, and generation caps. Record CPU and wall separately, along with
actual candidate/loss work.

## Attribution and metrics

At the proposal level, denominator is every crossover proposal examined after
the crossover-rate draw (not only successful crossovers). Record both child
directions independently: structural/grammar legality; whether that direction
was selected for insertion; post-mutation equation and whether mutation changed
the crossover output; and whether the resulting child received a fitness score.
Also report fractions by arm, including crossover calls with no proposal due to
the rate draw separately. Count invalid siblings as retained unchanged parents
in the opt-in arm, not as inserted offspring. For a final population slot that
uses only child A, count child B as not inserted and not scored.

For these fields, `left/right_inserted` means a legal crossover-produced child
was placed in and committed with the next population; a retained parent in an
illegal direction is not an inserted crossover child. `left/right_produced`
and `left/right_legal_child_offered` include a legal output even when the final
slot leaves that direction unused. `left/right_mutation_changed` reports whether
mutation changed the directional candidate after crossover (or after the
unchanged-parent fallback), when that candidate was placed in the prospective
generation. This keeps mutation of a carried parent visible without calling it
a crossover-child insertion. Mutation is counted even if later publication
fails. An unused final-slot direction is not mutated. `left/right_scored`
counts inserted crossover children actually scored at the generation boundary;
`single_legal_scored` is the subset from exactly-one-legal proposals. A proposal
with one legal direction remains in the proposal denominator when its legal
child is not inserted or never scored, but contributes no improvement numerator.

The opt-in attribution fields emitted by the runner distinguish proposal
legality (`left/right_legal_proposals`, `left/right_only_proposals`,
`both_legal_proposals`, `neither_legal_proposals`), offered legal children,
next-generation insertion, mutation changes, and scored inserted children.
`single_legal_beat_parent_best` counts retained single-legal children whose
post-mutation training score strictly beat the best valid member of the parent
generation; ties do not count as improvement. The score is associated with that
individual through scoring and ranking, rather than inferred from its pre-ranking
slot. Counts are per run and must be reported by arm before pooling.

The comparator is the best valid training score in the parent generation. Exact
training ties follow the existing selector: lower node count, then faithful
expression text. The same canonical tie is used for both arms.
Primary search metric: paired change in best training MSE at matched candidate
evaluation count, with actual generation/proposal counts reported. Secondary
mechanistic metrics: (a) fraction of proposal attempts with exactly one legal
direction, (b) fraction of those legal children actually inserted, and (c)
fraction where retaining the child improves on the best parent-generation
score. Define improvement as strictly lower MSE beyond exact floating-point
equality; tie is not improvement.

Freeze each arm's final training-selected winner before held-out scoring.
Report held-out NRMSE as `sqrt(heldout MSE) / max(1, training-target RMS)`;
recovery means NRMSE `<= 1e-6`. Show paired task/seed outcomes. Never use
held-out scores to select an equation or tune settings.

## Decision rule

Recommend making retention a production option only if all of these hold:

1. At least 5% of attempted crossover proposals have exactly one legal child
   in aggregate, and at least four of six tasks exhibit the event.
2. The opt-in arm improves best training score in at least 60% of the
   exactly-one-legal events where the retained child was actually scored.
3. Across the 36 pairs, held-out NRMSE improves in at least 22 pairs, degrades
   in no more than 8, and improves the count of `1e-6` recoveries by at least
   three without losing more recoveries than it gains.
4. No task has a median held-out NRMSE regression exceeding 10% relative to
   baseline, and median CPU time rises by no more than 10%.

Otherwise retain the current default and either reject the hypothesis or design
a separately reviewed follow-up from the observed failure mode. No result from
this small synthetic screen alone changes production defaults.

## Qualification only (before any target execution)

The deterministic contract covers both-legal, left-only, right-only,
neither-legal, proposal exhaustion, and a one-slot population consumer. The
baseline fixed-work parity check compares equations, scores, legacy variation
counters, and RNG state between implicit default and explicit opt-out.
Qualification of bounded export and held-out scorer uses a disposable synthetic
candidate through the ordinary export/verifier/scorer path. Qualification
results and fixture hashes are appended below before the target campaign could
be proposed for separate review.
