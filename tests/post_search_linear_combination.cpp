#include <PostSearchLinearCombination.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using K = ExpressionKind;

void check(bool value, const char* message) {
    if (!value)
        throw std::runtime_error(message);
}
void near(double actual, double expected, double tolerance, const char* message) {
    if (!std::isfinite(actual) || std::abs(actual - expected) > tolerance)
        throw std::runtime_error(message);
}

Expression add(const Expression& a, const Expression& b, ExpressionLimits limits = {}) {
    return Expression::binary(K::Add, a, b, limits);
}

ExpressionCandidate scored(const Expression& expression,
                           const std::shared_ptr<const RegressionProblem>& problem) {
    ExpressionCandidate result(expression, problem);
    result.calculateFitness();
    return result;
}

void addFrontier(SymbolicRegressionResult& search, ExpressionCandidate candidate) {
    const auto loss = candidate.fitnessState() == FitnessState::Valid
                          ? candidate.fitness()
                          : std::numeric_limits<double>::infinity();
    const auto nodes = candidate.expression().nodeCount();
    search.paretoFrontier.push_back(
        {std::move(candidate), loss, nodes, static_cast<long double>(nodes), {}});
}

ExpressionGrammar combinationGrammar() {
    ExpressionGrammar grammar;
    grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Powi};
    grammar.exponents = {2};
    grammar.constants = {-8, 8};
    grammar.continuousProbability = 1.0;
    grammar.continuousLower = -8.0;
    grammar.continuousUpper = 8.0;
    return grammar;
}

void suppliedTermFixture() {
    std::vector<RegressionRow> rows;
    for (double x : {-2., -1., 0., 1., 2.})
        rows.push_back({{x}, 1.0 + 2.0 * x - 3.0 * x * x});
    const ExpressionLimits limits{31, 8, 8};
    const auto training = RegressionProblem::create(rows, limits);
    const auto x = Expression::variable(0, 1, limits);
    const auto x2 = Expression::power(x, 2, limits);
    const auto xPlusX2 = add(x, x2, limits);

    SymbolicRegressionResult supplied;
    supplied.best = scored(x, training);
    addFrontier(supplied, scored(xPlusX2, training));
    const auto fitted = postSearchLinearCombination(supplied, *training, combinationGrammar());
    check(fitted.originalWinner && fitted.bestCombined && fitted.replacedIncumbent,
          "joint supplied-term fit should replace the original winner");
    near(fitted.bestCombined->intercept, 1.0, 1e-12, "joint-fit intercept");
    check(fitted.bestCombined->coefficients.size() == 2, "joint-fit coefficient count");
    near(fitted.bestCombined->coefficients[0], 5.0, 1e-12, "joint-fit x coefficient");
    near(fitted.bestCombined->coefficients[1], -3.0, 1e-12, "joint-fit x+x^2 coefficient");
    near(training->measure(fitted.bestCombined->expression).loss.score(), 0.0, 1e-25,
         "public training scorer for joint fit");

    std::vector<RegressionRow> heldoutRows;
    for (double value : {-1.5, 0.5, 1.5}) {
        heldoutRows.push_back({{value}, 1.0 + 2.0 * value - 3.0 * value * value});
        near(fitted.bestCombined->expression.evaluate(std::array{value}).value(),
             heldoutRows.back().target, 1e-12, "independent held-out prediction");
    }
    const auto heldout = RegressionProblem::create(heldoutRows, limits);
    near(heldout->measure(fitted.bestCombined->expression).loss.score(), 0.0, 1e-24,
         "held-out joint-fit MSE");
    check(fitted.work.totalWorkUnits > 1, "joint fit reports charged work");
    PostSearchCombinationConfig lateExhaustion;
    lateExhaustion.maximumWorkUnits = fitted.work.totalWorkUnits - 1;
    const auto partial =
        postSearchLinearCombination(supplied, *training, combinationGrammar(), lateExhaustion);
    check(partial.status == "resource_limit" && partial.bestCombined && partial.originalWinner &&
              partial.selectedExpression && !partial.replacedIncumbent &&
              partial.selectedExpression->sameRepresentation(*partial.originalWinner),
          "late work exhaustion keeps the incumbent despite a partial combination");
    std::cout << "supplied_terms intercept=" << fitted.bestCombined->intercept
              << " coefficients=" << fitted.bestCombined->coefficients[0] << ','
              << fitted.bestCombined->coefficients[1]
              << " training_mse=" << fitted.bestCombined->trainingMSE
              << " heldout_mse=" << heldout->measure(fitted.bestCombined->expression).loss.score()
              << " work_units=" << fitted.work.totalWorkUnits
              << " terms=" << fitted.bestCombined->terms[0].toString() << " | "
              << fitted.bestCombined->terms[1].toString() << '\n';
}

