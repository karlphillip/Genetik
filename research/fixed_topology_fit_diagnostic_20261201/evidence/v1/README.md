# Fixed-topology fit diagnostic packages

This evidence directory preserves the failed first synthetic rehearsal package and the corrected, successful v2 package. The first package's only invocation was synthetic and ended `nonzero_exit` because the adapter printed malformed JSON. Its bounded reservation, receipt, outputs, and original source are retained; it issued no target fit. The corrected v2 package was separately frozen under a new protocol/program ID, passed the synthetic rehearsal, ran exactly the two authorized target fits, then verified and scored the frozen outputs.

See [v2/REPORT.md](v2/REPORT.md) for the paired results and algebraic analysis, and [v2/BUILD-RECIPE.md](v2/BUILD-RECIPE.md) for offline reproduction and final package verification.
