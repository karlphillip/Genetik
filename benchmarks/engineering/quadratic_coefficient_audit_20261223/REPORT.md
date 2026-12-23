# Direct quadratic fitting qualification report

**Task source:** `codex/quadratic-coefficient-audit-20261223`, exact commit `a6d6c9cd5e4eb8e150869d4516dc089b9ff0751d`. The task worktree was based on `origin/main` at `af87452c95fe24a72ca93553be9a00dd29b75bac8`. The corrected fitter derives from the pinned public probe source at `4bcdb49d83f58ef7b5faccba2d0aefa46f443fa9`.

## Decision and scope

This investigation evaluates an explicit degree-at-most-two polynomial fitting component, not unconstrained symbolic regression. The implementation is benchmark-local in `quadratic_polynomial_api.hpp`; it is not installed or exported by Genetik. No production algorithm, public header, default, or resource ceiling changed.

**Engineering recommendation:** proceed to a separate, narrowly scoped production PR for an opt-in API that callers invoke only when they explicitly request a quadratic polynomial. The direct fitter matched the prior support-plus-refit method on all 160 well-conditioned positive confirmation datasets, while consistently abstaining on the 80 challenge cases. This demonstrates feasibility and deterministic execution, not a discovery advantage over Q or a general replacement for evolutionary search. The production proposal should preserve explicit declines for unsupported objectives and ill-conditioned data, document constant-only limitations, and retain the existing public search behavior by default.

**Dataset-limit deviation:** the development pilot used 240 unique datasets; the frozen confirmation then used another 240, for 480 total unique datasets. The authorization allowed up to 400. This exceeded the cap by 80. The pilot and confirmation are kept separate and not pooled for confirmation estimates. All records remain available. No further datasets were generated. This deviation must be considered in review; the results do not retroactively cure it.

## Methods and isolation

The three compared direct methods are:

- **Q:** the archived support proposal followed by a retained-support least-squares refit, reproduced from the pinned public comparison implementation.
- **F:** corrected two-solve quadratic fitter with shared-factor construction disabled; the proposed simple design.
- **F-factor:** F with the previously published one-shared-pair factoring option enabled.

All three use the same training rows, full degree-`<=2` monomial family, stable Householder least squares, deterministic support selection, grammar and expression limits of 31 nodes, depth 6, and absolute constant at most 2. They use no coefficient nudging. Fitting and selection see training rows only. Each returned expression is re-evaluated through Genetik’s expression evaluator and `RegressionProblem::measure`.

The frozen confirmation schedule contains 160 well-conditioned representable quadratics (20 for each dimension from 1 through 8) and 80 challenge cases. Each ordinary case has 128 training, 128 independent interpolation, and 128 disjoint extrapolation observations. The 80 challenges cover near-collinearity, duplicated sites, rank deficiency, underdetermination, noise, weak cubic perturbation, trigonometric interaction, near-constant response, coefficients over the configured bound, constant-only targets, and unsupported objectives. Twenty positive cases explicitly use valid target expressions at 29 nodes and depth 6. The target generator is used only to generate/evaluate synthetic data and to classify results after fitting; it does not supply candidate terms or coefficients to the fitter.

The first scorer had an assessment set that overlapped the training range. That file and its original values are retained, but is not called extrapolation evidence. The final independent scorer uses a genuinely disjoint range, recorded in `results/disjoint-extrapolation.tsv`. `results/identity-challenges.tsv` is another post-fit check on fixed numerical anchors. Neither sidecar is used to select a candidate. The `max_normalized_mse` field in the main TSV remains a legacy all-splits summary; use the disjoint sidecar for extrapolation statements.

## Archive reproduction

### 70-record screen

The archived screen was independently reproduced from pinned source and inputs. Reconciliation and probe records match the retained outputs. The corrected summary is in `results/archive-70-audit.txt`:

| Arm | Joint MSE `<=1e-4` | `<=1e-6` | `<=1e-12` | Proved real polynomial identities on 30 quadratic cases |
|---|---:|---:|---:|---:|
| B, released search + refinement | 11/70 | 6/70 | 5/70 | 0/30 |
| Q, support proposal + refit | 34/70 | 30/70 | 30/70 | 17/30 |
| F, corrected fitter | 34/70 | 30/70 | 30/70 | 17/30 |

Joint means all recorded training/interpolation/wider scores met the threshold; the old “wider” sample overlaps training and is not an independent extrapolation set. Q and F produce the same selected expression on 69/70 screen cases. Across the 30 quadratic cases, the standalone F proposal and final public selected expression agree exactly on all 30, and it declines all 40 nonquadratic cases. The archive’s raw F training field is stale for those 30 rows, but selected-expression rescoring agrees with the fit label on all 30. The original measurements were preserved; the correction is in the interpretation.

The coefficient-rounding diagnostic is not an accepted algorithm. Replacing/refining coefficients by one-step or powers-of-two ULP searches raised exact identities from 17/30 down to 13/30, despite often reducing training error. The target expression and candidate can sum/multiply in different orders, so a lower binary64 loss is not evidence of a more correct real equation. See the retained audit summary and parent README history in the branch’s predecessor.

