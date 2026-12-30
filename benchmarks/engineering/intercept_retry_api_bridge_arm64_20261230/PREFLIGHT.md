# Frozen ARM64 qualification setup

- Handoff branch/revision: `investigation/intercept-retry-api-bridge-20261230` / `0153fdb36ac2c8c96832b27be72aa8443acc64f5`.
- Production headers: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- ARM64 reference evidence: `investigation/intercept-retry-confirmation-arm64-20261230` / `f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93`.
- `origin/main` at qualification start: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Host: ARM64 Jetson (`aarch64`), Ubuntu 24.04, kernel `6.8.12-1021-tegra`; GCC 13.3.0; Python 3.12.3; affinity 0–7.
- Release flags: `-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`.
- ASan/UBSan flags: `-std=c++20 -O0 -g0 -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`; no address-space limit was placed on instrumented binaries.
- Fixed inputs: 18 disposable IDs 72000–72017 plus 64 deterministic engineering IDs `141900000 + 100*i + j` (`i,j=0..7`), already present in x86-64 qualification. No fresh scientific schedule or held-out rows were used.
- Each ID ran reference and extracted candidate policies N and S: 4 calls/ID. Release worker caps: 3 process CPU seconds, 10 elapsed seconds, 512 MiB. Suite limits: smoke 180 CPU/300 elapsed, extra 180 CPU/300 elapsed. The supplied ASan contract timeout was 120 seconds; sanitizer profiled-child timeout was 120 seconds.
- Output destination used during execution was a fresh durable `Genetik-data/research-runs` directory. This published branch contains sanitized copies only.
