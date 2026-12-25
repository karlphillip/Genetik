# Validation bindings

- Pinned task: `03b91f41fd88319efba2c16632713a75d593f75e`.
- Frozen continuation: `518dbb1853c9598e67c26af2b73f223f7b995955`.
- Main: `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Fresh input archive SHA-256: `4832471acb3ca66f155b90ec1ad765a4126b12244635bcd1640fc7de464d9cfb`.
- Continuation input archive SHA-256: `ecf4e3491de540712295c951fac9df4ea9cf5c636f7352baeaa3ea82fae50355`.
- Tolerance raw archive SHA-256: `2ed0c425d07a1315931dc7e6524b63f5cc3ac6d6701cae58fe964823785b3cd9`.
- Toolchain: Jetson aarch64, GCC 13.3.0; strict optimized FP flags are in README.
- Four probes compiled and linked. The base generated probe is byte-identical to the pinned source. LM defaults were independently inspected as `1e-10` / `1e-12`.
- Supplied coefficient diagnosis: 8/8 tests passed and the continuation diagnosis reproduced byte-for-byte. Continuation tests: 5/5 passed. Prior audit tests: 6 passed, one pre-existing skip. Signed-zero native C++ reproducer passed.
- All 79 baseline winners and both baseline start/fit records exactly match the retained full-pool archive. All 79 cases have unique 20x8 full-pool slot coverage and archived fit-start binding. 2026129401 was not run.
- `results/summary.json` was regenerated from retained raw outputs. `test_results.py` checks the frozen result cardinalities and acceptance gates.
