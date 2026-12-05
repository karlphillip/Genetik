#include <SymbolicRegression.hpp>

#include <array>
#include <cmath>
#include <stdexcept>
#include <vector>

namespace {
void check(bool value, const char* message) {
    if (!value)
        throw std::runtime_error(message);
}
using K = ExpressionKind;

std::vector<RegressionRow> lineRows(bool includeZero = false) {
    std::vector<RegressionRow> rows;
    for (int i = -8; i <= 8; ++i) {
        if (!includeZero && i == 0)
            continue;
        const double x = static_cast<double>(i) / 8.0;
        rows.push_back({{x}, 1.0 + 2.0 * x});
    }
    return rows;
}

ConstantFitConfig scalarFit() {
    ConstantFitConfig fit;
    fit.lower = -8;
    fit.upper = 8;
    fit.initialStep = 1;
    fit.minimumStep = 1e-10;
    fit.maxLossAttempts = 512;
    fit.maxSweeps = 128;
    fit.maxProposals = 4096;
    fit.lossThreshold = 1e-24;
    fit.method = ConstantFitMethod::LevenbergMarquardt;
    fit.levenbergMarquardt.maxIterations = 64;
    fit.levenbergMarquardt.maxObjectiveEvaluations = 64;
    fit.levenbergMarquardt.maxJacobianEvaluations = 64;
    fit.levenbergMarquardt.maxMathematicalOperations = 1'000'000;
    return fit;
}

void suppliedParentAndTermMechanisms() {
    constexpr ExpressionLimits limits{63, 12, 8, 4096};
    const auto x = Expression::variable(0, 1, limits);
    const auto parent = Expression::constant(1, 1, limits);
    const auto problem = RegressionProblem::create(lineRows(), limits);
    TrainingObjective objective(problem, 4096);
    const auto proposal = fitResidualAdditiveTerm(parent, x, objective, scalarFit());
    check(proposal.fit.loss.state() == FitnessState::Valid && proposal.fit.improved,
          "missing linear term receives a useful residual fit");
    check(proposal.fit.expression.toString().find("(1.0 + (x0 * ") == 0,
          "complete proposal preserves its parent as the additive left operand");
    for (const auto& row : problem->trainingRows())
        check(std::abs(proposal.fit.expression.evaluate(row.inputs).value() - row.target) < 1e-8,
              "residual-fit predictions recover the supplied missing term");

    const auto exactRows = std::vector<RegressionRow>{{{-1}, 1}, {{0}, 1}, {{1}, 1}};
    const auto exactProblem = RegressionProblem::create(exactRows, limits);
    TrainingObjective exactObjective(exactProblem, 4096);
    const auto exact = fitResidualAdditiveTerm(parent, x, exactObjective, scalarFit());
    check(exact.fit.loss.state() == FitnessState::Valid && !exact.fit.improved &&
              exact.fit.loss.score() == 0,
          "an already exact parent is not improved by a residual term");

    const auto zero = Expression::constant(0, 1, limits);
    TrainingObjective uninformativeObjective(problem, 4096);
    const auto uninformative = fitResidualAdditiveTerm(parent, zero, uninformativeObjective,
                                                       scalarFit());
    check(uninformative.fit.loss.state() == FitnessState::Valid &&
              !uninformative.fit.improved && uninformative.fit.loss.score() > 0,
          "an uninformative zero correction does not claim an improvement");

    const auto reciprocal = Expression::binary(K::Divide,
        Expression::constant(1, 1, limits), x);
    const auto holeProblem = RegressionProblem::create(lineRows(true), limits);
    TrainingObjective holeObjective(holeProblem, 4096);
    const auto hole = fitResidualAdditiveTerm(parent, reciprocal, holeObjective, scalarFit());
    check(hole.fit.stop == ConstantFitStop::InvalidStart &&
              hole.fit.loss.state() == FitnessState::Invalid,
          "a source divisor hole is rejected by ordinary checked fitting");
}

void optInSearchPath() {
    constexpr ExpressionLimits limits{63, 12, 8, 4096};
    const auto problem = RegressionProblem::create(lineRows(), limits);
    SymbolicRegressionConfig config;
    config.population = 8;
    config.elites = 1;
    config.maxEvaluations = 128;
    config.maxTrainingLossAttempts = 1024;
    config.maxGenerationAttempts = 8;
    config.grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Divide};
    config.grammar.constants = {-2, -1, 0, 1, 2};
    ResidualAdditiveProposalConfig residual;
    residual.probability = 1;
    residual.fitting = scalarFit();
    config.residualAdditiveProposal = residual;
    RandomContext random(77421);
    const auto result = symbolicRegression(problem, config, random);
    check(result.best.has_value(), "opt-in public search returns an incumbent");
    check(result.trainingWork.lossAttempts <= config.maxTrainingLossAttempts,
          "residual fitting shares the ordinary training-loss allowance");
    check(result.residualProposalWork.attempts > 0 &&
              result.residualProposalWork.fittingLossAttempts > 0,
          "opt-in search exposes residual fit work");

    const auto baseConfig = [&] {
        auto value = config;
        value.residualAdditiveProposal.reset();
        return value;
    }();
    RandomContext disabledRandom(77421);
    const auto disabled = symbolicRegression(problem, baseConfig, disabledRandom);
    check(disabled.rawInitialExpressions == result.rawInitialExpressions &&
              disabled.candidateEvaluations > 0,
          "same seed preserves ordinary initialization when residual proposals are disabled");
}
} // namespace

int main() {
    suppliedParentAndTermMechanisms();
    optInSearchPath();
}
