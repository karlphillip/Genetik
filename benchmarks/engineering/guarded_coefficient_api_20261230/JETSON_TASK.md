# ARM64 qualification of the guarded coefficient API

Work in Genetik on the Jetson. Keep the primary checkout, existing worktrees,
reference results, production defaults and services untouched. This is
unprivileged engineering replay of archived synthetic data. Create a fresh
detached worktree of the exact evidence commit named in the handoff and
verify its sole parent is the API proposal at
`2bb577fb32ebff4652c3c8640079bbd1d220b03c`. That proposal is a direct child of
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. Check current origin/main separately.
If main moved, preserve the replay pins and record the divergence.

1. Read the [report](REPORT.md), [API contract](../../../docs/GUARDED_COEFFICIENT_REFINEMENT.md)
   and [reproduction guide](README.md). Fetch the pinned branches using Git.
   Follow the guide in order. All builds and installation prefixes belong
   under task scratch. No manually transferred files are needed.
2. Run offline verification first. Then run one Release pass of the public
   adapter and one separate ASan/UBSan parity pass with the supplied 16-call
   slices. Include the TSan contract, focused Release contracts, relocated
   installed consumer and manifest check. Respect the script's limits.
   Keep unsuccessful directories. Report any timeout or environment limitation
   accurately. Do not retry a scheduled panel or substitute a sampled smoke test.
3. Run the independent offline score and witness audit described in the guide.
   It consumes already selected expressions. No new data, evolution, upstream
   fits, competitive benchmarks or real assessment data are permitted.
4. Require exact agreement on all 610 returned incumbents from 769 cases,
   preserving the separate 150 and nine upstream refusals. Check reasons,
   complete selected expression strings, replacement markers, public operation
   counters, training validation and 27 probes on each provisional candidate.
   Check the 10 and three guard vetoes by ID, and the 301 and 162 restricted
   proofs separately. List and classify any disagreement. Retain the identity,
   numerical accuracy and binary64 distinctions. This exercise cannot establish
   mathematical identifiability or incremental search speed.
5. Inspect the 16-file proposal diff against its parent. In particular check
   the borrowed lifetimes, scoped grammar, original and output limit validation,
   cancellation, edge-case numerical handling, termination on exhausted row
   allowances and handling of ties across layouts. Obtain a fresh independent
   read-only source review of the exact proposal if available and report its
   status separately. Do not edit the implementation during qualification.
6. Publish only sanitized logs, per-panel records, checksums, toolchain,
   reproducible commands, limitations and the review disposition on a new
   branch such as `investigation/guarded-coefficient-api-arm64-20261230`
   based on the pinned evidence commit. Keep these records under a separate
   results directory and preserve the original manifest. Do not commit machine
   paths, temporary builds, raw training tables or generated binaries. No PR,
   merge, package publication, system installation or change to prior refs.

When reporting, distinguish this new API check from the older native
prototype check at `8f162218903ccec9062de789a45b9e9005ce2667`. That
run completed the Release comparison and small sanitizer smoke. Its aggregate
full sanitizer replay exceeded the time limit. A complete new result needs every
slice on both panels. A partial sanitizer result remains partial even if all
Release results match.
