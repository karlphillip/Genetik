#include <ExpressionSimplification.hpp>

std::string_view simplification_peer_reason(ExpressionSimplificationReason reason) {
    return expressionSimplificationReasonName(reason);
}
