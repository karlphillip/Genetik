# Which stalled fit should Genetik try again?

The ARM64 screen suggests a small benefit from choosing by training residual. The [prospective task](JETSON_TASK.md) tests whether that choice reliably beats a random eligible start under the same retry allowance. This directory contains a benchmark plan and tools. It has no new panel results and changes no production code.

## What the 256-case screen showed

I replayed the [published score audit](https://github.com/karlphillip/Genetik/tree/e7c9aa42e4e91b9627d916223ecbe9405a28e67e/benchmarks/engineering/intercept_preservation_arm64_20261230) from saved training and scoring records. The independent verification JSON and per-case CSV matched byte for byte. The summary matched after excluding the two analysis timing fields. The comparison with the pre-correction scores preserved candidate decisions, errors, proof labels and witnesses. No historical fitting calls were needed.

| Coefficients | Datasets | N proofs | S proofs | U proofs | N strict | S strict | U strict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Grid | 192 | 119 | 127 | 121 | 120 | 128 | 122 |
| Continuous | 64 | 0 | 0 | 0 | 39 | 47 | 43 |

S and U each retried 65 refusals. They selected the same slot 20 times and different slots 45 times. Both of U's added proofs came from choosing the very same slot as S. The other six proofs favor S. These are all the new S proofs over N, with slots numbered from zero.

| ID | Family | S slot | U slot | U proved |
|---|---|---:|---:|---|
| 139900104 | biased_product | 5 | 5 | yes |
| 139900106 | biased_product | 5 | 7 | no |
| 139900108 | biased_product | 2 | 3 | no |
| 139900114 | biased_product | 2 | 5 | no |
| 139900117 | biased_product | 2 | 7 | no |
| 139900208 | sine_offset | 4 | 2 | no |
| 139900212 | sine_offset | 2 | 7 | no |
| 139900230 | sine_offset | 2 | 2 | yes |

All eight had genuine root offsets. The 6–0 proof comparison against U gave a two-sided exact p of 0.03125. A hypothetical 6–1 comparison would give 0.125. The evidence for ranking rests on few discordant pairs. The earlier handoff specified both adjusted tests and minimum proof gains of 8 and 5. The [frozen run plan](https://github.com/karlphillip/Genetik/blob/8ffef9621a2950b78ee3240efb28bb1762859725/benchmarks/engineering/intercept_preservation_arm64_20261230/PLAN.md) used a positive proof gain over N and a four-hit offset threshold with U reported descriptively. The observed result clears both sets of criteria. The next protocol explicitly requires a win against U.

The 256 distinct training inputs contained 255 distinct target forms under the restricted canonicalizer. IDs 139900708 and 139900718 shared one triple-sine law and all policies refused both. ID 139900602 matched the earlier target 136900242 and all three policies proved it. Neither repeat contributed to the paired gain. Keep these records in the original totals.

## Design choices

The new schedule triples the earlier sample at the same family and coefficient mix. At unchanged observed rates that would mean 24 additional proofs over N and 18 over U. The proposed minimum effects are half of those counts, with multiplicity correction and preservation checks. This is a practical sample size choice. The expected counts are extrapolations and do not guarantee power. The comparison addresses new laws drawn from known families. The panel cannot establish broad discovery capability or production readiness.

The generator enumerates fresh candidate IDs in deterministic family and coefficient streams, comparing restricted canonical targets against 1,025 prior records and earlier choices within this schedule. Six candidate IDs were skipped before generating training rows. Prior collisions were 140900004, 140960017 and 140960020. Within-panel collisions were 140930053, 140960007 and 140960027. No selection uses fitting outcomes. Canonical uniqueness under this checker cannot exclude every real-function equivalence.

The scoring check distinguishes finite split accuracy, restricted real-function identity, counterexamples and bitwise evaluation. On continuous coefficients, numerical improvement without a proof remains useful information. Report it separately.

## Local checks before handoff

The pinned Release worker built with GCC 14.2 on x86-64. The selector, intercept, prefix and bitwise controls passed, as did ten original harness tests and ten confirmation tests. The 18 disposable cases completed 54 calls and 72 score rows, with four retry routes per hybrid. All schedule and prior-input digests reproduced from the pinned Git objects. No scheduled confirmation fits ran here. The ARM64 decision remains open.

The local ASan/UBSan contract run initially exited during LeakSanitizer startup under the sandbox tracer. The same binary passed both contract groups with leak detection disabled. Leak detection remains unverified here.
