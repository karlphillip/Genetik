#include <ExpressionSimplification.hpp>

std::string_view expression_simplification_peer_reason(ExpressionSimplificationReason reason) {
    return expressionSimplificationReasonName(reason);
}
