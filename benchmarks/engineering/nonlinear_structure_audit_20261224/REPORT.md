# Nonlinear structure audit — reproduced archive and bounded proposal trace

## Executive result

The archived evidence supports a structural-coverage concern, but it does not support a blanket claim that useful-looking calls are never generated or that selection alone destroys them. A permissive test (“contains `sin` somewhere inside an argument mentioning the target variables”) finds some hits. A stricter target-call argument-shape test, with literal values ignored but variables, operators, and tree order retained, finds **no target-shaped unary call** in any initial candidate, traced offspring, committed member, or returned expression in the nine new fixed-generation runs.

The best supported next experiment is **bounded grammar-aware construction of nonlinear operator arguments**, with training-only candidate scoring and a matched-cost random argument control. Keep ordinary random initialization and the existing final refinement. This recommendation is a hypothesis about the earliest observed bottleneck; it is not a production change or a claim that alternative mathematical forms were absent.

## Reproduction of the preliminary audit

The supplied `audit.py` replay completed byte-for-byte against the adjacent `audit.txt`. It rechecked the three input hashes, 96 run identities, all 96 retained disjoint interval witnesses, and 15,441 selected A/B/C stage expressions. The archived result remains **505 disproved and 5 unresolved** among 510 A/B/C candidates; the 20 missing D candidates are not mathematical expressions and are not counted as failures.

I independently traversed native parsed postfix `Expression` nodes in `native_structure_crosscheck.cpp`. It reproduced all 25 family/stage component, pooled-component, and same-tree counts from the Python audit. It also checked a superset-argument positive control and a split-argument negative control (`sin(x0)+sin(x1)` does not satisfy a requirement for one `sin` call whose argument contains both variables). The native helper parsed all 15,541 rows in the stage file; the 25 compared cells are the audit's selected finite A/B/C stage rows.

This confirms the preliminary counts, not their causal interpretation. The variable-set match is intentionally permissive: `sin(x0+x1)` and `sin(x0*x1)` both pass for a required `sin` over `{x0,x1}`. It ignores coefficients, operand order, cancellations, call nesting and domains. The prior interval witnesses disprove the 96 archived returned expressions under the witness checker's real-function/literal convention. They do not prove anything about every unobserved proposal.

## Why a new bounded trace was needed

The retained stage archive has raw and prepared initial expressions, best-per-generation snapshots, and final returns. It does **not** contain rejected mutation/crossover subproposals, all members of later generations, or offspring before fitting/publication. That evidence cannot distinguish “never proposed” from “proposed, scored, and lost.”

I added optional observers behind `GENETIK_ENABLE_BENCHMARK_TRACE` in this isolated investigation branch. They record each completed whole offspring after variation but before its generation is evaluated, both selected parents (as generation/member-position sets when expression text identifies them), and a generation committed/not-committed event. They do not evaluate candidates, consult targets, draw RNG, or alter fitness. The no-macro public header compiled with its ordinary `SymbolicRegressionConfig` unchanged. The diagnostic driver was built with optimized strict FP:

```sh
g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off \
  -DGENETIK_ENABLE_BENCHMARK_TRACE -I genetik \
  benchmarks/engineering/equation_discovery_20261221/driver.cpp \
  -o /tmp/nonlinear-audit-driver
```

The eight complete added pairs and the initial pair used the same B settings, data, seed, 20-generation ceiling, training objective, and final refinement in observer and control arms. Each successful run published all 20 generations, requested 1,008 candidates and used the same final-refinement allowance/configuration. Across all nine pairs, the non-timing `RUN` fields, stage rows, returned expressions/fitness and full serialized MT19937 states matched exactly. No pair was excluded for mismatch. The observer only adds reporting work. Stable offspring IDs are `(workload, dataset seed, generation attempt, offspring slot)`; member IDs are `(workload, dataset seed, committed generation, member position)`. A parent edge records every exact-text matching member position, so duplicates remain explicitly ambiguous rather than being assigned fabricated ancestry.

