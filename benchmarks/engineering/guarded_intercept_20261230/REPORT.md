# ARM64 profiled-intercept comparison

## Decision

Profiling the root additive intercept improved the selected model on this historical panel and reduced process CPU, but the frozen exploratory acceptance gate **did not pass**. P added 16 net strict numerical recoveries and 17 net restricted identities overall, including eight net strict hits on the 64 ordinary cases with a genuine nonzero root offset. However, P lost four N strict hits and two N restricted proofs. The gate required preserving every N hit and proof. This is not production evidence or a fresh confirmation.

## Reproduction and integrity

- Production headers and N/P comparison base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Attribution handoff: `51d63717bf90852e37ee81333d1177252eb7b746`.
- Frozen experiment/protocol commit before measurements: `4b2970c7ff73533b7558e1229efde6bb759a1519`.
- Schedule SHA-256: `4b776fdf2f8fd040e75dfb15fdcacacc1ddc047b103bcee809bc37401a209880`.
- N source/archive: `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`.
- Restricted checker/audit: `75a1887baa50634879120dc8383cfa5177c00b47`.
- The 12 source objects in `inputs.json` passed direct Git-object SHA-256 verification. Re-running the published attribution script produced byte-identical `summary.json` and `refusals.csv` (SHA-256 `9d2b25ca…` and `ab6124e4…`).
- The generated schedule contains exactly 241 historical `ninth` cases: 192 ordinary, 32 stress, 13 regression and four legacy. It validates each archived training digest. No later confirmation records or generated datasets were used.
- ARM64 N replay matched the archived x86-64 N pool, first-eight start identity/order, winner index, expression text and return/refusal status on all 241 cases. The 166 returned N expressions also reproduced all 166 saved four-split MSE vectors exactly. Cross-architecture low-bit coefficient differences were not observed in this N cohort.
- The N/P decision and equation selection used training observations only. Assessment rows were materialized by the separate scorer after all runs completed. Numerical threshold status, restricted symbolic identity and interval counterexample disposition remain separate.

## Method

N is the original first-eight-start policy with its unchanged conditional ninth retry. P profiles only the root additive constant during the first eight LM fits. For each nonlinear trial it sets `b = clamp(mean(y - g), -2, 2)` on the 128 training rows, fits residuals `g + b - y`, and centers each Jacobian column only for an interior bias. At either bound, including equality, it uses the uncentered Jacobian. The accepted bias is restored from the last accepted LM point. Both arms use the same coefficient reconstruction, admission rule and strict training-L2 ordering with first-on-tie behavior. Both arms use the original unprofiled ninth fit if their own first eight all refuse.

Both arms retained at most 128 LM objective/loss attempts per start and 1,152 per case. P's added profile passes are charged against the same 100-million mathematical-operation allowance; no loss-attempt allowance was increased. A Release and ASan/UBSan contract run covered nonzero and zero offsets, finite-difference Jacobians, exact/clipped bounds, degenerate columns, nonfinite values, work exhaustion, cancellation, expression limits and rejected-last-trial bias preservation.

The single scheduled fit run completed all 241 N/P pairs in alternating order without retries or failed children. An initial runner-argument guard exited before spawning any workers; it was corrected and frozen before the scheduled run, so it consumed no fit. No candidate was chosen with held-out scores. The fit artifacts were scored and analyzed in separate passes. Downstream CLI/reporting corrections handled the scorer's argument count, the original N worker's lack of a P-only eight-start summary, and null archived baselines for refusals. These were harness-only corrections. The raw fit artifact was not changed and no search was rerun.

## Final selected models

Strict numerical recovery means finite predictions on all four splits with training, interpolation and outside-box MSE each at most `1e-24`. Boundary MSE is required to be finite but does not decide the strict threshold. A strict numerical hit is not itself a symbolic identity.

| Cohort | N returned / proved / strict | P returned / proved / strict | Strict paired W–L–T (net) | Proof paired W–L–T (net) |
|---|---:|---:|---:|---:|
| Ordinary (192) | 135 / 98 / 135 | 148 / 110 / 146 | 15–4–173 (+11), p=0.01921 | 14–2–176 (+12), p=0.00418 |
| Stress (32) | 15 / 15 / 15 | 20 / 20 / 20 | 5–0–27 (+5), p=0.0625 | 5–0–27 (+5), p=0.0625 |
| Regression (13) | 13 / 13 / 13 | 13 / 13 / 13 | 0–0–13 | 0–0–13 |
| Legacy (4) | 3 / 3 / 3 | 3 / 3 / 3 | 0–0–4 | 0–0–4 |
| **All (241)** | **166 / 129 / 166** | **184 / 146 / 182** | **20–4–217 (+16), p=0.001544** | **19–2–220 (+17), p=0.0002213** |

P's 184 returned models all had finite four-split evaluations. Two were finite but did not meet the strict threshold; P's worst outside-box MSE among those returns was `2.09e-24`. N's 166 returned models all met the threshold. Neither arm had a nonfinite returned prediction.

