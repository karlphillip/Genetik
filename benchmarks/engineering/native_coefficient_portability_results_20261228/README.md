# Native coefficient reconstruction portability results

This branch contains a sanitized ARM64 replay of the frozen native
coefficient reconstruction prototype. It is an engineering portability
check of the same 240-case panel, not a new independent confirmation.

- [Results and source review](REPORT.md)
- [Reproduction commands](REPRODUCE.md)
- [Raw sanitized ARM64 archive](evidence/arm64-records.json.gz)
- [ARM64 versus x86-64 field comparison](evidence/arm64-vs-x86.json)

Prototype source and frozen protocol are pinned at
`bda31ad0357468ffa5529dd1e2f1eff5be47a441` under
`benchmarks/engineering/native_coefficient_reconstruction_20261228/`.
Production reference is `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`.
No production changes were made.
