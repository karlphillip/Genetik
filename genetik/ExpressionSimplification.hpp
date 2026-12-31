#pragma once

// Deterministic, explicitly invoked postprocessing for immutable scalar trees.
// It never changes symbolicRegression() or consumes random state.
#include "ExpressionVariation.hpp"

#include <algorithm>
#include <bit>
#include <cfenv>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

enum class ExpressionSimplificationPolicy {
    exactArithmetic,
    checkedBinary64
};

enum class ExpressionSimplificationReason {
    simplified,
    unchanged,
    invalidConfig,
    invalidGrammar,
    unsupportedOperator,
    resourceLimit,
    unsupportedFloatingPointEnvironment
};

inline constexpr std::string_view
expressionSimplificationReasonName(ExpressionSimplificationReason reason) noexcept {
    switch (reason) {
    case ExpressionSimplificationReason::simplified: return "simplified";
    case ExpressionSimplificationReason::unchanged: return "unchanged";
    case ExpressionSimplificationReason::invalidConfig: return "invalid_config";
    case ExpressionSimplificationReason::invalidGrammar: return "invalid_grammar";
    case ExpressionSimplificationReason::unsupportedOperator: return "unsupported_operator";
    case ExpressionSimplificationReason::resourceLimit: return "resource_limit";
    case ExpressionSimplificationReason::unsupportedFloatingPointEnvironment:
        return "unsupported_floating_point_environment";
    }
    return "unknown";
}

struct ExpressionSimplificationConfig {
    static constexpr std::size_t defaultMaxNodes = 100'000;
    static constexpr std::size_t defaultMaxWorkUnits = 1'000'000;
    static constexpr std::size_t defaultMaxEstimatedWorkspaceBytes = 64 * 1024 * 1024;

    // Conservative exact arithmetic is the default. checkedBinary64 explicitly
    // opts into host-binary64 numerical folding, including transcendental calls.
    ExpressionSimplificationPolicy policy = ExpressionSimplificationPolicy::exactArithmetic;
    std::size_t maxNodes = defaultMaxNodes;
    std::size_t maxWorkUnits = defaultMaxWorkUnits;
    std::size_t maxEstimatedWorkspaceBytes = defaultMaxEstimatedWorkspaceBytes;
    // Bounds apply only to newly materialized constants, in addition to the
    // expression's maxAbsConstant. Existing literals are left untouched.
    double minimumFoldedConstant = -std::numeric_limits<double>::max();
    double maximumFoldedConstant = std::numeric_limits<double>::max();
};

struct ExpressionSimplificationWork {
    std::size_t inputNodes{};
    std::size_t outputNodes{};
    std::size_t visitedInputNodes{};
    std::size_t foldedOperations{};
    // Under exactArithmetic only, counts constant-only arithmetic operations
    // whose exact real result is not exactly representable by the evaluated
    // binary64 result. Other policies do not perform this classification and
    // leave the counter at zero.
    std::size_t inexactArithmeticOperations{};
    std::size_t invalidConstantOperations{};
    // Counts successful folded operation results outside the permitted
    // materialized-literal bounds, including intermediate values later
    // consumed by a valid parent operation. This is not limited to literals
    // present in the returned expression.
    std::size_t foldedConstantsOutsideBounds{};
    // Conservative model for simultaneous algorithm-owned vector payloads.
    // This is an admission estimate, not a hard allocator/RSS limit.
    std::size_t estimatedPeakWorkspaceBytes{};
    // Conservative units reserved by preflight: one per input node, one per
    // possible output-validation node, plus input arithmetic cost. Zero means
    // the operation refused before reserving work.
    std::size_t reservedWorkUnits{};
};

struct ExpressionSimplificationResult {
    ExpressionSimplificationReason reason = ExpressionSimplificationReason::resourceLimit;
    ExpressionSimplificationWork work;
    std::optional<Expression> expression;
    // For each output postfix node, the source postfix node that produced it.
    // A folded constant maps to the source operator at the root of its subtree.
    std::vector<std::size_t> sourceNodeIndices;

