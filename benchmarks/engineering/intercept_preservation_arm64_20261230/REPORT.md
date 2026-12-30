# ARM64 intercept-preservation experiment results

## Decision

The frozen exploratory acceptance criteria pass on the one scheduled 256-dataset ARM64 panel. Residual-ranked profiled-intercept retry S added eight restricted mathematical identity proofs versus N and six versus the matched uniform retry U. S gained 14 strict numerical recoveries within the predeclared nonzero-root-offset stratum. It preserved every admitted N proof and strict hit, introduced no invalid predictions, respected attempt limits and cost 2.57% more worker CPU than N. This supports a fresh, independent confirmation; it does not justify a production default or broad generalization claim.

## Exact inputs and qualification

- Production-header baseline: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- User-supplied handoff: `4a6b3e3d1f994c133735a36064ae89c189d8ab79`.
- Refusal-attribution predecessor: `51d63717bf90852e37ee81333d1177252eb7b746`.
- Archived fitting source: `96f52b6b03299b4dd7035abe90a74f471785b77e`.
- Restricted identity source: `46551de34d3826f9142d9febd0e41a01f8c483fa`.
- Frozen pre-run protocol: commit `8ffef9621a2950b78ee3240efb28bb1762859725` on this branch.
- Schedule SHA-256: `a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d`.
- ARM64: Ubuntu 24.04, Linux `6.8.12-1021-tegra`, 8 Cortex-A78AE, GCC 13.3.0, Python 3.12.3, SymPy 1.12.
- Release flags: C++20, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`.

The handoff's first build script extracted an empty tree because it resolved the archived `genetik` path relative to the nested benchmark directory. The experiment copy archives `7f9e845…:genetik` from the repository root. No production source changed. The copied upstream attribution bundle passes its published checksum file. Re-running `attribute.py` exactly reproduces its `summary.json` and `refusals.csv`; the 241-case replay exactly reproduces `derived/` byte-for-byte.

Retrospective results from those retained records are N 166 returned/strict and 129 proofs, versus S 178 returned/strict and 140 proofs: +12 strict and +11 proof, with no N loss. The 192-case ordinary stratum is N 135 strict/98 proof and S 147 strict/109 proof. Its 64-case ordinary offset subset is N 36 strict/26 proof and S 43 strict/32 proof. The 13 regression and four legacy cases are preserved. Historical S worker CPU was not measured, so these results do not support a retrospective CPU-efficiency claim. The separate pinned refusal audit reproduced 159 refusals: 108 matched starts (96 at the attempt cap, 12 below), 32 outside the supported start library, six missed-shortlist and 13 not fitted.

The Release worker contracts and selector tests passed; the 18-ID disposable N/S/U smoke completed 54 bounded fitting calls and 72 independent score rows. The ASan/UBSan worker contract run passed with LeakSanitizer disabled, as in the pinned qualification. The disposable C++ evaluation control found the exact target bitwise-equal on all 667 points; replacing `sin(x0*x1)` with `x0*x1` was numerically different and interval-disproved. Ten Python contract tests pass, including the post-run split-hash cases.

## Prospective panel and resource use

The frozen schedule contains 256 fresh IDs, eight families, 32 datasets per family, 24 grid and eight continuous coefficients per family, with balanced arm order. Each policy received the same 128 training rows. No target, assessment observations or identity result went to the fitting worker. Candidate choice was made by the worker's existing training-only reconstructed-loss ordering. Assessment began only after the complete fitting output was written.

All 768 scheduled worker calls completed once. All 256 prefix/route validations passed, all candidate and training bindings were exact, and there were zero worker failures, retries, missing calls or cap violations. Each child was subject to 3 CPU seconds, 10 elapsed seconds and 512 MiB address space. The slowest child used under 0.371 CPU seconds and under 0.374 elapsed seconds; maximum observed RSS was 23,812 KiB. Per-case attempts were at most 1,152 and per-fit attempts at most 128.

| Policy | Worker CPU (s) | Fits | Loss attempts | Retried cases | Max attempts/case |
|---|---:|---:|---:|---:|---:|
| N | 56.7892 | 2,164 | 175,113 | 0 | 1,152 |
| S | 58.2505 | 2,229 | 182,537 | 65 | 1,152 |
| U | 58.2754 | 2,229 | 182,790 | 65 | 1,152 |

Training runner process-tree CPU was 176.379 seconds and elapsed time 176.300 seconds, well within 600/900. The three policies' measured worker CPU sums to 173.315 seconds. S/N worker CPU ratio is 1.02573; U/N is 1.02617 and S/U is 0.99957. S adds eight proofs using 1.4613 seconds of worker CPU over N (5.47 net proofs per incremental CPU second). The profiled retry workspace maximum was 7,264 bytes; this is the worker-reported retry workspace, not a substitute for the measured process RSS.

S and U each invoked one additional fit in 65 cases. S added 7,424 loss attempts across those retries and U 7,677. S recorded 7,424 profiled objective evaluations, 3,074 Jacobian evaluations, 950,272 profiled rows and 22,789,134 linear-algebra operations. U recorded 7,677 objective evaluations, 3,160 Jacobians, 982,656 profiled rows and 22,627,957 linear-algebra operations. S and U used the same route gate and retry allowance; their realized work differs because the fits terminate at different points.

The original N conditional ninth start matters: the diagnostic first-eight winner produced 93 proofs and 126 strict hits, while final N produced 119 and 159. N's ninth changed the selected expression in 33 cases, adding 26 proofs and 33 strict hits. The S retry is therefore evaluated after the complete original N policy, not against an artificially truncated baseline.

## Numerical and mathematical outcomes

| Policy | Returned | Strict numerical recovery | Restricted identity proof | Interval-disproved returned candidates | Refused |
|---|---:|---:|---:|---:|---:|
| N | 160 | 159 | 119 | 41 | 96 |
| S | 176 | 175 | 127 | 49 | 80 |
| U | 166 | 165 | 121 | 45 | 90 |

Every non-proof returned candidate was independently interval-disproved on the declared box; there were no unresolved returned cases. Across the four scored views (N, S, U, and diagnostic N first-eight), the pinned exact-rational checker independently re-proved all 460 positive labels; the interval checker independently reproduced all 169 disproofs. The other 395 policy views were refusals. Numerical strict recovery is not proof: 40 N, 48 S and 44 U returned models met the strict numerical threshold without an exact restricted identity proof.

### Paired results and frozen acceptance

| Proof comparison | Wins | Losses | Ties | Exact two-sided McNemar p | Holm adjusted p |
|---|---:|---:|---:|---:|---:|
| S vs N | 8 | 0 | 248 | 0.0078125 | 0.015625 |
| S vs U | 6 | 0 | 250 | 0.03125 | 0.03125 |

The paired bootstrap (10,000 resamples within family and coefficient class, seed 139900) gives a proof-difference 95% interval of [3, 13] for S−N and [2, 11] for S−U. For strict numerical recovery, S beats N 16/0/240 (raw exact paired p `3.0517578125e-05`) and U 10/0/246 (p `0.001953125`); these were secondary outcomes.

The corrected target-derived root-offset grouping has 128 nonzero-offset and 128 zero-offset cases. On the nonzero-offset group, proof counts are N 50, S 58, U 52 and strict counts are N 70, S 84, U 74. S−N strict has 14 wins, zero losses, 114 ties (descriptive exact p `0.0001220703125`). On zero-offset cases, proof counts are 69 for each arm and strict counts are N 89, S 91, U 91. All eight S proof gains occur on the nonzero-offset group. All eight proof gains and all 16 strict gains over N are won by S's appended profiled retry; none comes from an admitted N incumbent being replaced.

| Family (32 each) | N proofs / strict | S proofs / strict | U proofs / strict |
|---|---:|---:|---:|
| biased_product | 13 / 17 | 18 / 24 | 14 / 19 |
| cos_contrast | 24 / 31 | 24 / 31 | 24 / 31 |
| mixed_argument | 24 / 32 | 24 / 32 | 24 / 32 |
| nonlinear_product | 22 / 28 | 22 / 30 | 22 / 30 |
| sine_cosine_product | 23 / 30 | 23 / 30 | 23 / 30 |
| sine_offset | 5 / 6 | 8 / 13 | 6 / 8 |
| solo | 8 / 15 | 8 / 15 | 8 / 15 |
| triple_sin | 0 / 0 | 0 / 0 | 0 / 0 |

There were no paired proof or strict losses in any family/grid stratum. Gains are concentrated in biased-product and sine-offset laws, with some strict-only gains in nonlinear products. The triple-sine family remained a complete failure for all arms.

### Accuracy, complexity and binary64 behavior

All scoring rows with a returned model were finite on all four splits; invalid predictions totaled zero. Median MSE for returned models was:

| Policy | Train | Interpolation | Outside box | Boundary |
|---|---:|---:|---:|---:|
| N | 7.70e-34 | 8.32e-34 | 2.33e-33 | 2.28e-34 |
| S | 8.37e-34 | 9.09e-34 | 2.57e-33 | 2.28e-34 |
| U | 8.13e-34 | 8.79e-34 | 2.46e-33 | 2.28e-34 |

These tiny median differences are numerical-rounding scale. They do not offset the additional exact proofs. Median complexity was 20 nodes and depth 7 for each arm; maximum was 23 nodes and depth 8, with no material bloat difference.

Binary64 equality was measured independently and was not an acceptance criterion. Equal prediction counts (summed over returned candidates) for N/S/U were respectively: train 15,224 / 16,238 / 15,492; interpolation 30,414 / 32,401 / 30,938; outside 27,606 / 29,452 / 28,079; boundary 3,187 / 3,399 / 3,239. Mathematically identical expressions can still differ by a few binary64 bits because evaluation grouping differs. Conversely, sampled equality is not used as a proof.

Example: case `139900104` was refused by N. S selected first-eight slot 5, appended the profile retry as start 10, and that retry won; the result was restricted-proven equal to target `(0.875*sin(0.875*x2*x0)*exp(0.875*x1)+0.875*cos(0.875*x0))+-0.375`. It had strict held-out errors around `1e-33`, but its predictions were not bitwise equal at every point. This illustrates why the three classifications are reported separately.

## Qualification corrections and accounting

No scheduled fitting call was consumed by two initial shell setup failures: the first launch had no results directory; the next found that `/usr/bin/time` was absent. The actual one-shot fitting runner then completed all 768 calls.

The first scorer pass failed at case `139900708` before writing a score artifact. Case `139900708` and `139900718` have the same generated law and therefore byte-identical fixed-boundary rows. Requiring every assessment split hash to be globally unique was too strong. The corrected validator still requires the four split hashes to differ within a case, every training artifact to be unique, and no training hash to overlap any assessment hash. Repeated assessment-only boundary rows are permitted. The scorer also now writes target root-offset metadata on refusals; this corrected an analysis bug that had placed N refusals into the zero-offset stratum. A minor aggregation correction now reports per-split invalid counts and counts S/U retries from their route records.

The corrected scorer regenerated 1,024 score rows without refitting. Comparing the complete pre-correction score file against the final file shows identical prior candidate expressions, statuses, MSE, binary64 counts, proof labels, interval witnesses and complexity. Only metadata for refused cases was added; per-run scorer timings naturally differ. The final score pass used 13.468 process-tree CPU seconds and 13.028 elapsed seconds; the final analysis used 5.685 CPU seconds and 5.701 elapsed seconds. The earlier failed/initial scoring and analysis passes are retained. The failed pass has shell timing (9.789 elapsed; 5.515 user + 4.569 system) but no process-tree metadata because it stopped before finalization. Including these attempts, post-fit scoring/analysis remained well below its separate 180 CPU / 360 elapsed seconds allowance.

## Frozen exploratory criteria

| Criterion | Result |
|---|---|
| At least four net additional strict recoveries on genuine nonzero-offset cases | Pass: +14 on 128 cases |
| Positive net restricted-proof gain over N | Pass: +8 |
| S proof advantage over matched random U | Pass: +6; Holm-adjusted p 0.03125 |
| S/N worker CPU ratio at most 1.15 | Pass: 1.02573 |
| Preserve all admitted N proof and strict hits | Pass: zero losses; every N prefix validated |
| No invalid outputs, cap violations, duplicate/missing runs or reused training data | Pass: zero |

This supports another independent confirmation on new coefficient draws and equations, especially because the benefit is concentrated in two families and no triple-sine case recovered. It is not evidence that the policy is generally superior, and does not authorize or recommend enabling it by default. Keep the mechanism opt-in/experimental until a broader confirmation succeeds.

## Output integrity

`results/training.jsonl`, `results/scores.jsonl`, `results/cases.csv`, `results/summary.json`, `results/verification.json` and logs are preserved with checksums. `scores-pre-audit.jsonl` and the `*-pre-audit*` / `*-before-retry-count-fix*` summaries are retained only to show the post-fit correction history; use the unprefixed final outputs for conclusions. The pre-run protocol remains preserved at commit `8ffef9621a2950b78ee3240efb28bb1762859725`.
