# ARM64 portability replay

This directory records the one fixed 237-case replay on the Jetson for the
published deferred-single investigation. It is portability evidence for the
same synthetic inputs, not an independent statistical sample. The source
investigation remains at `879c9c8c1c41130f65a3a7d37700a78bd8cc8347` and its
frozen implementation at `8c6b6c268209c7a39d07c7434b83a9805da4c60c`.

- [Results and discrepancies](REPORT.md)
- [Reproduction and hashes](REPRODUCE.md)
- [Raw replay and audit records](evidence/)

The original schedule, selection and acceptance criteria were unchanged.
No production code or default was modified.
