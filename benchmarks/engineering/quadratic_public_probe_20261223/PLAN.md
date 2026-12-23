# Frozen public-API comparison plan

## Purpose

Compare the released constructive-initializer search (B), the previously
confirmed post-search quadratic proposal and retained-term refit (Q), and the
corrected standalone two-solve quadratic fitter with optional one-pair
factoring (F). This is an engineering screen, not an evolutionary confirmation
campaign or a production API change.

## Implementation and execution

- Base: `origin/main` at `af87452c95fe24a72ca93553be9a00dd29b75bac8`.
- Target branch/source: `codex/quadratic-public-probe-20261223` at
  `b3a3a2660daa19e18ec0d416fbe4122be1458f10`.
- ARM64 Jetson, GCC 13, C++20 Release, `-O3 -DNDEBUG -fno-fast-math
  -ffp-contract=off -pthread`; one process at a time.
- All arms use the same public `symbolicRegression()` settings, grammar,
  expression limits `{31,6,2}`, population 48, final refinement, generated
  training rows, test-row seeds, and search seed for each paired dataset.
- Per-search hard process CPU ceiling: 10 seconds. The driver stops ordinary
  evolution at 8.75 seconds for B and 8.5 seconds for Q/F, leaving the released
  final-refinement allowance and a fixed 1.5-second Q/F post-pass reserve
  inside the same outer cap. No arm gets extra CPU. A killed or failed child is
  retained as a failure row in its scheduled denominator.
- Q uses the pinned earlier quadratic support fit and retained-term refit from
  `b6f4b527c9ad38681257d9de6e1feb3ef0bfb749`.
- F uses the benchmark-local corrected standalone fitter. It may replace the
  completed B result only for an eligible native unweighted MSE task, a legal
  expression under original grammar/limits, finite public training MSE at
  most `1e-12`, and strict improvement over the final B incumbent. It does not
  stop evolution, access test observations, perturb RNG, or replace a tie,
  exact fit, cancellation, missing incumbent, or declined proposal.
- Both proposal arms charge proposal work against the remaining 100M
  initializer-unit allowance after the released initializer. Q retains its
  published 2M internal reserve; F also reserves that amount for parity. The
  fitter's workspace cap remains 64 MiB.

## Fixed schedule

The 14 ordered families are copied unchanged from the prior public probe:
`poly2`, `lograd2`, `poly3_sparse`, `poly3_correlated`, `nested3`,
`exp_product3`, `rational3`, `trig3`, `feynman5`, `sparsepoly8`, `outclass3`,
`poly5_sparse`, `poly3_cubic`, `poly5_interactions`.

For family index `w` in that order and replicate `r=0..4`:

- dataset/law seed = `30300001 + 100*w + r`;
- independent search seed = `40400001 + 100*w + r`;
- train, interpolation, and domain-valid wider assessment rows are made by
  the pinned `rowsFor` generator using their distinct mode-specific row seeds;
- arm order rotates `B,Q,F`, `Q,F,B`, `F,B,Q` by `(w+r) mod 3`.

This gives 70 independent generated paired datasets and 210 scheduled
searches. The six quadratic cases (`poly2`, `poly3_sparse`,
`poly3_correlated`, `sparsepoly8`, `poly5_sparse`, `poly5_interactions`)
give 30 paired cases for the primary exact-identity comparison. There is no
post-result seed selection or additional sweep.

Before timed evaluation, a fixed-generation replay on shared generated
incumbents verifies that Q/F preserve B's search trajectory and RNG state.
Development-only timing probes set the 1.5-second reserve; their records are
not included in timed results.

## Outcomes and acceptance screen

- Primary: exact real-polynomial equality from the unchanged retained
  Fraction coefficient-map checker on the 30 quadratic paired cases. Exact
  polynomial identity is distinct from bitwise binary64 execution equality.
- Report joint training/interpolation/wider MSE thresholds `1e-4`, `1e-6`,
  and `1e-12`; symbolic dispositions; expression nodes/depth; initializer,
  search, final-refinement and proposal costs; proposal status/work; actual
  process CPU/wall time; loss/candidate/generation counts; all failures and
  unused budget.
- Proposed further-review screen: F has at least five net additional exact
  polynomial identities versus B, no net exact loss versus Q, and no family
  loses more than one joint `1e-4` numerical recovery versus B. Report paired
  gains/losses/ties and exact paired results descriptively; five datasets per
  family do not establish noninferiority.
- Negative controls outside the timed matrix: repeated-site cubic alias,
  small cubic perturbation, correlated predictors, out-of-basis function, and
  noise. These quantify when a strict training fit is not equation discovery.

The thresholds are not changed after observing timed results. Failure is a
valid outcome. No production integration is authorized by this plan.
