# Frozen ARM64 confirmation plan

This plan is frozen before any of the 768 scheduled datasets were fit. The implementation and schedule are derived from handoff `investigation/intercept-retry-confirmation-20261230` at `3f454976bddba07da5ad851b845310e79ac2c4e4`; production headers are pinned to `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.

## Policies

- **N:** original unprofiled fitting policy, including its original conditional ninth start.
- **S:** preserve all N trial/admission behavior; after N refusal, if at least 128 loss attempts remain, retry the eligible capped first-eight start with the smallest finite nonnegative post-reconstruction relative training residual (slot order breaks ties), using the frozen profiled-intercept LM procedure.
- **U:** identical N prefix, retry gate, eligible set, seed clipping and fit allowance, but choose `draw % eligible_count` in slot order. All eligible-count possibilities divide 840, so the scheduled draw is unbiased.

There is one binary and serial execution. No fitting parameters, source, identities, or criteria may change after this commit.

## Fixed panel

`frozen/stage/schedule.json` has SHA-256 `e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62`. It contains 768 fresh datasets, eight families, 96 per family, 72 grid and 24 continuous per family, and all six N/S/U arm orders balanced 128 each. The 1,025 prior training digests are pinned at `85929b1462a06215cb1f2e31bd644da81e1d594d458a26636c550ca73e524b42`; six deterministic candidate IDs were excluded before row generation. No IDs are substituted.

The fitting worker receives training rows, policy and control draw only. The scorer sees targets and assessment rows only after fitting has completed. Assessment uses training/interpolation/outside/boundary splits of 128/256/256/27 rows. Strict numerical recovery requires finite MSE `<= 1e-24` on training, interpolation and outside splits; boundary MSE is reported separately. Restricted exact rational identity, interval disproof/unresolved, binary64 equality and finite accuracy remain distinct.

## Resource limits

- One child at a time; each child: 3 process CPU seconds, 10 elapsed seconds, 512 MiB address space.
- Entire training runner: 900 process-tree CPU seconds and 1,350 elapsed seconds.
- Scoring, analysis and independent verification: separate 360 process-tree CPU seconds / 540 elapsed seconds.
- 128 loss attempts per fit; up to 1,152 attempts per arm/case; at most nine N starts and ten S/U starts. No retry of a scheduled call.

## Acceptance criteria

1. S adds at least 12 net restricted identity proofs against N and at least 9 against U (all 768 paired cases).
2. Both two-sided exact McNemar tests pass Holm correction at familywise 0.05.
3. S gains at least 12 net strict numerical hits over N on the full nonzero-root-offset stratum, including refusals.
4. S/N aggregate worker process-CPU ratio is `<= 1.15`.
5. S and U preserve every N prefix/admission/proof/strict hit, have identical retry eligibility, zero invalid rows, no cap violations, no reused training hashes, and complete verified schedule.

These are the handoff's fixed confirmation criteria. A fail is reported without tuning.

## Pinned preparation

- Handoff: `3f454976bddba07da5ad851b845310e79ac2c4e4`.
- Results worktree base and production implementation: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Prior ARM64 intercept panel: `e7c9aa42e4e91b9627d916223ecbe9405a28e67e`.
- Earlier policy/source references: `8ffef9621a2950b78ee3240efb28bb1762859725` and `96f52b6b03299b4dd7035abe90a74f471785b77e`.
- ARM64 environment: Ubuntu 24.04, kernel 6.8.12-1021-tegra, aarch64, GCC 13.3.0, Python 3.12.3, SymPy 1.12; process affinity 0-7.
- Release compile flags: `-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`.
- Release worker SHA-256: `17e5a6f18f25b6b1611392b62b866df2f7270ceda9373229fbbb46d96c194b59`.
- Selector binary SHA-256: `49393c9f5f52f29663975053b9cb88528481ff6ac4a58967644385caca350bab`.
- Worker source SHA-256: `58d5b2416551cf07f99ef68f353cce127f71e6e66cb9d0fc34d68f3bfeafcf00`.
- Fixture generator SHA-256: `62d8aeebaa5bd1cd23e8284400c5f4ef8eb5aba76f36126c45091ca8c5b0f7cb`.
- Control file SHA-256: `3a2f798ac33ba3b07d5074f23675f519d6c60456415dfad2fbdcd2469b621912`.
- Full frozen staging and build-source manifests: `evidence/preflight/stage.sha256`, `evidence/preflight/build.sha256`.

`prepare.py` independently generated and checked schedule, exclusions, prior-digest and pinned source digests. The disposable C++ and Python qualification completed successfully before this freeze. The prospective runner has not yet been invoked at this commit.