void duplicateInvalidAndBudgetCases() {
    const ExpressionLimits limits{31, 8, 8};
    const auto x = Expression::variable(0, 1, limits);
    const auto div = Expression::binary(K::Divide, Expression::constant(1, 1, limits), x, limits);
    const auto zeroHole = Expression::binary(K::Divide, x, x, limits);
    std::vector<RegressionRow> rows;
    for (double value : {-2., -1., 0., 1., 2.})
        rows.push_back({{value}, value});
    const auto training = RegressionProblem::create(rows, limits);

    SymbolicRegressionResult duplicate;
    duplicate.best = scored(x, training);
    addFrontier(duplicate, scored(x, training));
    auto deduplicated = postSearchLinearCombination(duplicate, *training, combinationGrammar());
    check(deduplicated.work.duplicateTermsRemoved > 0 && deduplicated.work.candidatePoolSize == 1,
          "duplicate retained terms should be deduplicated");
    check(deduplicated.work.twoTermFits == 0,
          "duplicate expression must not create a rank-deficient pair");
    check(deduplicated.originalWinner && deduplicated.bestCombined &&
              !deduplicated.replacedIncumbent && deduplicated.selectedExpression &&
              deduplicated.selectedExpression->sameRepresentation(*deduplicated.originalWinner),
          "exact original winner is preserved on a combination tie");
    PostSearchCombinationConfig boundedPool;
    boundedPool.maximumCandidatePool = 1;
    const auto truncated =
        postSearchLinearCombination(duplicate, *training, combinationGrammar(), boundedPool);
    check(truncated.work.candidatePoolSize == 1 && truncated.work.candidatePoolTruncated,
          "candidate archive examination is bounded");

    SymbolicRegressionResult pairLimited;
    pairLimited.best = scored(x, training);
    const auto x2 = Expression::power(x, 2, limits);
    addFrontier(pairLimited, scored(x2, training));
    addFrontier(pairLimited, scored(add(x, Expression::constant(1, 1, limits), limits), training));
    PostSearchCombinationConfig onePair;
    onePair.maximumPairsConsidered = 1;
    const auto pairLimitResult =
        postSearchLinearCombination(pairLimited, *training, combinationGrammar(), onePair);
    check(pairLimitResult.status == "pair_limit" && pairLimitResult.work.pairsConsidered == 1,
          "two-term solve attempts are bounded");

    std::vector<RegressionRow> cubicRows;
    for (double value : {-2., -1., 0., 1., 2.})
        cubicRows.push_back({{value}, 3.0 + value * value * value});
    const auto cubicTraining = RegressionProblem::create(cubicRows, limits);
    const auto x3 = Expression::power(x, 3, limits);
    SymbolicRegressionResult cubicSearch;
    cubicSearch.best = scored(x, cubicTraining);
    addFrontier(cubicSearch, scored(x2, cubicTraining));
    addFrontier(cubicSearch, scored(x3, cubicTraining));
    auto cubicGrammar = combinationGrammar();
    cubicGrammar.exponents.push_back(3);
    const auto singlesBeforePairLimit =
        postSearchLinearCombination(cubicSearch, *cubicTraining, cubicGrammar, onePair);
    check(singlesBeforePairLimit.work.singleTermFits == 3 &&
              singlesBeforePairLimit.work.pairsConsidered == 1 &&
              singlesBeforePairLimit.status == "pair_limit",
          "pair cap must not limit the eligible singleton fits");
    near(singlesBeforePairLimit.bestCombined->trainingMSE, 0.0, 1e-25,
         "all single terms are considered before the pair cap");

    ExpressionCandidate invalidCandidate(zeroHole, training);
    invalidCandidate.calculateFitness();
    check(invalidCandidate.fitnessState() == FitnessState::Invalid,
          "division by zero on training rows is invalid through public scoring");
    SymbolicRegressionResult invalid;
    invalid.best = scored(x, training);
    addFrontier(invalid, std::move(invalidCandidate));
    auto invalidSkipped = postSearchLinearCombination(invalid, *training, combinationGrammar());
    check(invalidSkipped.work.invalidTermsSkipped == 1, "invalid training term is excluded");

    std::vector<RegressionRow> noZeroRows;
    for (double value : {-2., -1., 1., 2.})
        noZeroRows.push_back({{value}, value});
    const auto noZeroTraining = RegressionProblem::create(noZeroRows, limits);
    SymbolicRegressionResult domainHole;
    domainHole.best = scored(x, noZeroTraining);
    addFrontier(domainHole, scored(div, noZeroTraining));
    PostSearchCombinationConfig certified;
    certified.certificationDomain = FiniteBox{{-2.0}, {2.0}};
    auto rationalGrammar = combinationGrammar();
    rationalGrammar.operators.push_back(K::Divide);
    const auto domainResult =
        postSearchLinearCombination(domainHole, *noZeroTraining, rationalGrammar, certified);
    check(domainResult.work.uncertifiedDomainTermsSkipped == 1,
          "original divisor with an in-domain zero must be excluded");
    check(domainResult.bestCombined &&
              domainResult.bestCombined->expression.toString().find("/ x0") == std::string::npos,
          "domain-hole term must not enter the combined expression");

    PostSearchCombinationConfig exhausted;
    exhausted.maximumWorkUnits = 1;
    const auto stopped =
        postSearchLinearCombination(duplicate, *training, combinationGrammar(), exhausted);
    check(stopped.status == "resource_limit" && stopped.work.workLimitReached,
          "work allowance exhaustion is reported");
    check(stopped.originalWinner && stopped.selectedExpression &&
              stopped.originalWinner->sameRepresentation(*stopped.selectedExpression) &&
              !stopped.replacedIncumbent,
          "resource exhaustion preserves the ordinary incumbent");

    // The workspace budget includes retained term predictions, target rows,
    // the design matrix, and simultaneous Householder scratch.
    std::vector<RegressionRow> workspaceRows;
    for (double value : {-2., -1., 0., 1., 2.})
        workspaceRows.push_back({{value}, 1.0 + 2.0 * value - 3.0 * value * value});
    const auto workspaceTraining = RegressionProblem::create(workspaceRows, limits);
    SymbolicRegressionResult workspaceCase;
    workspaceCase.best = scored(x, workspaceTraining);
    addFrontier(workspaceCase, scored(add(x, x2, limits), workspaceTraining));
    PostSearchCombinationConfig tightWorkspace;
    tightWorkspace.maximumWorkspaceBytes = 1;
    const auto refused = postSearchLinearCombination(workspaceCase, *workspaceTraining,
                                                     combinationGrammar(), tightWorkspace);
    check(refused.status == "resource_limit" && refused.work.workLimitReached &&
              refused.originalWinner && refused.selectedExpression &&
              refused.selectedExpression->sameRepresentation(*refused.originalWinner) &&
              !refused.replacedIncumbent,
          "tight workspace cap refuses before work buffers and preserves incumbent");
    PostSearchCombinationConfig sufficientWorkspace;
    sufficientWorkspace.maximumWorkspaceBytes = 16 * 1024;
    const auto completed = postSearchLinearCombination(workspaceCase, *workspaceTraining,
                                                       combinationGrammar(), sufficientWorkspace);
    check(completed.status == "complete" && completed.bestCombined &&
              completed.bestCombined->trainingMSE < *completed.originalTrainingMSE,
          "sufficient simultaneous-workspace cap completes the same fit");
}

