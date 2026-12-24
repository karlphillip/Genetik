#include <QuadraticPolynomialRegression.hpp>

#include <atomic>
#include <barrier>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

std::string quadraticPeerResult();

namespace {
void require(bool condition, const char* message) {
    if (!condition)
        throw std::runtime_error(message);
}

ExpressionGrammar arithmeticGrammar() {
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    grammar.constants = {-1.0, 0.0, 1.0};
    return grammar;
}

std::vector<RegressionRow> univariateRows(double a = 0.75, double b = 0.5, double c = 0.625) {
    std::vector<RegressionRow> rows;
    for (int i = -5; i <= 5; ++i) {
        const double x = static_cast<double>(i) / 2.0;
        rows.push_back({{x}, a + b * x + c * x * x});
    }
    return rows;
}

void checkOwnedFit(const RegressionProblem& problem, const ExpressionGrammar& grammar) {
    const auto fit = fitQuadraticPolynomial(problem, grammar);
    require(fit.succeeded(), "representable quadratic fit should succeed");
    require(fit.expression->variableCount() == problem.dimensions(),
            "returned expression owns full schema");
    const auto checked = problem.checkedExpression(*fit.expression);
    require(checked.sameRepresentation(*fit.expression), "returned expression is already checked");
    const auto metrics = problem.measure(*fit.expression);
    require(metrics.loss.state() == FitnessState::Valid && metrics.loss.score() <= 1e-22,
            "public scorer confirms returned fit");
    require(fit.scoringRows == problem.sampleCount(), "public scoring rows are accounted");
    require(fit.scoringArithmeticOperations > 0, "public scoring arithmetic is recorded");
    require(fit.workUnits > fit.firstSolveWorkUnits + fit.refitWorkUnits,
            "stage and scoring work is included in total");
    require(fit.estimatedWorkspaceBytes <= 64 * 1024 * 1024,
            "workspace estimate respects hard cap");
    require(fit.estimatedWorkUnits <= 100'000'000, "work preflight respects hard cap");
    require(fit.estimatedWorkUnits >= fit.workUnits,
            "preflight estimate bounds charged completed work");
}

class DerivedProblem final : public RegressionProblem {
public:
    using RegressionProblem::RegressionProblem;
};

void testSuccessAndDeterminism() {
    RegressionProblem problem(univariateRows());
    const auto grammar = arithmeticGrammar();
    const auto first = fitQuadraticPolynomial(problem, grammar);
    const auto second = fitQuadraticPolynomial(problem, grammar);
    require(first.succeeded() && second.succeeded(), "univariate quadratic succeeds");
    require(first.expression->sameRepresentation(*second.expression),
            "repeated fit is deterministic");
    checkOwnedFit(problem, grammar);

    auto linear = univariateRows(-0.25, 1.25, 0.0);
    RegressionProblem linearProblem(linear);
    checkOwnedFit(linearProblem, grammar);

    std::vector<RegressionRow> multivariate;
    for (int i = -4; i <= 4; ++i) {
        for (int j = -3; j <= 3; ++j) {
            const double x = static_cast<double>(i) / 4.0;
            const double z = static_cast<double>(j) / 3.0;
            multivariate.push_back(
                {{x, z}, 0.75 + 0.5 * x - 0.25 * z + 0.625 * x * x - 0.375 * x * z});
        }
    }
    RegressionProblem multivariateProblem(multivariate, {31, 6, 2.0});
    checkOwnedFit(multivariateProblem, grammar);

    std::vector<RegressionRow> smallConstantBound;
    for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0, 3.0})
        smallConstantBound.push_back({{x}, 0.1 + 0.1 * x + 0.2 * x * x});
    RegressionProblem smallBoundProblem(smallConstantBound, {31, 6, 0.5});
    auto smallConstantGrammar = arithmeticGrammar();
    smallConstantGrammar.constants = {0.0, 0.1};
    checkOwnedFit(smallBoundProblem, smallConstantGrammar);
    require(quadraticPeerResult() ==
                fitQuadraticPolynomial(problem, grammar).expression->toString(),
            "multi-translation-unit API consumer links and agrees");
}

