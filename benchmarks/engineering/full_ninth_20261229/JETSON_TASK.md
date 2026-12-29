# ARM64 portability qualification of the conditional ninth fit

Work from the supplied exact evidence commit on
`investigation/full-ninth-20261229` in a fresh isolated
Jetson checkout of karlphillip/Genetik. The pinned source is
`bdb6b9bbff73a5045335d53aa5bb522c5649a7d6` with production parent
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. All required files are on GitHub.

1. Read [PLAN.md](PLAN.md), [REPORT.md](REPORT.md) and [README.md](README.md).
   Confirm the parent, frozen files, checksums and offline replay. Inspect
   eligibility, conditional funding, admission and tie priority, the actual
   training objective caps and accounting. Confirm how T preserves all
   original starts, J can use only remaining attempts, and N/R can spend
   128 on an eligible retry after eight refusals. The released baseline
   B's work is separate. If the preceding checkouts are available, verify
   controls.json and the historical trial comparison as in README.md.
2. Run the strict Release build and contracts, 18 disposable cases, all
   harness and interval tests, native 384-check budget sweep, the two
   multi-translation-unit API contracts and focused ASan/UBSan smoke.
   The smoke uses a 300-second timeout per child with leak detection off.
3. After successful offline and Release checks, run the fixed portable
   schedule once following README.md. Keep its saved target columns,
   seeds, order, thresholds and budgets. It already contains all 237
   prior inputs, the four additional edge cases, and 256 fresh x86-64
   cases. Do not separately fit controls, resample, retune or retry
   failed IDs. Preserve all partial and failed records. Use one process
   at a time, 800 CPU and 1200 elapsed seconds through scoring, 3 CPU
   seconds and 10 elapsed seconds per native child, 512 MiB address space
   and 6 CPU seconds per B-plus-one-alternative policy. Record builds,
   testing and analysis separately.
4. Check the historical live N replay against the 139,391-attempt
   prediction for the 192 ordinary inputs. Inspect preservation on all
   regression and stress inputs, especially 133900028 and 136900285,
   the three 131900xxx partial recoveries and the zero-slack 131901113.
   Compare fresh N/J and N/R with exact paired tests and the predefined
   adjustment. Verify actual attempts, CPU, peak RSS, retry source, caps,
   costs above 1,024 and every lost or gained proof. Check the full
   per-case comparison and arithmetic replay. Report any work or
   last-bit differences separately from changed decisions or classifications.
   Treat supplementary coefficient splits as descriptive. This reuses the
   x86-64 inputs and contributes no new independent statistical sample.
5. Publish sanitized results and reproduction commands on a new
   investigation branch. Include the environment, raw compressed outputs,
   audit, decision and diagnostics, comparison against the archived runs,
   checksums, caveats and final SHA. Preserve every existing branch and
   worktree. No production changes, automatic fallback, new datasets,
   aggregate competitive claims, PR, merge, or privileged operations.
