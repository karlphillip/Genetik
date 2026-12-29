# A one-step ambiguity check protects previously recovered equations

**The simple guard G passed the fixed archive checks.** It added 24 restricted
identities on the 192 ordinary ninth-start inputs and 51 on the 272 transfer
inputs. It lost no incumbent proof or strict numerical hit on either panel or
the 49 controls. The stronger check H also passed, with one fewer new proof.

This is a bounded engineering replay on two existing, disjoint sets of
synthetic inputs. Neither had contributed cases to the prior 256-case
coefficient diagnostic. The original structural search results were
available before the new policies ran. The findings support a prospective
test with new data. They establish neither a general identifiability
guarantee nor a reason to change Genetik defaults.

## What was measured

The earlier [x86-64 study](https://github.com/karlphillip/Genetik/commit/dac069709bcfec1bcfd3f404f4c71b09a474f3d6)
and its [Jetson replay](https://github.com/karlphillip/Genetik/commit/a66475f1036f51b17f2cc5fc9538f5a850c65f1c)
showed two wrong changes that matched all 128 training predictions.
One displaced a correct equation. Retrospectively, vetoing an update
when an adjacent coefficient matched the same observations would have
caught both errors. That original failure stands. I verified the ARM64
files and replayed the saved-center scan against all 5,090,825 trials,
reproducing all 311 matches. The old cases are excluded here.

The new [plan](PLAN.md), training program, data and limits were pinned
in `8d327bbfd6601febd52b7320d1dd3cbab47577b9` on production
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab` before the scheduled pass.

- **O** keeps each archived incumbent, including refusals. The first
  archive uses policy N. Transfer uses policy T after the original B
  refusal, with 15 direct B returns retained.
- **U** runs the unchanged coefficient postprocessor from the earlier
  study. It tries high-precision QR, independent and tied magnitudes,
  neighboring coefficients and equivalent product orders. It accepts a
  unique literal vector matching all training predictions bit for bit
  within its bounded search.
- **G** considers only proposed U replacements. It moves one literal at
  a time to the next smaller or larger representable value in the chosen
  evaluation order. If any alternative still matches all 128 training
  outputs including signed zeros, G keeps the original incumbent.
- **H** checks all combinations of one-step changes and all supported
  multiplication orders. Any collision also retains the incumbent.

The vetoes use training rows alone. No alternative found by a guard is
adopted. The policies share one fit trace and one combined guard scan.
No structural search, additional data generation or production edit occurred.

## Results

A proof uses restricted real algebra and exact rational interpretations
of the parsed binary64 literals. Strict numerical hits require finite
scores on all four splits and MSE at most 1e-24 on training, interpolation
and outside individually. Every strict-hit indicator stayed unchanged for
every policy on every case.

| Panel | Cases | O proofs | U proofs | G proofs | H proofs | Strict hits per policy |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary N, continuous | 48 | 0 | 24 | 24 | 23 | 36 |
| Ordinary N, grid | 144 | 98 | 97 | 98 | 98 | 99 |
| Ordinary N, all | 192 | 98 | 121 | **122** | 121 | 135 |
| Separate stress and regression controls | 49 | 31 | 30 | **31** | 31 | 31 |
| Transfer, continuous | 136 | 0 | 52 | 51 | 51 | 99 |
| Transfer, grid | 136 | 97 | 97 | 97 | 97 | 98 |
| Transfer, all | 272 | 97 | 149 | **148** | **148** | 197 |

Counts use scheduled denominators. The 150 original refusals were preserved.
All 363 returned incumbents already met the numerical threshold, so this
panel cannot demonstrate improved numerical threshold recovery. G gained
24 proofs and lost zero on ordinary N, retained all 31 control proofs,
and gained 51 and lost zero on transfer. No inference treats the panels,
shared traces or host replays as independent random replications.

The 24 ordinary gains were ten nonlinear products, four sine-cosine
products, four cosine contrasts, three mixed arguments and three solo
expressions. Transfer gains included 13 square exponentials, 12 cosine
contrasts, ten mixed arguments, seven nonlinear products, six trigonometric
products, two cosine differences and one biased trigonometric pair.
Two transfer gains were direct B outputs and 49 were T outputs.

## Why the simpler check helped

U proposed 233 replacements. G rejected ten and accepted 223. All 223
were proved under the restricted rules. Of these, 75 added proofs and
148 replaced an already correct expression. All 223 improved measured
training, interpolation and outside MSE compared with their incumbents.
Boundary MSE improved on 130 and tied on 93. Only 216 of the 223 changes
matched all 667 recorded predictions bit for bit. A different evaluation
order can change prediction bits while preserving the real equation.

The ten vetoes included all three wrong U replacements. Six other vetoes
preserved a proved incumbent when U was also proved. The remaining veto,
`130900329`, declined a genuine new transfer identity.

| Wrong U change | Prior proof | Matching train / interpolation / outside / boundary predictions | What the collision revealed |
|---|---|---|---|
| 135900003 | No | 128 / 253 / 225 / 27 | An adjacent literal recovers the true equation |
| 135900102 | Yes | 128 / 256 / 244 / 27 | Even all interpolation predictions match the wrong law |
| 134900138 | Yes | 128 / 238 / 153 / 19 | The adjacent matching alternative is also wrong |

The last case is why the guard abstains. Choosing a neighboring fit would
still have lost the correct equation. The first case also shows the cost
of abstaining. Although a neighbor was correct, the incumbent remained
wrong because training observations did not resolve the choice.

H vetoed three additional proved replacements. On `135900124`, a joint
change to two coefficients produced a different law with identical
training predictions. On `135900211` and `136900805` the alternative
needed a different multiplication order. G happened to choose the right
equation in these cases. H protected against the wider ambiguity but
gave up a new proof on `135900211`. **A passing G check does not establish
uniqueness.** Neither check excludes distant alternatives, different
model structures or small undetectable additive offsets.

## Cost and verification

Training closed once with 513 bound records. It used 90.726 process-tree
CPU seconds and 90.857 elapsed seconds. The largest child RSS was
16,496 KiB. The highest parent-observed CPU increment around one worker
was 0.968 seconds. The child timers measured 57.271 CPU seconds for U
and 1.199 seconds for the shared G/H scan. The difference from process-tree
time includes interpreter startup and orchestration. There is no separate
end-to-end time measurement of G alone.

| Check | Work | Training row comparisons |
|---|---:|---:|
| U center neighborhoods | 7,273,545 vector-layout trials | 12,200,475 |
| G subset of guard scan | 2,146 trials | 19,750 |
| H including G | 289,942 trials | 795,428 |

The independent saved-center audit reproduced all 448 U matches over 575
scans. A separate traversal of the guards using binary encodings verified
all 28 collisions and all veto decisions. Every collision had an interval
witness separating the alternative real law from the U expression.
The largest individual U search mode used 398,200 row checks. The largest
guard used 6,552 trials and 21,301 row comparisons. The first offline
assessment and independent scans used 32.65 elapsed seconds and about
32.62 CPU seconds. Analysis and reporting were separate.

The native evaluator used Genetik's released parser and strict floating
point on every returned policy expression and recorded collision. Saved
incumbent scores matched. SymPy agreed with the restricted proof
dispositions for every policy output. The 246 unique truth-comparison
witness records all disprove equality. They include alternative expressions
and are separate from the 28 pairwise collision witnesses.

Seventeen local Python tests, six witness tests, the disposable native
Release and ASan/UBSan checks passed. Leak detection was off for the
sanitizer smoke. This is focused qualification of an offline Python
postprocessor with C++ scoring. No general C++ solver performance, noisy
data, continuous-domain safety, architecture portability or competitive
advantage is claimed.

## Next decision

Use G as the primary candidate for a separate, prospective test once
portability is verified. Keep H as a comparison. Include close-coefficient
alternatives, non-dyadic parameters and genuinely different generating
families. Keep the distinction between precision on already successful
fits and discovery of missing structures. No production PR is warranted
from this archived comparison alone.

[Case table](evidence/cases.csv) · [Outcomes](evidence/summary.json) ·
[Vetoes and error changes](evidence/detail.json) ·
[Training record](evidence/meta.json) · [Reproduction](README.md)
