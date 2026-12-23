# Preparation and qualification record

This record was committed before any fresh confirmation rows were executed.

## Source and drift

The exact assignment source is codex/quadratic-confirmation-20261223 at 8aeb32af2f716dbf6126353c4bfc6a60dfac0c72. Its referenced baseline string in JETSON_TASK.md has 41 hexadecimal characters and does not resolve as a Git object. The live fetched origin/main is af87452c95fe24a72ca93553be9a0dd29b75bac8 (40 characters). The prior audit commit's merge base is this exact main revision, and there is no diff in genetik/ConstructiveInitializer.hpp, genetik/Expression.hpp, genetik/SymbolicRegression.hpp, or genetik/Regression.hpp between them. The comparison build is pinned to the valid main SHA, not the malformed identifier.

The earlier polynomial audit source is a6e415647d02e46ab64edd87e81fc60538444da3. The confirmation uses its original four-arm driver and proposal builder, with only the dataset noise-generator portability correction described below. polynomial_refit_probe.cpp is included unchanged; compact_api_probe_confirmation.cpp is derived from the exact pinned compact_api_probe_reference.cpp.

## Independent development replay

The supplied offline verifier was compiled and run against the retained 280 development rows and stage scores. It reproduced:

| Arm | Joint MSE <= 1e-4 | Joint MSE <= 1e-6 | Joint MSE <= 1e-12 | Exact real polynomials |
|---|---:|---:|---:|---:|
| B | 24 | 7 | 7 | 1 |
| P | 55 | 28 | 21 | 1 |
| Q | 44 | 30 | 30 | 20 |
| R | 25 | 9 | 9 | 4 |

There were 2,462.493173 total process-CPU seconds across the 280 original timed records. The one-solve versus refit comparison reproduced 17 versus 20 exact polynomial identities, with four exact wins and one loss for refitting; both had 61 joint 1e-4 and 30 joint 1e-12 proposal passes. This supports the value of refitting as a plausible contributor but does not establish a fresh confirmation result or a public-search CPU saving.

## Frozen schedule and generator qualification

The generated schedule SHA-256 is 733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68. It contains exactly 1,120 rows, 280 unique workload/dataset/search pairs, 20 per workload, and has each arm at every execution position 20 times per workload. Its 1,120 dataset/split/search identifiers are disjoint from all four identifiers used by each of the 70 prior screen pairs.

The old generator constructed normal_distribution(0, 0) in noise-free modes. The frozen harness instead draws normal_distribution(0, 1) and multiplies by scale zero or 0.015. A bit-pattern hash comparison verified exact training, interpolation, and wider-domain row equality on all 70 archived dataset seeds. The score cases use modes 0, 1 and 2, all with noise scale zero; the changed expression preserves the same RNG draw schedule. Mode 3 remains a fixed, unused noisy mode at scale 0.015.

## Contract tests

- Release driver compile: g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread, GCC 13.3.0 on an AArch64 Jetson development system (Linux 6.8 series), 8 logical CPUs, schedutil.
- --contract: phase-stop search returns 48 final-refinement attempts; exact-fit skips refinement; genuine cancellation skips refinement.
- --fixedcheck: Q/R preserve B raw/prepared population hashes, generation-zero and final RNG, fixed-work trace, work counts, candidate evaluations and generations on three archived cases; P preserves generation-zero RNG while changing exploration.
- One archived Q arm passed the driver output/scoring path smoke test (48 fields, no missing identity).
- The schedule runner was exercised on a disposable 1,120-row stub to validate full matrix ordering, append/resume, identity uniqueness and no-op restart. Stub output is not scientific evidence and is not included in the benchmark data.
- Independent held-out data only enter the post-selection scoring path. Q/R selection tests training MSE only; exact-polynomial classification and interpolation/wider scores happen offline after models are fixed.

## Build identity

Flags: -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread.
Driver SHA-256 before confirmation: 5bba9fc6dfc74b9043734eb7fec7c95e0020dbdabea8f266d10afd6184f4a66d.
Corrected row-helper SHA-256: 1afb9e78062cac71c8c665d69015129dbd8591a9cac15d76e6b8fa68a578557f.

No fresh results were read before this freeze.
