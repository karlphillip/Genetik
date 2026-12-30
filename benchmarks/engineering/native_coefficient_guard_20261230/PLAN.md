# Native coefficient guard feasibility

Use the published [513-case audit](https://github.com/karlphillip/Genetik/commit/75a1887baa50634879120dc8383cfa5177c00b47)
and [256-case confirmation](https://github.com/karlphillip/Genetik/commit/46551de34d3826f9142d9febd0e41a01f8c483fa).
Verify the [Jetson confirmation](https://github.com/karlphillip/Genetik/commit/2bcfd652f284e0e51aefe454ea13e83fc3761483)
against the latter. Baseline for C++ is `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
This is engineering replay on known fixtures. No new observations, upstream
searches, model-family choices or production changes.

Port the unchanged G rule to a separate standard C++20 postprocessor. The only
inputs are each incumbent expression and its 128 training rows. Pass refusals
through. Use signed binary64 equality at training, bounded independent and tied
coefficient scans, the same product order and the single-step same-layout veto.
Try portable two-double arithmetic for the three QR updates. The bound applies
to the neighborhood search. No claim of arbitrary precision or correct rounding.

Compare the complete two panels separately. Require no differing G decisions,
U decisions, selected expression trees including all constant bits, proofs,
training and assessment scores or prediction bit counts. Require all single-step
vetoes, scan counts, checked rows and training hit lists to agree. Check the QR
centers separately. Any discrepancy must be reported. Do not select candidates
using any archived decision or assessment. A veto or inability to finish must
leave the incumbent untouched.

Measure serial native and reference CPU on the same host over all returned
incumbents. Separate compilation and verification from solving. Report the scope
of the timer, peak RSS and work limits. Native pass bounded at 180 CPU / 300 wall
seconds per panel, optional reference pass 300 CPU / 450 wall seconds per panel.
Use a 512 MiB address-space cap for the release workers. Separate sanitizer
and disposable contract tests. No inference of end-to-end search speedup,
universal identification, or generalization. A favorable result warrants
an ARM64 replay before discussing any production API.
