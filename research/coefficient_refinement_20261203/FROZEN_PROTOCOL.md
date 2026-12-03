# Frozen protocol: supplied rational seed refinement

Base: `043033ef990ddf8cc73b0769e45c5097e3c82fd6` (fresh `origin/main`).

This is a deterministic synthetic diagnostic, not a search campaign. The sole
training design has 31 points `x_i=-1+2i/30`, `i=0..30`. The disjoint held-out
design has 32 points `x_j=-1+2(j+0.5)/32`, `j=0..31`. The two targets are
`(0.8-0.3*x+0.2*x^2)/(1+0.25*x)` and that same function plus
`0.2*sin(2*x)`. They share both designs. Search/fitting receives training rows
only; held-out scoring is performed after a fit/search result is frozen.

Starting expression in each mode is the same postfix tree for
`(0.7-0.1*x0+0.1*x0^2)/(1+0.10*x0)`, preserving the explicit denominator
constant literal `1`. All literals start eligible except mode 2, which calls
the public selected-constants API with only the denominator constant `1`
omitted. Bounds are `[-8,8]`. LM settings match #95: 64 iterations, 64
objective evaluations, 64 Jacobians, 1,000,000 mathematical operations,
64 MiB workspace, loss tolerance `1e-24`; the enclosing training objective
allows 2,000 loss attempts. Fallback mode sets only
`rankAwareFallback=true`; it has the same initial selected coordinates and
shared fitting-work allowance.

Each public-search exercise uses ordinary initialization, population 24,
2 elites, 20 generation attempts, 96 candidate evaluations, 512 training
loss attempts, one reserved initializer slot, arithmetic grammar
`+,-,*,/`, `sin`, and `powi`, continuous constants in `[-8,8]`, initial depth
5 and mutation depth 8, and the same LM settings. The slot provider offers
exactly the starting tree and declares one initializer work unit. Runs use serial execution and seeds 202612031 and
202612032. The provider records the supplied tree and the prepared initial
population records its post-preparation instance and score.

The rational-plus-sine task is a structural control: its topology cannot
represent the added sine term. Its fitting result is reported separately from
the realizable rational task. Recovery is held-out RMSE divided by
`max(1, training-target RMS) <= 1e-6`. Whole-domain validity means every
original divisor is nonzero throughout closed `[-1,1]`.

Frozen execution order: direct ordinary rational, fixed-denominator rational,
fallback rational, direct ordinary structural control, fixed-denominator
structural control, fallback structural control, then public search ordinary
and fallback on the rational task. The program performs no target lookups
beyond the specified synthetic generator and does not use held-out rows before
the direct fit outputs/search winners are stored.
