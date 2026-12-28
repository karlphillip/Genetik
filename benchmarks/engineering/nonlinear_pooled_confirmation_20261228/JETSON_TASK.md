# ARM64 portability and review

Use the published pooled benchmark revision in an isolated worktree, preserving
main, all previous evidence and worktrees. This is a standalone synthetic
engineering check. No production edits, PR, service changes, outside solvers,
competitive data or formal campaign.

1. Read PROTOCOL.md, REPORT.md and README.md. Verify SHA256SUMS,
   EVIDENCE.sha256 and the compressed x86 audit using the report commands.
   Independently inspect the policy, fresh generator, true perturbations,
   selection order, acceptance gates, receipt binding and CPU attribution.
   Report any implementation issue even if the numerical gates pass.
2. Follow README.md in a fresh persistent output directory. Build strict FP,
   run all tests, and execute the single 240-ID schedule once on ARM64.
   It already includes the 48 true perturbation cases. Do not add a supplement,
   repeat any ID on that host or substitute for an incomplete run. Run score
   and verify. Keep any partial records and report an inconclusive outcome
   if incomplete. No retry of a prior study.
3. From the benchmark directory, after packaging the ARM64 archive as in
   README.md, compare it with the x86 evidence.

```bash
python3 -B compare.py evidence/records.json.gz "$out/records.json.gz" > "$out/portability.json"
```

4. Report per-host choices, exact identity tests and corrected p-values,
   training-only selection, negative controls, numerical accuracy and
   caller-inclusive CPU. Explain differing inputs separately from differing
   decisions and expressions. Do not pool hosts or count portability as
   fresh confirmation. Keep identity and binary64 claims distinct.
5. Publish sanitized results and reproduction commands on a new investigation
   branch, keeping this reference unchanged. Recommend whether to proceed
   to a separate opt-in C++ API design. Do not implement the API here.
