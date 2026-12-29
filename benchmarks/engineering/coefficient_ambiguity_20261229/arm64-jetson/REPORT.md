# ARM64 portability qualification: coefficient ambiguity guards

This fixed portability replay ran the published 513-case panel once on
ARM64. It preserved the original U acceptance failure and did not generate
data, rerun structural searches, or change production code. G and H are
training-only guards evaluated on the saved incumbents and saved training
rows. The findings are a replay on reused synthetic inputs, not independent
statistical confirmation.

## Integrity and qualification

- Source commit: `75a1887baa50634879120dc8383cfa5177c00b47`.
- Training parent: `8d327bbfd6601febd52b7320d1dd3cbab47577b9`.
- Production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Every pinned source checksum passed. The training ancestry and data/source
  bindings matched the assignment.
- Release build and the 17 coefficient ambiguity/polish tests passed. Six
  interval-witness tests passed. Native Release and ASan/UBSan disposable
  smoke checks passed (ASan leak detection was disabled as prescribed).
- The complete archived x86-64 offline replay reproduced byte-identical
  logical outcomes: all 513 records; no changed decisions, proofs, strict
  hits, MSE, prediction-bit counts, traces, witnesses, scans or detail rows.
- The one ARM64 training pass closed all 513 inputs and retained all 150
  refusals. Its log hash and source hashes are in `evidence/training-meta.json`.
  The post-close scorer and independent audits completed successfully.

The first native smoke command was pointed at a temporary path that the
published build script does not use. The Release build itself had succeeded;
the smoke was rerun against the script's documented `build/benchmarks/ambiguity/native`
path and passed. This was an invocation-path correction only.

## Identity and numerical outcomes

A restricted proof concerns the parsed real expression and its exact rational
binary64 literals. It is not a claim that two evaluation orders produce equal
binary64 results. Strict numerical hit remains the separate frozen threshold:
finite MSE at most `1e-24` on training, interpolation and outside splits.
Bit counts are reported independently for train/interpolation/outside/boundary.

| Panel | O proofs / strict | U proofs / strict | G proofs / strict | H proofs / strict |
|---|---:|---:|---:|---:|
| Ordinary N, 48 continuous | 0 / 36 | 24 / 36 | **24 / 36** | 23 / 36 |
| Ordinary N, 144 grid | 98 / 99 | 97 / 99 | **98 / 99** | 98 / 99 |
| Ordinary N, all 192 | 98 / 135 | 121 / 135 | **122 / 135** | 121 / 135 |
| Separate controls, 49 | 31 / 31 | 30 / 31 | **31 / 31** | 31 / 31 |
| Transfer, 136 continuous | 0 / 99 | 52 / 99 | **51 / 99** | 51 / 99 |
| Transfer, 136 grid | 97 / 98 | 97 / 98 | **97 / 98** | 97 / 98 |
| Transfer, all 272 | 97 / 197 | 149 / 197 | **148 / 197** | 148 / 197 |

G added 24 restricted identities to ordinary N and 51 to transfer (75 total)
relative to O, with zero incumbent proof losses and zero strict numerical-hit
losses. It left all 49 controls at their incumbent proof and strict-hit counts.
All 363 returned models were strict numerical hits under the frozen criterion
before and after guard selection; thus this run did not increase numerical
threshold recovery. The 150 refused inputs stayed refused.

G accepted 223 U replacements; every accepted replacement had a restricted
proof. Seven accepted rewrites did not match every recorded prediction bit,
consistent with mathematically equivalent expressions having different
floating-point evaluation order. G vetoed ten U replacements. Its fixed-panel
criterion is met, but that is only permission to consider a prospective study;
it does not establish guard completeness, a global identifiability property,
or production readiness.

## U errors and every G veto

The three incorrect unguarded U replacements were all vetoed:

| Case | U result | G result | Meaning |
|---|---|---|---|
| `135900003` | 128/128 training bits, but interval-disproved; 253/256 interpolation and 225/256 outside bits | veto; retains the also-disproved O incumbent | A one-literal adjacent collision exposes ambiguity; no correct expression is selected. |
| `135900102` | 128/128 train and 256/256 interpolation bits, yet interval-disproved; 244/256 outside bits | veto; retains the proved O incumbent | Sample agreement on the entire interpolation split still did not establish identity. |
| `134900138` | 128/128 train bits, but interval-disproved; 238/256 interpolation and 153/256 outside bits | veto; retains the proved O incumbent | The detected matching neighbor is not a safe replacement either; abstention protects O. |

The remaining seven G vetoes are `135900105`, `135900114`, `135900136`,
`134900114`, `134900141`, `134900144`, and `130900329`. On the first six,
O and U were both proved; G retains the incumbent. `130900329` is the
important false veto: O is disproved, U is proved, but G's adjacent-bit
ambiguity check rejects the valid transfer gain and retains O. Consequently
G has 51 rather than U's 52 additional transfer proofs. G is conservative,
not complete.

## The three H-only vetoes

H contains every G veto and adds three:

- `135900124`: the incumbent and G-selected expression are both proved;
  simultaneous perturbation finds another training-bit match, and H keeps O.
- `135900211`: O is disproved while G/U is proved. A different multiplication
  order supplies an ambiguous match, so H vetoes one identity gained by G.
- `136900805`: O and G/U are proved; a different multiplication order causes
  H to retain the incumbent.

Thus H adds no baseline-proof or strict-hit loss, but its ordinary-panel gain
is 23 rather than G's 24. A G pass is not proof of uniqueness: H found
additional collisions outside G's one-literal, fixed-layout neighborhood.

## Replayed audit and resource use

The independent saved-center scan reproduced 7,273,545 candidate trials,
12,200,475 row comparisons and 448 matches over 575 scan modes. The separate
reverse-order guard audit reproduced 289,942 trials, 795,428 row comparisons,
28 collision records, ten G vetoes and thirteen H vetoes. Its largest single
proposal used 6,552 trials / 21,301 row comparisons. The largest U search
mode checked 398,200 rows.

ARM64 training accounting: **169.552 process-tree CPU seconds**, **170.003
elapsed seconds**, and **20,300 KiB** largest child RSS. There were 363
workers for non-refusals, run sequentially. The largest recorded total
worker increment was 1.762 CPU seconds; the maximum guard scan increment was
0.060 seconds. The 8 CPU-second, 15-second timeout and 512 MiB child limits
were enforced; aggregate use was below 600 CPU / 900 elapsed seconds.

Scoring plus scan, guard audit and detail generation used **54.922 CPU
seconds** and **55.012 elapsed seconds**, below the separate 360 / 540-second
allowance. `compare.py` then reported `same: true` against the x86-64 archive.

Environment: ARM64/aarch64, GCC 13.3.0, Python 3.12.3, mpmath 1.2.1,
SymPy 1.12. The reference archive used x86-64, GCC 14.2.0, Python 3.12.16,
mpmath 1.3.0 and SymPy 1.14.0. Despite toolchain differences, all frozen
logical result files reproduced exactly.

## Decision

The previous U-only acceptance failure remains recorded and unchanged.
The guarded G/H results meet the specified fixed-panel engineering checks,
but the data are reused and non-independent. No production change or PR is
recommended from this portability replay. A new prospective study would need
fresh inputs, identity-aware controls, close-coefficient alternatives,
non-dyadic coefficients and explicit measurement of G's false veto behavior.
