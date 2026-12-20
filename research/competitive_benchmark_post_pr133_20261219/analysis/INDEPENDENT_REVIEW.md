# Independent evidence review

A separate read-only reviewer independently checked the final active protocol and result package.

- Production `verify-program` returned `valid` for protocol SHA `b7d75c01be5152ecd51bd8494c81fce09cbe5933384ca2a44f8b0b890103a15c`, with 282 reserved/completed invocations and cumulative charges 9,914.325589 CPU seconds / 11,532.980265 wall seconds.
- The reviewer reran the evidence builder; it verified all 255 search receipts and candidate associations and found timing for all 255. Reconstructed search-only totals were 8,726.775152 process-tree CPU seconds and 10,303.546590 elapsed seconds.
- Independently reproduced overall recoveries (A/B/C 3 each, PySR 27, PyOperon 9), the 15-workload recovery table, 37 export failures, and C initializer outcomes (15 successes × 2 expressions; 36 resource-limit fallbacks with zero expressions).
- Independently reproduced paired counts and two-sided exact sign tests: A→B 0/0/51, B→C 0/0/51, A→PySR 24/0/27 (p = 1.1920928955e-7), and A→PyOperon 8/2/41 (p = 0.109375). Other A/B/C-to-competitor results are identical because A/B/C recovery outcomes are identical.
- Confirmed the report and sanitized results contain no assessment rows, prediction vectors, or private filesystem paths. Per-run scalar held-out errors and expressions are reported.

Review limitation: the statement about no post-outcome configuration changes is based on the frozen protocol and campaign records; it is not independently provable from result rows alone.
