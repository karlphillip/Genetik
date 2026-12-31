#include <ExpressionSimplification.hpp>
#include <ExpressionParsing.hpp>

#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <initializer_list>
#include <limits>
#include <stdexcept>
#include <string_view>

std::string_view simplification_peer_reason(ExpressionSimplificationReason);

namespace {
void check(bool condition, const char* message) {
    if (!condition)
        throw std::runtime_error(message);
}
std::uint64_t bits(double value) { return std::bit_cast<std::uint64_t>(value); }
Expression parse(std::string_view text, ExpressionLimits limits = {63, 16, 10}) {
    return parseExpression(text, 1, {}, limits);
}
ExpressionGrammar grammar(std::initializer_list<ExpressionKind> operators) {
    ExpressionGrammar result;
    result.operators = operators;
    result.constants = {-2, -1, 0, 1, 2, 3, 5, 10};
    return result;
}

void policiesAndMeaning() {
    const auto source = parse("(((1.0 + 2.0) * x0) + (0.1 + 0.2))");
    auto rules = grammar({ExpressionKind::Add, ExpressionKind::Multiply});
    const auto original = source;
    const auto exact = simplifyExpression(source, rules);
    check(exact.succeeded() && exact.reason == ExpressionSimplificationReason::simplified,
          "default exact policy should simplify exact region");
    check(exact.expression->nodeCount() == 7, "exact pass should retain inexact 0.1 + 0.2");
    check(source.sameRepresentation(original), "source expression was mutated");
    check(exact.work.foldedOperations == 1, "exact operation accounting");
    check(exact.sourceNodeIndices.size() == exact.expression->nodeCount(), "source map size");
    const auto repeat = simplifyExpression(*exact.expression, rules);
    check(repeat.succeeded() && repeat.expression->sameRepresentation(*exact.expression),
          "exact pass is not idempotent");

    ExpressionSimplificationConfig checkedConfig;
    checkedConfig.policy = ExpressionSimplificationPolicy::checkedBinary64;
    const auto checkedResult = simplifyExpression(source, rules, checkedConfig);
    check(checkedResult.succeeded() && checkedResult.expression->nodeCount() == 5,
          "checked binary64 did not fold every constant-only arithmetic region");
    const auto checkedAgain = simplifyExpression(*checkedResult.expression, rules, checkedConfig);
    check(checkedAgain.succeeded() &&
              checkedAgain.expression->sameRepresentation(*checkedResult.expression),
          "checked binary64 pass is not idempotent");
    const auto foldedValue = checkedResult.expression->evaluate(std::array{1.0});
    const auto sourceValue = source.evaluate(std::array{1.0});
    check(foldedValue.valid() && sourceValue.valid() && bits(foldedValue.value()) == bits(sourceValue.value()),
          "checked fold changed same-host evaluation bits");
    check(std::string_view(simplification_peer_reason(checkedResult.reason)) == "simplified",
          "stable reason spelling differs across translation units");

    // The binary64 constant is the rounded value, not the exact rational sum
    // of the two stored binary64 literals. This is the intended policy split.
    const auto decimalSum = parse("(0.1 + 0.2)");
    const auto conservativeSum = simplifyExpression(decimalSum, grammar({ExpressionKind::Add}));
    const auto numericalSum = simplifyExpression(decimalSum, grammar({ExpressionKind::Add}), checkedConfig);
    check(conservativeSum.expression->nodeCount() == 3 &&
              conservativeSum.work.inexactArithmeticOperations == 1,
          "exact policy accepted the classic non-exact decimal sum");
    check(numericalSum.expression->nodeCount() == 1 &&
              numericalSum.expression->nodes()[0].constantValue() == 0.30000000000000004 &&
              numericalSum.work.inexactArithmeticOperations == 0 &&
              numericalSum.work.foldedOperations == 1,
          "checked policy did not preserve the rounded binary64 sum");
    const auto trigonometric = parse("sin(1.0)");
    auto sineRules = grammar({ExpressionKind::Sin});
    check(simplifyExpression(trigonometric, sineRules).expression->nodeCount() == 2 &&
              simplifyExpression(trigonometric, sineRules, checkedConfig).expression->nodeCount() == 1,
          "policy distinction for transcendental constants");

    // Four distinct whole-equation real-function counterexamples from the
    // retained ARM64 corpus. The table in the documentation has independent
    // exact-rational evaluations for the relevant arithmetic subtree at
    // (x0,x1)=(1/8,1/4). Keep these expressions as permanent policy guards.
    const auto witnessRules = grammar({ExpressionKind::Add, ExpressionKind::Subtract,
                                       ExpressionKind::Multiply, ExpressionKind::Divide});
    const std::array<std::string_view, 4> witnesses{
        "(((1.7617246789897685 * ((-0.050775321010231522) * x1)) * ((1.8125 - ((-0.25) / 1.4052793664897685)) + ((x0 * 0.263671875) - ((-0.625) * 0.375)))) + (((-0.048700125697731522) + (x1 + 0.44922467898976837)) * x0))",
        "((((-1.225667483919108) * (-0.16297674905582671)) * ((x0 - 0.00102996826171875) - (x1 - x0))) + (((x0 * (-0.6875)) * x1) * ((((-0.53797674905582671) * 1.35601806640625) - 0.6875) - (x0 * 0.00241851806640625))))",
        "(((((x0 + x0) - x1) * 0.19965892357248838) + ((-0.97488377387418113) * ((-0.000244140625) - (x1 * x0)))) + (0.0 - (((x1 + x0) - (0.915771484375 * 1.0608279934166556)) * (-0.00045130345834448748))))",
        "((((-1.0283203125) - (x1 * 0.4296875)) * ((-0.9375) + ((-0.1572265625) / (-1.6328125)))) + ((x0 + 0.568359375) * 0.533203125))"};
    for (const auto text : witnesses) {
        const auto witness = parseExpression(text, 2, {}, {127, 16, 10});
        const auto exactWitness = simplifyExpression(witness, witnessRules);
        const auto roundedWitness = simplifyExpression(witness, witnessRules, checkedConfig);
        check(exactWitness.succeeded() && roundedWitness.succeeded(),
              "retained mathematical counterexample was refused");
        check(!exactWitness.expression->sameRepresentation(*roundedWitness.expression),
              "checked folding did not expose a retained mathematical counterexample");
        for (const std::array<double, 2> point :
             {std::array<double, 2>{0.125, 0.25}, std::array<double, 2>{-0.5, 0.75}}) {
            const auto before = witness.evaluate(point);
            const auto after = roundedWitness.expression->evaluate(point);
            check(before.valid() && after.valid() && bits(before.value()) == bits(after.value()),
                  "checked policy changed same-host witness predictions");
        }
    }
}

void domainsBoundsAndSignedZero() {
    auto rules = grammar({ExpressionKind::Add, ExpressionKind::Subtract,
                          ExpressionKind::Multiply, ExpressionKind::Divide,
                          ExpressionKind::Log, ExpressionKind::Sin, ExpressionKind::Sqrt});
    ExpressionSimplificationConfig checkedConfig;
    checkedConfig.policy = ExpressionSimplificationPolicy::checkedBinary64;
    const auto negZero = parse("((-0.0) + (-0.0))");
    for (const auto policy : {ExpressionSimplificationPolicy::exactArithmetic,
                              ExpressionSimplificationPolicy::checkedBinary64}) {
        auto config = checkedConfig;
        config.policy = policy;
        const auto folded = simplifyExpression(negZero, rules, config);
        check(folded.expression->nodeCount() == 1 &&
                  bits(folded.expression->nodes()[0].constantValue()) == bits(-0.0),
              "negative zero sign was not retained");
        for (const auto& text : {"(x0 * 0.0)", "(x0 / (2.0 - 2.0))", "log((-1.0))",
                                 "sqrt((-1.0))", "(1.0 / (-0.0))"}) {
            const auto invalidOrVariable = parse(text);
            const auto result = simplifyExpression(invalidOrVariable, rules, config);
            check(result.succeeded(), "valid partial expression was refused");
            for (double x : {-1.0, -0.0, 0.0, 1.0}) {
                const auto before = invalidOrVariable.evaluate(std::array{x});
                const auto after = result.expression->evaluate(std::array{x});
                check(before.valid() == after.valid(), "fold changed mathematical validity");
                if (before.valid())
                    check(bits(before.value()) == bits(after.value()), "fold changed prediction bits");
                else
                    check(result.sourceNodeIndices.at(*after.failedNode()) == *before.failedNode(),
                          "failure source-node mapping is wrong");
            }
        }
    }
    const auto tiny = Expression::binary(ExpressionKind::Multiply,
        Expression::constant(std::numeric_limits<double>::denorm_min(), 1),
        Expression::constant(0.5, 1));
    auto exact = simplifyExpression(tiny, grammar({ExpressionKind::Multiply}));
    auto rounded = simplifyExpression(tiny, grammar({ExpressionKind::Multiply}), checkedConfig);
    check(exact.expression->nodeCount() == 3 && exact.work.inexactArithmeticOperations == 1,
          "exact policy folded an underflowed inexact product");
    check(rounded.expression->nodeCount() == 1 &&
              bits(rounded.expression->nodes()[0].constantValue()) == bits(0.0),
          "checked policy failed to preserve positive underflow zero");

    const auto bounded = parse("((2.0 + 2.0) - 2.0)", {31, 6, 2});
    auto boundedGrammar = grammar({ExpressionKind::Add, ExpressionKind::Subtract});
    boundedGrammar.constants = {0, 1, 2};
    const auto boundedResult = simplifyExpression(bounded, boundedGrammar, checkedConfig);
    check(boundedResult.expression->nodeCount() == 1 &&
              boundedResult.expression->nodes()[0].constantValue() == 2.0 &&
              boundedResult.work.foldedConstantsOutsideBounds == 1,
          "a valid parent of an out-of-bound intermediate was not folded");
    checkedConfig.minimumFoldedConstant = 3;
    checkedConfig.maximumFoldedConstant = 4;
    const auto interval = simplifyExpression(parse("(1.0 + 1.0)"), grammar({ExpressionKind::Add}), checkedConfig);
    check(interval.succeeded() && interval.reason == ExpressionSimplificationReason::unchanged &&
              interval.work.foldedConstantsOutsideBounds == 1,
          "new-literal interval was not enforced");
}

void grammarAndResources() {
    const auto multiply = parse("(x0 * x0)");
    const auto rejected = simplifyExpression(multiply, grammar({ExpressionKind::Add}));
    check(rejected.reason == ExpressionSimplificationReason::invalidGrammar && !rejected.expression,
          "operator outside grammar was accepted");

    auto powRules = grammar({ExpressionKind::Pow});
    powRules.powerExponentsAreConstants = true;
    const auto constantPower = parse("pow(x0, 2.0)");
    check(simplifyExpression(constantPower, powRules).succeeded(), "legal constant exponent refused");
    const auto arbitraryPower = parse("pow(x0, x0)");
    const auto powRejected = simplifyExpression(arbitraryPower, powRules);
    check(powRejected.reason == ExpressionSimplificationReason::invalidGrammar && !powRejected.expression,
          "arbitrary exponent was accepted under a constant-only grammar");
    const auto computedExponent = parse("pow(x0, (1.0 + 1.0))");
    check(simplifyExpression(computedExponent, powRules).reason ==
              ExpressionSimplificationReason::invalidGrammar,
          "rewriting hid an input grammar violation in the exponent");
    powRules.powerExponentsAreConstants = false;
    check(simplifyExpression(arbitraryPower, powRules).succeeded(),
          "arbitrary exponent was rejected when grammar permits it");
    auto powerRules = grammar({ExpressionKind::Powi, ExpressionKind::NegativePowi});
    powerRules.exponents = {2};
    powerRules.negativeExponents = {3};
    const auto wrongPositivePower = Expression::integerPower(Expression::variable(0), 4);
    const auto wrongNegativePower = Expression::integerPower(Expression::variable(0), -2);
    check(simplifyExpression(wrongPositivePower, powerRules).reason ==
              ExpressionSimplificationReason::invalidGrammar &&
              simplifyExpression(wrongNegativePower, powerRules).reason ==
                  ExpressionSimplificationReason::invalidGrammar,
          "disallowed integer-power metadata was accepted");

    const auto source = parse("(1.0 + 2.0)");
    auto sufficient = simplifyExpression(source, grammar({ExpressionKind::Add}));
    ExpressionSimplificationConfig config;
    config.maxEstimatedWorkspaceBytes = sufficient.work.estimatedPeakWorkspaceBytes - 1;
    const auto memoryRefusal = simplifyExpression(source, grammar({ExpressionKind::Add}), config);
    check(memoryRefusal.reason == ExpressionSimplificationReason::resourceLimit &&
              !memoryRefusal.expression && memoryRefusal.work.visitedInputNodes == 0,
          "workspace preflight did not refuse before work");
    config.maxEstimatedWorkspaceBytes = sufficient.work.estimatedPeakWorkspaceBytes;
    check(simplifyExpression(source, grammar({ExpressionKind::Add}), config).succeeded(),
          "exact estimated workspace boundary refused");
    config.maxWorkUnits = sufficient.work.reservedWorkUnits - 1;
    const auto workRefusal = simplifyExpression(source, grammar({ExpressionKind::Add}), config);
    check(workRefusal.reason == ExpressionSimplificationReason::resourceLimit &&
              !workRefusal.expression && workRefusal.work.visitedInputNodes == 0,
          "work preflight did not refuse before work");
    config.maxWorkUnits = sufficient.work.reservedWorkUnits;
    check(simplifyExpression(source, grammar({ExpressionKind::Add}), config).succeeded(),
          "exact work boundary refused");
    config.maxNodes = source.nodeCount() - 1;
    check(simplifyExpression(source, grammar({ExpressionKind::Add}), config).reason ==
              ExpressionSimplificationReason::resourceLimit,
          "node preflight limit was not enforced");

    config = {};
    const auto originalRound = std::fegetround();
    check(std::fesetround(FE_DOWNWARD) == 0, "could not change rounding mode for test");
    const auto fenv = simplifyExpression(source, grammar({ExpressionKind::Add}), config);
    check(std::fesetround(originalRound) == 0, "could not restore rounding mode");
    check(fenv.reason == ExpressionSimplificationReason::unsupportedFloatingPointEnvironment &&
              !fenv.expression,
          "non-default rounding mode was not refused");
    config.minimumFoldedConstant = 2;
    config.maximumFoldedConstant = 1;
    check(simplifyExpression(source, grammar({ExpressionKind::Add}), config).reason ==
              ExpressionSimplificationReason::invalidConfig,
          "invalid folded-constant interval was accepted");

    bool called = false;
    CustomScalarOperator custom{"postprocess_test", 1,
        [&called](std::span<const double>) -> std::optional<double> { called = true; return 1.0; }, {}};
    auto customRules = grammar({});
    customRules.customOperators.push_back(custom);
    const auto customTree = Expression(std::array{ExpressionNode::constant(1.0),
                                                  ExpressionNode::custom(custom)}, 1);
    const auto customResult = simplifyExpression(customTree, customRules);
    check(customResult.reason == ExpressionSimplificationReason::unsupportedOperator && !called,
          "custom callback ran during simplification");
}
} // namespace

int main() {
    try {
        policiesAndMeaning();
        domainsBoundsAndSignedZero();
        grammarAndResources();
        std::cout << "expression simplification contracts passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
