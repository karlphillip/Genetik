# Reproduction

Use clean isolated worktrees; do not modify either pinned reference checkout.

## Fetch and pin

The exact reference branch is investigation/nonlinear-solver-contract-results-20261225, commit b0d3d31188cd3b2474c21e732e9c2d4c3295fbca. The proposal branch is investigation/nonlinear-pair-api-proposal-20261225, commit c163d763f9542674fbd96876e151d603a8a71cde. Verify each worktree HEAD and run sha256sum --strict -c on its published manifest.

## Archived differential and score replay

From the proposal repository root, follow the frozen commands in its engineering README and build.sh. Build both implementations with the same compiler and strict-FP settings, then run compare.py against the pinned reference checkout. The expected local comparison is 306 calls, with 0 local mismatches. Run the pinned reference qualify.py score on the same saved call output and compare the produced scores.jsonl with results/rescored-calls.jsonl in this branch by cmp and SHA-256. No command in this replay opens test/assessment observations to the API or selector.

## Production integration

The production implementation diff is the separate codex/nonlinear-pair-api-20261225 branch from 28e9be6b5f930e6ea876e6fa4800df934cc769fb.

    cmake --preset release
    cmake --build --preset release --target genetik_nonlinear_pair_tests genetik_nonlinear_pair_quickstart
    ctest --test-dir build/release --output-on-failure -R '^genetik_nonlinear_pair_contracts$'
    ./build/release/tests/genetik_nonlinear_pair_tests
    ./build/release/genetik_nonlinear_pair_quickstart

For sanitizers, configure separate ASan/UBSan and TSan build trees using repository options. Under sanitizers define GENETIK_SKIP_TIMED_NONLINEAR_CANCELLATION; Release runs the dynamic screening and in-fit cancellation checks.

The package integration test is tests/package_integration.py. Its full quickstart consumer build has a 300-second per-command timeout on this Jetson; if that cap expires, preserve the workspace and resume cmake --build '<workspace>/ordinary consumer build' -j2 instead of deleting/restarting it. Run the resulting installed_consumer and quickstarts/nonlinear_pair_quickstart. For relocation, copy the installed prefix to a distinct path, configure a consumer using find_package(Genetik CONFIG REQUIRED PATHS '<relocated prefix>' NO_DEFAULT_PATH), compile tests/installed/nonlinear_pair.cpp and nonlinear_pair_peer.cpp as separate translation units, then run the consumer.

Raw result file hashes are in SHA256SUMS. CPU/RSS values are host measurements and should not be treated as portable bounds.
