#include "quadratic_polynomial_api.hpp"
#include <RationalFunctionRegression.hpp>

#include <cmath>
#include <iostream>

int main() {
    std::vector<RegressionRow> rows;
    std::vector<RationalObservation> scalar;
    for (int i = -10; i <= 10; ++i) {
        const double x = i / 10.0;
        const double y = 0.25 + 0.5 * x - 0.75 * x * x;
        rows.push_back({{x}, y}); scalar.push_back({x, y});
    }
    const auto p = RegressionProblem::create(rows, {31, 6, 2});
    ExpressionGrammar g; g.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    g.constants = {-1, 0, 1};
    genetik_quadratic_audit::Config qc; qc.allowOneSharedFactor = false;
    const auto direct = genetik_quadratic_audit::fitQuadraticPolynomial(*p, g, qc);
    RationalConfig rc; rc.maximumNumeratorDegree = 2; rc.maximumDenominatorDegree = 0;
    rc.expressionLimits = {31, 6, 2}; rc.maximumAbsoluteCoefficient = 2;
    const auto rational = fitRationalFunction(scalar, rc);
    if (!direct.expression || rational.status != RationalStatus::Success || !rational.selected) return 1;
    const auto& model = rational.models[*rational.selected];
    double maxDifference = 0;
    for (const auto& row : rows) {
        const auto a = direct.expression->evaluate(row.inputs);
        const auto b = model.predict(row.inputs[0]);
        if (!a.valid() || !b) return 2;
        maxDifference = std::max(maxDifference, std::abs(a.value() - *b));
    }
    if (maxDifference > 1e-10) return 3;
    std::cout << "univariate control direct_nodes=" << direct.nodes << " rational_nodes="
              << model.expression.nodeCount() << " max_prediction_difference=" << maxDifference << '\n'
              << "RationalFunctionRegression is univariate; it is not a two-variable comparator.\n";
}
