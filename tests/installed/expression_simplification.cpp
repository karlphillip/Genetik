#include <ExpressionSimplification.hpp>
#include <array>

std::string_view expression_simplification_peer_reason(ExpressionSimplificationReason);

bool expression_simplification_check() {
    const auto source = Expression::binary(ExpressionKind::Add,
        Expression::constant(2.0, 1), Expression::constant(3.0, 1));
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add};
    grammar.constants = {2.0, 3.0};
    const auto result = simplifyExpression(source, grammar);
    return result.succeeded() && result.expression->nodeCount() == 1 &&
           result.expression->evaluate(std::array{0.0}).value() == 5.0 &&
           expression_simplification_peer_reason(result.reason) == "simplified";
}
