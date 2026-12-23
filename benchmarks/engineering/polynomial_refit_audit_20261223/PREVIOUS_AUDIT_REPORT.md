# What the polynomial proposals already contain

The saved P proposals on 30 of 35 polynomial datasets already have the target monomials. Refitting just their coefficients recovered 20 exact real polynomials and 10 with coefficient differences. All 30 reached MSE at most 1e-12 on training, interpolation and the archived wider-domain evaluation. The other five targets contain cubic terms. This is a retrospective x86-64 calculation using saved Jetson proposals. There were no new evolutionary searches or fresh datasets.

## Screen audit

Evidence comes from [the pinned investigation](https://github.com/karlphillip/Genetik/tree/85fa540069680c27e5e220ecbd2e1d0cd8cd7d52/benchmarks/engineering/polynomial_challenger_20261222). The following distinctions affect what can be inferred from its 350 development runs and 70 pilot runs.

1. In [the development driver](https://github.com/karlphillip/Genetik/blob/85fa540069680c27e5e220ecbd2e1d0cd8cd7d52/benchmarks/engineering/polynomial_challenger_20261222/polynomial_challenger_probe.cpp#L384-L404), C calls the released provider, as B does. The compact routine in the included file does not run for C. B and C match on initializer status, work, provided expressions, generation-zero best and generation-zero RNG hash in 70/70 primary and 14/14 pilot pairs. They returned identical final expressions in 65/70 primary pairs. Timing can change evolutionary work. Do not compare this C to the real compact arm in the older 1,200 rows.
2. The [time callback](https://github.com/karlphillip/Genetik/blob/85fa540069680c27e5e220ecbd2e1d0cd8cd7d52/benchmarks/engineering/polynomial_challenger_20261222/polynomial_challenger_probe.cpp#L408-L425) returns true. The [search marks this as cancellation](https://github.com/karlphillip/Genetik/blob/af87452c95fe24a72ca93553be9a0dd29b75bac8/genetik/SymbolicRegression.hpp#L796-L798) and [skips final refinement](https://github.com/karlphillip/Genetik/blob/af87452c95fe24a72ca93553be9a0dd29b75bac8/genetik/SymbolicRegression.hpp#L1080). Every one of the 420 rows records zero final-refinement attempts. The earlier compact study used a phase limit and recorded positive attempts on 1,152/1,200 runs. The new rows lack stop reasons, so zero work alone cannot identify each individual stop.
3. [P and R insert a candidate](https://github.com/karlphillip/Genetik/blob/85fa540069680c27e5e220ecbd2e1d0cd8cd7d52/benchmarks/engineering/polynomial_challenger_20261222/polynomial_challenger_probe.cpp#L302-L316) and consume extra ordinary initialization draws where needed. They change the population. A matching generation-zero RNG hash does not give a comparison against an independently preserved B result.
4. The 10-second joint 1e-4 counts reproduce, including P versus B at 27 wins and 1 loss, and P versus R at 11 wins and 1 loss. On poly3_cubic all five arms have 2/5. On poly5_interactions P has 1/5 and A, B, C and R have 0/5. The latter differs from the handoff summary.

## Offline calculation

[The builder](https://github.com/karlphillip/Genetik/blob/85fa540069680c27e5e220ecbd2e1d0cd8cd7d52/benchmarks/engineering/polynomial_challenger_20261222/polynomial_challenger_probe.cpp#L217-L236) uses the sign of each fitted coefficient to emit a unit constant. That loses the magnitude. Terms can also be dropped to meet tree limits, so the original full-basis coefficients may no longer fit the retained terms.

For each of 70 paired inputs, take the last provided expression from P and R. It is the challenger, after any retained released candidate. Verify linearity in the signed unit constants. Keep tree shape, variables and operators fixed. Build one design column per constant by setting that coefficient to 1 and the rest to 0. Fit with Genetik's Householder solver on training rows alone. Decline the entire proposal if a coefficient exceeds the existing magnitude limit of 2. All P fits returned, 9 R fits declined. No extra intercept, term selection, local search or target coefficients enter the solve.

The program regenerates the same synthetic splits and verifies the target text. It remeasures the archived B final expression for every pair. On this host all three B scores matched their archived doubles on all 70 datasets. The replay script tolerates small cross-platform variation. The two selection rules below use training loss only and keep B on ties. Both were examined after seeing the development evidence. No additional assessment data entered the study.

| Method | Joint 1e-4 /70 | Joint 1e-6 /70 | Joint 1e-12 /70 | Exact polynomials /35 | Median nodes returned |
|---|---:|---:|---:|---:|---:|
| Archived B | 23 | 6 | 2 | 1 | 23 |
| Archived P | 49 | 9 | 2 | 1 | 29 |
| Archived R | 39 | 9 | 3 | 1 | 27.5 |
| Pfit alone | 61 | 33 | 30 | 20 | 29 |
| Rfit alone | 10 | 6 | 3 | 3 | 21 |
| Ppick, lower train MSE of B and Pfit | 62 | 33 | 30 | 20 | 28 |
| Rpick, lower train MSE of B and Rfit | 30 | 11 | 5 | 4 | 23 |
| Pstrict, require improvement and train MSE ≤ 1e-12 | 43 | 30 | 30 | 20 | 21.5 |
| Rstrict, same restriction | 24 | 8 | 5 | 4 | 23 |

Joint means both training and interpolation. Declines count as misses for the standalone fits and preserve B for selection. Exact refers to rational expansion interpreting binary64 constants as real numbers. It does not imply identical floating-point execution. The checker uses eight variable coordinates even when a particular target omits variables. Only the seven polynomial families enter its denominator. No non-polynomial identity is claimed.

Ppick selects the refit 60 times. Only 44/70 meet 1e-4 on all three splits. On lograd2 the median wider-domain MSE moves from 1.048e-4 to 1.416e-4. Pstrict selects it 29 times, always on quadratic-family datasets, preserving B on all 35 non-polynomial cases and all five cubic cases by construction of this retrospective selection. This cannot guarantee protection on future data. The wider-domain sample includes points inside the training range. Five datasets per family, the fixed support library and reuse of exploratory evidence limit generalization. Absolute MSE thresholds are scale-sensitive.

The selection rows reuse B's complete historical search. They exclude incremental fitting and scoring costs and B itself ran without final refinement. They provide no matched-CPU result or production qualification. The QR routine uses long double internally. Jetson and x86-64 may round differently, so compare coefficient residuals and numerical results as well as exact counts.

## Reproduction

Use an isolated checkout of this audit branch. The command below exports only the pinned evidence directory into disposable storage. The replay creates a new file without overwriting existing results.

```sh
set -eu
git fetch origin investigation/polynomial-challenger-20261222
source_sha=85fa540069680c27e5e220ecbd2e1d0cd8cd7d52
src=benchmarks/engineering/polynomial_challenger_20261222
audit=benchmarks/engineering/polynomial_refit_audit_20261223
scratch=$(mktemp -d)
git archive "$source_sha" "$src" > "$scratch/source.tar"
tar -xf "$scratch/source.tar" -C "$scratch"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik -I"$scratch/$src" "$audit/refit.cpp" -o "$scratch/refit"
python3 -B "$audit/audit.py" "$scratch/$src" "$scratch/refit" "$scratch/replay.tsv"
```

The reference replay.tsv contains 420 derived rows, six calculations per primary dataset. Pilot and older compact runs are used only for the audit. On x86-64 with GCC 14.2 the second replay was byte-identical. An independent expansion using sorted lists of variable factors and exact rational constants gave the same 20 exact, 10 coefficient-only and 5 different-support classifications on the 35 polynomial Pfit records. The next development comparison is in [JETSON_TASK.md](JETSON_TASK.md).