    bool succeeded() const noexcept {
        return (reason == ExpressionSimplificationReason::simplified ||
                reason == ExpressionSimplificationReason::unchanged) && expression.has_value();
    }
};

namespace genetik_expression_simplification_detail {
using Kind = ExpressionKind;
using Policy = ExpressionSimplificationPolicy;
using Reason = ExpressionSimplificationReason;
using Work = ExpressionSimplificationWork;
struct StackFrame {
    std::size_t firstOutput{};
    std::optional<double> constantValue;
};

inline bool addWouldOverflow(std::size_t a, std::size_t b) noexcept {
    return b > std::numeric_limits<std::size_t>::max() - a;
}
inline bool multiplyWouldOverflow(std::size_t a, std::size_t b) noexcept {
    return a != 0 && b > std::numeric_limits<std::size_t>::max() / a;
}

inline std::optional<std::size_t> workspaceEstimate(std::size_t nodes) noexcept {
    // The peak is either source+candidate+stack+source-map during the walk, or
    // candidate+owned Expression+subtree table+validator stack+source-map at
    // construction. Three node arrays and the extra scalar/index allowance
    // conservatively cover both, including vector element capacities.
    constexpr std::size_t perNode = 3 * sizeof(ExpressionNode) + 8 * sizeof(std::size_t) +
                                    4 * sizeof(double);
    if (multiplyWouldOverflow(nodes, perNode) ||
        addWouldOverflow(nodes * perNode, 512))
        return {};
    return nodes * perNode + 512;
}

inline bool supportedBuiltIn(Kind kind) noexcept {
    return kind != Kind::Variable && kind != Kind::Constant && !isCustomScalarOperator(kind) &&
           static_cast<std::size_t>(kind) < scalarOperators.size();
}

struct ExactFactor {
    std::uint64_t odd{};
    int exponent{};
};

// Every finite nonzero binary64 magnitude is odd * 2^exponent.
inline ExactFactor factor(double value) noexcept {
    const auto bits = std::bit_cast<std::uint64_t>(value);
    const int biasedExponent = static_cast<int>((bits >> 52) & 0x7ffu);
    auto significand = bits & ((std::uint64_t{1} << 52) - 1);
    if (biasedExponent != 0)
        significand |= std::uint64_t{1} << 52;
    const int trailing = static_cast<int>(std::countr_zero(significand));
    return {significand >> trailing, std::max(1, biasedExponent) - 1075 + trailing};
}

inline bool exactProduct(double left, double right, double rounded) noexcept {
    if (left == 0.0 || right == 0.0)
        return rounded == 0.0;
    if (rounded == 0.0 ||
        ((std::signbit(left) != std::signbit(right)) != std::signbit(rounded)))
        return false;
    const auto a = factor(left);
    const auto b = factor(right);
    const auto result = factor(rounded);
    return a.exponent + b.exponent == result.exponent && result.odd % a.odd == 0 &&
           result.odd / a.odd == b.odd;
}

inline bool exactArithmetic(Kind kind, double left, double right, double rounded) noexcept {
    if (kind == Kind::Multiply)
        return exactProduct(left, right, rounded);
    if (kind == Kind::Divide)
        return right != 0.0 && exactProduct(rounded, right, left);
    if (kind != Kind::Add && kind != Kind::Subtract)
        return false;
    if (kind == Kind::Subtract)
        right = -right;
    if (std::abs(left) < std::abs(right))
        std::swap(left, right);
    // FastTwoSum's residual is zero exactly when this rounded operation had no
    // discarded finite component. The checked evaluator already produced the
    // same binary64 result with a store at the node boundary.
    volatile double recovered = rounded - left;
    return recovered == right;
}

inline bool withinFoldBounds(double value, double lower, double upper,
                             double expressionLimit) noexcept {
    return std::isfinite(value) && value >= lower && value <= upper &&
           std::abs(value) <= expressionLimit;
}

} // namespace genetik_expression_simplification_detail

