#include <ConstructiveInitializer.hpp>

#include <cmath>
#include <future>
#include <iostream>

int main() {
    const ExpressionLimits limits{31, 6, 2};
    std::vector<RegressionRow> rows;
    rows.reserve(64);
    for (std::size_t i = 0; i < 64; ++i) {
        const double x = -1.5 + 3.0 * i / 63.0;
        const double z = -1.0 + 2.0 * ((i * 37) % 64) / 63.0;
        rows.push_back({{x, z}, std::sin(x * z) + 0.4 * x - 0.2 * z});
    }
    auto problem = RegressionProblem::create(rows, limits);
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos};
    grammar.initialMaxDepth = 5;

    ConstructiveInitializerConfig initializerConfig;
    initializerConfig.seed = 12345;
    auto provider = constructiveInitialExpressionProvider(grammar, initializerConfig);
    const auto first = provider(*problem, 2, initializerConfig.maximumWorkUnits);
    const auto repeat = provider(*problem, 2, initializerConfig.maximumWorkUnits);
    if (first.status != "success" || first.expressions.empty() || first.expressions.size() > 2 ||
        first.workUnits == 0)
        return 1;
    if (first.workUnits != repeat.workUnits || first.status != repeat.status ||
        first.expressions.size() != repeat.expressions.size())
        return 2;
    auto concurrentA = std::async(std::launch::async, [&] {
        return provider(*problem, 2, initializerConfig.maximumWorkUnits);
    });
    auto concurrentB = std::async(std::launch::async, [&] {
        return provider(*problem, 2, initializerConfig.maximumWorkUnits);
    });
    const auto parallelA = concurrentA.get();
    const auto parallelB = concurrentB.get();
    if (parallelA.workUnits != parallelB.workUnits ||
        parallelA.expressions.size() != parallelB.expressions.size())
        return 8;
    for (std::size_t i = 0; i < parallelA.expressions.size(); ++i)
        if (parallelA.expressions[i].toString() != parallelB.expressions[i].toString())
            return 9;
    for (std::size_t i = 0; i < first.expressions.size(); ++i) {
        const auto& expression = first.expressions[i];
        if (expression.toString() != repeat.expressions[i].toString() ||
            expression.nodeCount() > limits.maxNodes || expression.depth() > limits.maxDepth)
            return 3;
        for (const auto& row : rows) {
            const auto value = expression.evaluate(row.inputs);
            if (!value.valid() || !std::isfinite(value.value()))
                return 4;
        }
    }

    const auto exhausted = provider(*problem, 2, 1);
    if (!exhausted.expressions.empty() || exhausted.workUnits > 1 ||
        exhausted.status != "resource_limit")
        return 5;

    bool invalidRejected = false;
    try {
        auto invalid = initializerConfig;
        invalid.maximumFeatureNodes = 7;
        (void)constructiveInitialExpressionProvider(grammar, invalid);
    } catch (const std::invalid_argument&) {
        invalidRejected = true;
    }
    if (!invalidRejected)
        return 6;

    auto unsupportedGrammar = grammar;
    unsupportedGrammar.operators.erase(std::remove(unsupportedGrammar.operators.begin(),
                                                   unsupportedGrammar.operators.end(),
                                                   ExpressionKind::Multiply),
                                       unsupportedGrammar.operators.end());
    const auto unsupportedProvider =
        constructiveInitialExpressionProvider(unsupportedGrammar, initializerConfig);
    const auto unsupported = unsupportedProvider(*problem, 2, initializerConfig.maximumWorkUnits);
    if (!unsupported.expressions.empty() || unsupported.status != "unsupported_grammar")
        return 10;

    SymbolicRegressionConfig search;
    search.population = 8;
    search.elites = 1;
    search.maxGenerationAttempts = 2;
    search.maxEvaluations = 24;
    search.maxTrainingLossAttempts = 256;
    search.grammar = grammar;
    search.initialExpressionSlots = 2;
    search.maximumInitializerWorkUnits = initializerConfig.maximumWorkUnits;
    RandomContext random(9876);
    const auto result = symbolicRegression(problem, search, random, {}, provider);
    if (!result.best || result.best->fitnessState() != FitnessState::Valid ||
        !std::isfinite(result.best->fitness()))
        return 7;
    return 0;
}