Across all returned models, median nodes were 20 and maximum nodes 22 for both arms; median depth was 7 and maximum depth 8. P therefore showed no aggregate complexity increase. For all returned models, the N/P median MSEs (train / interpolation / outside / boundary) were approximately:

- N: `7.70e-34 / 7.16e-34 / 2.31e-33 / 8.56e-35`.
- P: `7.67e-34 / 7.00e-34 / 2.23e-33 / 2.85e-35`.

P returned more approximate models too, so its all-returned 90th-percentile MSE was higher: outside-box `4.86e-27` versus N's `2.84e-28`. Recovery counts above are the more relevant distinction at the fixed strict threshold.

## Genuine offsets and start attribution

The 192 ordinary cases contain 64 targets whose expanded root constant is nonzero (an offline target-only label). On those 64, N returned/proved/strict-hit 36/26/36; P returned/proved/strict-hit 44/32/44. Paired strict results were 10 P-only, two N-only, 52 ties (net +8; two-sided exact sign p=0.03857). Paired restricted proofs were eight P-only, two N-only, 54 ties (net +6; p=0.1094). Thus the strict gain is supported within this selected subset, while the proof gain is positive but not significant by the exact paired test.

The change came from the original eight starts, not from an improved ninth start:

| First-eight result | N | P |
|---|---:|---:|
| Returned | 97 | 155 |
| Strict numerical hits | 97 | 153 |
| Restricted exact proofs | 73 | 122 |

The paired first-eight strict comparison was 60 P-only versus four N-only (net +56; p=`7.36e-14`); for proofs it was 51 versus two (net +49; p=`3.18e-13`). After those results, N invoked the conditional ninth fit 131 times and selected it 69 times; P invoked it 82 times and selected it 29 times. The ninth fit itself was unchanged and unprofiled in both policies. This shorter retry path reduced P's first-eight advantage at final selection.

Four N strict hits were lost in final selection: cases `135900019`, `135900047`, `135900410` and `135900614`. The last two were genuine-offset restricted identities that P refused after its first eight starts; N had recovered them without needing its ninth fit. The first two were zero-offset numerical hits whose P fits remained just above the threshold. These concrete regressions are why the no-loss gate fails.

## Work and runtime

| Measurement across 241 cases | N | P |
|---|---:|---:|
| Process-tree CPU | 58.48 s | 39.92 s |
| Summed per-run elapsed time | 59.06 s | 40.41 s |
| LM loss/objective attempts | 181,399 | 173,022 |
| Median attempts per case | 746 | 697 |
| Conditional ninth runs / ninth winners | 131 / 69 | 82 / 29 |

The complete alternating fit stage consumed 100.13 process-tree CPU seconds and 100.12 elapsed seconds, below its 600/900-second guard. P/N CPU ratio was `0.6826`, below the 1.15 gate. P recorded 21,170,304 profiled rows and 119,010,674 additional profile arithmetic units; per-case added profile work had median 494,887 and maximum 732,441. These are charged operations, not extra loss attempts.

Descriptively, final strict hits per policy CPU-second were 2.84 for N and 4.56 for P; restricted proofs per CPU-second were 2.21 and 3.66. These rates are from the fixed archived panel and should not be read as prospective general performance.

P recorded per-process peak RSS with `getrusage`: median 11,016 KiB, maximum 11,040 KiB. N's original executable did not emit per-process RSS; the Python runner's cumulative child high-water mark was 11,040 KiB across both arms. Every worker was subject to the 512 MiB address-space cap. Do not interpret that combined high-water as a per-run N measurement.

Separate process costs: scoring 6.39 s elapsed / 6.54 s process-tree CPU; identity/witness analysis 20.87 s / 20.77 s. The fit-runner metadata includes its wrapper and children, while per-arm timing is the measured child CPU/elapsed. Compilation and contract/sanitizer checks were engineering preparation outside the fit-stage allowance.

## Identity interpretation and limitations

Selected final outcomes: N had 129 restricted proofs, 37 disproved nonidentities and 75 refusals; P had 146 restricted proofs, 38 disproved nonidentities and 57 refusals. The restricted checker uses exact parsed rational coefficients and its documented limited algebra. Among the 602 returned final/eight-start candidate records from both arms, 470 were established by that checker; the interval checker found counterexamples for the other 132. An interval result without a counterexample is not used as an identity proof. Numerical MSE is not used as proof, and binary64 execution equality is not claimed from real-function identity.

This is a fixed historical synthetic cohort, not fresh statistical confirmation. The true-offset analysis is offline diagnosis, not a search signal. The paired sign-test p-values describe this selected panel only. Most importantly, intercept profiling did not preserve all known good outputs despite better total recovery and lower CPU. It should not be integrated as a replacement policy on this evidence.

## Reproduction and artifacts

See `README.md` for commands. `evidence/arm64/` contains the complete 241-row training record, frozen split scores, per-case CSV, summary, witness dispositions and checksums. The training-row files used by workers are excluded; they are regenerable from the pinned public synthetic sources and hashes.