void testTypedDeclines() {
    const auto grammar = arithmeticGrammar();
    std::vector<RegressionRow> zero;
    std::vector<RegressionRow> constant;
    for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0}) {
        zero.push_back({{x}, 0.0});
        constant.push_back({{x}, 0.5});
    }
    const auto zeroFit = fitQuadraticPolynomial(RegressionProblem(zero), grammar);
    const auto constantFit = fitQuadraticPolynomial(RegressionProblem(constant), grammar);
    require(zeroFit.reason == QuadraticPolynomialFitReason::ConstantResponseUnsupported,
            "zero constant response is declined consistently");
    require(constantFit.reason == zeroFit.reason,
            "nonzero constant response has same typed decline");

    RegressionProblem mae(univariateRows(), {31, 6, 2.0}, RegressionLoss::MeanAbsoluteError);
    require(fitQuadraticPolynomial(mae, grammar).reason ==
                QuadraticPolynomialFitReason::UnsupportedObjective,
            "non-MSE objective is a typed decline");
    DerivedProblem derived(univariateRows());
    require(fitQuadraticPolynomial(derived, grammar).reason ==
                QuadraticPolynomialFitReason::UnsupportedObjective,
            "custom RegressionProblem subclass is not silently treated as native MSE");

    QuadraticPolynomialFitConfig invalid;
    invalid.minimumPivotRatio = -0.1;
    require(fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, invalid).reason ==
                QuadraticPolynomialFitReason::InvalidSettings,
            "invalid lower pivot-ratio setting is rejected");

    auto missingMultiply = grammar;
    missingMultiply.operators = {ExpressionKind::Add};
    require(fitQuadraticPolynomial(RegressionProblem(univariateRows()), missingMultiply).reason ==
                QuadraticPolynomialFitReason::GrammarOrExpressionLimit,
            "missing arithmetic grammar operator is a typed decline");

    RegressionProblem smallNodes(univariateRows(), {2, 2, 2.0});
    require(fitQuadraticPolynomial(smallNodes, grammar).reason ==
                QuadraticPolynomialFitReason::GrammarOrExpressionLimit,
            "insufficient expression nodes are a typed decline");
    RegressionProblem shallow(univariateRows(), {31, 2, 2.0});
    require(fitQuadraticPolynomial(shallow, grammar).reason ==
                QuadraticPolynomialFitReason::GrammarOrExpressionLimit,
            "insufficient expression depth is a typed decline");

    auto noisyRows = univariateRows();
    noisyRows[noisyRows.size() / 2].target += 0.01;
    QuadraticPolynomialFitConfig exactOnly;
    exactOnly.maximumNormalizedTrainingSse = 0.0;
    require(fitQuadraticPolynomial(RegressionProblem(noisyRows), grammar, exactOnly).reason ==
                QuadraticPolynomialFitReason::ResidualRejected,
            "residual gate has a typed decline after stable refit");

    std::vector<RegressionRow> overBound;
    for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0})
        overBound.push_back({{x}, 3.0 * x * x + 0.2 * x});
    require(fitQuadraticPolynomial(RegressionProblem(overBound, {31, 6, 2.0}), grammar).reason ==
                QuadraticPolynomialFitReason::CoefficientLimit,
            "coefficient bound is reported separately");
}

void testNormalizedResidualScale() {
    const auto grammar = arithmeticGrammar();
    for (double scale : {1.0, std::ldexp(1.0, -600)}) {
        std::vector<RegressionRow> cubic, linear;
        for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0}) {
            cubic.push_back({{x}, scale * (x * x * x / 8.0)});
            linear.push_back({{x}, scale * (x / 4.0)});
        }
        // The least-squares line has slope 17/40 times scale. The SSE
        // ratio is 36/325 even when every binary64 squared error is zero.
        const RegressionProblem problem(cubic);
        const auto rejected = fitQuadraticPolynomial(problem, grammar);
        require(rejected.reason == QuadraticPolynomialFitReason::ResidualRejected &&
                    !rejected.expression,
                "scaling a cubic must not bypass the residual gate");
        require(std::abs(rejected.normalizedTrainingSse - 36.0 / 325.0) < 1e-14,
                "the residual ratio is independent of the response scale");
        QuadraticPolynomialFitConfig config;
        config.maximumNormalizedTrainingSse = 0.12;
        config.maximumWorkUnits = rejected.estimatedWorkUnits;
        const auto accepted = fitQuadraticPolynomial(problem, grammar, config);
        require(accepted.succeeded() && accepted.scoringRows == cubic.size() &&
                    accepted.workUnits <= config.maximumWorkUnits &&
                    accepted.normalizedTrainingSse == rejected.normalizedTrainingSse,
                "a relaxed gate admits the same measured residual within its budget");
        --config.maximumWorkUnits;
        const auto limited = fitQuadraticPolynomial(problem, grammar, config);
        require(limited.reason == QuadraticPolynomialFitReason::ResourceLimit &&
                    limited.workUnits == 0,
                "the full scoring bound is required before fitting");
        require(fitQuadraticPolynomial(RegressionProblem(linear), grammar).succeeded(),
                "a small response alone must not reject an accurate fit");
    }

    // A nonzero residual can be too small even for the reported double ratio.
    auto almostLinear = univariateRows(0.0, 1.0, 0.0);
    almostLinear[almostLinear.size() / 2].target = 1e-200;
    QuadraticPolynomialFitConfig exactOnly;
    exactOnly.maximumNormalizedTrainingSse = 0.0;
    const auto exact = fitQuadraticPolynomial(RegressionProblem(almostLinear), grammar, exactOnly);
    require(exact.reason == QuadraticPolynomialFitReason::ResidualRejected,
            "a zero threshold requires exact training predictions");
}

