# ARM64 portability qualification: adaptive nonlinear retry

This is a same-input portability replay of the fixed 210-case schedule in
[`../README.md`](../README.md). It is not a new independent confirmation and
does not change the frozen policy or acceptance criteria. The source branch
at `b585ab11bd5b7ddaf69d5fae1f03c6737bf89760` and production base
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab` remain the reference.

## Result

The ARM64 run reproduced the published choices, equation dispositions and
assessment scores. The requested three retained primary equations are
recovered by J; the zero-budget case makes no ninth fitting call; and the
last-slot displacement equation is retained by T/G/J (also V/W), while F
still refuses it. The adaptive policy reproduces G's full-budget retries and
adds partial retries. It does **not** close the gap to F: its 12 fresh
F-only proofs are all sine-cosine-product cases.

The replay therefore qualifies the implementation and frozen evidence for
ARM64 portability. It does not show general superiority of J over G: the
five-proof J-over-G gain has exact two-sided paired sign-test `p = 0.0625`.
The comparison is descriptive and retains the original interpretation.

## Qualification and resources

| Check | ARM64 result |
|---|---|
| Source/evidence SHA256SUMS | all entries pass |
| Frozen portable audit and separate recount | byte-identical to published results |
| Previous 17 insufficient-slack records and displacement incident | all 18 linked records verified |
| Opportunity replay with predecessor records | byte-identical to published `evidence/opportunity.json` |
| Strict Release contracts | pass |
| Disposable 12-ID run and harness/accounting suite | pass; 20 tests |
| Retry-cap sweep | 128 caps x 3 limit modes = 384 pass; 128 saturated on the fixture |
| Multi-TU coefficient reconstruction and nonlinear-pair tests | pass |
| Focused ASan/UBSan smoke | pass with a 300-second diagnostic timeout; no sanitizer report |
| Fixed schedule | 210/210 IDs; 1,470 calls; no failed IDs |

Release panel command completed in **431.228 process-CPU seconds** and
**431.077 elapsed seconds**, including training, candidate scoring and report
inputs. Maximum observed child RSS was **29,040 KiB**. The highest observed
`B + one alternative` pair was **0.904226 CPU seconds**, well below the
six-second pair cap. Each child remained inside its 3-CPU-second,
10-elapsed-second and 512-MiB address-space bounds. The outer ceiling was
800 CPU / 1,200 elapsed seconds.

The strict Release build used GCC 13.3.0, C++20, `-O3 -DNDEBUG`,
`-ffp-contract=off -fno-fast-math`, pthreads, warnings-as-errors. Environment
and per-call timing records are in [`environment.json`](environment.json),
[`evidence/meta.json`](evidence/meta.json), and the compressed raw logs.

### Sanitizer timeout discrepancy

The repository `checks.sh sanitize` invokes `smoke.py` with a 120-second
per-child timeout. On this ARM64 host the instrumented T process took 124.311
seconds and hit that timeout, with no sanitizer diagnostic. I then copied the
smoke script to `/tmp` and changed only its subprocess timeout from 120 to 300
seconds. The same disposable fixture/policies T, G, J and F completed in
124.311, 124.328, 127.818 and 126.356 seconds. The partial-grant assertion
passed and no ASan/UBSan report appeared. The tracked source and smoke script
were not changed. This is a timeout-margin discrepancy, not evidence that the
120-second command completed successfully.

The README's unittest example sets a relative `DEV_OUTPUT`, then changes the
working directory to the benchmark directory. That makes its disposable log
path resolve incorrectly. The tests passed when `DEV_OUTPUT` was made
absolute; no test logic was changed.

## Fresh 192-case panel

Counts are restricted exact proofs / strict numerical hits / returned models.
A strict hit has finite predictions on all four splits and MSE at most
`1e-24` on training, interpolation and outside-box data. A numerical hit is
not a symbolic identity proof.

| Fresh family | n | T | F | G | J | V | W |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nonlinear product | 64 | 18/26/26 | 40/54/54 | 39/52/52 | 40/54/54 | 38/50/50 | 29/41/41 |
| Sine-cosine product | 64 | 19/31/31 | 47/63/63 | 31/46/46 | 35/51/51 | 32/47/47 | 24/36/36 |
| Cosine contrast | 16 | 10/13/13 | 12/16/16 | 12/16/16 | 12/16/16 | 12/16/16 | 11/14/14 |
| Biased product | 16 | 5/9/9 | 5/9/9 | 5/9/9 | 5/9/9 | 5/9/9 | 5/9/9 |
| Sine offset | 16 | 1/2/2 | 1/2/2 | 1/2/2 | 1/2/2 | 1/2/2 | 1/2/2 |
| Excluded triple-sine control | 16 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 |
| **Total** | **192** | **53/81/81** | **105/144/144** | **88/125/125** | **93/132/132** | **88/124/124** | **70/102/102** |

B returned no candidate on the 192 fresh cases. No policy returned an invalid
candidate. J's 132 strict hits include 39 expressions disproved as exact
identities; the 93 proof count is the restricted symbolic criterion.

### Paired J comparisons on fresh cases

| Comparator | Wins / losses / ties (restricted proof) | Exact two-sided p | Holm p (the three primary comparisons) |
|---|---:|---:|---:|
| G | 5 / 0 / 187 | 0.0625 | 0.0625 |
| T | 40 / 0 / 152 | 1.818989e-12 | 5.456969e-12 |
| F | 0 / 12 / 180 | 0.00048828125 | 0.0009765625 |

J's 12 losses against F are precisely the fresh IDs
`134900101, 134900110, 134900114, 134900121, 134900124, 134900125,
134900133, 134900137, 134900138, 134900141, 134900144, 134900158`;
all are sine-cosine products. In these cases F's replacement fit used 19–127
attempts. J had either zero remaining attempts (two cases) or only 7–57,
which stopped at the evaluation limit. It is not accurate to describe the
adaptive policy as retaining F's recoveries.

J versus V was 8/3/181 and J versus W 25/2/165 on restricted proofs; those
comparisons remain exploratory. G and J outputs matched wherever G returned
an equation. The first eight T trials, including expressions and accounting,
are identical within each G/J/V/W continuation. All T-admitted expressions
were retained by G/J/V/W.

## Retained controls and requested cases

The 18 diagnostic controls are excluded from the fresh counts.

| Case | T | F | G | J | J retry allowance / use |
|---|---|---|---|---|---:|
| 131900332 | refuse | proof | refuse | proof | 105 / 17 |
| 131900430 | refuse | proof | refuse | proof | 117 / 117 |
| 131900440 | refuse | proof | refuse | proof | 81 / 19 |
| 131901113 | refuse | refuse | refuse | refuse | 0 / 0; no ninth call |
| 133900028 | proof | refuse | proof | proof | 0 / 0; T's slot-eight result kept |

On 133900028 the selected T result is the exact stored generating
expression. G and J keep it without a retry. F's eighth-slot replacement
removes it and returns no model. This reproduces the displacement incident.

J ran 104 retries on the fresh panel: the 74 G full-budget retries are
identical, plus 30 partial grants. Those partial retries received 7–57
attempts, used 1,726 attempts total, and stopped 20 times at the evaluation
limit and 10 times at minimum step. For J the fresh attributed CPU was
140.683 seconds, versus 140.237 for G and 137.766 for F (these include the
shared B cost per policy). J was 0.32% above G and 2.12% above F on fresh
cases; the all-210 differences were 0.50% and 2.36%. Both are below the
frozen 10% guardrail. Timing is descriptive across architectures.

## Retrospective opportunity audit — separate from prospective evidence

`opportunity.py` was run with the two earlier public evidence directories;
its JSON exactly matches the frozen `evidence/opportunity.json`. This
reorders saved decisions and makes no fit calls. The deduplicated routed
universe is 786 inputs: 465 earlier routed cases, 128 translation cases,
192 fresh cases and the single displacement incident (the script excludes
17 duplicated controls and 15 prior inputs resolved by B). Across those
786, the second single-term fit was admitted **zero** times and won **zero**
times. The first single-term fit was admitted 54 times and won 36 times in
the 480-case stratum. This is retrospective evidence only; it is not an
adaptive policy result and supplies no prospective runtime measurement.

## Cross-platform discrepancies and evidence interpretation

- The original target rows, IDs, schedule, training/assessment associations,
  control draws and arm routing match. The full 1,470-row per-case table has
  no difference in outcome, proof, strict-hit, invalid, complexity, retry,
  or fitting-account fields.
- `compare.py` reports 210/210 records as changed at its broad raw-text
  level because low-level floating-point diagnostics differ on ARM64. Its
  structured signatures show no changed pool/shortlist, starts, caps, stop
  reasons, seeds, fitted expressions, reconstructed expressions, winner or
  selected expression. Every score record matches.
- B's baseline loss-attempt work differs on five fresh IDs, while remaining a
  refusal with unchanged search visit/start counts: 134900030 (817 x86 to
  897 ARM), 134900031 (966 to 850), 134900044 (815 to 812), 134900046 (908
  to 907), and 134900512 (962 to 1216). This is platform-sensitive fitting
  work, not a recovery or selection change.
- The independent crosscheck reproduced all 2,932 MSE values exactly across
  733 returned models: largest difference 0.0. It found 516 restricted proofs
  and no additional proof under the optional exponential expansion. The
  interval witness records have identical dispositions on both hosts: 217
  disproved and 516 unresolved/no-separation. Unresolved is not a proof.
- SymPy is 1.12 here versus 1.14.0 on x86-64. Crosscheck results are otherwise
  identical.

The panel confirms same-input ARM64 portability. It does not validate
statistical generalization, and it does not establish a general advantage
for the adaptive retry over F.
