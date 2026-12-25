# Conditional reserved starts on fresh nonlinear traces

## Decision

The frozen offline acceptance criteria pass for the product-reserve postprocessor on the 96 fresh exponential-product datasets. P produced 76 joint numerical hits at 1e-24 versus 56 for D and 63 for the matched random-reserve control R. Paired outcomes were P–D: 20 wins, 0 losses, 76 ties; P–R: 13 wins, 0 losses, 83 ties. Both exact paired sign tests pass Holm correction. P did not lose any D 1e-12 guardrail hit, did not add boundary-invalid winners, retained all 20 log/radical hits, and its attributed CPU was 0.9854× D. All per-policy-per-ID costs remained below six CPU seconds.

This supports a further public-API engineering experiment, not production integration. The measured outcome is strict numerical recovery across training, interpolation and wider samples. The interval checker returned a counterexample for every selected candidate (360/360), so this experiment established no exact mathematical identities. Low MSE is not proof of equation identity.

## Frozen design and qualification

The assignment reference was fetched and verified at `c9e05a45e8a8a1095fe6d322e4cfaa4d4889031e`; that reference worktree is unchanged. The results branch was based on current `origin/main` at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. The schedule and pre-run harness were committed before the fresh run (`2713cb59`). It contains 24 log/radical datasets and 96 exponential-product datasets, each with a fresh dataset seed and fixed sampler/order. Every ID used one trace with 20 generations and 46 proposals per generation, then D/P/R screens in its frozen order. Original slot rows in both shared screens were checked byte-for-byte against D. Each view was checked for the complete 160 generation/rank slots. P and R shared-work records were checked for all 20 generations, exact n(n−1)/2 projections and at most 16 pair trials per generation.

The Jetson used GCC 13.3.0, ARM64 Cortex-A78AE, and `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`. The required GCC 14 compiler was unavailable, so same-toolchain parity was performed on the installed compiler before confirmation. Four archived traces produced 16 same-toolchain slot files / 2,560 row comparisons that were byte-identical across old and shared screen implementations. Against the retained published Jetson archive, the comparison covered 28 screen-view files / 4,480 rows with zero field mismatches. The latter differs from the earlier cross-machine report of 55 numerical/text differences; the discrepancy was not reproduced locally and is retained as a limitation rather than attributed to a cause. The archive audit, schedule/ID checks and native ranking contract tests passed.

The frozen runner commit preserves the policy, seed, fitting limits, and decision rule. D is fit once. P and R each receive up to two reserve starts only when D training MSE exceeds 1e-12; selection uses training MSE only and keeps D on ties. The four newly corrected analysis/scoring details are documented in [FAILURES.md](FAILURES.md). No search was repeated after the run. The runner's raw `selected.tsv` is preserved; `selected-corrected.tsv` changes only family labels by joining the frozen schedule. Target equations and assessment scores were never inputs to `decision.select`.

## Results

The primary recovery definition requires a boundary-valid candidate and training, interpolation, and wider MSE each <= 1e-24. The 1e-12 column applies the same three-split rule. Each row is an independent scheduled dataset.

| Family | Policy | n | joint hits <=1e-24 | joint hits <=1e-12 | median train MSE | median interpolation MSE | median wider MSE | median attributed CPU / ID | max nodes (AST count) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Exponential product | D | 96 | 56 | 59 | 1.28e-29 | 4.32e-29 | 1.81e-26 | 2.064 s | 27 |
| Exponential product | P | 96 | 76 | 79 | 1.12e-30 | 2.80e-30 | 4.08e-28 | 2.066 s | 25 |
| Exponential product | R | 96 | 63 | 66 | 4.17e-30 | 9.30e-30 | 4.05e-27 | 2.070 s | 25 |
| Log/radical | D | 24 | 20 | 20 | 2.91e-31 | 4.91e-31 | 1.27e-29 | 2.432 s | 27 |
| Log/radical | P | 24 | 20 | 20 | 2.91e-31 | 4.91e-31 | 1.27e-29 | 2.223 s | 27 |
| Log/radical | R | 24 | 20 | 20 | 2.91e-31 | 4.91e-31 | 1.27e-29 | 2.220 s | 27 |

P/R did not discard any D hit at either threshold. No selected output failed the boundary probes. The expression node/depth summaries are a deterministic AST count over the exported expression strings, not the Genetik complexity objective.

| Frozen primary comparison | Wins | Losses | Ties | Net hits | Exact two-sided sign p | Holm p | Paired bootstrap percentile 95% delta |
|---|---:|---:|---:|---:|---:|---:|---:|
| P–D, exponential product | 20 | 0 | 76 | +20 | 1.9073e-6 | 3.8147e-6 | [+0.1250, +0.2917] |
| P–R, exponential product | 13 | 0 | 83 | +13 | 2.4414e-4 | 2.4414e-4 | [+0.0729, +0.2083] |

The paired bootstrap resampled datasets (20,000 fixed-seed percentile replicates). Holm adjustment covered only the two preregistered comparisons above. R–D is supplementary: 7 wins, 0 losses, 89 ties, unadjusted exact p=0.015625, net +7.

### Where reserve fitting helped

D crossed the reserve trigger on 41/120 datasets: 37 exponential-product and 4 log/radical. P selected a reserve result on 26 datasets (22 first fitting-history entry, 4 second); R selected one on 17 (14 first, 3 second). All 20 P gains over D were reserve-selected exponential-product candidates. P's gain over R was 13 paired datasets. No log/radical case selected a reserve result, and neither shared screen changed the log/radical hit count.

