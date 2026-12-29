# ARM64 replay of the ambiguity checks

Fetch the supplied exact head of
`investigation/coefficient-ambiguity-20261229` in karlphillip/Genetik.
Create a new isolated Jetson worktree. Preserve the source branch, primary
checkout, prior evidence and worktrees. Training commit
`8d327bbfd6601febd52b7320d1dd3cbab47577b9` has production parent
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.

1. Read [PLAN.md](PLAN.md), [REPORT.md](REPORT.md) and [README.md](README.md).
   Follow README.md for checksums, source binding, Release, contract and
   witness tests, the disposable ASan/UBSan smoke and the offline audit.
   Confirm that the training workers receive only the incumbent and
   training rows. Review the three regression cases and the guard code.
   Keep the earlier failed U result intact.
2. After those checks, run the archived 513-case ARM64 qualification
   once. Preserve all 150 refusals. Use the existing 363 returned
   expressions and all stored target bits. Do not rerun structural search,
   generate new data, tune from outcomes, retry failed fits or use
   assessment data for selection. Retain any failed outputs.
3. Enforce 600 CPU and 900 elapsed seconds for training with 8 CPU seconds,
   15 elapsed seconds and 512 MiB address space per worker. Allow 360
   CPU and 540 elapsed seconds for offline scoring and independent scan
   verification. Record other engineering checks separately.
4. Compare O/U/G/H on ordinary N, controls and transfer separately.
   Report every changed decision and both sets of proof and numerical
   results. Investigate U errors 135900003, 135900102 and 134900138.
   Check the correct transfer gain vetoed by G on 130900329. Inspect
   all H-only vetoes. Distinguish exact real identity, sample agreement
   and binary64 predictions. Keep numerical differences visible.
5. Publish sanitized records, tools or commands, checksums and a report
   on a new `investigation/coefficient-ambiguity-arm64-20261229` branch
   with a distinct suffix if needed. Verify the remote SHA. This is a
   portability replay. No production changes, default changes, PR,
   merge, additional research campaign or system services.