### 280-record replay

The archived 280-case factor probe was replayed using the corrected fitter source. Output matched the retained replay byte-for-byte (`results/replayed-280.tsv`). Summary (`results/replayed-280-process.txt`): 120 successful direct fits, including 5 successes through the shared-factor path; the factor path attempted 108 cases and declined 103. The remaining 115 successes were non-factored. Non-factored differential outcomes were identical on 172 records. The independent exact polynomial checker proved 72 exact real-polynomial identities among the 140 polynomial outputs. This confirms factoring has some coverage value, but it does not improve the fresh 160 positive confirmation cases below.

## Fresh qualification results

### Well-conditioned legal quadratics

| Method | Accepted | Correct support | Joint normalized MSE `<=1e-12` | Exact real polynomial identity | Median fit + public score CPU | Maximum |
|---|---:|---:|---:|---:|---:|---:|
| Q | 160/160 | 160/160 | 160/160 | 132/160 | 38.080 ms | 192.280 ms |
| F | 160/160 | 160/160 | 160/160 | 132/160 | 38.252 ms | 192.520 ms |
| F-factor | 160/160 | 160/160 | 160/160 | 132/160 | 38.206 ms | 192.504 ms |

The exact identity checker parses the generated and returned polynomial expressions into exact rational coefficients for real-polynomial comparison. Thus 132 cases are proved identities. In the other 28, the supports agree and all three scores pass the tight numerical criterion, but one or more coefficients differ. Across 488 target coefficients, 457 match binary64 exactly, 30 are one ULP away, and one is six ULP away. Those cases are not promoted to proved identities. Under strict binary64 evaluation, all positive returned models had maximum absolute error on the separate identity anchors `1.7763568394002505e-15`; this is numerical agreement, not a proof of equal execution on all inputs.

All three methods have zero paired outcome differences on positive cases: 0 wins, 0 losses, 160 ties for support, joint accuracy, and exact-identity outcomes (two-sided exact paired test `p=1`). F is a reliable, simpler factor-off implementation, but these results establish parity with Q, not a recovery improvement. The 95% Wilson interval for 160/160 success is 0.977–1.000.

The explicit near-limit subgroup is 20/20 for each method on acceptance, support, and `<=1e-12` joint normalized error. Exact identities are 11/20 in that subgroup. Each dimension subgroup (1 to 8, 20 datasets each) is 20/20 accepted with correct support and joint accuracy. Exact identity counts by dimension are 20, 14, 18, 14, 20, 15, 16, and 15, respectively. Legal affine/linear cases are included.

### Challenge cases and abstention

Q returned a candidate on 45/80 challenges; F and F-factor declined all 80. This is intentionally a precision-versus-coverage distinction, not a direct win for F in a family-agnostic task. Q’s 45 accepted cases include ill-conditioned, noisy, near-constant, and out-of-family approximations. Only 20/80 Q challenge candidates have disjoint extrapolation normalized MSE `<=1e-4`: the 10 near-collinear and 10 weak-cubic cases. Ten noisy quadratics and ten trigonometric targets were accepted with normalized error above `1e-4`; three near-constant outputs and two constant-only outputs also have poor/undefined scale-normalized behavior. No candidate had invalid assessment predictions.

F’s refusal categories are explicit in `status_detail` and retained in the TSV: near-collinear (10), noisy (10), weak cubic (10), trigonometric (10), duplicated-site and rank/underdetermined rank failures (20 total), near-constant/grammar or expression restrictions (3), constant-only unsupported (2), coefficients beyond the configured bound (2), and unsupported objective (3). The F variants return no challenges as accepted fits. In particular, F declines near-collinear true quadratics that Q can fit; this conservative conditioning policy is a known limitation for any API proposal.

Mathematical dispositions for all candidates are in `results/confirmation-per-case.tsv`. Q’s accepted challenge classifications include 12 exact polynomial identities, 10 same-target-support coefficient differences, 10 target-support-plus-extra terms, 3 target-support-missing terms, 10 different polynomial supports, and 10 unresolved non-polynomial expressions (plus constant and near-constant controls). A weak cubic can approximate well over sampled ranges without being a quadratic identity. Numerical threshold success must not be interpreted as equation discovery.

### Independent extrapolation and identity checks

On the 160 positive cases, Q, F and F-factor each pass normalized-MSE thresholds `1e-4`, `1e-6`, `1e-8`, and `1e-12` on all 160 genuinely disjoint extrapolation sets. Maximum positive disjoint extrapolation normalized MSE is `1.700902052878692e-29`. There are no invalid extrapolation predictions. On challenges, Q has 20/80 at `<=1e-4`; F and F-factor have no candidate, so these are abstentions rather than invalid outputs.

At post-fit identity anchors, Q has 205 candidates across all cases, with maximum positive-case absolute prediction error `1.7763568394002505e-15`. F/F-factor each return 160 candidates with the same positive maximum and no invalid predictions. These checks are independent numerical validations, not a general symbolic-equivalence proof.

