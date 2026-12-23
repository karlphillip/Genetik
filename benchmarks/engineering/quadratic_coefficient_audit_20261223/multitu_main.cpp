#include "quadratic_polynomial_api.hpp"

#include <iostream>

genetik_quadratic_audit::Result quadraticFromSecondTranslationUnit(const RegressionProblem&,
                                                                   const ExpressionGrammar&);

int main() {
    std::vector<RegressionRow> rows;
    for (int i = -10; i <= 10; ++i) {
        const double x = i / 10.0;
        rows.push_back({{x}, .25 + .5 * x - .75 * x * x});
    }
    const auto p = RegressionProblem::create(rows, {31, 6, 2});
    ExpressionGrammar g; g.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    g.constants = {-1, 0, 1};
    const auto one = genetik_quadratic_audit::fitQuadraticPolynomial(*p, g);
    const auto two = quadraticFromSecondTranslationUnit(*p, g);
    if (!one.expression || !two.expression || !one.expression->sameRepresentation(*two.expression)) return 1;
    std::cout << "multi-translation-unit API contract passed\n";
}
