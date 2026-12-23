# Polynomial challenger development screen

Base source: `origin/main` at `af87452c95fe24a72ca93553be9a00dd29b75bac8`. The published compact probe and its confirmation records remain a read-only reference. This screen is synthetic engineering work, not a competitive campaign.

## Questions

1. Can an independent, training-only quadratic least-squares support proposal compete with the released constructor under the same public search CPU budget?
2. Is an observed result attributable to the complete quadratic basis or to simply adding one fitted symbolic proposal?
3. Does inserting a candidate change the initialization engine state, and does that state difference explain later structural exploration?

## Frozen arms

- A: ordinary public search with final refinement.
- B: released constructive provider with final refinement.
- C: compact full quadratic constructor with final refinement.
- P: first released-provider candidate (if any) plus a support proposal from an affine full degree-two feature fit; fit-selected coefficients supply support and sign only. Ordinary Genetik fitting refines materialized `-1`/`+1` coefficients.
- R: same as P, except the equal-cardinality feature basis is sampled without replacement from all linear, quadratic, and cubic monomials, using an independent deterministic seed. The same QR, support ranking, expression builder, caps, slots and ordinary fitting apply.

P and R share two initializer slots and the existing 100-million initializer work cap. They preserve the first released proposal and replace the second proposal, if present; if the released provider returns none, one challenger occupies one slot. Complete ordinary `ExpressionVariation::initialize` calls are consumed for any increase in supplied slot count so generation-zero RNG state matches B. These discarded expression constructions are included in process CPU and initializer work; they are not fitted or scored. The candidate itself is fit/scored only by the public search's ordinary objective. The proposal's feature, QR and materialization units are charged against remaining provider work. Its conservative simultaneous workspace estimate is limited to 64 MiB.

The support rule is fixed: coefficients of absolute size at most `1e-10 * max(1, max_abs_coefficient)` are treated as zero; retained terms are ordered by `abs(coefficient) * RMS(feature)` and greedily kept while expression node/depth limits permit. The generated coefficient nodes are `-1` or `+1`, values from the existing grammar. No held-out rows enter this computation.

## Data and budget

Fourteen workload definitions are frozen in the driver: all 12 compact confirmation workloads plus two independently designed polynomial equations (`poly3_cubic` and `poly5_interactions`). These vary polynomial support and coefficients by dataset seed. Each workload receives five new, paired dataset/search-seed groups. At the primary 10-second budget this is 14 × 5 × 5 = 350 actual public API runs. A separate one-pair-per-workload five-arm 3-second pilot is 70 runs. Arms rotate in execution order by workload and replicate. Run inputs and equation seeds are paired within each arm group and disjoint from the archived compact confirmation seeds.

Training data alone reaches the initializer, fit, search and selection code. Interpolation and domain-valid extrapolation data are generated separately and evaluated after the search returns. Each run uses the archived grammar, expression limits, fitting and final-refinement settings. CPU time includes initializer work and is supervised by a generation callback; the driver's wall/CPU record includes the search call. No settings are tuned on pilot or screen results. The screen is feasibility evidence, not inferential confirmation.

## Feasibility decision

Continue beyond this screen only if P yields legal proposals on the intended polynomial cases under the unchanged caps, exposes a repeatable training-selected benefit over B, and does not materially worsen non-polynomial guardrails or exceed the total CPU envelope. Report paired per-run values and all declines. A large aggregate count is not symbolic-equivalence evidence. No production default or API change is proposed here.