## Runtime and resources

Strict-FP optimized command configuration: GCC 13 on Jetson ARM64, C++20, `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`. Work and memory limits remain 100,000,000 units and 64 MiB. No case crossed either bound.

| Method | Median work | Maximum work | Maximum estimated workspace | Maximum tracked live `new` bytes | Positive fit+score CPU median / max |
|---|---:|---:|---:|---:|---:|
| Q | 46,614 | 426,004 | 176,032 B | 165,096 B | 38.080 / 192.280 ms |
| F | 55,327 | 465,821 | 230,224 B | 153,680 B | 38.252 / 192.520 ms |
| F-factor | 55,327 | 465,821 | 230,224 B | 153,680 B | 38.206 / 192.504 ms |

Across the 240 confirmation cases x 3 methods, the recorded process maximum RSS is about 3,968 KiB. Tracked `new` bytes do not include allocator metadata, stack, or all possible mmap allocations; RSS is reported separately. Maximum per-method work and workspace estimates are far below the unchanged ceilings. Fit+score CPU is below the frozen 250 ms maximum for all positive cases. Factor-on and factor-off outputs/statuses are identical on all 240 fresh datasets, although the archived 280 replay contains five additional shared-factor successes.

Total fresh qualification process record is `results/confirmation-process.txt` (about 31.3 seconds process CPU, including the 720 method records and checks), well under 900 seconds. The 240-case development pilot was similarly bounded. This low CPU use does not excuse the 480-dataset authorization overrun.

## API contract and limits

The proposed local function in `quadratic_polynomial_api.hpp` accepts an immutable `RegressionProblem`, an `ExpressionGrammar`, and bounded config. It reads only training rows and returns an owned Genetik expression only after grammar and problem-limit validation. Its declared objective is ordinary unweighted mean-squared error. The full degree-at-most-two feature family is solved deterministically using stable Householder least squares, then retained support is refit. It does not infer a family from data, nudge coefficients, mutate a population, or accept assessment rows. Work, workspace, row, variable and coefficient bounds are explicit; exhaustion or unsupported/unstable conditions return a typed decline rather than an unchecked expression.

Constant-only models are explicitly unsupported by the current normalized residual gate. Unsupported objectives, including MAE, are explicitly declined. Rank deficiency/conditioning, insufficient degrees of freedom, grammar/expression limits, coefficient bounds, and resource exhaustion are also declines. This API should be documented as a requested-family fitter, not a certificate that arbitrary data are quadratic. Ownership is by ordinary expression nodes; callers receive a value result and retain no pointer into fitter storage. Arithmetic still uses strict binary64 evaluator semantics. Exact real polynomial equality is checked separately in the audit.

The runnable example is `example.cpp`; expected output and its score are described in [README.md](README.md). Permanent focused standalone tests cover deterministic repeated calls, concurrent independent calls, public objective scoring, unsupported/constant-only cases, duplicate sites/rank and resource declines, and coefficient bounds. The two-source test checks header-only linkage.

## Validation performed

- Reproduced archived 70-record score reconciliation, exact counterexample/probe outputs, and archived 280-case factor replay.
- Ran the supplied public-comparison driver contract and fixed-generation/RNG check once; it passed.
- Built and ran the runnable example.
- Built and ran `standalone_test.cpp` under optimized strict-FP settings; passed.
- Built and ran `standalone_test.cpp` with AddressSanitizer and UndefinedBehaviorSanitizer; passed.
- Built and ran the test under ThreadSanitizer; passed.
- Compiled, linked, and ran the two-translation-unit check; passed.
- Ran the univariate rational comparator control. Direct quadratic and rational predictions differed by at most `5.55e-17` on the checked points. The existing rational fitter is univariate, so this is not a multivariate comparison.
- Recomputed per-case dispositions and both post-fit assessment sidecars from the retained rows. Deterministic outputs, expression strings, work counts and scores matched on the replay; timing and allocation measurements are expected to vary.
- Ran the retained exact checker over the archived 280-case replay (140 polynomial candidate records): 72 proved exact real identities, 48 same-support coefficient differences, and 20 unresolved non-polynomial expressions. Independent identity, literal-difference, and non-polynomial parser controls passed.

Commands are in `README.md`; exact raw files are retained under `results/`. Replaying the confirmation schedule reproduces method outputs but is not another independent dataset sample.

## Limitations

This is a bounded synthetic qualification of an explicitly specified polynomial family. It does not measure equation-family selection, evolutionary search, noisy model selection, unrestricted coefficients, more than eight variables, more than the tested row sizes, or a runtime speedup over general symbolic regression. The strict F fitter abstains on every challenge, including ill-conditioned exact quadratics, and does not support constant-only responses. Exact polynomial parsing proves real-function identity only for the parsed polynomial expressions; it says nothing about all floating-point evaluation paths. Numerical scoring alone remains insufficient to establish symbolic equivalence.

The investigation is not an authorization to change production defaults. Any API proposal should remain opt-in, preserve the current general search path, and include this abstention behavior and the dataset-count deviation in its review context.
