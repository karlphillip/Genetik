# Proposed assignment — opt-in direct quadratic fitting

Implement one reviewable production change in karlphillip/Genetik from freshly fetched main. Follow the repository's isolated branch and worktree guidance. Preserve all prior evidence and worktrees. This assignment takes effect only when Karl authorizes it. No merge or deployment.

## Before editing

Read README.md here and reproduce its read-only audit against investigation/quadratic-coefficient-audit-20261223 at d182f00a4058baf7d12f4d83d202ae3929a4dc67. Record the 480 scheduled pilot plus final entries, 400 distinct recorded identities, 80 reused challenges, seed-plan deviation and limits of the timing evidence in the PR. Keep the two positive sets separate. Do not rewrite prior evidence or claim the challenges are independent confirmation.

## Implementation

- Offer an explicit header-only C++20 function for direct fitting of a nonconstant polynomial of degree at most two, provisionally fitQuadraticPolynomial. Follow existing Genetik regression conventions. Use the corrected F method with shared factoring disabled, two bounded least-squares solves, deterministic support selection and checked returned expressions. Keep factoring experimental. Preserve the published baseline path for successful supported inputs. Include a small runnable example.
- Keep symbolicRegression(), genetic operators, initialization, final refinement, checkpoints, public defaults, dependencies and compiler policy unchanged. No automatic dispatch. No implicit evolutionary fallback. No automatic family recognition or exact-identity claim.
- Return an owned expression on success and a stable typed reason otherwise. Avoid string parsing and an exposed dependency on benchmark namespaces. Handle zero and nonzero constant-only targets consistently. Separate unsupported objective, invalid settings, rank/conditioning, residual rejection, coefficient limit, grammar/size and resource failures. Use a minimum pivot ratio name for a lower bound. Make the strict acceptance policy obvious to callers. Document why noisy or ill-conditioned data can decline.
- Use only native scalar, unweighted MSE training inputs. Preserve expression constraints, strict FP evaluation and the 64 MiB / 100M work ceilings. Keep the supported 8-variable, 10,000-row envelope clear, with safe preflight before expensive work. Ensure users can lower budgets. Document work accounting, bounds, normalized residual and workspace estimate. Keep constant and unsupported-objective checks inside bounded logic. The prototype's extra uncharged wrapper scan should go away.
- Preserve work consumed on every exit, including a non-finite product of finite inputs. Ensure failed QR attempts remain accounted. Preserve operational exceptions such as allocation failure instead of converting them into numerical declines. Validate successful results through the public problem scorer and account for that evaluation. Retain deterministic results and thread safety.

## Verification and delivery

Use existing records, existing deterministic fixtures and focused C++ contract tests only. No fresh benchmark datasets, new scientific searches, new timing campaign or rerun of qualification.cpp. Avoid generating replacement evidence. Unit tests may use small fixed literal fixtures for specific boundary conditions. Use one pre-existing case for the example. For a required behavioral comparison that cannot be made from retained inputs, state the gap rather than creating another matrix.

Test standalone include and multiple translation units, ownership, ordinary success, intercepts and linear models, unsupported/constant inputs, overflow and small budgets, rank and conditioning, bounds and depth, deterministic repeated and concurrent calls. Exercise existing fitting and symbolic contracts, installed consumer integration, strict Release and sanitizers. Include the new tests in portable CI registration. Review the diff, run relevant regression suites and request an independent local review of the final candidate. Address findings with focused tests.

If explicitly approved to open a PR, push the task branch, open one production PR against main, monitor both hosted workflows and resolve failures. Leave it unmerged for review. Otherwise publish the implementation branch alone. Return the exact SHA, links, compatibility and validation results, limitations and any unresolved issues. Avoid further research or governance changes.