void largeWorkspaceBoundary() {
    constexpr std::size_t rowCount = 512;
    const ExpressionLimits limits{31, 8, 8};
    const auto x = Expression::variable(0, 1, limits);
    std::vector<RegressionRow> rows;
    rows.reserve(rowCount);
    for (std::size_t i = 0; i < rowCount; ++i) {
        const double value = static_cast<double>(i) / static_cast<double>(rowCount);
        rows.push_back({{value}, 1.0 + 2.0 * value});
    }
    const auto training = RegressionProblem::create(rows, limits);
    SymbolicRegressionResult search;
    search.best = scored(x, training);

    // Independent lower-bound calculation for simultaneously live prediction,
    // target and double design buffers, plus the long-double matrix, RHS,
    // reflector, and both row-vector tables. This intentionally does not call
    // the estimator under test.
    const auto checkedProduct = [](std::size_t a, std::size_t b) {
        if (a && b > std::numeric_limits<std::size_t>::max() / a)
            throw std::runtime_error("test workspace arithmetic overflow");
        return a * b;
    };
    const auto checkedSum = [](std::size_t a, std::size_t b) {
        if (b > std::numeric_limits<std::size_t>::max() - a)
            throw std::runtime_error("test workspace arithmetic overflow");
        return a + b;
    };
    const std::size_t n = rowCount, d = 2;
    std::size_t admissionThreshold = checkedProduct(n, sizeof(double)); // retained term predictions
    admissionThreshold =
        checkedSum(admissionThreshold, checkedProduct(n, sizeof(double))); // targets
    admissionThreshold =
        checkedSum(admissionThreshold, checkedProduct(checkedProduct(n, d), sizeof(double)));
    admissionThreshold =
        checkedSum(admissionThreshold, checkedProduct(n, sizeof(std::vector<double>)));
    admissionThreshold =
        checkedSum(admissionThreshold, checkedProduct(checkedProduct(n, d), sizeof(long double)));
    admissionThreshold =
        checkedSum(admissionThreshold, checkedProduct(n, sizeof(std::vector<long double>)));
    admissionThreshold = checkedSum(admissionThreshold,
                                    checkedProduct(n, 2 * sizeof(long double))); // RHS + reflector
    admissionThreshold = checkedSum(
        admissionThreshold,
        checkedProduct(d, sizeof(std::size_t) + 2 * sizeof(long double) + sizeof(double)));

    PostSearchCombinationConfig insufficient;
    insufficient.maximumWorkspaceBytes = admissionThreshold - 1;
    const auto refused =
        postSearchLinearCombination(search, *training, combinationGrammar(), insufficient);
    check(refused.status == "resource_limit" && refused.work.workLimitReached &&
              refused.work.designPreparationUnits == 0 && refused.work.leastSquaresWorkUnits == 0 &&
              refused.originalWinner && refused.selectedExpression &&
              refused.selectedExpression->sameRepresentation(*refused.originalWinner) &&
              !refused.replacedIncumbent,
          "insufficient portable workspace cap refuses before solve and retains incumbent");

    PostSearchCombinationConfig sufficient;
    sufficient.maximumWorkspaceBytes = admissionThreshold;
    const auto fitted =
        postSearchLinearCombination(search, *training, combinationGrammar(), sufficient);
    check(fitted.status == "complete" && fitted.bestCombined && fitted.selectedExpression,
          "portable sufficient workspace cap completes public fit");
    near(fitted.bestCombined->trainingMSE, 0.0, 1e-25,
         "512-row public fit retains zero MSE with sufficient workspace");
    std::cout << "large_workspace rows=" << rowCount
              << " workspace_admission_threshold=" << admissionThreshold
              << " insufficient_refused=1 mse=" << fitted.bestCombined->trainingMSE << '\n';
}

