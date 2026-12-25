# Nonlinear full-pool replay on the Jetson

Run only with Karl's prospective approval. This is a bounded engineering comparison on the existing 72 synthetic records. Do not generate new IDs, run evolutionary searches, tune against outcomes, access real assessment data, change production code or services, open a PR or merge. Preserve all prior evidence. Publish the sanitized runnable comparison, hashes, controls, measurements, failures, report and reproduction commands on a new investigation branch from current main. Report its SHA and link.

## Inputs and checks

Fetch these branches directly from karlphillip/Genetik in isolated checkouts. Pin each SHA. Use absolute paths throughout.

- D is this directory on the supplied reference commit.
- G is investigation/nonlinear-gradient-confirmation-results-20261225 at 5dee970c27ec0b82751a8c4c743ec1e52aca0c78.
- C is investigation/nonlinear-full-pool-continuation-results-20261224 at 518dbb1853c9598e67c26af2b73f223f7b995955.
- T is investigation/nonlinear-coefficient-tolerance-results-20261225 at eacb10ba445b04a2463d6d200517d5722959c8cb.

Use B for an empty scratch directory. First reproduce the adjacent README audit with its g and t variables, including all 360 supplemental witness results. Do not run the old screen.py schedule. Prepare a clean build.

~~~bash
set -euo pipefail
c="$C/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
python3 -B "$g/prepare.py" "$c" "$t" "$B/src"
cmp "$B/src/schedule.tsv" "$g/schedule.tsv"
python3 -B "$D/stage.py" "$B/src" "$B/variants"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -I"$G/genetik")
g++ "${flags[@]}" "$D/contracts.cpp" -o "$B/contracts"
"$B/contracts"
for u in gradient fresh_pair_screen domain_batch; do
    g++ "${flags[@]}" "$B/src/$u.cpp" -o "$B/$u"
done
for u in guard tree product random; do
    g++ "${flags[@]}" "$B/variants/$u.cpp" -o "$B/$u"
done
mkdir "$B/archive"
tar -xzf "$g/results/fresh-screen-20261225.tar.gz" -C "$B/archive"
root="$B/archive/fresh-screen-20261225"
~~~

The prior experiment used unmodified production headers from 28e9be6b5f930e6ea876e6fa4800df934cc769fb. Check G's genetik tree matches. Inspect generated diffs, log compiler and source hashes. Before measurements commit an executable harness and the fixed comparison plan locally. Unit-test parsing and scoring using existing records. No extra measurements for tuning.

## Five paired arms

Keep 20 generations of 46 recorded offspring each, full-pool training screening, up to 8 retained pairs per generation and two SdivScale starts with 128 loss attempts per fit, gradient tolerance 1e-14 and original step tolerance. Use the same input IDs and schedule as G. Selection must never read target coefficients, family shape tests, held-out scores or boundary results. Freeze the selected expression before independent scoring. Record the two actual fit histories even when a fitted expression is rejected.

| Arm | Pair screen | Refitter | Comparison |
|---|---|---|---|
| A | fresh_pair_screen | gradient | Reproduce archived tighter-gradient policy |
| D | reuse A | guard | Add training-only validity probes before ranking and after each fit |
| T | reuse A | tree | D with diversity over both argument trees and variable indices, ignoring constant values |
| P | product | guard | D plus sin, cos and exp of every distinct unordered product of two columns |
| R | random | guard | D plus the same wrapper count with add, subtract or multiply drawn independently of evolution |

The T arm name is separate from checkout T. P and R append 3 or 9 raw terms per generation before ordinary exact deduplication. R chooses one operator per pair per dataset. Record the draws and overlap with P. Raw counts are matched, unique terms and actual CPU may differ. The source log uses proposal_id -1 for supplements. The old A source header omits the first two fields family and seed. Parse by validated row shape.

Cycle through the six permutations of the A, P, R screens by schedule index modulo six. Within the A block cycle the six permutations of A, D, T fits by index divided by six modulo six. Run serially. Make a separate directory for each screen and a fresh working directory per fit. For each seed use sd="$root/$seed" and family from pair_family in schedule.tsv. Example command forms with screen, pairs, refit and job set for each arm follow.

~~~bash
"$B/$screen" "$family" "$seed" "$sd/trace.tsv" "$pairs"
mkdir "$job"
(cd "$job" && "$B/$refit" "$pairs/full/pair-slots-$seed.tsv" "$sd/seed.tsv" "$sd/caps.tsv" fixed-primary > stdout.tsv 2> stderr.txt)
~~~

The SdivScale row is the result. The driver also writes an internal no-fit row named A. Keep it separate. Validate A pair slots and non-timing outputs against the original gradient archive, including starts, loss counts and expression. Stop for unexplained baseline drift. Missing result or invalid output counts as failure. No resampling, substitutions or repeat measurements.

## Limits and decision

Proposed envelope is 720 local CPU seconds and 1,200 elapsed seconds for all numerical work including replay, validation, failed attempts, scoring and analysis. Compilation and source preparation are separate. Meter child user plus system and supervisor CPU without double counting. Keep a margin for final analysis. At most 216 screen calls and 360 primary refit driver calls. Stop on exhaustion and report partial coverage. For every arm count original trace CPU plus its complete screen and fit child CPU, charging shared work to each arm for comparisons and once in actual execution totals. Retain the six-second per-arm ceiling as a qualification rule. Report any excess as a failure and retain raw results.

Use the original native --score replay and domain_batch probes on frozen winners. Check training, interpolation and wider MSE, finite validity, boundary failure, complexity, CPU and original interval witness results plus the supplemental assessment boxes. Reuse the archived controls and separately score the intended unshifted log/radical control a*x0+b*x1+c on the 36 existing IDs. Preserve the shifted version. No control may enter selection.

Primary hit requires all three MSEs at most 1e-24 and valid boundary probes. Also report raw and qualified 1e-12 hits. Report paired wins, losses, ties by family and pooled for D/A, T/D, P/D, R/D and P/R. Report where the seven missing products, five missed starts and four invalid outputs change. Trace coverage, actual selected starts, rejection reasons, coefficient error where supported and counterexamples. Retain failed cases. No post hoc combined arm.

This is an exploratory falsification study on reused datasets. Consider P for fresh confirmation only if A reproduces, all 72 pairs complete within caps, P preserves all 60 A hits and all A qualified 1e-12 hits, eliminates the four invalid outputs with valid winners and introduces none, gains at least four net primary hits over A and beats both D and R in net primary hits. Report D and T separately even if P fails. Do not infer symbolic identity from numerical accuracy or finite probes. Return the next engineering recommendation before any production change or fresh study.
