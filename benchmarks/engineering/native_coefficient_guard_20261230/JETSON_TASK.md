# Jetson assignment for the native coefficient guard

Use the published `investigation/native-coefficient-guard-20261230` source in
karlphillip/Genetik. Check the exact head from the accompanying prompt and
that its parent is `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. Use an isolated
worktree on a separate results branch. Preserve main, all prior refs and
worktrees, current user files, archived snapshots and production defaults.

Follow [README.md](README.md) including the fixture fetch, hash checks,
Release tests, offline verification, one live differential pass and separate
ASan/UBSan checks. The scripts fetch and extract everything needed. This is
unprivileged synthetic engineering work. Do not generate any new data, call
the upstream solver or optimizer, rerun a failed fit, or change any frozen
reference. Do not install services, change production, open a PR or merge.

- Work on the exact archived 513-case and 256-case panels. Bypass their
  150 and nine upstream refusals. Evaluate only the 363 and 247 incumbents.
  Measure C++ and the pinned Python implementation in serial batches.
- Use the existing per-panel Release limits of 180 CPU / 300 wall seconds
  for native and 300 CPU / 450 wall seconds for Python, each with a 512 MiB
  address-space limit. Builds, offline scoring and separate instrumented checks
  have their own timeouts in the guide. Record costs and any deviations or
  failures. If the live command fails, preserve the partial directory.
- Check every rounded center, ordered scan hit, trial count, row count,
  single-step collision, U and G decision, expression tree, literal bits,
  numerical score, proof and witness disposition. Report any difference
  even if totals agree. Confirm the full 10 and three veto sets separately.
  Inspect 134900138 and 135900102 where G preserves an incumbent proof,
  130900329 and 138900206 where G sacrifices a proof, and 135900003 and
  138900012 where both G and U are wrong.
- Report input digests, compiler flags and versions, process CPU, wall time,
  peak child RSS, sanitizers and timing scope. Compare the stages on this
  host without generalizing to full search speed or independent recovery.
- Publish sanitized ARM64 records, report, checksums and reproduction commands
  in a new results directory on `investigation/native-coefficient-guard-arm64-20261230`
  or a new suffixed branch if occupied. Keep the pinned source and x86-64
  evidence intact. Verify remote head and return links with the exact commit.
