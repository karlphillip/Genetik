# Jetson qualification of the revised resource contract

Use the published commit named in the handoff and a new isolated checkout.
The direct parent must be 64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8.
Read REPORT.md and README.md. Check the checksums and run the README
commands. Git supplies all inputs. Keep the existing worktrees, evidence
and production checkout unchanged. Do not start a search, repeat a fit,
sample a new dataset or modify any archive.

1. Reproduce the old header accepting 9 and SIZE_MAX on the saturated
   eight-trial fixture. Distinguish invalid configuration from an actual
   array exception. Check the corrected zero, exact and excessive limits.
2. Run the boundary sweep, cancellation and allocation tests and compare
   the measured payload traffic with the prior header on the same host.
   Check the allocation calibration before interpreting the in-pass stop.
   Report sanitizer restrictions or any calibration failure explicitly.
3. Re-score all three saved inputs as directed in verify.sh. Require
   exact agreement between the live native and Python policies on ARM64,
   plus exact agreement with the saved ARM64 record. Report x86 archive
   score drift separately with field counts and maximum ULP distances.
   Investigate changes in a proposal, admission, winner or assessment.
   Never combine the two 116-series archives as independent observations.
4. Obtain an independent read-only review of the exact source and tests.
   Challenge work charges and underflow, overflow, interrupted results,
   the borrowed lifetimes, memory estimate exclusions and cancellation
   granularity. Confirm that the documented limits match the code. Give
   a recommendation on whether the explicitly estimated-memory contract
   is adequate for an opt-in API. A hard allocation bound is not claimed.
5. Publish the sanitized measurements, commands, test results, reviewer
   findings and checksums to a new investigation branch. Verify the SHA
   and report it. No production PR, merge, default change, privileged
   installation or new experimental campaign.