void realExponentGrammarCase() {
    const ExpressionLimits limits{31, 8, 8};
    const auto x = Expression::variable(0, 1, limits);
    const auto sqrtX = Expression::binary(K::Pow, x, Expression::constant(0.5, 1, limits), limits);
    std::vector<RegressionRow> rows;
    for (double value : {1., 4., 9., 16.})
        rows.push_back({{value}, 1.0 + 2.0 * std::sqrt(value)});
    const auto training = RegressionProblem::create(rows, limits);
    SymbolicRegressionResult search;
    search.best = scored(sqrtX, training);
    addFrontier(search, scored(sqrtX, training));
    ExpressionGrammar grammar;
    grammar.operators = {K::Add, K::Multiply, K::Pow};
    grammar.realExponents = {0.5};
    grammar.constants = {1.0, 2.0};
    check(post_search_combination_detail::expressionAllowed(sqrtX, grammar),
          "grammar-generated Pow literal is admitted from realExponents");
    const auto halfCoefficient =
        Expression::binary(K::Multiply, Expression::constant(0.5, 1, limits), sqrtX, limits);
    check(!post_search_combination_detail::expressionAllowed(halfCoefficient, grammar),
          "real exponent source does not admit 0.5 as an ordinary coefficient");
    const auto result = postSearchLinearCombination(search, *training, grammar);
    check(result.bestCombined && result.work.expressionBuildRejections == 0,
          "Pow exponent from realExponents is valid in exponent position");
    near(result.bestCombined->trainingMSE, 0.0, 1e-24, "real-exponent term fits 1+2 sqrt(x)");
    near(result.bestCombined->intercept, 1.0, 1e-12, "real-exponent fit intercept");
    near(result.bestCombined->coefficients.front(), 2.0, 1e-12, "real-exponent fit coefficient");
    check(std::find(grammar.constants.begin(), grammar.constants.end(), 0.5) ==
              grammar.constants.end(),
          "exponent source does not add 0.5 to ordinary coefficient constants");
}

