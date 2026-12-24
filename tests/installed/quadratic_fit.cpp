#include <QuadraticPolynomialRegression.hpp>

#include <cmath>
#include <vector>

bool quadratic_fit_check() {
    std::vector<RegressionRow> rows;
    for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0, 3.0})
        rows.push_back({{x}, 0.75 + 0.5 * x + 0.625 * x * x});
    const auto problem = RegressionProblem::create(rows);
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    const auto fit = fitQuadraticPolynomial(*problem, grammar);
    if (!fit.succeeded())
        return false;
    const auto score = problem->measure(*fit.expression).loss;
    return score.state() == FitnessState::Valid && score.score() < 1e-22 &&
           fit.nodes == fit.expression->nodeCount();
}
