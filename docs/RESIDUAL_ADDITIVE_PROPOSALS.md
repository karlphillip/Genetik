# Residual-guided additive proposals

## Mechanism

`SymbolicRegressionConfig::residualAdditiveProposal` is an opt-in variation
policy for scalar MSE search. It preserves the current parent, draws `g` from
the enabled ordinary expression grammar, constructs the complete expression
`f + c*g`, and fits only the newly introduced coefficient literal `c` against
training rows with the existing selected-constant fitter. The default fitter
is ordinary LM. The fitted complete expression must remain within the active
grammar and expression limits; accepted candidates then enter the ordinary
checked scoring, selection and publication path.

Residual fitting uses the same `TrainingObjective` as candidate evaluation.
Its training-loss and row attempts therefore consume the configured search
allowance. `ResidualProposalStatistics` reports proposal attempts, complete
trees generated, completed fits, useful improvements, invalid starts, grammar
or limit rejections, proposal node visits, fit loss/row attempts, optimizer
work, and available winner lineage. An invalid original division is evaluated
by the normal checked evaluator and cannot become a candidate with a favorable
score. Both the disabled configuration and ordinary initialization retain the
base behavior and RNG draw sequence. Residual proposals require serial
`symbolicRegression`; checkpointed scalar mathematics runs reject this option
until their checkpoint identity can represent the additional state.

The public `fitResidualAdditiveTerm` helper accepts an explicit parent and term
for deterministic mechanism tests. Tests using this helper are labelled
mechanism tests: the supplied parent or term is not a search initializer or a
prospective benchmark hint.

## Mechanism qualification

The deterministic public-API tests cover a constant parent missing a known
linear term, an already exact parent, a zero-valued uninformative correction,
and a proposed term containing `1/x` with a training row at its source hole.
The final case stops as an invalid fit through the ordinary evaluator. A public
search test exercises the opt-in path and confirms residual fit work is charged
inside `maxTrainingLossAttempts`. With the same seed, ordinary raw initial
expressions match when the option is disabled.

## Prospective screen

The paired campaign and its frozen scorecard are recorded under
`research/residual_additive_proposal_20261205/`. It compares the same
training-only, ordinary-initialized public search with residual proposals off
and on for four paired seeds on each of two fresh tasks. Both arms share the
candidate and training-loss ceilings and outer bounded-process allowance;
residual fitting consumes the latter through the shared objective. Target
equations are available only in the generator and independent assessor, and
held-out rows enter only after search winners are frozen.

See the study [`REPORT.md`](../research/residual_additive_proposal_20261205/REPORT.md)
and [`SCORECARD.md`](../research/residual_additive_proposal_20261205/SCORECARD.md)
for the frozen per-seed equations, paired outcomes, structural uncertainty,
domain validity, and measured proposal costs. This screen did not establish a
full structural or numerical recovery benefit, so the option remains disabled
by default.