The P-R comparison is useful because both arms did the same type and count of extra screening/fitting work; the different product-guided starts beat random wrappers on 13 datasets without losing a hit. It does not show exact identities: all selected expression witnesses are `disproved` on their declared boxes, even though many are numerically extremely close to the generating laws; the witness outcome is about exact real-function identity, not binary64 prediction agreement. No selected candidate was proved equivalent or unresolved by the witness checker.

### Negative controls

All family-specific incorrect controls were independently scored. None passed even the training-only 1e-24 threshold. The linearized exponential control had median training MSE 1.05e-5, interpolation MSE 1.27e-5 and wider MSE 3.06e-3 across its 96 datasets, well away from the strict primary threshold. Both log affine controls failed on all 24 cases. All 144 controls were mathematically disproved by the interval witness; this is a finite negative-control result, not a proof over all possible alternatives.

One representative exponential case (seed 42518007) has target `0.70563270937972034*exp(0.60637523401382731*x0*x1) + 0.73950816582408108*sin(0.60793447510458476*x2)`. D returned a different structure at training MSE 1.03e-3 and wider MSE 0.128. P returned an exponential-plus-sinusoid structure at training MSE 7.17e-33, interpolation MSE 5.61e-33 and wider MSE 5.47e-32. The witness still disproved exact identity for the fitted literals. A representative log/radical result (42517001/P) had train/interpolation/wider MSE 4.89e-32 / 5.41e-32 / 7.03e-32 and was also disproved.

## Cost and limits

The runner completed 120 traces, 360 screens and 202 fit invocations (120 D plus 41 each for P and R), with no failed children or retries. The 41 triggers caused 82 conditional reserve fit invocations. Per-policy attributed totals follow the frozen accounting, which allocates the shared trace and D fit to each policy but not the other arm's screen:

| Policy | Attributed total CPU | P/D ratio | Median per-ID CPU | Maximum per-ID CPU | IDs over 6 s | Maximum child RSS |
|---|---:|---:|---:|---:|---:|---:|
| D | 277.055 s | 1.000 | 2.064 s | 5.272 s | 0 | 15,776 KiB |
| P | 273.007 s | 0.9854 | 2.066 s | 5.261 s | 0 | 13,720 KiB |
| R | 271.478 s | 0.9799 | 2.070 s | 5.210 s | 0 | 13,720 KiB |

The policy attribution totals overlap by design because trace and D-fit costs are shared; do not sum them as physical process cost. The single physical runner reported 696.041 CPU seconds and 698.600 elapsed seconds. Per-stage child-plus-local-supervisor totals were: traces 59.453 CPU seconds, screens 625.023, and fits 8.190. Scoring/validation/witness ran twice due to the post-run scorer-output corrections; each pass cost about 1.47 CPU seconds and 1.48 elapsed seconds. Both outputs are retained. The final candidate JSON joins native scores, domain checks, and witness status. The corrected report uses the final replay; no search was repeated.

The conservative preflight charge was 84 CPU seconds; the final scheduled runner plus both scorer passes was about 699 CPU seconds, leaving substantial margin below the authorized 1,200 CPU seconds. Compilation and source preparation were separate. Full runner elapsed was about 699 seconds; preflight parity wall time was 39.9 seconds. All six-second policy limits passed.

Aggregate shared-work totals across 120 datasets × 20 generations were:

| Screen | terms | original terms | projections | unique pair trials | QR solves | QR work |
|---|---:|---:|---:|---:|---:|---:|
| P | 348,482 | 332,155 | 28,837,934 | 33,196 | 234,874 | 618,693,032 |
| R | 349,039 | 332,155 | 28,930,547 | 31,922 | 233,615 | 613,209,856 |

These are implementation work counters, not a universal hardware-independent cost metric.

## Limitations and recommendation

This experiment postprocesses one fixed evolutionary trace per dataset; it does not run separate complete searches under separate per-policy budgets and does not establish a public `symbolicRegression()` benefit. The fresh schedule shares each trace and baseline fit for paired policy comparison. The strict three-split threshold reduces approximation ambiguity, and the negative control shows that replacing the exponential with its first-order linearization does not qualify here. Nonetheless, all checked fitted expressions differ mathematically from their literal generating targets according to the interval counterexamples. Thus the results support improved numerical recovery of the generating family, not exact equation discovery.

The highest-value next experiment is a public-API opt-in test of conditional product-reserved starts, preserving D as fallback and charging construction/screen/refinement work within an identical total CPU budget. Keep the matched random wrapper control. Predeclare both strict multi-split numerical recovery and interval-witness outcomes. A production change should not follow from these archived-trace results alone.

## Evidence index

- `results/raw/fresh-120/`: schedules, traces, fit histories, process accounting, raw selected output, schedule-corrected selection and both scoring passes. `screens.tar.gz` contains 3,724 archive entries (2,640 files), including 720 slot files and 240 shared-work tables; it is 73 MiB with SHA-256 `32c0d279f5a10b509a6701896787ead2bee586257cb336788fa927b8dccd1f81`.
- `results/final-analysis/`: per-run, scorecard, paired tests, guardrail preservation, disagreement list, reserve winners, work and stage summaries. `results/archive-analysis-check/` independently reproduces those summaries from the compressed screen archive.
- `results/preflight/`: archived audit, toolchain build hash manifest, same-toolchain slot parity, schedule and native contracts, and budget reconciliation.
- `results/SHA256SUMS.txt`: checksums of the published experiment files (except the manifest itself).
- `REFERENCE_README.md` / `REFERENCE_REPRODUCE.md`: exact pinned task's adjacent background and reproduction documentation.
- `REPRODUCE.md`: reproducible commands.
