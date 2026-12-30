# ARM64 qualification: native coefficient guard

## Decision

The C++20 postprocessor passed the fixed ARM64 differential qualification on
both archived panels. It reproduced every checked coefficient center, ordered
scan hit, work counter, candidate/proposal decision, selected expression tree
and literal bit pattern, score, proof disposition, and veto. The evidence
supports portability of this bounded postprocessor on this fixed data; it does
not establish end-to-end search speedup, general recovery, or a production API.

## Pinned inputs and environment

- Source: `660d10cf9b0ae5ae13bdf96be51a497364f29597`
- Parent / production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`
- Historical audit panel: source commit `75a1887baa50634879120dc8383cfa5177c00b47`,
  manifest SHA-256 `2288dd2026efa42911e624794ad2ef14f30c2bd5b42de4501c349e030f816450`
- Confirmation panel: source commit `46551de34d3826f9142d9febd0e41a01f8c483fa`,
  manifest SHA-256 `6d6046cef5e0adacfce1aa8468db457dcab86461e601891628147d85a23a0da3`
- ARM64 Jetson, Linux aarch64, GCC 13.3.0, Python 3.12.3, mpmath 1.2.1,
  SymPy 1.12.
- Release flags: `-std=c++20 -ffp-contract=off -fno-fast-math -pthread
  -O3 -DNDEBUG` plus the published warnings and include flags.

All 27 source-bundle checksums passed before execution. The fixture extractor
checked every file in both pinned snapshots. The runner verified both manifest
digests and bound worker records to the exact incumbent-plus-training-row
input bytes. `CONFIRM_DATA` was unset.

## Replay and differential results

| Panel | Scheduled | Upstream refusals | Returned incumbents | O / U / G proofs | O / G strict hits | G vetoes |
|---|---:|---:|---:|---:|---:|---:|
| Historical audit | 513 | 150 | 363 | 226 / 300 / 301 | 363 / 363 | 10 |
| Confirmation | 256 | 9 | 247 | 62 / 163 / 162 | 244 / 246 | 3 |
| Total | 769 | 159 | 610 | — | — | 13 |

Every published historical and confirmation result reproduced. The native
audit summaries report `differences: {}`. The independently rescored case
tables match the pinned tables byte for byte. Across the native traces, the
audit compared the binary64 QR centers and their bit patterns, ordered hit
parameters, scan candidates/checks, checked rows, iterations, layouts,
pruning, exact rows, single-literal trials/checks/collisions, validation rows,
U/G decisions, and expression trees. The scorer also compared all four split
MSE bit patterns, prediction-bit counts, strict-hit decisions, proof results,
and counterexample dispositions. No intermediate or final numerical
discrepancy was found between the x86-64 reference records and ARM64.

| Differential counters | Historical audit | Confirmation |
|---|---:|---:|
| Feature candidates | 7,273,545 | 3,062,855 |
| Feature row checks | 12,200,475 | 4,936,623 |
| Ordered training hits | 448 | 323 |
| QR rows | 220,800 | 145,536 |
| Single-literal trials / row checks | 2,146 / 19,750 | 1,386 / 10,416 |

The G policy added 175 proofs over O across these two panels (75 in the
historical panel: 301 vs 226; 100 in the confirmation panel: 162 vs 62). There were
zero G losses of incumbent proofs or strict hits, and zero incorrect G
replacements. The 13 vetoes are:

| Panel | Case | Effect verified from the archived proof records |
|---|---:|---|
| Historical | 134900114 | O and U are proved; veto retains a correct incumbent |
| Historical | 134900138 | O is proved and U is disproved; G preserves the proof |
| Historical | 134900141 | O and U are proved; veto retains a correct incumbent |
| Historical | 134900144 | O and U are proved; veto retains a correct incumbent |
| Historical | 135900003 | O and U are both disproved; G retains the disproved incumbent |
| Historical | 135900102 | O is proved and U is disproved; G preserves the proof |
| Historical | 135900105 | O and U are proved; veto retains a correct incumbent |
| Historical | 135900114 | O and U are proved; veto retains a correct incumbent |
| Historical | 135900136 | O and U are proved; veto retains a correct incumbent |
| Historical | 130900329 | U is proved while O is not; G sacrifices this proof |
| Confirmation | 138900012 | O and U are both disproved; G retains the disproved incumbent |
| Confirmation | 138900021 | O and U are proved; veto retains a correct incumbent |
| Confirmation | 138900206 | U is proved while O is not; G sacrifices this proof |

Thus the rule has two false vetoes (130900329 and 138900206), preserves two
correct incumbents against wrong U replacements (134900138 and 135900102), and
leaves the two cases where both O and U are wrong unchanged. It is an ambiguity
guard, not a general identity certificate.

## CPU and memory

One serial worker was run for each panel and method. The measured process CPU
is `RUSAGE_CHILDREN` for the worker process and includes its startup, input
parsing, reconstruction/reference calculation, and output. Fixture extraction,
input packet creation, compilation, and independent scoring are outside this
timer. No workers overlapped.

| Panel | Method | Process CPU | Wall | Max child RSS | Calls | CPU / call |
|---|---|---:|---:|---:|---:|---:|
| Historical | Native C++ | 1.802243 s | 1.850539 s | 17,308 KiB | 363 | 4.97 ms |
| Historical | Python reference | 112.813038 s | 113.289801 s | 20,540 KiB | 363 | 310.78 ms |
| Confirmation | Native C++ | 0.875210 s | 0.892028 s | 18,572 KiB | 247 | 3.54 ms |
| Confirmation | Python reference | 66.344168 s | 66.619810 s | 20,160 KiB | 247 | 268.60 ms |
| Both | Native C++ | 2.677453 s | 2.742567 s | 18,572 KiB | 610 | 4.39 ms |
| Both | Python reference | 179.157206 s | 179.909611 s | 20,540 KiB | 610 | 293.70 ms |

The pooled process-CPU ratio is **66.92×** in favor of C++ for this exact
postprocessing batch. The published x86-64 batch measured 2.032 s native and
107.457 s Python (52.88×). On this Jetson, the native batch used 31.7% more CPU
than that x86-64 native batch, and Python used 66.7% more CPU; these are
single-batch host observations, not controlled platform-performance estimates.
Peak child RSS was 20,540 KiB. Every worker stayed below its panel cap (native
180 CPU / 300 wall s; Python 300 CPU / 450 wall s; 512 MiB address space).

## Validation and sanitizer scope

- Release C++ contracts passed.
- Published panel harness tests: 6 tests passed.
- Historical panel tests: 17 passed; confirmation panel tests: 21 passed.
- Equation-witness tests: 6 passed.
- Offline replay and scorer verification passed; regenerated summaries match
  the retained summaries byte for byte.
- ASan/UBSan contracts passed with `detect_leaks=0`, matching the documented
  environment workaround. LeakSanitizer is therefore unverified.
- An ASan/UBSan trace smoke matched all eight selected historical incumbents
  and all eight selected confirmation incumbents against Release traces,
  excluding timing fields.
- The published full historical instrumented replay uses a 180 s subprocess
  timeout and exceeded it on ARM64. A temporary timeout extension was started
  then stopped rather than expanding the assignment allowance. Consequently,
  full-panel sanitizer trace parity is not claimed. The Release all-case
  differential pass is complete and exact.

## Limitations

`Precision.hpp` uses a two-double approximation for fitting, not a general
multiple-precision or correctly-rounded arithmetic implementation. The
postprocessor only handles the narrow three-variable grammar, expression
envelope, coefficient range, and bounded scans described in `PLAN.md`. It
does not rerun or replace upstream fits. The single-step neighboring-literal
veto cannot distinguish laws that agree on all observed rows, and can reject a
correct new proof as shown above. RSS is process high-water RSS, not an
allocation measurement. Timing covers postprocessing only, not evolutionary
search.
