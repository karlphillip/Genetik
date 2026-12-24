# Nonlinear feature assembly on archived offspring

## Result

This bounded offline screen tested whether nonlinear terms that were absent from individual archived offspring could be assembled from terms exposed by the same committed generation. It used the four retained log/radical and three-variable exponential-product trajectories (two seeds per family; 80 batches of 46 pre-fit offspring). It did not launch a search or generate a dataset.

The screen **does not meet the frozen feasibility criterion**. Guided assembly produced one exponential-product winner with train and interpolation MSE below `1e-8`, and lower extrapolation MSE than both the archived incumbent and random-pair result for that seed. No log/radical guided winner reached the required train/interpolation `1e-8` threshold. All twelve selected models (archived B, guided, and random for four trajectories) were disproved as real-function identities by the supplied interval-counterexample checker. Thus these are numerical improvements/approximations, not recovered generating equations.

Guided pairing did not show a reliable advantage over random pairing. There are only two correlated archived datasets per family, and the arms share their training-ranked top-32 term pool and best single-term anchor. This comparison tests conditional partner ranking after that shared screen; it does not test fully random term generation or random feature retention.

## Independent reproduction and inputs

The preliminary reference branch is pinned at [`dc71ff41d5bc6d0d539f884f98c5081bf28f03b6`](https://github.com/karlphillip/Genetik/tree/dc71ff41d5bc6d0d539f884f98c5081bf28f03b6). The structural trace source is pinned at `fec7d48342e081314035a360cc64a17eaf7210b6`. This investigation is based on `origin/main` commit `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.

The adjacent checks replay the preliminary trace audit and its independent edit enumeration. Both matched byte-for-byte. The C++ replay independently parses and scores the native postfix expressions and matches all 25 audited family/stage summaries (15,541 parsed stage expressions; 15,441 selected A/B/C rows); the intentionally malformed split-argument control is rejected. Archived B predictions were reconstructed from the pinned driver and verified on training, interpolation, extrapolation and identity-challenge rows. The retained archive inputs are protected by [`results/ARCHIVE-INPUTS.SHA256SUMS`](results/ARCHIVE-INPUTS.SHA256SUMS), a path-adjusted subset of the prior archive manifest retained as [`SOURCE-SHA256SUMS`](SOURCE-SHA256SUMS). The generated screen outputs are separately hashed by [`results/ASSEMBLY-OUTPUTS.SHA256SUMS`](results/ASSEMBLY-OUTPUTS.SHA256SUMS).

Commands from the repository root:

```sh
set -eu
d=benchmarks/engineering/nonlinear_argument_coverage_20261224
(cd "$d" && sha256sum -c results/ARCHIVE-INPUTS.SHA256SUMS)
python3 -B "$d/audit.py" | diff -u "$d/audit.txt" -
python3 -B "$d/check_edits.py" | diff -u "$d/edits.txt" -
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -I genetik \
  "$d/assembly_screen.cpp" -o /tmp/genetik-assembly-screen
/tmp/genetik-assembly-screen "$d/results" \
  > "$d/results/assembly-raw.tsv" 2> "$d/results/assembly-time.txt"
python3 -B "$d/analyze_assembly.py" > "$d/results/assembly-summary.txt"
python3 -B "$d/classify_outputs.py" > "$d/results/assembly-witness-summary.txt" 2>&1
python3 -B "$d/test_assembly.py"
python3 -B "$d/verify_screen_replay.py" /tmp/genetik-assembly-screen
g++ -std=c++20 -O2 -I genetik "$d/native_structure_crosscheck.cpp" \
  -o /tmp/genetik-native-structure-check
/tmp/genetik-native-structure-check \
  benchmarks/engineering/equation_discovery_20261221/results/runs.tsv \
  benchmarks/engineering/equation_discovery_20261221/results/stages.tsv \
  > "$d/results/native_audit.txt"
python3 -B "$d/verify_native_replay.py"
```

The scorer and all candidate choices see training observations only. Interpolation and broader, domain-valid extrapolation rows are generated and scored after one winner per trajectory/arm is selected. Identity challenges and interval counterexamples are post-selection diagnostics. The reference formula is used offline to classify structures and assess mathematical identity; it is not passed to candidate generation or selection.

## Frozen policy and resource use

[`PLAN.md`](PLAN.md) records the policy before this screen. Each of the 80 generations contributes 46 archived pre-fit offspring. Their positional subtrees seed legal unary argument proposals for `sin`, `cos`, `log`, `exp`, and `sqrt`; bare variables also receive the fixed `{-1,-0.5,0.5,1}` shift/scale starts. Trees preserve operand order and must satisfy 31-node, depth-8, strict-FP, constant-bound and domain checks. Exact serialized terms are deduplicated in stable first-occurrence order.

Each finite term gets one training-only affine single-term fit using Genetik's bounded, pivoted Householder least-squares implementation. The best 32 by training SSE reduction (then node count and exact key) form a shared pool. The best single term anchors each pool. All other anchor/partner combinations receive the same conditional centered two-predictor screening. Guided chooses up to eight best conditional partners. The random control samples up to eight partners without replacement from that same list, with `splitmix64(search_seed ^ generation_index ^ 0xA55E4B1D)`. Both arms attempt exactly the same number of joint Householder fits per batch and use the same materialization checks, ordinary objective scorer and `fitConstants` cap (128 attempts per finalist). Selection across batches is by training MSE, then node count and deterministic expression order; archived B is a fallback and contextual comparison.

The existing `PostSearchLinearCombination` component was reviewed. It consumes ordinary search/Pareto results and its public policy cannot directly express generation-batch subtree terms with this fixed-anchor/random-partner control. The screen therefore reuses the bounded Householder solver and applies the same affine two-term least-squares form offline, then verifies each materialized expression through the ordinary Genetik objective. It does not modify production behavior.

Observed process CPU was **13.539 s**, elapsed **13.576 s** (80/80 batches; no cap hit), far below the authorized 300 CPU / 600 elapsed seconds. Breakdown summed over batches: generation `0.581 s`; feature evaluation and all single-term solves `10.835 s`; conditional pair screening `0.152 s`; guided joint pair solves `0.867 s`; random joint pair solves `0.864 s`; guided final refinement `0.108 s`; random final refinement `0.107 s`. Small wall/process-clock residual and measurement overhead are included in the whole-screen number. Refinement consumed 2,835 guided and 2,856 random training-loss attempts. The expensive stage is repeated term evaluation/single-term Householder fitting, not pair ranking.

Across all batches: 3,680 offspring; 218,590 generated term occurrences; 20,428 exact-unique terms; 198,162 exact duplicates; 5 construction exceptions; 4,545 domain-invalid unique terms; 15,883 valid feature vectors; 9,790 single-term legal fits; 6,011 single-fit rejects; 82 single-model failures; 2,560 top-32 slots; 2,480 partner screens; 640 guided and 640 random exact pair trials; 606 guided and 584 random legal joint pair fits. These are counts, not a claim that guided and random consume exactly equal CPU.

## Paired outcomes

MSE values below are independent of target scaling and are the ordinary binary64 evaluator results. Each cell is `training / interpolation / extrapolation MSE`; node/depth follows.

| Family / seed | Archived B | Guided | Random-pair control |
|---|---|---|---|
| log/radical / 2026127101 | `7.4783e-4 / 2.9626e-3 / 1.7379e-3`; 10/6 | `3.3171e-5 / 2.6998e-4 / 4.4394e-4`; 19/7 | `3.4029e-5 / 4.3055e-4 / 3.8643e-4`; 15/6 |
| log/radical / 2026127102 | `5.4725e-3 / 3.1830e-3 / 3.8914e-2`; 16/5 | `1.3033e-4 / 3.9311e-5 / 2.3411e-4`; 17/7 | `1.3639e-4 / 4.5676e-5 / 2.7547e-4`; 17/7 |
| exp product / 2026128101 | `4.6743e-3 / 2.3027e-3 / 6.4143e-3`; 10/4 | `1.1704e-7 / 6.9743e-8 / 6.6122e-7`; 17/7 | `2.5872e-7 / 1.5451e-7 / 1.4624e-6`; 17/7 |
| exp product / 2026128102 | `5.6366e-3 / 7.4795e-3 / 8.9102e-2`; 7/3 | `7.4577e-6 / 4.3100e-6 / 6.2084e-3`; 13/5 | same errors and size as guided; operand order differs |

Within the four paired datasets, guided versus random had lower training and interpolation error on 3, higher on 0, and a tie on 1. Extrapolation was lower on 2 and higher on 2. The apparent tiny `3-0-1` edge is descriptive only: four observations cannot establish a dependable advantage, and assessment error is not used to select the winner.

The frozen feasibility condition is missed because the log/radical family has no guided winner at joint train/interpolation MSE `<=1e-8`. The exponential-product seed `2026128101` does meet that numerical condition and improves extrapolation over B and random. Across all four guided winners, joint train/interpolation recovery counts are 2 at `1e-4`, 2 at `1e-6`, 2 at `1e-8`, and 0 at `1e-12`; all two `<=1e-8` records are exponential-product, and these remain interval-disproved. These are threshold counts, not symbolic recovery.

Representative final expressions:

```text
log guided, seed 2026127101:
0.29067489073798813
 + 0.98299245842191174 * sqrt((0.875 + x0) + x1)
 + 0.34822500965146408 * log((x0 + 1.25) + 0.5)

exp guided, seed 2026128101:
-0.056713620399238683
 + 0.89422872572078993 * exp((x0 * 0.375) * x1)
 - 0.30140045397188581 * sin(x2 * -0.5)
```

The latter is numerically close on these scores, but an interval point disproves real-function identity. Its recovered terms and coefficients also differ from the generating expression. No strict binary64 identity claim is made.

## Component attrition and causal limits

The archived whole offspring contained both target call shapes in 0/40 log batches and 0/40 exponential batches. The enumerated training-valid term pool contained both shapes in 40/40 log batches but only 15/40 exponential batches. For log/radical, both required call shapes were individually fit-legal in all 40 batches, yet the top-32 single-term cutoff retained both in only 1/40. Neither selected log pair contained both target call shapes. This is the earliest repeated loss of those available log components: individual whole-expression fit ranking.

For exponential-product, both calls co-occurred in the valid term pool in 15/40 batches, remained together in the top-32 in 15/40, and were selected as a pair in 7/40 guided versus 6/40 random batches. This shows some complete call assembly, not recovery of the exact target. One finalist per arm and trajectory eventually contained both calls for seed `2026128101`; none did for seed `2026128102`.

Provenance is based on exact call shapes with literal values ignored and commutative/associative arithmetic normalization only. In exponential batches the two component shapes came from 102 and 187 proposal IDs respectively. Both were attributable to at least one same offspring source in 6/40 batches. Across 4 guided and 3 random selected target-call pairs, the feature pair source sets were disjoint in those respective counts. The log tally (1,140 and 461 source proposal IDs) is larger because each call shape has many terms/locations; each log batch had a common source offspring with both wrap-capable arithmetic arguments. This does **not** mean an original offspring already held both exact target-call expressions; its whole-expression union measure remained zero for log. Source attribution does not infer lineage or functional equivalence.

The screen demonstrates that bounded unary feature construction and two-feature fitting can reduce error on these archived datasets. It does not establish that the generated term was uniquely responsible, that a future evolutionary run would preserve it, or that the weak guided/random difference is causal. It also does not test argument structures outside arithmetic subtrees of the archived offspring plus the fixed unary shift/scale starts.

## Recommendation

Do not integrate a production operator based on this screen. The task's “one successful guided family” condition was met for exponential-product, but the explicit all-family feasibility gate failed on log/radical and the witness checker disproved every selected expression. The most useful next *diagnostic*, if separately authorized, is not another broad search: use a small training-only archive retaining structurally distinct valid log/radical terms through the top-32 stage, then compare a fixed number of joint fits to the same random control. Acceptance should require a fresh, paired dataset set, correct real-function identity witnesses for any equation-discovery claim, held-out gains, and a demonstrated gain over the matched random control. This proposal is falsifiable; the present four datasets do not justify selecting it as a production change.

## Artifacts

- [`PLAN.md`](PLAN.md): frozen assembly policy.
- [`assembly_screen.cpp`](assembly_screen.cpp): standalone strict-FP screen.
- [`results/assembly-raw.tsv`](results/assembly-raw.tsv): all 80 batch rows and 12 final outputs.
- [`results/assembly-terms.tsv`](results/assembly-terms.tsv), [`assembly-term-sources.tsv`](results/assembly-term-sources.tsv), [`assembly-shortlist.tsv`](results/assembly-shortlist.tsv), [`assembly-pairs.tsv`](results/assembly-pairs.tsv): full term, provenance, shortlist and pair records.
- [`results/component-attrition.tsv`](results/component-attrition.tsv) and [`component-provenance.tsv`](results/component-provenance.tsv): target-shape audit performed offline.
- [`results/assembly-witnesses.jsonl`](results/assembly-witnesses.jsonl): one-sided interval counterexamples for selected outputs.
- [`test_assembly.py`](test_assembly.py) and [`verify_screen_replay.py`](verify_screen_replay.py): record integrity and deterministic replay checks.

No production algorithms, defaults, public APIs, search traces or benchmark infrastructure were changed.
