# Failed corrected-path attempt r04

This package is a new bounded qualification attempt whose program ID is
`subtree-export-handoff-gate-20261211-r04`. It shares the parent directory
`export-handoff-r04` with an earlier direct synthetic qualification, but does
not replace that qualification: the pre-existing `RESULTS.json` and
`synthetic-training.csv` are preserved byte-for-byte. The failed run package,
receipt, stdout/stderr, protocol, and ledger snapshot are the files under
`export-handoff-r04/package` plus this directory's `ledger-snapshot`.

The run failed because the wrapper treated an exact MSE/node-count/expression
tie as an ID mismatch. The later read-only verifier also refused because the
runtime script bytes had changed after this package was frozen. This attempt
is not counted as successful qualification; its charge is retained in the
machine-readable r05 qualification record.
