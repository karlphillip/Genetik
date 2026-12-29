# ARM64 replay of the archived coefficient study

Use the exact supplied tip of `investigation/coefficient-identifiability-20261229`
in a new isolated Jetson checkout of karlphillip/Genetik. The training
commit is `8860e08f1db681cac7984025edef8573b4f1d22d` on production
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. Keep production, existing
worktrees, the pinned source branch and prior evidence unchanged.

1. Read [PLAN.md](PLAN.md), [REPORT.md](REPORT.md) and [README.md](README.md).
   Follow README.md for checksums, source binding, Release, Python contracts,
   the witness tests, the disposable native sanitizer smoke and offline
   verification. Record all tool versions and any differences. If a
   qualification step fails, preserve the evidence and diagnose the failure
   before spending the live replay budget.
2. Run the fixed 256-case ARM64 replay once. Use all 195 returned N
   expressions and preserve all 61 refusals. Do not refit N, resample
   inputs, retry IDs, change the frozen search or use held-out rows for
   selection. Keep the 400 CPU / 600 elapsed second training limits,
   8 CPU / 15 elapsed seconds and 512 MiB address space per worker,
   and 240 CPU / 360 elapsed seconds for offline assessment. Track test,
   build and independent verification costs separately.
3. Compare training hashes, fits, selected expressions, all four split
   scores and bit counts, symbolic results, sensitivity controls and
   actual resource records. Inspect U errors `137900139` and `137900158`
   and grid gain `137900144`. Check whether the adjacent correct literal
   agrees on all 128 training predictions in each error. Keep any
   architecture differences and every failure visible.
4. Report the fixed failure and the post-hoc neighborhood audit
   separately. Do not change any policy or turn this portability replay
   into a new independent confirmation. Record exact, numerical and
   bitwise agreement separately.
5. Publish the sanitized raw records, report, checksums and reproduction
   steps on a separate `investigation/coefficient-identifiability-arm64-20261229`
   branch, using a distinct suffix if occupied. Confirm the remote SHA.
   No PR, merge, production changes, system services or new datasets.