void publicSearchQualification() {
    constexpr double pi = 3.14159265358979323846;
    std::vector<RegressionRow> trainingRows, heldoutRows;
    const auto target = [](double x) { return 0.3 + 0.6 * std::sin(x) + 0.4 * x * x; };
    for (int i = 0; i <= 14; ++i) {
        const double x = -pi + (2.0 * pi * i) / 14.0;
        trainingRows.push_back({{x}, target(x)});
    }
    for (int i = 0; i < 9; ++i) {
        const double x = -pi + (2.0 * pi * (i + 0.37)) / 9.0;
        heldoutRows.push_back({{x}, target(x)});
    }
    const ExpressionLimits limits{21, 8, 8};
    const auto training = RegressionProblem::create(trainingRows, limits);
    const auto heldout = RegressionProblem::create(heldoutRows, limits);
    SymbolicRegressionConfig config;
    config.population = 24;
    config.maxGenerationAttempts = 2;
    config.maxEvaluations = 24 * 3;
    config.grammar = combinationGrammar();
    config.grammar.operators.push_back(K::Sin);
    config.grammar.initialMaxDepth = 5;
    config.grammar.mutationMaxDepth = 4;
    config.selectionStrategy = SymbolicRegressionConfig::SelectionStrategy::Pareto;
    config.maximumParetoFrontier = 48;
    RandomContext random(42);
    const auto search = symbolicRegression(training, config, random);
    check(search.best && search.best->fitnessState() == FitnessState::Valid,
          "ordinary public search returns a winner");

    PostSearchCombinationConfig combination;
    combination.maximumCandidatePool = 32;
    combination.maximumPairsConsidered = 64;
    combination.maximumWorkUnits = 2'000'000;
    const auto before = std::clock();
    const auto combined =
        postSearchLinearCombination(search, *training, config.grammar, combination);
    const auto after = std::clock();
    check(combined.originalWinner && combined.originalTrainingMSE,
          "post-search result retains the same-run incumbent");
    const auto beforeHeldout = heldout->measure(*combined.originalWinner).loss;
    const auto selected = combined.selectedExpression.value_or(*combined.originalWinner);
    const auto afterHeldout = heldout->measure(selected).loss;
    check(beforeHeldout.state() == FitnessState::Valid &&
              afterHeldout.state() == FitnessState::Valid,
          "both frozen equations score on held-out rows");
    const double cpuSeconds = static_cast<double>(after - before) / CLOCKS_PER_SEC;
    const double searchHeldoutMSE = beforeHeldout.score();
    const double selectedHeldoutMSE = afterHeldout.score();
    const std::size_t selectedSize = selected.nodeCount();
    const std::size_t ordinarySize = combined.originalWinner->nodeCount();
    std::cout << "public_search seed=42 stop=" << searchStopName(search.stoppingReason)
              << " candidates=" << search.candidateEvaluations
              << " pool=" << combined.work.candidatePoolSize
              << " winner=" << combined.originalWinner->toString()
              << " winner_train_mse=" << *combined.originalTrainingMSE
              << " winner_heldout_mse=" << searchHeldoutMSE << " winner_nodes=" << ordinarySize;
    if (combined.bestCombined) {
        std::cout << " combined=" << combined.bestCombined->expression.toString()
                  << " combined_train_mse=" << combined.bestCombined->trainingMSE << " terms=";
        for (std::size_t i = 0; i < combined.bestCombined->terms.size(); ++i)
            std::cout << (i ? " | " : "") << combined.bestCombined->terms[i].toString() << "*"
                      << combined.bestCombined->coefficients[i];
    } else
        std::cout << " combined=none";
    std::cout << " selected=" << selected.toString()
              << " selected_train_mse=" << *combined.selectedTrainingMSE
              << " selected_heldout_mse=" << selectedHeldoutMSE
              << " selected_nodes=" << selectedSize << " improved=" << combined.replacedIncumbent
              << " fits=" << (combined.work.singleTermFits + combined.work.twoTermFits)
              << " pairs=" << combined.work.pairsConsidered
              << " scored=" << combined.work.combinationsScored
              << " rank_deficient=" << combined.work.rankDeficientFits
              << " build_rejected=" << combined.work.expressionBuildRejections
              << " grammar_units=" << combined.work.grammarValidationUnits
              << " term_eval_units=" << combined.work.termEvaluationUnits
              << " design_units=" << combined.work.designPreparationUnits
              << " solve_units=" << combined.work.leastSquaresWorkUnits
              << " score_units=" << combined.work.scoreEvaluationUnits
              << " total_units=" << combined.work.totalWorkUnits << " added_cpu_s=" << cpuSeconds
              << '\n';
}
} // namespace

int main() {
    std::cout << std::setprecision(17);
    suppliedTermFixture();
    duplicateInvalidAndBudgetCases();
    largeWorkspaceBoundary();
    realExponentGrammarCase();
    publicSearchQualification();
    std::cout << "post-search linear combination contracts passed\n";
}
