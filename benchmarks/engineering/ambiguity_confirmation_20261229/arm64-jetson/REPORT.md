# ARM64 portability qualification: prospective coefficient ambiguity

This is a one-host portability replay of the frozen 256-case panel, not an
independent statistical sample. No production code, defaults, scheduled data,
or frozen protocol files changed. The single ARM64 fit pass was completed in
the frozen order; there were no scheduled fit retries.

## Integrity and qualification

- Pinned source: `46551de34d3826f9142d9febd0e41a01f8c483fa`.
- Frozen protocol parent: `faa013e9d377ee21af5d621d6a0c595193aa7021`.
- Production grandparent: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- The 23 frozen files and all published SHA-256 entries verified unchanged.
- Release build, native contracts, polish tests, all 21 ambiguity harness
  tests, and all six equation-witness tests passed. A disposable eight-case
  ASan/UBSan smoke passed with the documented `detect_leaks=0` setting.
- The offline archive replay reproduced 256 cases with no changed policy
  selection, proof, strict hit, MSE, prediction-bit record, witness, scan,
  detail, summary, or CSV result. The replay tables compare byte-for-byte.
- The one ARM64 training pass closed all 256 IDs. The post-close scorer and
  audits completed. Nine N routes returned their documented refusal; there
  were no infrastructure or scorer failures.

Environment: Linux `aarch64`, GCC 13.3.0, Python 3.12.3, mpmath 1.2.1,
SymPy 1.12. The reference archive is x86-64, GCC 14.2.0, Python 3.12.16,
mpmath 1.3.0, SymPy 1.14.0. The training-library hash and all frozen
input/source hashes match. The native executable hashes differ, as expected
for separately compiled architectures.

## Confirmation outcomes

The independently recomputed restricted-identity totals match the published
x86-64 record exactly:

| Policy | O | U | G | H |
|---|---:|---:|---:|---:|
| Restricted identities | 62 | 163 | 162 | 160 |
| Strict numerical hits (`MSE <= 1e-24` on train, interpolation, outside) | 244 | 246 | 246 | 246 |

G adds 100 restricted identities over O, loses no O identity and loses no O
strict hit. G gains two strict hits relative to O. It introduces no
mathematically disproved replacement: every changed G result is proved by the
restricted checker. This is a result for the frozen finite panel and restricted
dictionary only.

For the primary continuous strata, O has zero proofs in each stratum. G has 40
proofs in the 64 familiar cases and 24 in the 64 transfer cases. These are net
gains of 40 and 24 with no proof or strict-hit losses. The two-sided exact
McNemar p-values and Holm-adjusted values match x86-64: familiar
`1.8189894035458565e-12` and `3.637978807091713e-12`; transfer
`1.1920928955078125e-7` for both. The fixed acceptance calculation therefore
reproduces, but ARM64 supplies portability evidence rather than a new
independent confirmation.

U returns 163 proofs, one more than G, but its result for `138900012` is
disproved. G vetoes that unsafe change. Across the complete panel, 140 of G's
162 proved expressions match every stored prediction bit across all four
splits. The remaining proved expressions are mathematically equivalent under
the restricted checker but differ in binary64 evaluation on at least one
stored point. Conversely, 85 G outputs are mathematically disproved even
though many meet the numerical threshold. Numerical fit, mathematical identity,
and binary64 execution equality are separate outcomes.

## Ambiguity cases

The current 256-case panel has **three G vetoes**, not ten:

| Case | O | U | G | Interpretation |
|---|---|---|---|---|
| `138900012` | disproved | disproved | veto, retains O | U matches all 128 training bits but is a wrong real-function replacement. Its proposed adjacent literal also matches training. Abstention does not repair the already-wrong incumbent. |
| `138900206` | disproved | proved | veto, retains O | A genuine correct U gain is sacrificed by G's local one-step ambiguity rule. |
| `138900021` | proved | proved | veto, retains O | The incumbent already has the identity, so the veto loses no identity against O. |

H adds three vetoes beyond G: `138900119`, `138900225`, and `138900529`.
At 119, O and G are both proved, so H's abstention preserves an identity.
At 225 and 529, O is disproved while G is proved; H blocks two correct G gains.
Accordingly H ends at 160 proofs, two below G.

