# ARM64 portability check for deferred single-term fitting

Use the exact commit given in the handoff on the published Genetik branch
`investigation/deferred-single-20261229`. Use a new isolated Jetson worktree.
The fixed implementation is `8c6b6c268209c7a39d07c7434b83a9805da4c60c`
on production `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. No downloads outside GitHub
or user-provided files are required.

1. Read [PLAN.md](PLAN.md), [REPORT.md](REPORT.md) and [README.md](README.md).
   Confirm the parent and the frozen implementation. Inspect the live fit
   and selector, especially the first five eligible pairs, physical order,
   original tie priority, no-intercept retry and preservation of pair six.
   Verify the evidence checksums, portable offline audit and separate
   decision recount. With the earlier x86-64 checkout, verify controls
   using check_controls.py. Keep raw score differences separate from
   differences that change a fit, score, proof or decision.
2. Run the strict Release build, contracts, sixteen disposable cases,
   harness, interval tests, native 384-check cap sweep, focused multi-TU
   tests and disposable ASan/UBSan smoke in README.md. The smoke uses
   300 seconds per child and disables leak checks. Report failures.
3. On successful offline and Release checks, run the exact portable panel
   once. Keep the published target columns and rank selection fixed.
   All 32 stress cases, 13 regressions and 192 new comparisons are included
   in this schedule. No preliminary individual fits on these IDs, no new
   data or retuning, no reruns or replacements. Keep failures and partial
   evidence. Use the runner's 800 CPU and 1200 elapsed seconds through
   scoring. Each Release child has 3 CPU seconds, 10 elapsed seconds,
   512 MiB address space and one thread. Shared B plus one alternative
   must fit 6 CPU seconds. Record compilation, testing and analysis separately.
4. Use portable audit, decision.py, compare.py and the supplementary SymPy
   crosscheck on the resulting panel. Verify the complete returned models
   and examine every case where solo two admitted, was the sole admission,
   or was displaced. Inspect the first five capped pairs and the sixth pair
   independently. Compare the three panels separately. Identify the
   133900028 outcome, the twelve previous J misses, all D losses versus
   T/F/J and D versus W discordances. Check for invalid outputs. Keep the
   restricted proofs and wider algebraic checks distinct.
5. Publish sanitized results and reproduction instructions on a new
   investigation branch. Include commit, environment, timings, raw logs,
   scores, checksum manifest, discrepancies and limitations. Leave all
   existing refs, production files and defaults untouched. This verifies
   portability on the same samples. No production PR, merge, service,
   privileged operation, private input or competitive campaign.
