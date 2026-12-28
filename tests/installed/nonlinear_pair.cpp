#include <NonlinearPairRegression.hpp>

#include <cmath>
#include <string_view>
#include <vector>

const char* nonlinear_pair_peer_reason(NonlinearPairFitReason reason);

bool nonlinear_pair_check() {
    std::vector<RegressionRow> rows;
    for (int i = 0; i < 128; ++i) {
        const double x = ((i % 16) - 7.5) / 10.0;
        const double y = ((i / 16) - 3.5) / 5.0;
        const double z = ((i * 43) % 127 - 63) / 88.0;
        rows.push_back({{x, y, z}, 0.625 * std::cos(0.5 * (x * y)) + 0.75 * std::sin(0.5 * z)});
    }
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Exp,
                         ExpressionKind::Log, ExpressionKind::Sqrt};
    const auto fit = fitNonlinearPair(problem, grammar);
    return std::string_view(nonlinear_pair_peer_reason(fit.reason)) == "accepted" &&
           fit.succeeded() && fit.expression && fit.trainingMse &&
           problem->measure(*fit.expression).loss == Fitness::valid(*fit.trainingMse);
}