Example fixed-work pair commands (repeat with the stored workload index and dataset seeds):

```sh
/tmp/nonlinear-audit-driver 3 B 10 2026125101 control > control.txt
/tmp/nonlinear-audit-driver 3 B 10 2026125101 trace > trace.txt
```

The sixth argument fixes the maximum at 20 generations and disables elapsed-time stopping; `trace` additionally enables observers. `control` uses the same fixed-work build with empty observers.

The diagnostic invocation cap was **20 total search calls**. Nine paired runs (18 calls) are saved. A second attempt at the first trig pair also ran a duplicate control and an observer run that aborted at the generation-zero snapshot because the first observer version read `fitness()` from an invalid member. That observer defect was corrected. Those two invocations were not individually timed or their output retained; the whole serial parent command returned in 2.2 seconds. Saved calls total 12.8001 process-CPU seconds (11.54349 for the later 16 calls plus 1.2566 for the initial pair). Even charging the two unretained calls their entire 2.2-second parent wall time gives a conservative total below 15.001 CPU seconds and 15.051 elapsed seconds, far below the authorized 300/600 seconds. `results/invocation_accounting.tsv` records this limitation rather than fabricating per-call timings.

The fixed-work matrix uses the two existing data seeds per family where calls allowed: trig (2), nested (2), log/radical (2), exponential product (2), and Feynman-shaped (1). The second Feynman seed was not run because the 20-call ceiling included the observer-aborted invocation. This is a bounded diagnostic, not statistical confirmation. All runs used the original training generator; assessment rows were produced/scored only after search and training-only selection.

## What the candidate trace says

Across the nine saved instrumented trajectories, **8,280** whole offspring events were traced (920 each). All 180 observed generations committed; none was abandoned at the generation boundary. This does not cover individual subtree attempts that `ExpressionVariation` rejects internally for grammar/size/domain construction; those attempted fragments are not materialized as whole candidates and are not exposed by the current observer. Nor does a committed generation mean every candidate is valid: invalid members can remain in the committed population.

For the eight traces that include per-member scores after publication, constant fitting can change literal values and population ranking reorders members. I therefore join pre-fit offspring to published members by the constant-insensitive expression structure key, not by an invented one-to-one candidate identity. Of 7,360 such offspring, 6,754 map to structure-key groups observed valid, 574 to groups observed invalid, and 32 to mixed/ambiguous groups. This is a **structure-group** disposition; duplicates and refitted constants make exact candidate-level fit-to-slot attribution unavailable. The ninth trace has all proposal and generation events but lacks the later member-score detail; its 920 proposal statuses are reported as unavailable. Parent positions are set-valued when duplicate expressions occur. 4,596 of 8,280 proposal events have at least one ambiguous parent-position match; the remaining matches are unique expression-position matches, not proof of which parent subtree survived variation.

| Workload / data seed | Loose target-call-variable proposal hits | First loose component proposals | Loose same-tree population hits | Exact target-call argument shapes in any traced candidate |
|---|---:|---|---|---:|
| trig / 2026125101 | 7 | generation 4 | member-status trace unavailable for this pair | 0 |
| trig / 2026125102 | 9 | generation 5 | generations 0, 5, 9, 18–20 | 0 |
| nested / 2026126101 | 0, 0 | none | none | 0 |
| nested / 2026126102 | 2, 1 | generations 19, 20 | none | 0 |
| log/radical / 2026127101 | 22, 144 | generations 2, 1 | generations 14–18 and 20 | 0 |
| log/radical / 2026127102 | 41, 14 | generation 1 for both | none | 0 |
| exp/product / 2026128101 | 6, 11 | generations 14, 3 | none | 0 |
| exp/product / 2026128102 | 1, 8 | generations 1, 3 | none | 0 |
| Feynman-shaped / 2026129101 | 0 | none | none | 0 |