[[nodiscard]] inline ExpressionSimplificationResult
simplifyExpression(const Expression& input, const ExpressionGrammar& grammar,
                   ExpressionSimplificationConfig config = {}) {
    using namespace genetik_expression_simplification_detail;
    ExpressionSimplificationResult result;
    const auto inputNodes = input.nodeCount();
    result.work.inputNodes = inputNodes;

    if (!std::isfinite(config.minimumFoldedConstant) ||
        !std::isfinite(config.maximumFoldedConstant) ||
        config.minimumFoldedConstant > config.maximumFoldedConstant ||
        (config.policy != Policy::exactArithmetic && config.policy != Policy::checkedBinary64)) {
        result.reason = Reason::invalidConfig;
        return result;
    }
    const auto estimate = workspaceEstimate(inputNodes);
    if (!estimate) {
        result.reason = Reason::resourceLimit;
        return result;
    }
    result.work.estimatedPeakWorkspaceBytes = *estimate;
    const auto expressionLimits = input.limits();
    if (inputNodes > config.maxNodes || *estimate > config.maxEstimatedWorkspaceBytes ||
        inputNodes > (std::numeric_limits<std::size_t>::max() - input.arithmeticCost()) / 2 ||
        inputNodes * 2 + input.arithmeticCost() > config.maxWorkUnits) {
        result.reason = Reason::resourceLimit;
        return result;
    }
    result.work.reservedWorkUnits = inputNodes * 2 + input.arithmeticCost();
    if (std::fegetround() != FE_TONEAREST ||
        std::numeric_limits<double>::has_denorm != std::denorm_present) {
        result.reason = Reason::unsupportedFloatingPointEnvironment;
        return result;
    }
    volatile double denormal = std::numeric_limits<double>::denorm_min();
    volatile double one = 1.0;
    volatile double preservedDenormal = denormal * one;
    if (std::bit_cast<std::uint64_t>(static_cast<double>(preservedDenormal)) !=
        std::bit_cast<std::uint64_t>(std::numeric_limits<double>::denorm_min())) {
        result.reason = Reason::unsupportedFloatingPointEnvironment;
        return result;
    }

    try {
        genetik_detail::validateExpressionGrammar(input.variableCount(), expressionLimits, grammar);
    } catch (const std::invalid_argument&) {
        result.reason = Reason::invalidGrammar;
        return result;
    }

    const double lower = std::max(config.minimumFoldedConstant, -expressionLimits.maxAbsConstant);
    const double upper = std::min(config.maximumFoldedConstant, expressionLimits.maxAbsConstant);
    const auto sourceNodes = input.nodes();
    std::vector<ExpressionNode> output;
    std::vector<std::size_t> sourceIndices;
    std::vector<genetik_expression_simplification_detail::StackFrame> stack;
    output.reserve(inputNodes);
    sourceIndices.reserve(inputNodes);
    stack.reserve(inputNodes);

    for (std::size_t i = 0; i < sourceNodes.size(); ++i) {
        ++result.work.visitedInputNodes;
        const auto& node = sourceNodes[i];
        const auto kind = node.kind();
        if (kind == Kind::Constant || kind == Kind::Variable) {
            const auto firstOutput = output.size();
            if (kind == Kind::Constant)
                stack.push_back({firstOutput, node.constantValue()});
            else
                stack.push_back({firstOutput, {}});
            output.push_back(node);
            sourceIndices.push_back(i);
            continue;
        }
        if (!supportedBuiltIn(kind)) {
            result.reason = Reason::unsupportedOperator;
            return result;
        }
        if (std::find(grammar.operators.begin(), grammar.operators.end(), kind) ==
            grammar.operators.end()) {
            result.reason = Reason::invalidGrammar;
            return result;
        }
        if (expressionPowerMetadata(kind)) {
            const auto& allowed = kind == Kind::Powi ? grammar.exponents : grammar.negativeExponents;
            if (std::find(allowed.begin(), allowed.end(), node.exponent()) == allowed.end()) {
                result.reason = Reason::invalidGrammar;
                return result;
            }
        }
        const auto arity = expressionArity(kind);
        if (stack.size() < arity)
            throw std::logic_error("validated expression has insufficient simplification operands");
        const auto first = stack.size() - arity;
        const auto firstOutput = stack[first].firstOutput;
        bool constantChildren = true;
        for (std::size_t child = first; child < stack.size(); ++child)
            constantChildren = constantChildren && stack[child].constantValue.has_value();
        if (kind == Kind::Pow && grammar.powerExponentsAreConstants &&
            (i == 0 || sourceNodes[i - 1].kind() != Kind::Constant)) {
            result.reason = Reason::invalidGrammar;
            return result;
        }
        std::optional<double> value;
        const bool exactArithmeticKind = kind == Kind::Add || kind == Kind::Subtract ||
                                         kind == Kind::Multiply || kind == Kind::Divide;
        if (constantChildren &&
            (config.policy == Policy::checkedBinary64 || exactArithmeticKind)) {
            const auto cost = expressionOperationCost(kind,
                expressionPowerMetadata(kind) ? node.exponent() : 0);
            (void)cost; // Included in the preflight reservation above.
            std::optional<double> evaluated;
            if (kind == Kind::Powi || kind == Kind::NegativePowi) {
                evaluated = genetik_detail::scalarUnary(kind, *stack[first].constantValue,
                                                         node.exponent(), [] {});
            } else if (arity == 1) {
                evaluated = genetik_detail::scalarUnary(kind, *stack[first].constantValue, 0, [] {});
            } else if (arity == 2) {
                evaluated = genetik_detail::scalarBinary(kind, *stack[first].constantValue,
                                                          *stack[first + 1].constantValue, [] {});
            } else {
                evaluated = genetik_detail::scalarTernary(kind, *stack[first].constantValue,
                                                           *stack[first + 1].constantValue,
                                                           *stack[first + 2].constantValue, [] {});
            }
            if (!evaluated) {
                ++result.work.invalidConstantOperations;
            } else if (config.policy == Policy::exactArithmetic) {
                if (!exactArithmetic(kind, *stack[first].constantValue,
                                     *stack[first + 1].constantValue, *evaluated)) {
                    ++result.work.inexactArithmeticOperations;
                } else {
                    value = evaluated;
                }
            } else {
                value = evaluated;
            }
            if (value && !withinFoldBounds(*value, lower, upper, expressionLimits.maxAbsConstant))
                ++result.work.foldedConstantsOutsideBounds;
        }
        stack.resize(first);
        const bool eligible = value && withinFoldBounds(*value, lower, upper,
                                                        expressionLimits.maxAbsConstant);
        if (eligible) {
            output.erase(output.begin() + static_cast<std::ptrdiff_t>(firstOutput), output.end());
            sourceIndices.resize(firstOutput);
            output.push_back(ExpressionNode::constant(*value));
            sourceIndices.push_back(i);
            ++result.work.foldedOperations;
        } else {
            output.push_back(node);
            sourceIndices.push_back(i);
        }
        stack.push_back({firstOutput, value});
    }

    result.work.outputNodes = output.size();
    if (output.size() > config.maxNodes || output.size() > expressionLimits.maxNodes) {
        result.reason = Reason::resourceLimit;
        return result;
    }
    Expression simplified(output, input.variableCount(), expressionLimits);
    result.sourceNodeIndices = std::move(sourceIndices);
    result.expression.emplace(std::move(simplified));
    result.reason = result.expression->sameRepresentation(input) ? Reason::unchanged : Reason::simplified;
    return result;
}
