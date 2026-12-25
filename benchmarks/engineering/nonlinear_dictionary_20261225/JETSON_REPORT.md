# Jetson nonlinear reserve/dictionary confirmation

This report records the completed fresh screen. `README.md`, `JETSON_TASK.md` and `REPRODUCE.md` are preserved as the frozen pre-execution brief and reference reproduction material; the README's statement that the prospective screen had no results described the state before this run.

## Decision

The frozen primary acceptance criteria **do not pass**. On the 36 fresh `sin_product` and `cos_product` datasets, fixed-population reserve policy H gained only 3 strict numerical hits over matched-random J (exact two-sided paired p = 0.25), and lost one net strict hit to P (1 win, 2 losses; p = 1.0). Holm-adjusted p-values are 0.50 for H/J and 1.00 for H/P. H did not meet the required six-net-hit advantage over either comparator. It also had a net strict loss to P on `sin_product` alone (7/18 versus 8/18). The experiment supports no production change.

The evidence does support a **next experiment, not an integration decision**: test a deterministic-first nonlinear dictionary with a training-only abstention/fallback into ordinary evolutionary search. The fixed dictionary X reached exactly the same 18/18 strict `exp_product` outcomes as H with about 14x less CPU for that family. X was also close on the new `sin_product` family (6 versus H's 7), but could not solve `exp_sum` or `nested`; H's population-derived primary candidates supplied 7 `exp_sum` numerical hits where X supplied none. Thus the useful components are complementary. The direct public search return itself had zero strict or loose numerical hits across the 432 D/P/H/J calls, so more evolutionary search alone is not the best-supported first change. A fallback design should be measured before deciding whether evolution is needed per problem.

## Reproduction and pins

- Investigation source: `investigation/nonlinear-dictionary-20261225` at `3afe91cfc8c7a7cbed72eb6e92201da189b88ddd`.
- Archived public-reserve evidence: `investigation/nonlinear-public-reserves-results-20261225` at `a52e8a8df26c7b87ee16af51ed75a37228c5ca79`.
- Both use Genetik `origin/main` base `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. The reference worktree is detached and unchanged. Production headers were not edited.
- Jetson: `aarch64`, Linux `6.8.12-1021-tegra`, GCC 13.3.0, Python 3.12.3. Release flags: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`.
- The original source package is still checked by its frozen `SHA256SUMS`; all checks passed before the panel. `results/jetson-20261225/` holds the new raw data, and `JETSON_SHA256SUMS` checks the report and added evidence.

From the root of this worktree, with a new writable output directory:

```bash
set -euo pipefail
d="$PWD/benchmarks/engineering/nonlinear_dictionary_20261225"
a="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_public_reserves_20261225"
out="$OUT"
test "$(git -C "$ARCHIVE_ROOT" rev-parse HEAD)" = a52e8a8df26c7b87ee16af51ed75a37228c5ca79
(cd "$a" && sha256sum --strict -c "$d/ARCHIVE.sha256")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
bash "$d/build.sh" "$PWD" "$out/bin"
python3 -B "$d/check.py" "$out/bin"
python3 -B "$d/fresh.py" schedule | cmp - "$d/schedule.tsv"
python3 -B "$d/replay.py" fit "$a" "$out/bin" "$out/replay"
python3 -B "$d/replay.py" score "$a" "$out/bin" "$out/replay"
python3 -B "$d/shadow.py" "$a" "$out/bin" "$out/replay"
python3 -B "$d/audit.py" "$a" "$out/bin" "$out/replay" > "$out/replay/summary.json"
diff -u "$d/results/summary.json" "$out/replay/summary.json"
python3 -B "$d/fresh.py" run --bin "$out/bin" --out "$out/panel" --cpu 2100 --wall 3000
python3 -B "$d/fresh.py" score --bin "$out/bin" --out "$out/panel" --scores "$out/panel/scores.tsv"
python3 -B "$d/summarize.py" "$out/panel/scores.tsv" > "$out/panel/summary.json"
```

For exact fresh-panel commands, including inspection, see [JETSON_REPRODUCE.md](JETSON_REPRODUCE.md). For the post-hoc stage audit and complexity table, compile `inspect.cpp` with the same strict flags, then run:

```bash
python3 -B "$d/analyze_jetson.py" "$out/panel" "$out/bin" "$out/analysis"
```

The exact schedule, panel outputs, scorecard, interval witnesses, complexity records, stage attribution and operator draws are retained under `results/jetson-20261225/`. No assessment rows are stored; fixture seeds and the compiled fixture generator recreate the synthetic data.

## Independent archived reproduction

The pinned archive and investigation source checksums verified. The Jetson replay independently refit the 120 archived X datasets from the archived training bytes, rescored the resulting candidates, reran the 120 H shadow continuations from archived D primary candidates, and reran the witness/paired audit. The generated `summary.json` was byte-identical to the archived summary. All 120 training hashes matched, all refit/shadow calls remained under the six-CPU-second process cap, and the reported 92/96 product numerical hits for X and H were reproduced. The reconstructed P-vs-R random operator table and its paired breakdown also matched. This is a replay of the archived panel, not fresh evidence.

The disposable preflight passed all fixture, schedule, protected-path, shadow, binding, score and corrupted-output checks. It exercised the actual public API for D/P/H/J and the fixed dictionary executable for X. D/P/H/J had identical generation, evaluation, RNG and primary-fit records per dataset. The scorer regenerated training bytes and independently evaluated candidates on separate interpolation/wide rows and boundary/corner probes. Invalid outputs remain misses. One external launch wrapper initially named nonexistent `/usr/bin/time`; it exited 127 before Python ran and created no case. The unchanged runner was then launched once using Bash `time -p`; all scheduled calls completed without retries.

## Frozen panel

There are 108 distinct datasets, 18 in each of six families. The 36 primary new-product datasets are `sin_product` and `cos_product`; other families are replication or guardrails. Three-variable pair location and three input-generation modes are balanced within families. Each dataset has 128 training, 256 interpolation and 256 outside-box observations. Training is in `[-0.8,0.8]^3` or `[0.15,1.6]^2`; wider checks are in `[-1.44,1.44]^3` or `[0.02,2.5]^2`. Modes are uniform, mean-of-two uniform draws, and clipped normal. Positive coefficients are independently drawn in `[0.3,0.9]`. No noise robustness is claimed.

Targets:

| Family | Generating law |
|---|---|
| `sin_product` | `a sin(b x_i x_j) + c exp(d x_k)` |
| `cos_product` | `a cos(b x_i x_j) + c sin(d x_k)` |
| `exp_product` | `a exp(b x_i x_j) + c sin(d x_k)` |
| `log_radical` | `a log(x0 + 1.1) + b sqrt(x1 + 1.2) + c` |
| `exp_sum` | `a exp(b (x_i + x_j)) + c sin(d x_k)` |
| `nested` | `a sin(b cos(x_i + x_j)) + c exp(d x_k)` |

Every arm ran once for every dataset, in the frozen balanced order, at a six-process-CPU-second limit. Each D/P/H/J search used the same 20 committed generations, 48-member population and seed; the runner checked the protected path exactly. X had no population or seed-dependent variation. J drew one add/subtract/multiply argument operator per variable pair from a seed-derived stream and held the draw fixed across its wrappers. Training data alone selected candidates and triggered reserves.

## Outcomes

A strict numerical hit requires finite, valid axis/corner evaluations and each of training, interpolation and wider MSE at most `1e-24`. Loose uses `1e-12` with the same conditions. The score is not a symbolic-identity test.

| Family (n=18) | D strict / loose | P | H | J | X |
|---|---:|---:|---:|---:|---:|
| `sin_product` | 4 / 7 | 8 / 12 | 7 / 13 | 4 / 8 | 6 / 13 |
| `cos_product` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `exp_product` | 11 / 11 | 15 / 15 | 18 / 18 | 12 / 12 | 18 / 18 |
| `log_radical` | 18 / 18 | 18 / 18 | 18 / 18 | 18 / 18 | 16 / 16 |
| `exp_sum` | 7 / 7 | 7 / 7 | 7 / 7 | 13 / 13 | 0 / 0 |
| `nested` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| **All (n=108)** | **40 / 43** | **48 / 52** | **50 / 56** | **47 / 51** | **40 / 47** |

`invalid` counts are separate from numerical misses: D 3, P 2, H 2, J 1, X 0 overall. H and P had equal invalid counts family-by-family (both two in `exp_sum`, zero elsewhere), so H has no additional invalid selected winner against P.

Primary paired tests on the 36 new product datasets:

| Comparison | Strict wins / losses / ties | Exact two-sided p | Holm p |
|---|---:|---:|---:|
| H vs P | 1 / 2 / 33 | 1.0000 | 1.0000 |
| H vs J | 3 / 0 / 33 | 0.2500 | 0.5000 |

At `1e-12`, H/P is 2/1/33 (p=1.0000); H/J is 5/0/31 (p=0.0625; Holm p=0.1250). Neither threshold meets the frozen primary condition. On `sin_product`, H/P strict is 7/8 and loose is 13/12; `cos_product` ties at zero. Thus H violates the family-level no-net-strict-loss condition on one of the two new families.

The four guardrails satisfy the frozen H-vs-P no-net-loss condition at both thresholds: H/P strict and loose are 18/15 on `exp_product`, 18/18 on `log_radical`, 7/7 on `exp_sum`, and 0/0 on `nested`. H's invalid count does not exceed P's in any guardrail. H/P total process CPU is 0.967x, under the 1.15 ceiling. Those guardrail results do not rescue the failed primary endpoint.

The controlled random argument operation is informative but not proof of a generally better policy. On `exp_sum`, J obtained six strict reserve hits beyond the shared seven primary hits, while P and H remained at seven. All six J reserve hits occurred when the deterministic random draw for the target variable pair was `add`. This accords with `exp(b(x_i+x_j))`; it also exposes that the systematic product-only wrapper dictionary omits a useful argument family. The 90 target-pair random draws across the five 3D families were 28 add, 25 multiply and 37 subtract. On the primary `sin_product`/`cos_product` panel, H/J is favorable to H by only three hits and is not significant.

## Cost and stage attribution

| Arm | Total process CPU (s) | Sum arm elapsed (s) | Strict hits | Hits / CPU-s | Median final nodes / depth |
|---|---:|---:|---:|---:|---:|
| D | 243.88 | 247.46 | 40 | 0.164 | 17 / 6 |
| P | 259.79 | 263.08 | 48 | 0.185 | 17 / 6 |
| H | 251.24 | 254.88 | 50 | 0.199 | 17 / 6 |
| J | 251.35 | 255.03 | 47 | 0.187 | 17 / 6 |
| X | 14.65 | 17.49 | 40 | 2.730 | 17 / 6 |

The per-arm calls sum to 1,020.93 process CPU seconds; the runner including its own orchestration observed 1,025.07 CPU seconds and 1,039.13 elapsed seconds. The external Bash timer recorded 1,018.98 user + 6.11 system CPU seconds and 1,039.26 real seconds. Maximum arm CPU was 5.756 seconds; 540/540 statuses were successful. Scoring took 3.49 CPU/4.42 elapsed seconds. The runner's own allowance was 2,100 CPU/3,000 elapsed seconds; the overall user authorization was 3,600/5,400 seconds. The saved archive replay timings are 17.97 CPU/17.84 elapsed seconds for the 120 X fits and 6.16/6.00 for 120 H shadows. A timed strict build was 79.44 CPU/81.99 elapsed seconds and its disposable runner qualification was 4.87 CPU/5.02 elapsed seconds. These explicitly timed phases sum to about 1,137 CPU and 1,154 elapsed seconds. Two earlier preparation builds/checks and small analysis commands were not separately externally timed, so this is not presented as an exact whole-assignment total; the full task remained within the 3,600/5,400 authorization.

The four public-search arms had the same aggregate search work: 2,160 published generations, 108,864 candidate evaluations, 1,779,763 evolutionary training-loss attempts and 324 public final-refinement starts / 108,672 final-refinement loss attempts per arm. The benchmark process also emitted per-stage process-clock totals, shown below for attribution; the external process-tree totals above remain the headline measurements:

| Arm | API search + API final refinement (s) | Population screen before wrapper fit (s) | Wrapper fit and conditional static reserve screen (s) | Wrapper starts | Wrapper loss attempts |
|---|---:|---:|---:|---:|---:|
| D | 61.84 | 178.55 | 3.10 | 215 | 12,801 |
| P | 61.86 | 192.42 | 5.12 | 338 | 21,065 |
| H | 61.92 | 178.58 | 10.37 | 326 | 20,303 |
| J | 61.91 | 178.52 | 10.52 | 322 | 21,331 |
| X | — | — | 14.65 total | 340 | 21,817 |

The table separates the API search, first screen and remaining work. For H/J the remaining work includes the conditional variable-only static screen and reserve fit. `X` has no API search; its reported 14.65 seconds covers its whole fitting path. Full per-family `WORK` and `STATIC_WORK` counts are in [screen-work.json](results/jetson-20261225/screen-work.json); these retain proposal pool sizes, projection calls, unique pairs, QR solves/work, feature/public rows and invalid starts.
The direct `symbolicRegression()` return, independently rescored after freezing all outputs, produced **0 strict and 0 loose hits** on each of D/P/H/J (0/108 per arm). All strict hits in these arms came from post-search primary/reserve fits. X's outcomes came from the fixed dictionary fitting stages. In H, strict hits by source were: `sin_product` 4 primary + 3 reserve, `exp_product` 11 primary + 7 reserve, `log_radical` 18 primary, `exp_sum` 7 primary, and zero on cosine/nested. The `exp_sum` advantage over X therefore used candidates from the evolved population for the primary fitter, even though the engine's own returned candidate did not meet the endpoint.

X's strict product count equals H's on `exp_product` (the same 18 paired datasets), at 2.74 versus 37.92 CPU seconds for that family. Across all six families X used 14.65 CPU seconds for 40 strict hits; H used 251.24 seconds for 50. This comparison is descriptive and highly workload/model-class dependent, not a matched-compute claim or proof that X generalizes.

## Mathematical status and representative candidates

The independent interval checker returned **540 disproved, 0 unresolved, 0 proved** for the selected final candidates. A hit is therefore only an extremely close numerical fit on these finite synthetic sets. Real-function equivalence is disproved for each checked candidate. The interval checker does not prove equivalence of strict binary64 execution over all inputs.

Representative H outputs visibly follow the generating structure but have fitted floating-point coefficients and nonzero counterexamples:

- `sin_product`, ID 61740050, primary: `((1.10e-14 + 0.85188*exp(x0*0.69413)) + 0.31828*sin(x2*x1*0.68025))`; training/interpolation/wide MSE `2.37e-29 / 5.26e-30 / 6.28e-27`.
- `exp_product`, X, ID 61740019, reserve: `((2.39e-13 - 0.38430*sin(x1*(-0.59285))) + 0.69732*exp(x0*x2*0.75629))`; MSE `9.49e-31 / 2.51e-29 / 8.27e-28`.
- `exp_sum`, H, ID 61740080, primary: `((2.96e-15 + 0.68855*sin(x1/1.14009)) + 0.34617*exp((x2+x0)*0.86851))`; MSE `3.40e-30 / 2.36e-30 / 3.03e-28`.
- `log_radical`, H, ID 61740009, primary: `(0.57332 + 0.84064*log(1.1+x0)) + 0.86106*sqrt(1.2+x1)`; MSE `2.36e-28 / 4.91e-28 / 1.44e-26`.

Across all final candidates, median size/depth was 17 nodes / 6 for every arm. `exp_sum` X was smaller (15/6) but inaccurate. No accuracy result here certifies an exact generating equation.

## Limits and recommendation

This 108-dataset screen does not support a production solver, a production hybrid, or claims against other frameworks. It uses six clean synthetic families, 18 datasets per family, fixed coefficient ranges and three variables for all nonlinear product families. The primary evidence is negative under its frozen criteria. The product-only H arm did not beat the matched random control after Holm correction, and its loss on sin-product versus P is small but real in this sample. Cos-product and nested composition remained unrecovered by every arm. J's exp-sum success is a guardrail observation, not a preregistered primary win.

The next falsifiable experiment should compare (1) X-like deterministic fitting first, with an abstention test based only on training fit and training-domain validity, followed by (2) the same ordinary evolutionary search only on abstentions, against X alone, H, J, and an evolution-only control. Freeze an operator-diverse, small dictionary before new data; include cosine and nested families and previously unused laws that the dictionary does not template. Match and report total process CPU, preserve all per-arm outputs, and require independent held-out improvements across families. If deterministic-first fallback cannot retain the cheap exponential-product results while adding robust successes on omitted families, do not invest in a standalone specialist. The present data do not justify simply increasing evolutionary generations: its selected public return had no strict numerical recovery, while useful evolved-population structures only became hits after separate coefficient fitting.

### Per-family CPU, fit work and wider error

All CPU values are total process-tree CPU across 18 datasets. `wrapper starts / attempts` count post-search FIT work; X has no evolutionary public call. Wide MSE is the median across valid selected outputs; invalid outputs are reported separately above.

| Family | H CPU s | P CPU s | J CPU s | X CPU s | H wrapper starts / attempts | P starts / attempts | J starts / attempts | X starts / attempts | H median wide MSE | P | J | X |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sin_product | 42.01 | 44.99 | 41.98 | 2.86 | 58 / 4076 | 58 / 4362 | 58 / 4073 | 70 / 5025 | 8.09e-24 | 6.96e-24 | 1.05e-05 | 1.15e-23 |
| cos_product | 39.02 | 40.32 | 38.94 | 2.65 | 53 / 5557 | 64 / 6558 | 53 / 5557 | 40 / 4612 | 2.38e-06 | 3.56e-06 | 7.02e-06 | 2.38e-06 |
| exp_product | 37.92 | 40.95 | 38.06 | 2.74 | 50 / 3437 | 50 / 3043 | 50 / 4003 | 64 / 4437 | 1.87e-29 | 3.97e-29 | 3.24e-28 | 1.87e-29 |
| log_radical | 37.45 | 37.53 | 37.47 | 1.49 | 36 / 1006 | 36 / 1006 | 36 / 1006 | 36 / 875 | 4.27e-30 | 4.27e-30 | 4.27e-30 | 2.03e-31 |
| exp_sum | 51.46 | 50.77 | 51.70 | 2.06 | 58 / 2181 | 58 / 2204 | 58 / 2604 | 68 / 2202 | 1.53e-05 | 1.53e-05 | 8.95e-28 | 0.135 |
| nested | 43.38 | 45.24 | 43.21 | 2.86 | 71 / 4046 | 72 / 3892 | 67 / 4088 | 62 / 4666 | 0.00119 | 0.00119 | 0.000922 | 0.134 |