“Loose” uses the preliminary audit's permissive function/variable-subset rule, so these are syntactic resemblance counts, not useful fragments. The exact argument-shape check ignores literal values but preserves operators, variables, ordering, and nesting. Its result challenges the preliminary interpretation: a call can mention the right variables while having an unrelated argument. No strict target-shaped unary component was observed in the new traces. An equivalent alternative structure could still exist.

The clearest case separating assembly from usefulness is log/radical seed 2026127101. A valid member with both **loose** signatures persisted for generations 14–16 and reappeared at 20, but its training score at generation 14 was about `3.30e-3`; the calls were not `log(x0 + c)` and `sqrt(x1 + c)`. The returned expression later had training/interpolation MSE `7.48e-4 / 2.96e-3` and retained only a loose sqrt signature. That is evidence of poor approximate assembly and model selection in one trajectory, not evidence that the required functions were assembled correctly.

In nested seed 2026126102, the two loose signatures appeared only at generations 19 and 20, too late to make a useful full equation in this 20-generation diagnostic. In both exponential-product searches, loose components appeared separately but never in one member. The Feynman-shaped search never generated even a loose sqrt call whose argument mentioned all required variables. These distinctions suggest both call-argument generation and cross-component construction can bind, depending on family; the sample cannot rank their population-wide prevalence.

No exact full target structure key appeared among traced proposals. The strict call-shape test is not a complete equivalence test: expansions, identities, or different operator forms can be equivalent. The archived disjoint interval witnesses and fresh numerical errors are separate evidence; no new run is claimed symbolically equivalent.

## Returned models from these diagnostic trajectories

The values below are B runs with 20 published generations and final refinement, not the original wall-stopped archive. MSE is training / interpolation / domain-valid extrapolation.

| Workload / seed | MSE | Nodes / depth | Returned expression (short description) |
|---|---|---:|---|
| trig / 2026125101 | `8.12e-5 / 3.88e-5 / 1.70e-4` | 19 / 7 | large algebraic expression without sine |
| trig / 2026125102 | `1.10e-3 / 1.01e-3 / 2.82e-2` | 11 / 5 | algebraic expression without sine |
| nested / 2026126101 | `2.57e-3 / 4.07e-3 / 1.04e-1` | 19 / 8 | nested sine/exponential approximation, not target call structure |
| nested / 2026126102 | `6.54e-3 / 3.99e-2 / 9.02e-2` | 19 / 6 | unrelated sine/algebraic composition |
| log/radical / 2026127101 | `7.48e-4 / 2.96e-3 / 1.74e-3` | 10 / 6 | sqrt/algebraic approximation |
| log/radical / 2026127102 | `5.47e-3 / 3.18e-3 / 3.89e-2` | 16 / 5 | exp/log/cos/division approximation |
| exp/product / 2026128101 | `4.67e-3 / 2.30e-3 / 6.41e-3` | 10 / 4 | sine/variable product approximation |
| exp/product / 2026128102 | `5.64e-3 / 7.48e-3 / 8.91e-2` | 7 / 3 | algebraic approximation |
| Feynman / 2026129101 | `2.83e-5 / 3.14e-5 / 8.39e-3` | 16 / 8 | algebraic/cosine approximation without required sqrt |

The first trig and Feynman examples pass the old joint `1e-4` train/interpolation numerical threshold while lacking the target call shape. Treat them as approximations, not equation discovery.

## Earliest observed bottleneck and limits

1. **Target-shaped nonlinear argument generation is the strongest measured lead.** It is the first missing stage in the strict syntax audit across the nine trajectories. This is an observation about one fixed-work sample and exact argument shapes, not a proof that no equivalent structure was searched.
2. **Composition happens, but loose signatures overstate its usefulness.** One log/radical run produced a valid but poor-scoring member with both permissive calls; an exp/product run had both components in separate proposals but no same-tree member. Fitting/selection should be studied only after tracing a stronger candidate with correctly shaped components.
3. **Population replacement did not discard whole generations in this diagnostic.** All traced generation boundaries committed. Invalid offspring were present among committed members. Within-generation structural proposal rejection and exact post-fit candidate-to-member identity remain unobserved, so no causal claim about mutation rejection or parent lineage is justified.

