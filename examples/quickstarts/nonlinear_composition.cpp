#include "NonlinearCompositionRegression.hpp"

#include <cmath>
#include <iomanip>
#include <iostream>
#include <memory>
#include <vector>

int main() {
    std::vector<RegressionRow> rows;
    rows.reserve(NonlinearCompositionFitConfig::requiredTrainingRows);
    for (int i = 0; i < 128; ++i) {
        const double x = ((i * 17) % 137 - 68) / 80.0;
        const double y = ((i * 29) % 139 - 69) / 80.0;
        const double z = ((i * 37) % 149 - 74) / 80.0;
        const double target = 0.75 * std::sin(0.625 * x + 0.625 * y) + 0.375;
        rows.push_back({{x, y, z}, target});
    }

    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Exp,
                         ExpressionKind::Log, ExpressionKind::Sqrt};
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    const auto result = fitNonlinearComposition(problem, grammar);
    if (!result.succeeded()) {
        std::cerr << "composition fit declined: " << nonlinearCompositionFitReasonName(result.reason)
                  << '\n';
        return 1;
    }

    std::cout << std::setprecision(17) << result.expression->toString() << '\n'
              << "training_mse=" << *result.trainingMse
              << " relative_residual=" << *result.relativeResidual
              << " fitting_attempts=" << result.work.fitLossAttempts
              << " reconstruction_units=" << result.work.reconstructionUnits << '\n';
    return 0;
}
