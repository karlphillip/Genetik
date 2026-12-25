# Numerical allowance reconciliation

Authorized continuation allowance: 180 process-CPU seconds / 360 elapsed seconds. Compilation is separate.

| Work | CPU charge / upper bound (s) | Elapsed charge / upper bound (s) | Notes |
|---|---:|---:|---|
| Earlier retained diagnosis tests, digest checks and first interrupted runner segment | <=14.00 | <=14.00 | Conservative upper bound; first wrapper segment observed at about 11.3 seconds wall before a provenance-mapping error. It had completed 260 arm calls. |
| Resumed 56 remaining arm calls and replay accounting | included in 21.07 total | included in 21.08 total | No completed output was re-run. Runner final accounting includes the 14 second prior bound. |
| Final replay/preflight reconciliation total | 21.07 | 21.08 | Includes the conservative prior charge and the later no-refit reconciliation. |
| Three complete score/witness/analysis passes | 52.43 | 52.59 | 316 native rescores, 79 wrong-control scores, 395 interval checks, 316 boundary checks per pass. These repeats were analysis/verification only, not fitting or searching. |
| Two summary-only passes reusing immutable diagnostics | <=32.11 | <=32.20 | No native scoring, witness or fitting child process; one run's CPU is conservatively bounded by elapsed. |
| Small result-validation and packaging reserve | 5.00 | 5.00 | Conservative allowance for post-analysis checks. |
| **Conservative cumulative total** | **<111** | **<112** | Below 180 / 360. |

All 316 per-arm fixed-primary refit calls are present once in the raw archive. The per-call `refit_cpu_s` field is preserved from the pinned driver stderr. The initial incomplete wrapper did not persist its outer per-call elapsed timings; selected-fit `cpu_s` and `wall_s` and the aggregate process accounting remain available. No claimed per-call wrapper timing is fabricated. The original 1,200-second archive/accounting charges are separate and unchanged.