## Recommended next experiment

Implement only a benchmark prototype of **bounded grammar-aware nonlinear argument composition**: construct legal argument subtrees from existing grammar-generated arithmetic and variable expressions, wrap a bounded sample in permitted nonlinear operators, then submit those full expressions to ordinary fitting/evaluation/selection. Keep ordinary initialization slots. Do not rank using target formulas, target masks, or assessment rows. Compare against (1) current B and (2) a matched-cost control drawing the same count of argument/operator proposals without training-guided retention.

Use fresh paired datasets for trig interactions, nested composition, exponential products, log/radical, and Feynman-shaped laws, with varied coefficients and broader domain-valid ranges plus explicit wrong-family controls. Freeze the proposal count and CPU share before confirmation. Retain proposal IDs, fit outcomes, publication positions and parent IDs from the start. Score training, interpolation, extrapolation, normalized error, exact supported algebraic/witness disposition, and complexity separately.

A falsifiable success criterion: under equal 10-second process-CPU budgets, at least **4 net additional joint train/interpolation recoveries at `1e-8`** across 80 paired difficult-family datasets versus current B, an exact paired test excluding zero after Holm correction across the five families, at least **3 additional recoveries versus the matched random control**, and no family losing more than two recoveries at `1e-4`. Require fewer passes of deliberately wrong equation controls on wider domain-valid assessment ranges. Any stricter “exact equation” claim must be backed by supported symbolic proof or independently checked counterexample disposition; small MSE alone is insufficient.

## Reproduction and tests

From the repository root in this branch:

```sh
g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -I genetik \
  benchmarks/engineering/nonlinear_structure_audit_20261224/native_structure_crosscheck.cpp \
  -o /tmp/native-structure-crosscheck
/tmp/native-structure-crosscheck \
  benchmarks/engineering/equation_discovery_20261221/results/runs.tsv \
  benchmarks/engineering/equation_discovery_20261221/results/stages.tsv \
  > benchmarks/engineering/nonlinear_structure_audit_20261224/results/native_audit.txt
python3 -B benchmarks/engineering/nonlinear_structure_audit_20261224/audit.py \
  | diff -u benchmarks/engineering/nonlinear_structure_audit_20261224/audit.txt -
python3 benchmarks/engineering/nonlinear_structure_audit_20261224/verify_native_replay.py
python3 -m unittest discover \
  -s benchmarks/engineering/nonlinear_structure_audit_20261224 -p 'test_*.py'
python3 benchmarks/engineering/nonlinear_structure_audit_20261224/analyze_trace.py
python3 benchmarks/engineering/nonlinear_structure_audit_20261224/analyze_exact_components.py
```

To regenerate a new diagnostic call, build the local driver with the compile command above and pass `control` or `trace` as its sixth argument. The saved raw pair files are the authoritative results for this assignment; do not rerun searches to reproduce timing. `SHA256SUMS` covers the sanitized report inputs and raw traces.

## Limitations

The added searches are intentionally bounded and not a confirmation campaign: nine paired data instances, one Feynman seed, one fixed 20-generation schedule, and B configuration only. The first trace lacks member-score rows. One observer-aborted call and one duplicate control completed during setup but were not individually timed/output-saved; they remain in invocation accounting. Internal rejected subtree proposals were not observed. Parent matching is ambiguous for duplicate expressions, and fit/output mapping is at constant-insensitive structure-key granularity. Exact argument shape is a useful diagnostic, not mathematical equivalence. Numerical metrics are from small existing synthetic datasets and cannot support broad recovery-rate claims.
