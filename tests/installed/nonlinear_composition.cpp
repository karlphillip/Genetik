#include "NonlinearCompositionRegression.hpp"
#include <cmath>
#include <memory>
#include <string_view>
#include <vector>
const char* nonlinear_composition_peer_reason(NonlinearCompositionFitReason reason);
bool nonlinear_composition_check() {
    std::vector<RegressionRow> rows;
    for (int i = 0; i < 128; ++i) {
        const double x = ((i * 17) % 137 - 68) / 80.0;
        const double y = ((i * 29) % 139 - 69) / 80.0;
        const double z = ((i * 37) % 149 - 74) / 80.0;
        rows.push_back({{x, y, z}, .75 * std::sin(.625 * x + .625 * y) + .375});
    }
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Sin,
                         ExpressionKind::Cos, ExpressionKind::Exp};
    const auto fit = fitNonlinearComposition(RegressionProblem::create(rows, {31, 8, 2}), grammar);
    return fit.succeeded() && fit.trainingMse && *fit.trainingMse == 0.0 &&
           std::string_view(nonlinear_composition_peer_reason(fit.reason)) == "accepted" &&
           fit.work.fitLossAttempts <= NonlinearCompositionFitConfig::maximumCombinedLossAttempts;
}
