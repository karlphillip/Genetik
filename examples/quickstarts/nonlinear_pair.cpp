#include <NonlinearPairRegression.hpp>

#include <cmath>
#include <iomanip>
#include <iostream>
#include <vector>

int main() {
    std::vector<RegressionRow> rows;
    rows.reserve(128);
    for (int i = 0; i < 128; ++i) {
        const double x = ((i % 16) - 7.5) / 10.0;
        const double y = ((i / 16) - 3.5) / 5.0;
        const double z = ((i * 43) % 127 - 63) / 88.0;
        rows.push_back({{x, y, z}, 0.625 * std::cos(0.5 * (x * y)) + 0.75 * std::sin(0.5 * z)});
    }

    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    ExpressionGrammar outputOperators;
    outputOperators.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                 ExpressionKind::Multiply, ExpressionKind::Sin,
                                 ExpressionKind::Cos, ExpressionKind::Exp,
                                 ExpressionKind::Log, ExpressionKind::Sqrt};

    const auto result = fitNonlinearPair(problem, outputOperators);
    if (!result.succeeded()) {
        std::cerr << "nonlinear pair fit declined: " << nonlinearPairFitReasonName(result.reason) << '\n';
        return 2;
    }

    std::cout << std::setprecision(17) << result.expression->toString() << '\n'
              << "training_mse=" << *result.trainingMse
              << " relative_residual=" << *result.relativeResidual
              << " pair_visits=" << result.work.pairVisits
              << " fit_loss_attempts=" << result.work.fitLossAttempts << '\n';
}
