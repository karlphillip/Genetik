#include <QuadraticPolynomialRegression.hpp>

#include <vector>

std::string quadraticPeerResult() {
    std::vector<RegressionRow> rows;
    for (double x : {-2.0, -1.0, 0.0, 1.0, 2.0, 3.0})
        rows.push_back({{x}, 0.75 + 0.5 * x + 0.625 * x * x});
    RegressionProblem problem(rows);
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    const auto result = fitQuadraticPolynomial(problem, grammar);
    return result.succeeded() ? result.expression->toString()
                              : quadraticPolynomialFitReasonName(result.reason);
}