The task's “ten G vetoes / three incorrect unguarded replacements” refers to
the **earlier 513-case panel**, not this frozen 256-case panel. I separately
checked the retained ARM64 records from that earlier
[qualification](https://github.com/karlphillip/Genetik/tree/3155138c4c584c741bcd8257c740b0b9b581fb59/benchmarks/engineering/coefficient_ambiguity_20261229/arm64-jetson).
Its ten
G vetoes were `134900114`, `134900138`, `134900141`, `134900144`,
`135900003`, `135900102`, `135900105`, `135900114`, `135900136`, and
`130900329`. The three incorrect U replacements (`135900003`, `135900102`,
`134900138`) were all vetoed. Six other vetoes retained an already-proved
incumbent; `130900329` was a false veto of a correct transfer gain. Those
historical outcomes are not pooled with the prospective panel.

### Near-grid negative controls

Cases `138900024`, `138900027`, and `138900528` move a generating coefficient
one representable binary64 step off a dyadic grid point. For each, the
unchanged-grid wrong law matches all 128 training prediction bits. That is a
finite-sample collision, not an identity:

| Case | Wrong grid-law bit matches: train / interpolation / outside / boundary | Wrong-law MSE: train / interpolation / outside |
|---|---|---|
| `138900024` | 128 / 253 / 242 / 27 | `0`, `1.0833355937178202e-34`, `4.122693787203927e-34` |
| `138900027` | 128 / 255 / 245 / 23 | `0`, `3.009265275584559e-36`, `3.490748024201865e-34` |
| `138900528` | 128 / 254 / 237 / 25 | `0`, `3.851859888774472e-34`, `2.6481536735324493e-33` |

All three remain below the broad `1e-24` strict numerical threshold on the
first three splits despite being mathematically disproved. In 528, O itself
has the complete 128/128 training-bit collision, so the postprocessor retains
it. These controls demonstrate why the exact-identity disposition cannot be
replaced by numerical threshold or training-bit agreement.

## Cross-architecture differences

`x86-arm64-comparison.json` reports no differences in selected expressions,
proofs, strict hits, assessment MSEs, prediction-bit counts, witnesses,
guard decisions, or derived files. Pool contents, start order, fitted and
selected expression strings, proposal values, and N work/stop counters match.

There is limited intermediate floating-point drift in all 256 N-routed cases:
among 2,094 trial rows, the recorded baseline-relative residual changed in
1,795 rows, selected-relative residual in 1,782, and selected L2 in 1,697.
The maximum absolute difference in either relative-residual field or L2 was
`6.661338147750939e-16`; the maximum relative difference was
`2.199417102373758e-15` (19 representable steps at the worst reported value).
Affine/tangent-start fields, trial counts, evaluation counts, fitted strings,
selected values, stop reasons, start ordering, and proposal/guard traces did
not change. This is consistent with small platform arithmetic differences;
the replay does not isolate a particular library or instruction as the cause.

One B worker's `lossAttempts` changed: case `138900013` used 1,254 on x86-64
and 1,127 on ARM64. Its route, incumbent, expression, and every downstream
selection and assessment remained the same. B total attempts were 221,168 on
x86-64 and 221,041 on ARM64. N attempts matched at 166,137. This work-counter
change is retained as a portability discrepancy, not normalized away.

## Resource use

| Stage | Process-tree CPU | Elapsed | Limit |
|---|---:|---:|---:|
| 256-case training | 277.557 s | 278.027 s | 600 / 900 s |
| Fresh scoring and audits (`audit.sh`, shell user + system) | 32.765 s | 32.787 s | 360 / 540 s |
| Offline archive audit replay (`audit.sh`, shell user + system) | 33.065 s | 33.105 s | 360 / 540 s |

The training shell measured 267.471 user + 10.133 system seconds and 278.189
elapsed; the trainer's authenticated process-tree accounting is 277.557 / 278.027.
Largest child RSS was 20,688 KiB. The maximum measured per-case worker CPU
increment was 1.659 s. All per-worker limits (3 CPU / 10 elapsed seconds for
native fit workers, 8 / 15 for postprocessors, 512 MiB address space) were
retained. Builds, 21 tests, witness tests and sanitizer smoke were separate.

The fresh ARM64 table reports B work 221,041 attempts, N work 166,137,
46 conditional ninth starts, seven cases above 1,024 attempts, maximum 1,152,
1,195,194 reconstruction evaluations, and 247 U postprocessor calls.
The independent post-fit scan replay checked 3,062,855 candidates and
4,936,623 row comparisons. The ambiguity audit recorded 141,174 guard trials,
299,998 row comparisons, eight collisions, three G vetoes and six H vetoes;
the maximum full scan was 2,178 trials / 10,500 row checks. All observed work
stayed within the frozen bounds.

## Qualification decision

The portability qualification passes: the frozen x86-64 outcomes and exact
proof decisions reproduce on ARM64, and the prescribed resource limits were
met. The historical ten-veto result and the new three-veto result are distinct
panels. No production change is proposed. G's false veto on 138900206 and its
inability to repair a wrong incumbent at 138900012 remain important limitations;
the near-grid controls also show that a strict numerical hit is not evidence
of generating-equation identity.

## Reproduction

See [REPRODUCE.md](REPRODUCE.md). Full sanitized per-case records and logs are
under [`evidence/`](evidence/); SHA-256 checksums are in `SHA256SUMS`.
