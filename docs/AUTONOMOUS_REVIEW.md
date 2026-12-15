# Reviewing Genetik changes

The optional [engineering queue](ENGINEERING_QUEUE.md) runs local checks and
separate developer and reviewer sessions, records progress across interruptions,
and monitors approved pull requests. The existing authorization rules apply.

Choose checks according to what could make the claim false. A documentation
correction, an operator change and a ledger migration need different evidence.

## Exercise the claim

- Read the diff against its actual base and follow the changed behavior from its
  normal entry point to the observable result. Inspect the tests as code. Identify
  any mock, cached output or shared implementation that could make the assertion
  pass even with the original defect. Exercise the real boundary when it matters.
- For a bug fix, use a small reproducer that fails for the expected reason on the
  affected revision and passes on the fix, where feasible. For mathematical
  claims, derive the expected answer independently. Include a counterexample
  that exercises the decision boundary, such as a cancelled expression with an
  invalid original divisor. Compare floating-point results under the stated rule.
- When a change concerns replay or packaging, try a clean checkout, empty output
  directory and pinned inputs. Check that every manifest entry is available to a
  fresh consumer. For stateful changes, exercise a relevant refusal, interruption
  or concurrent retry on disposable state and inspect the resulting files and
  charges. Use archived bytes for historical compatibility checks.
- Fix in-scope defects and repeat the failing check and the applicable suite.
  Record what each check exercised, including material paths still untested.

## Evaluate a benchmark or improvement opportunity

Routine engineering comparisons on synthetic data may use ordinary
unprivileged CLI execution with explicit CPU and elapsed-time limits; record
revisions, inputs, seeds, compiler/build settings, correctness checks,
measurements, and failures. They need no research protocol or persistent ledger.
Sealed assessment data, solver campaigns, scientific studies, and competitive
claims remain subject to formal research governance; preserve historical
evidence and accounting.

- Start from an observation and a competing explanation. Trace the relevant
  stages before attributing a result to generation, fitting, selection or
  export. For example, count single-legal-child proposals before recommending
  a crossover change. Specify what measured outcome would change the decision.
- For an authorized comparison, freeze baseline and variant, inputs, seeds,
  budgets, selection rule and metrics before measuring. Pair runs where
  appropriate, keep assessment data out of fitting and selection, and report
  per-task outcomes, denominators, failures and variation. Separate startup
  and worker costs when they affect the comparison. For other frameworks,
  document differences in resource caps, operators and return semantics.
- Reconcile narrative claims with machine-readable evidence. Identify a record
  by task, seed, sequence and phase, checking its generation and publication
  status when relevant. Distinguish a valid export, numerical recovery and
  symbolic equivalence. Report the scope of trace coverage and any unknowns.
- If evidence points to a new experiment, propose the smallest discriminating
  comparison, its cost and its decision rule. Use the existing research
  execution and admission process for target runs.

## Review and handoff

Inspect the final diff from a reviewer's perspective. For each blocking finding,
give the affected behavior, evidence, and a way to verify a fix. Distinguish
author self-review from independent review. An authorized update to an existing
PR includes addressing in-scope findings, checking the new head, and monitoring
its required hosted checks to a terminal result when access permits. Reassess
findings that depend on changed code.

Report the exact head, disposition, decisive checks and remaining uncertainty.
When handing a change to another machine, provide a fetchable ref or a tested
patch against a named base. If blocked, identify the failed operation, what was
preserved, and the precise decision or access needed to resume.
