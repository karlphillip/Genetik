# ARM64 portability qualification: coefficient identifiability

## Decision

The fixed ARM64 replay reproduced the archived x86-64 decisions and
measurements exactly, and it independently reproduces the **failed** U
acceptance decision. This is portability evidence for the same 256-case
panel, not a new sample. U adds 28 restricted real identities on the 64
continuous-coefficient cases, but makes two incorrect bit-exact
replacements. It also replaces one correct grid identity. The frozen
acceptance rule therefore remains failed; no policy or threshold was
changed.

## Provenance and qualification

- Input branch: `investigation/coefficient-identifiability-20261229`
- Pinned source commit: `dac069709bcfec1bcfd3f404f4c71b09a474f3d6`
- Production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`
- ARM64 output branch: `investigation/coefficient-identifiability-arm64-20261229`
- The complete pinned `SHA256SUMS` passed. The source-binding checks in
  `README.md` passed. The frozen x86-64 offline scan, score replay,
  sensitivity audit, controls, witnesses and decisions were reproduced.
- Release build, 12 Python contracts, six interval-witness contracts,
  native Release smoke, and ASan/UBSan native smoke passed. Leak detection
  was disabled for the sanitizer smoke as specified.
- The independent scan matched the frozen `scan.json` byte-for-byte.
  The full ARM64 comparison reports no differences in selection, fit
  traces, assessment, exact proofs, strict classifications, MSE, output
  bits, controls, witnesses, summary or sensitivity records.

ARM64 used GCC 13.3.0, Python 3.12.3, mpmath 1.2.1 and SymPy 1.12. The
reference x86-64 environment used GCC 14.2.0, Python 3.12.16, mpmath
1.3.0 and SymPy 1.14.0. These are version differences. The archived
outputs still matched exactly. Build flags were strict C++20 with
`-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra
-Wpedantic -Werror`.

The fitting code receives only the incumbent expression and 128 training
rows. It parses a bounded `sin`/`cos`/`exp`, `+`/`-`/`*` grammar; runs
three 40-decimal QR Gauss-Newton updates; tests independent and optionally
tied literal occurrences; then checks the frozen representable-neighbor
and product-order lists against training prediction bits. It accepts a
single unique matching literal vector, otherwise it retains the incumbent
or abstains. Assessment rows, targets and symbolic witnesses are loaded
only after the training log closes. Exact real identity, strict numerical
accuracy and bitwise execution agreement remain separate outcomes.

## Fixed 256-case results

Each cell is `restricted real proofs / strict numerical hits / returned
models`. Proof counts use exact rational interpretation of binary64
literals in the restricted real algebra and were cross-checked with
SymPy. Strict means finite scores on all four splits, with training,
interpolation and outside MSE each at most `1e-24`; boundary predictions
must be finite. Bitwise counts are reported separately below.

| Policy | Continuous (64) | Grid (192) | Total (256) |
|---|---:|---:|---:|
| N, archived incumbent | 0 / 48 / 50 | 144 / 145 / 145 | 144 / 193 / 195 |
| P | 1 / 48 / 50 | 144 / 145 / 145 | 145 / 193 / 195 |
| I | 1 / 48 / 50 | 143 / 145 / 145 | 144 / 193 / 195 |
| A | 10 / 48 / 50 | 143 / 145 / 145 | 153 / 193 / 195 |
| U | **28 / 49 / 50** | **144 / 145 / 145** | **172 / 194 / 195** |

Relative to N, U had 29 exact-proof wins, one loss and 226 ties over all
256 scheduled cases. It added 28 proofs on the continuous subset. On
grid data it gained one proof and lost one. U retained all 193 N strict
hits and added one strict hit, but it did **not** preserve all N exact
identities. There are no inferential p-values: these are reused,
previously inspected cases.

U's selected equations matched every recorded prediction bit on all four
splits in 136 cases. It matched all 128 training prediction bits in 143
cases. These counts do not certify identity: only 172 selected U models
were proved equal in the restricted real algebra, and two of U's matched
replacements were disproved. The interval checker found counterexamples
for the unproved selected expressions; no unresolved selected expression
was used to claim a proof.

### Required case checks

- **137900139 (continuous):** U selected the cosine coefficient
  `0.7519048296508298`; the generating literal is
  `0.7519048296508299`. U is not a real identity, despite matching all
  128 training bits. The adjacent `+1` representable value is proved to
  be the generating identity and the native evaluator reports bits
  `[128, 256, 256, 27]` on training, interpolation, outside and boundary.
- **137900158 (grid):** N was a proved identity with coefficient `0.875`.
  U replaced it with `0.8749999999999999`, losing that identity while
  still matching all 128 training bits. Moving that selected coefficient
  one representable step up gives `0.875`, is proved equal, and also
  reports `[128, 256, 256, 27]` bits. This is the displaced correct
  incumbent.
- **137900144 (grid):** U gains a proved identity where N was not one;
  its prediction bits are `[128, 256, 256, 27]`.

The two wrong U selections are not caused by ARM64 drift. They are the
same cases and expressions as in the x86-64 evidence. In both, the correct
neighbor agrees with the wrong selected expression on the complete
training set. Training-bit equality cannot distinguish them.

## Retrospective ambiguity audit

The frozen post-hoc check examined one-literal adjacent variants of the
130 U replacements. It found 23 variants matching every training bit in
18 cases; interval witnesses disprove equality for each neighbor. The
18 flags include both wrong U replacements and 16 correct U replacements.
If N is retained on every flagged case, the retrospective count is 26
continuous proofs plus 145 grid proofs, **171 total**, with no N proof or
strict hit lost and no wrong replacement in this closed panel. It gives
up two of U's new continuous proofs and restores the displaced grid
identity. This is exploratory reuse of the same panel, not an accepted
policy or independent confirmation. It can miss coupled, more distant or
structurally different alternatives and cannot certify identity.

## Fitting and resource accounting

The previous full-ninth ARM64 evidence commit `132d8f4504d8134b165226bf967894df1315fdec` contains the N resource records for these exact 256 IDs: 189,644
loss attempts. Twenty-five cases exceed the old 1,024-attempt reference
level; the largest is 1,141. This is the observed aggregate N fitting
work for these scheduled cases, not a rerun. Per-case values and prior
outcomes are retained in `evidence/resource-by-case.csv`.

The new polishing replay processed 195 incumbents and preserved all 61
prior refusals. It completed with 100.133 process-tree CPU seconds and
100.270 elapsed seconds, below the 400 CPU / 600 elapsed training cap.
The largest child peak RSS was 21,260 KiB, below 512 MiB. The largest
per-child recorded CPU increment was 1.390 seconds, below eight CPU
seconds; each child was guarded by the 15-second timeout. The runner's
overall stop margin remained active. Per-child wall durations are not
emitted by the frozen runner, so only the 15-second enforced bound and
overall elapsed time are reported.

Across returned incumbents, the independent scans made 4,636,250
candidate-layout trials and 7,647,116 row checks. The tied scans made
454,575 trials and 822,288 row checks. The largest individual scan used
140,625 trials and 269,495 row checks, within the 5^6, 27-layout,
5-million-check and 256-hit caps. Sum of worker CPU increments was
99.885 seconds; the largest was 1.390 seconds.

The ARM64 scoring, sensitivity and independent-scan stages took 7.653,
3.724 and 25.773 elapsed seconds, respectively (about 37.0 process CPU
seconds combined), within the 240 CPU / 360 elapsed assessment allowance.
The archived offline replay took 7.624, 3.627 and 25.600 elapsed seconds
for score, sensitivity and scan. Release and sanitizer builds took 6.580
and 7.887 seconds. Contract suites and sanitizer smoke timings are in
`evidence/timing.txt`.

## Interpretation

The replay establishes that the 28 continuous proofs, two incorrect
replacements, one displaced grid identity and 171-case retrospective
audit are reproducible on ARM64. It does not repair the frozen policy's
false replacements. The next step, if pursued, should be a separately
frozen, disjoint test of a conservative ambiguity abstention rule. No
production change or default change is supported by this portability
replay.
