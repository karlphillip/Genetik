# Frozen prospective screen protocol

This file and the runner were committed before generating any fresh fit outcomes.

## Schedule and data

There are exactly 240 IDs, `id = family*40 + regime*8 + replicate`, with family
indices 0..5 in this order: log/radical, exponential product, sine product,
cosine product, exponential sum, nested. Regimes 0..4 are dyadic, simple
fraction, decimal, continuous, and near-grid negative control. Replicates are
0..7. The primary panel is IDs 0..15 for each family (96 datasets).

The source `fixtures.cpp` is the byte-level generator. Every independent
`std::mt19937_64` seed is a SplitMix64 transform of the integer ID and an
ASCII-purpose tag:

* coefficients: `0x434f454646` (`COEFF`)
* point sampling: `0x53414d504c45` (`SAMPLE`)
* near-grid slot and sign: `0x4e45474154495645` (`NEGATIVE`)

Before the transform, ID is xored with `0x91e10da5c79e7b1d`. The transform
adds the tag and `0x9e3779b97f4a7c15`, then applies the two
specified xor/multiply rounds and final xor shift in the source. Sampling
uses the `std::uniform_real_distribution<double>` and `std::normal_distribution`
implementations of the compiled C++ standard library. Thus seeds and source are
fixed, while generated normal values are explicitly toolchain-dependent.

Each family has the pinned two- or three-variable formula in `fixtures.cpp`.
For non-log families, the dimension permutation is `k=(n/3+n%3)%3`,
`i=min((k+1)%3,(k+2)%3)`, `j=max(...)`, where `n=regime*8+replicate`.
The log shifts are fixed at 1.1 and 1.2, and its unused fourth coefficient is
not generated. Coefficients are serialized as round-trip binary64 literals.

All three data splits use 128 training and 256 assessment rows. Interpolation
uses sampling seed plus `0x10000`; the outside-box sample uses plus `0x20000`.
The training/interpolation box is [.15,1.6] for log/radical and [-.8,.8]
otherwise. Outside sampling draws from [.02,2.5] or [-1.44,1.44] and rejects a
row unless at least one coordinate lies beyond the interpolation box. The
three replicate modes cycle uniform, average-of-two-uniforms, and clamped
normal sampling (replicates 6 and 7 repeat the first two modes).

Two compile/plumbing smoke fits on the unsalted development generator were
performed before this freeze and are excluded. The frozen nonce above gives
all 240 scheduled cases distinct coefficient and sampling streams from those
smoke fixtures; none of their outcomes informed policy or acceptance choices.

## Arms, fitting and selection

One `fitNonlinearPair()` call is made for each ID, with strict optimized C++20
scalar build, limits `{31,8,2}`, native MSE, default nonlinear-pair tolerances,
and the full dictionary output operators. A subprocess CPU limit of six seconds
is applied to each call. There are no retries. A refusal is a miss in all arms.

The returned expression is frozen before four policies run. A returns it
unchanged. Z/R/D use the pinned `proposals.py` unchanged with `offset` / `simple`
/ `decimal`. Candidate validation uses the ordinary parser, same limits,
operator set, finite training predictions, the nonlinear-pair training probes
and corners, and the default relative L2 residual threshold of 1e-12. Candidate
selection is training-only: iterative `hypot` L2, strict lower score replaces,
so exact ties retain the original or the earliest proposal. No fitting or
test-data access occurs in these policies. All generated proposals, admissions,
scores, and selections are recorded.

Scoring starts only after all training decisions are serialized. Primary
mathematical identity is complete key equality from `canonical.py` on dyadic
and simple-fraction cases. The key interprets each parsed binary64 literal as
its exact rational value; a key match is a sound sufficient identity result
under the canonicalizer's restricted grammar. A mismatch is unresolved unless
the pinned interval checker gives a disjoint enclosure at a valid point.
Binary64 bitwise equality on each split is reported separately. MSE hits are
not equation identity.

The decision rule is unchanged from `JETSON_TASK.md`: R advances only if it
beats both A and Z by at least 16 paired net wins on the 96 primary cases,
both exact two-sided McNemar tests pass Holm adjustment at .05, no A identity
is lost anywhere, there are zero new invalid selected predictions and zero
lost baseline strict hits across 240, and aggregate standalone CPU overhead
versus A is at most 15%. D is descriptive; all D losses and any outside-box
regression for continuous/near-grid cases must be reported. Incomplete runs
are inconclusive, never acceptance.
