# Build and evidence replay

This study is frozen at base 97061db2102617116952852fc2e43953fcb5aee9. Build the target-blind search executable with the saved tracing patch applied to a disposable copy of tracked headers:

    OUT="$PWD/research/rational_discovery_prospective_20261130/evidence/v1"
    mkdir -p "$OUT/source2"
    cp -a genetik "$OUT/source2/genetik"
    patch -p1 -d "$OUT/source2" < "$OUT/trace-instrumentation.patch"
    mkdir -p out/runs/rational-discovery-prospective-20261130
    g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -DGENETIK_RATIONAL_TRACE=1 -I "$OUT/source2/genetik" "$OUT/run_genetik_search.cpp" -o out/runs/rational-discovery-prospective-20261130/genetik-rational-search

The frozen protocol path inside the evidence tree is a symlink to this ignored build output. Its exact SHA-256 is recorded in freeze-record.json; the executable is not checked in.

Preparation generated the shared noiseless CSVs, hashes, ten training-only runner manifests, held-out-only scorer bindings, protocol, and study freeze record before any target invocation. The frozen generator and assessor sources, their SHA-256 identities, splits, seed matrix, settings, and program digest are recorded in freeze-record.json, protocol-source.json, and study-protocol.json.

The bounded program was frozen with:

    export GENETIK_RESEARCH_PROCESS_LEDGER_ROOT="$PWD/../Genetik-data/research-runs/rational-discovery-prospective-20261130/process-ledgers"
    python3 scripts/research_execution.py freeze-program       --protocol "$OUT/protocol-source.json" --destination "$OUT/frozen"

The four preflight stage receipts were run and qualified through the Python API research_execution.qualify_program(frozen_path). Then the eight campaign-task ordinary_lm runner invocations and two separate campaign-task rational_control invocations ran in the order frozen in protocol-source.json. frozen-target-candidates.json and its checksum were written after all ten runners completed and before campaign-scorer or the independent assessor ran. The later bounded verifier/scorer/aggregator/reverify stages and final verify-program completed successfully. The process ledger is copied under ledger/.

To inspect the saved, offline analysis, use the frozen assessor bytes at frozen-source/assess_targets.py. Its trace parser rejects the instrumentation's loss=invalid text; the failed invocation is retained in assessor-original-failure.txt. The byte-preserving retrospective parser changes only that parsing behavior and is saved as assess_targets_retrospective.py. The published assessment and candidate classifications are derived from that parser and the frozen candidate bundle; neither search nor fitting was rerun.
