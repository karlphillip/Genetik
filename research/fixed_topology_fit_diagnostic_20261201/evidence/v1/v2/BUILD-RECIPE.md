# Build and verify

From the repository root at source commit `d441710bbf875c6f54da38c33bdfe2d30836cbbb`:

```sh
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/source/fixed_topology_fit.cpp \
  -o out/fixed-topology-fit-diagnostic-20261201/fixed_topology_fit_v2
sha256sum out/fixed-topology-fit-diagnostic-20261201/fixed_topology_fit_v2
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/frozen-program
python3 research/fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/source/offline_assess.py
python3 research/fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/validate_diagnostic.py
```

The qualified binary SHA-256 is `97f7e9ca1e963626c50073afd527936d27efb7eb5963e0584e8cc335bed9c0f1`. The executable stays in ignored `out/`; source, protocol, receipts, outputs, and its hash are retained in this evidence directory. `offline_assess.py` is a post-fit assessor and did not invoke the fitter. Its exact source SHA-256 is recorded in `outputs/offline-assessment.json`.

The first draft package is retained in the parent directory and has a valid one-invocation bounded receipt marked `nonzero_exit` for the synthetic rehearsal's malformed adapter JSON. That consumed preparation attempt is preserved. The corrected v2 package has its own program ID and ledger. It completed one synthetic rehearsal, exactly two target fit calls, and the post-fit stages; its final bounded verifier receipt is `final-package-verification.json`.

The retained first-draft synthetic adapter can be rebuilt separately from `../source/fixed_topology_fit.cpp` with the same compiler flags to reproduce its pinned SHA `a456fb741e50a422b4210baf77452e7fabdb0c16bc2c3d18ae51fb0f7c4558de`; its only run remains a documented failed synthetic rehearsal.