void testRankAndResources() {
    const auto grammar = arithmeticGrammar();
    std::vector<RegressionRow> rankDeficient;
    for (int i = 0; i < 10; ++i) {
        const double x = static_cast<double>(i % 2);
        rankDeficient.push_back({{x}, x + x * x});
    }
    require(fitQuadraticPolynomial(RegressionProblem(rankDeficient), grammar).reason ==
                QuadraticPolynomialFitReason::RankDeficient,
            "rank-deficient features are declined");

    QuadraticPolynomialFitConfig ill;
    ill.minimumPivotRatio = 0.99;
    require(fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, ill).reason ==
                QuadraticPolynomialFitReason::IllConditioned,
            "caller-selected minimum pivot ratio is enforced");

    QuadraticPolynomialFitConfig tinyMemory;
    tinyMemory.maximumWorkspaceBytes = 1;
    require(
        fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, tinyMemory).reason ==
            QuadraticPolynomialFitReason::ResourceLimit,
        "workspace preflight declines before fitting");
    QuadraticPolynomialFitConfig tinyWork;
    tinyWork.maximumWorkUnits = 1;
    const auto workDecline =
        fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, tinyWork);
    require(workDecline.reason == QuadraticPolynomialFitReason::ResourceLimit &&
                workDecline.workUnits == 0 && workDecline.estimatedWorkUnits > 1,
            "work preflight declines without doing uncharged work");
    QuadraticPolynomialFitConfig tooManyRows;
    tooManyRows.maximumRows = 4;
    require(
        fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, tooManyRows).reason ==
            QuadraticPolynomialFitReason::FeatureLimit,
        "user row ceiling can lower the hard limit");
    QuadraticPolynomialFitConfig tooFewDimensions;
    tooFewDimensions.maximumDimensions = 0;
    require(fitQuadraticPolynomial(RegressionProblem(univariateRows()), grammar, tooFewDimensions)
                    .reason == QuadraticPolynomialFitReason::InvalidSettings,
            "zero dimensional resource setting is invalid");

    std::vector<RegressionRow> overflowing;
    for (double x : {1e200, 1.1e200, 1.2e200, 1.3e200, 1.4e200, 1.5e200})
        overflowing.push_back({{x}, x});
    const auto overflow = fitQuadraticPolynomial(RegressionProblem(overflowing), grammar);
    require(overflow.reason == QuadraticPolynomialFitReason::NumericalFailure &&
                overflow.workUnits > overflowing.size(),
            "nonfinite feature arithmetic preserves its charged work");
}

void testConcurrentCalls() {
    RegressionProblem problem(univariateRows());
    const auto grammar = arithmeticGrammar();
    std::atomic<bool> ok{true};
    std::barrier start(6);
    std::vector<std::thread> threads;
    for (int i = 0; i < 6; ++i) {
        threads.emplace_back([&] {
            start.arrive_and_wait();
            const auto result = fitQuadraticPolynomial(problem, grammar);
            if (!result.succeeded() || result.expression->toString().empty())
                ok.store(false, std::memory_order_relaxed);
        });
    }
    for (auto& thread : threads)
        thread.join();
    require(ok.load(std::memory_order_relaxed),
            "concurrent calls use independent scratch and agree");
}
} // namespace

int main() {
    try {
        testSuccessAndDeterminism();
        testTypedDeclines();
        testNormalizedResidualScale();
        testRankAndResources();
        testConcurrentCalls();
        std::cout << "quadratic polynomial contracts passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
