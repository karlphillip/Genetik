# Independent review of the polynomial refit screen

**Decision.** Confirm Q as a specialist for quadratic equations. Keep the two-solve policy, the evolutionary baseline and its selection rule unchanged for this comparison. The present evidence does not justify a default change or a general equation-discovery claim.

## What reproduced

The [Jetson evidence](https://github.com/karlphillip/Genetik/tree/a6e415647d02e46ab64edd87e81fc60538444da3/benchmarks/engineering/polynomial_refit_audit_20261223) contains 280 timed rows, four arms on 70 paired inputs. I checked pair keys, search seeds, target text, selections, recorded work, loss and CPU ceilings, and re-expanded the expressions with the archived polynomial checker. The timed rows sum to 2,462.493173 process CPU seconds. All 70 Q scaffolds matched P. The evidence supports the following counts.

| Arm | Joint MSE ≤ 1e-4 /70 | Joint MSE ≤ 1e-12 /70 | Exact real polynomials /35 | Median nodes |
|---|---:|---:|---:|---:|
| B, released search and final refinement | 24 | 7 | 1 | 23 |
| P, signed-unit insertion | 55 | 21 | 1 | 29 |
| Q, separate quadratic refit | 44 | 30 | 20 | 21 |
| R, separate random-basis refit | 25 | 9 | 4 | 23 |

Joint means training and interpolation. Every one of Q's 30 strict hits was on a quadratic-family dataset. The other 40 inputs include five cubic and 35 non-polynomial cases. The checker interprets each binary64 coefficient as an exact rational in a real polynomial. This does not imply identical floating-point execution. The 10 coefficient-difference cases had the same monomials as the target. None of the 30 strict hits establishes general recovery beyond the chosen basis.

The development threshold was global for median nodes and per-family for the two error medians. Q passed with that interpretation. The largest error ratios were 1.033 for interpolation and 1.078 for the wider domain on feynman5. The five-variable interaction case grew from 23 to 31 median nodes, up 34.8%, with strict successes rising from 0/5 to 5/5. A per-family 10% node rule would fail. Workspaces in the source report are estimates.

## Corrections to the narrative

- Q replaced its own baseline on **29** rows. The 30th eligible candidate was poly2 seed 2042132034. Its baseline already had zero training loss and was an exact identity. Q's 20 exact results include that one retained baseline. No accepted Q or R replacement worsened interpolation or wider-domain error versus its own incumbent.
- At 1e-4 Q improved **six** families over B. The raw Q refit passed 1e-4 on 61 inputs and 29 of those were accepted. Hence 32 were left with the incumbent, including the zero-loss case.
- Fixed-work trajectory reproduction and timed-run agreement are different questions. Q and B matched on raw and prepared population hashes and generation-zero RNG in all 70 pairs. Only 43/70 complete trace hashes and 43/70 final RNG hashes matched under CPU stopping. For attribution use each Q run's pre-refit result. The separately timed B is the comparison for total outcomes.
- The two Jetson replay files match each other. Relative to [the x86-64 reference](https://github.com/karlphillip/Genetik/blob/3200a16e927e9f50746443977122ac5ae84409b3/benchmarks/engineering/polynomial_refit_audit_20261223/replay.tsv), 47 of 420 derived rows have different expression strings. Training, interpolation and wider scores differ in 9, 6 and 2 rows respectively. No source-choice or polynomial-class fields differ. The byte-for-byte result applies to Jetson repeats.

## Is a second solve necessary?

I instrumented the pinned builder to expose the coefficients of its first full-basis QR solve in retained-term order. On the same 70 development inputs the x86-64 replay regenerated every signed-unit proposal exactly. It applies the first coefficients directly or solves again on the retained columns. Both variants use the same tree, inputs and constant bound. No evolution, B fallback, fresh data, or threshold-based model selection enters this comparison.

| Standalone proposal | Joint 1e-4 /70 | Joint 1e-12 /70 | Exact /35 |
|---|---:|---:|---:|
| First coefficients on retained terms | 61 | 30 | 17 |
| Refit retained terms | 61 | 30 | 20 |

The refit gained four exact identities and lost one. That is weak evidence for the incremental benefit of a second solve. The larger effect is using fitted magnitudes on a well-chosen support. The comparison does not isolate a speed advantage. See [per-case results](ablation.tsv). NA denotes targets outside the polynomial set.

## CPU opportunity and caution

The public search inside Q used 257.963459 CPU seconds on the 30 inputs whose standalone refit reached the training threshold. That is 41.8% of Q's 616.717426 seconds. These costs identify a possible saving if the polynomial fit ran first. They are not a measured speedup. Running it first changes resource availability and foregoing B removes the incumbent comparison.

A units check illustrates the risk. For a fixed prediction and target rescaled together by 2^-20, every MSE scales by 2^-40. Applying the same absolute cutoff to those scaled recorded errors would make all 70 proposals eligible, with 60 beating their incumbent on training and seven of those worsening wider-domain MSE. This is arithmetic on fixed predictions. Retraining in different units could produce different candidates. Any future early-exit policy needs separate validation with normalized errors, near-constant outputs, noise and out-of-basis controls.

## Reproduce the offline comparison

From the root of this handoff branch with GCC and Python 3, use a fresh scratch directory. The programs read the pinned branch through a Git archive and leave it unchanged. The retained table used x86-64 GCC 14.2. Platform-dependent rounding can change individual literals.

```sh
set -eu
git fetch origin investigation/polynomial-refit-audit-20261223
src=benchmarks/engineering/polynomial_refit_audit_20261223
task=benchmarks/engineering/quadratic_confirmation_20261223
tmp=$(mktemp -d)
git archive a6e415647d02e46ab64edd87e81fc60538444da3 "$src" > "$tmp/evidence.tar"
tar -xf "$tmp/evidence.tar" -C "$tmp"
python3 -B "$task/prepare.py" "$tmp/$src" "$tmp/compare.cpp"
g++ -std=c++20 -O2 -pthread -DNDEBUG -ffp-contract=off -fno-fast-math \
  -Igenetik -I"$tmp/$src" "$tmp/compare.cpp" -o "$tmp/compare"
python3 -B "$task/verify.py" "$tmp/$src" "$tmp/compare" "$tmp/local.tsv"
python3 -B "$task/schedule.py" "$tmp/schedule.tsv"
sha256sum "$tmp/schedule.tsv"
```

[The proposed Jetson assignment](JETSON_TASK.md) is a new development decision. The fresh schedule has not been run.
