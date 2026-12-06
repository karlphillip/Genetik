# Rebuild the preserved prototype

The opt-in implementation and its mechanism-test registration are preserved
in the PR's historical prototype commit:

- Prototype: `e4ff7e45d7dea7582f640e0ebc9051be92df66f8`
- Prototype base: `c1332905371cf28a375cd45fb65a851fba34e580`

After the evidence-only PR is merged, create a detached worktree at the exact
prototype commit and build its deterministic public-API test:

```sh
git worktree add --detach ../Genetik-residual-additive-prototype \
  e4ff7e45d7dea7582f640e0ebc9051be92df66f8
cmake -S ../Genetik-residual-additive-prototype \
  -B ../Genetik-residual-additive-prototype/build/residual-prototype \
  -DCMAKE_BUILD_TYPE=Release
cmake --build ../Genetik-residual-additive-prototype/build/residual-prototype \
  --target genetik_residual_additive_proposal_tests
ctest --test-dir ../Genetik-residual-additive-prototype/build/residual-prototype \
  --output-on-failure -R genetik_residual_additive_proposal_contracts
```

This builds the original prototype source, including the opt-in public API and
the supplied-parent mechanism tests. The final tree of this PR restores the
public headers and prototype-only test/CI registrations to the base revision;
the commands intentionally check out the preserved prototype commit. No
generated build products are required from this study.
