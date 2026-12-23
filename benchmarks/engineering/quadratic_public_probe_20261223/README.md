# Quadratic proposals after symbolic regression

This is an isolated engineering diagnostic against Genetik af87452c95fe24a72ca93553be9a0dd29b75bac8. It changes no production code. The proposed next development comparison is in [JETSON_TASK.md](JETSON_TASK.md).

## Which improvements actually reach the user?

The [standalone Jetson evidence](https://github.com/karlphillip/Genetik/tree/7e760c6d07ab781acf42ab60dfc9e4984f061a09/benchmarks/engineering/quadratic_factor_probe_20261223) contains 280 cases. The retained Fraction checker treats each binary64 coefficient as an exact rational. It tests equality over the reals. Execution rounding may differ.

| Recount across the same archived inputs | Accepted | Exact identities among accepted |
|---|---:|---:|
| Unfactored | 115 | 71 |
| One shared factor permitted | 120 | 72 |

All 115 existing accepted expressions were preserved. One of the five additional proposals was exact, poly5_sparse seed 1194572057. Four had correct support and coefficient differences. Factoring was attempted on 108 inputs, including 103 that ultimately declined. The raw factored flag alone cannot count successes.

I joined the scores to the [earlier Q arm](https://github.com/karlphillip/Genetik/tree/b6f4b527c9ad38681257d9de6e1feb3ef0bfb749/benchmarks/engineering/quadratic_confirmation_20261223) by workload and dataset seed, checking identical target text. In a score-only projection, 118 proposals pass the old absolute training gate of 1e-12 and beat Q's pre-proposal incumbent. Two poly2 incumbents already scored zero. One tied the new fit and the other beat it. The published checker recognizes 71 projected final identities on the 120 quadratic targets versus 70 for the earlier Q. One preserved incumbent at seed 1129033272 contains sqrt(1) and also simplifies to the target by hand. It stays outside the checker count. This projection compares stored training scores with different scoring implementations and ignores compute availability. It does not measure a new run.

## Standalone contract probes

[before.tsv](before.tsv) and [after.tsv](after.tsv) use the pinned fitter and a temporary variant built by [prepare.py](prepare.py). Seven of nine controls disagreed with the desired integration contract originally. All nine passed after correction.

- Tight depth and arithmetic budgets threw length errors on the second scaffold build. The variant converts these to explicit declines. A constant ceiling below one also threw because the scaffold uses signed units. It is conservatively unsupported.
- Factoring x + x² under a seven-node, depth-four limit produced a legal depth-four tree carrying maxDepth seven. It now retains the original limits throughout.
- An all-zero response and a work cap exhausted by the response scan each reported zero despite 120 charged rows. Both report 120 now. The variant checks column and workspace limits before constructing the basis and uses the immutable native problem's existing row validation.
- A mean-absolute-error problem previously received a least-squares fit. This smoke restricts eligibility to native unweighted MSE. This is a proposed scope restriction.
- Two deliberate negative controls **still pass the fitter**. On 120 observations drawn from just −1, 0 and 1, the cubic x³ fits x perfectly. At 2 the proposal predicts 2 while the answer is 8. Even with 120 distinct sites, x + 1e-7 x³ passes as a line. A normalized residual is evidence of training fit only.

The corrected standalone suite passed including 100 expanded controls. Release and ASan/UBSan passed the nine boundary tests. A same-machine original versus corrected replay produced byte-identical 280-row archives, SHA-256 2e8a7e9f46eb0ba511bb41713f93f61e9275397edaf78abe0d38d3b205d16ce8. Relative to the archived Jetson file, six rows differed numerically, including two one-ULP coefficient differences at poly3_correlated seed 1189003421 and poly2 seed 1384411037. Dispositions were unchanged. Platform, compiler and flags differ. No single cause was isolated.

## Public search smoke on x86-64

[public.cpp](public.cpp) calls the released symbolicRegression() once per family, with its released constructor, final refinement, population 48 and at most four generation attempts. A separate wrapper offers a training-only quadratic alternative after a generation stop. It uses remaining initializer work and one objective evaluation on success. A strict improvement and raw MSE at most 1e-12 are required in addition to the fitter's normalized rule. Held-out data are generated after selection. The released search result stays intact. The wrapper verifies unchanged RNG engine state, direct incumbent-score replay and budget accounting. The specialist has separate internal work units for its fitting and residual calculations.

The two [14-case runs](public.tsv) matched byte for byte. One exact training stop skipped the proposal, eight declined and five replaced the incumbent. All five replacements had interpolation MSE below 4e-33. The checker proved exact identities for poly5_sparse and poly5_interactions. It found coefficient differences on poly3_sparse, poly3_correlated and sparsepoly8. The unchanged poly2 incumbent contains log(1) and simplifies to the target manually. The checker leaves it unresolved.

This is one synthetic dataset per family. No successful public proposal used factoring here. The wider samples overlap the training domain. There is no matched-time benefit estimate, cross-platform equivalence claim, or production qualification. Keep the fitter optional and preserve evolution. Measure its incremental value against the earlier quadratic approach and the released baseline.

## Reproduction

Run in Bash from the root of this branch. The public API screen was measured on ARM64 Jetson using GCC 13, C++20 Release, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`. The retained header is the exact corrected fitter input used for the screen; `prepare.py` is only a comparison aid to regenerate it from the pinned prototype. Both prior commits remain read-only. Temporary outputs go into a fresh user-owned directory.

```bash
set -euo pipefail
git fetch origin investigation/quadratic-factor-probe-20261223 investigation/quadratic-confirmation-20261223
d=benchmarks/engineering/quadratic_public_probe_20261223
a=benchmarks/engineering/quadratic_factor_probe_20261223
b=benchmarks/engineering/quadratic_confirmation_20261223
tmp=$(mktemp -d)
git archive 7e760c6d07ab781acf42ab60dfc9e4984f061a09 "$a" | tar -xf - -C "$tmp"
git show "b6f4b527c9ad38681257d9de6e1feb3ef0bfb749:$b/results/confirmation_runs.tsv" > "$tmp/q.tsv"
src="$tmp/$a"
python3 -B "$d/prepare.py" "$src/quadratic_fitter.hpp" "$tmp/quadratic_fitter.hpp"
cxx=(g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Igenetik)
"${cxx[@]}" -I"$src" "$d/boundary.cpp" -o "$tmp/original-boundary"
rc=0
"$tmp/original-boundary" > "$tmp/before.tsv" || rc=$?
test "$rc" = 1  # expected original failures
"${cxx[@]}" -I"$tmp" "$d/boundary.cpp" -o "$tmp/boundary"
"$tmp/boundary" > "$tmp/after.tsv"
"${cxx[@]}" -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -I"$tmp" "$d/boundary.cpp" -o "$tmp/san"
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 "$tmp/san" > "$tmp/san.tsv"
cmp "$tmp/san.tsv" "$tmp/after.tsv"
cp "$src/standalone_test.cpp" "$src/archived_q_replay.cpp" "$tmp/"
"${cxx[@]}" -I"$tmp" "$tmp/standalone_test.cpp" -o "$tmp/controls"
"$tmp/controls" > "$tmp/controls.tsv"
for variant in "$src" "$tmp"; do
  "${cxx[@]}" -I"$variant" -I"$src" "$variant/archived_q_replay.cpp" -o "$tmp/replay"
  "$tmp/replay" "$src/reference/fresh_q_supports.tsv" "$variant/local-replay.tsv" 49480d3794dc361035de72de0eaaa412b6d3d069
done
cmp "$src/local-replay.tsv" "$tmp/local-replay.tsv"
python3 -B "$src/exact_polynomial_check.py" "$tmp/local-replay.tsv" > "$tmp/class.tsv"
"${cxx[@]}" -I"$tmp" -I"$src" "$d/public.cpp" -o "$tmp/public"
"$tmp/public" > "$tmp/public.tsv"
"$tmp/public" > "$tmp/repeat.tsv"
cmp "$tmp/public.tsv" "$tmp/repeat.tsv"
python3 -B "$d/audit.py" "$src" "$tmp/q.tsv" "$tmp/public.tsv" > "$tmp/audit.tsv"
echo "$tmp"
```


The recorded 210-run Jetson outputs are `results/screen.raw.tsv` and
`results/screen.supervisor.tsv`. They are not recreated by the short smoke
command above. Recompute the checked tables from those retained records with:

```bash
python3 -B benchmarks/engineering/quadratic_public_probe_20261223/analyze.py \
  benchmarks/engineering/quadratic_public_probe_20261223/results/screen.raw.tsv \
  benchmarks/engineering/quadratic_public_probe_20261223/results/screen.supervisor.tsv \
  /tmp/quadratic-public-analysis \
  benchmarks/engineering/quadratic_public_probe_20261223/results/analysis/rescored.tsv
```
