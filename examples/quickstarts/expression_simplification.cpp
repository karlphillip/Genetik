#include <ExpressionSimplification.hpp>

#include <array>
#include <iostream>

int main() {
    const auto x = Expression::variable(0);
    const auto exactSubtree = Expression::binary(ExpressionKind::Add,
        Expression::constant(1.0, 1), Expression::constant(2.0, 1));
    const auto roundedSubtree = Expression::binary(ExpressionKind::Add,
        Expression::constant(0.1, 1), Expression::constant(0.2, 1));
    const auto scaled = Expression::binary(ExpressionKind::Multiply, exactSubtree, x);
    const auto source = Expression::binary(ExpressionKind::Add, scaled, roundedSubtree);

    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    grammar.constants = {0.0, 0.1, 0.2, 1.0, 2.0};

    // The default policy folds only operations proven exact on stored literals.
    const auto conservative = simplifyExpression(source, grammar);
    if (!conservative.succeeded())
        return 1;

    ExpressionSimplificationConfig numericalConfig;
    numericalConfig.policy = ExpressionSimplificationPolicy::checkedBinary64;
    const auto numerical = simplifyExpression(source, grammar, numericalConfig);
    if (!numerical.succeeded())
        return 2;

    std::cout << "source:       " << source.toString() << '\n'
              << "exact:        " << conservative.expression->toString() << '\n'
              << "checked:      " << numerical.expression->toString() << '\n'
              << "exact nodes:  " << conservative.work.outputNodes << '\n'
              << "checked nodes:" << numerical.work.outputNodes << '\n';
    for (double value : {-1.0, 0.0, 1.0}) {
        const auto result = numerical.expression->evaluate(std::array{value});
        if (!result.valid())
            return 3;
        std::cout << "f(" << value << ") = " << result.value() << '\n';
    }
    return 0;
}
