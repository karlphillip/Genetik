# ARM64 qualification results: coefficient reconstruction resource contracts

This package records the Jetson qualification of the benchmark-local
implementation at [`d8ff9e7`](https://github.com/karlphillip/Genetik/tree/d8ff9e7400e6a340569b5aaf5447e6b0a3cf0224).
The production reference remained `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`.

- [Results and decision](REPORT.md)
- [Independent read-only source review](SOURCE_REVIEW.md)
- [Reproduction commands](REPRODUCE.md)
- [Raw replay summaries](evidence/)

No production source or default changed. No fit or search was started; all
work replays saved incumbents and saved training rows. The three 240-case
archives are kept distinct. In particular, the two 116-series inputs are not
independent observations.
