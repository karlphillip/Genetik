# Environment and source binding

- Architecture: aarch64, Cortex-A78AE, 8 online CPUs.
- OS/kernel: Ubuntu 24.04.4 LTS; Linux 6.8.12-1021-tegra.
- Compiler: GCC 13.3.0 (`g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1)`).
- Python: 3.12.3; SymPy: 1.12 (the archived x86-64 replay used 1.14.0).
- glibc: 2.39.
- Frozen evidence: `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`.
- Implementation parent: `bdb6b9bbff73a5045335d53aa5bb522c5649a7d6`.
- Production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Compiler options: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik`.
- Native binary SHA-256: `67d6ab57434da58fa22353ee2b7a52d5d394ce4e80330eaf5969463ffa613254`.

No local username, home-directory path, host identifier, or assessment data is
needed to reproduce the synthetic qualification.
