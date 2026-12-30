# Which coefficient changes can we trust?

**G passed the prospective x86-64 engineering test.** On 256 fresh synthetic datasets it
raised the count of proved real-function identities from 62 to 162. All 144 expressions
it changed had a proof, including 44 where the incumbent already expressed the same
real function. Strict numerical hits rose by just two, from 244 to 246.

The practical gain was correcting coefficient values in equations that already predicted
well. An unchanged output still needs scrutiny. G inherited 85 incorrect expressions,
including 25 that used a nearby simple fraction in place of the generating coefficient.
The fitter declined nine cases. Proceed to a portability check and, if that holds, a
separate native research prototype. Production search, APIs and defaults are unchanged.

[Plan](PLAN.md) · [Per-case decisions](evidence/cases.csv) · [Counts and tests](evidence/summary.json) · [Reproduction](README.md) · [ARM64 task](JETSON_TASK.md)

## Design and provenance

The [freeze commit](https://github.com/karlphillip/Genetik/commit/faa013e9d377ee21af5d621d6a0c595193aa7021)
was published before scheduled generation. All 23 pinned files are unchanged.
The production base is `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
The previous [ARM64 result](https://github.com/karlphillip/Genetik/commit/3155138c4c584c741bcd8257c740b0b9b581fb59)
replayed the earlier 513 cases. It informed this design and contributes no observations
to these tables. Scheduled IDs and training hashes were disjoint from the 1,681 records
in [prior.json](prior.json).

There were 32 designs per family. Sixteen used continuously drawn coefficients stored
as binary64, eight used simple dyadic coefficients, and eight moved one coefficient
one representable step away from a dyadic value. All eight families use the available
dictionary. Transfer changes the composition within that dictionary.
There was no noise. Each design had 128 training points, 256 independent interpolation
points, 256 points outside the training box and 27 boundary and zero probes.

Only the training rows went to the workers. The released nonlinear-pair fit (B) declined
all 256 on residual, routing each case to the existing experimental structural fitter
(N). N returned 247 incumbents. These are the starting point O. The original signed
zeros and other prediction bits count in the training match. Decisions were recorded
and hashed before independent assessment. All arms share that one trace.

- **U** fits coefficients with three high-precision QR updates, checks independent
  and applicable tied coefficients, searches the nearest two binary64 values each
  way, and tries supported multiplication orders. A unique local vector matching all
  training bits is eligible. A bit-exact incumbent stays unchanged.
- **G** additionally keeps the incumbent if changing just one proposed literal by
  one binary64 step in the same expression also matches every training bit.
- **H** extends the veto to simultaneous one-step changes and other supported product
  layouts. G was primary. U and H were descriptive comparisons.

A proof uses exact rational values of parsed binary64 literals, polynomial algebra,
trigonometric parity and matching function arguments. SymPy checked the proved cases.
The interval checker supplied counterexamples for all other selected expressions.
A strict hit requires finite predictions on all four sets and MSE at most `1e-24` on
training, interpolation and outside separately. Refusals count as misses.

## Prespecified results

| Panel | Scheduled | Returned | O proofs | U proofs | G proofs | H proofs | O strict | G strict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Familiar continuous | 64 | 60 | 0 | 41 | 40 | 40 | 58 | 59 |
| Transfer continuous | 64 | 63 | 0 | 24 | 24 | 24 | 62 | 63 |
| Simple dyadic | 64 | 62 | 62 | 62 | 62 | 62 | 62 | 62 |
| Adjacent to dyadic | 64 | 62 | 0 | 36 | 36 | 34 | 62 | 62 |
| **Total** | **256** | **247** | **62** | **163** | **162** | **160** | **244** | **246** |

| G vs O, continuous only | Wins | Losses | Ties | Exact paired p | Holm p |
|---|---:|---:|---:|---:|---:|
| Familiar | 40 | 0 | 24 | 1.819e-12 | 3.638e-12 |
| Transfer | 24 | 0 | 40 | 1.192e-7 | 1.192e-7 |

Both two-sided McNemar tests passed after adjustment over the two primary strata.
The 64 net gains exceed the required 16, with at least six per stratum. G lost zero
incumbent proofs and zero strict hits on the full schedule. All selections were finite.
Only 138900202 and 138900507 crossed the strict numerical threshold. U and H had the
same strict hit counts as G. ID 138900300 was the only returned G expression below
the required accuracy. No supplementary expansion changed the proof totals.

### Continuous coefficients by family

Each row has 16 scheduled designs. The first four were familiar.

| Family | Returned | O proofs | G proofs | G strict |
|---|---:|---:|---:|---:|
| sine_cosine | 15 | 0 | 5 | 15 |
| sine_exp | 14 | 0 | 12 | 14 |
| cos_contrast | 16 | 0 | 15 | 16 |
| square_exp | 15 | 0 | 8 | 14 |
| sine_sum_exp | 16 | 0 | 7 | 16 |
| cos_mix_exp | 16 | 0 | 9 | 16 |
| cos_sine_sine | 16 | 0 | 2 | 16 |
| sine_exp_square | 15 | 0 | 6 | 15 |

The cosine-sine product plus sine illustrates the remaining challenge. All 16
continuous cases met strict numerical accuracy, yet only two had identities.

## Where the guard matters

U changed 147 outputs. It made one incorrect replacement. G vetoed three of the
147 and H vetoed six. All eight recorded collisions were also checked as pairs of
expressions, with interval counterexamples distinguishing their real functions.

| ID | Consequence |
|---|---|
| 138900012 | G blocked the only wrong U replacement. The retained incumbent is also wrong. |
| 138900206 | G vetoed a correct U gain. The incumbent remained wrong. |
| 138900021 | Both the incumbent and proposal were already correct. G retained the incumbent. |
| 138900119 | H additionally kept a correct incumbent where G changed to another proved expression. |
| 138900225, 138900529 | H additionally blocked two correct G gains on adjacent controls. |

At 138900012, U chose `0.7958331984751695` inside a cosine. Its next larger
binary64 value `0.7958331984751696` yielded a proved identity. Both matched all 128
training outputs bit for bit. U matched only 241 of 256 interpolation and 208 of 256
outside predictions. G had no basis in training data to choose the true value and
kept the original fit. At 138900206 the same conservative rule cost a real gain.
These two observations explain why comparing only proof totals would favor U by one
and miss the failed safety criterion.

### Adjacent controls and binary64 behavior

Of the 62 returned adjacent controls, O expressed the unperturbed, incorrect grid law
in 61. G corrected 36 of those 61 and retained the other 25. One other incorrect O
model stayed unchanged. G introduced no incorrect grid selection. In 138900024,
138900027 and 138900528 the grid law evaluated in the generator's order matched
all training bits, despite differing from the generating law. Incumbents may use
different multiplication orders. In 138900528 the incumbent itself matched all
training bits, preventing a proposal.

Only 140 of the 162 G proofs matched every prediction bit over all 667 points.
Of the 144 G changes, 132 matched all bits. Interpolation MSE improved on 143
changes and rose once, from 1.44e-34 to 4.81e-34 on 138900217, where both expressions
were proved. Outside MSE improved on all 144. This last comparison is descriptive.
Agreement on finite observations cannot certify identity or uniqueness.

## Work and validation

The serial x86-64 run used GCC 14.2, C++20 with `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math`,
Python 3.12.16, mpmath 1.3.0 and SymPy 1.14.0. Training closed all 256 IDs once.
There were no failed scheduled calls or reruns.

| Measurement | Observed | Limit |
|---|---:|---:|
| Training process-tree CPU / elapsed | 168.194 / 168.179 s | 600 / 900 s |
| Maximum combined measured workers per case | 1.062 s | 10 CPU s |
| Largest child RSS | 16,368 KiB | 512 MiB address space per worker |
| Scoring and independent audits, shell user + system / elapsed | 18.361 / 18.279 s | 360 / 540 s |

The address-space bound was enforced per training worker. RSS is a separate observation.
The shell measurement including training startup was 158.514 user + 9.703 system,
168.331 elapsed seconds. Builds, rehearsal, tests and a second offline verification
were separate. The second verification used 18.950 user + 1.619 system, 20.502 elapsed
seconds. It read the compressed archive and did no fits.

B used 221,168 loss attempts. N used 166,137, with 46 conditional ninth starts,
seven cases above 1,024 and a maximum of 1,152. The independent replay of the
postprocessor checked 3,062,855 candidates and 4,936,623 row comparisons. The
combined guard scan reproduced 141,174 trials and 299,998 comparisons. The simple
G check accounted for 1,386 of those trials and 10,416 comparisons. The largest
full guard scan used 2,178 trials against a 19,656 ceiling.

B workers consumed 67.34 CPU seconds, N 40.68 and the 247 Python postprocessors
59.75, including process startup. Inside the postprocessors the solver used 34.53
CPU seconds and the joint G/H audit 0.524. This design does not measure standalone
G latency or establish a production speedup.

During preparation, an empty rehearsal setup stopped before fitting because the
plan file was missing. The eight disposable cases then exposed a CSV export conversion
error. The fix and successful rescoring preceded the freeze. No rehearsal case entered
the primary panel. The Release and ASan/UBSan smokes passed with leak detection off
for ASan. The 21 harness tests and six witness tests passed. Replaying the compressed
log reproduced selection, scoring, witnesses, scans, summary and per-case CSV exactly.

[Work and collision records](evidence/guard_scan.json) · [Diagnostic tables](evidence/tables.json) · [Split changes](evidence/detail.json) · [Full archive](evidence/)

## Limits and decision

The proof increases come from postprocessing successful structural fits in a
restricted, noiseless dictionary. The guard checks a small local neighborhood.
There is no guarantee against distant alternatives, noise, new grammars or different
rounding behavior. All 85 disproved G outputs were inherited. An API must distinguish
an accepted rewrite, an ambiguity veto, no proposal and an upstream refusal.
Keep these distinctions in the next native experiment and preserve the original
expression on abstention. No production integration or change to search defaults is
recommended from this study.
