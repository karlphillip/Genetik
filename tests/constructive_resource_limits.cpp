#include <ConstructiveInitializer.hpp>

#include <cmath>
#include <iostream>

namespace {
bool check(bool condition, const char* message) {
    if (!condition)
        std::cerr << message << '\n';
    return condition;
}
} // namespace

int main(int argc, char**) {
    const ExpressionLimits limits{31, 6, 2};
    std::vector<RegressionRow> rows4;
    rows4.reserve(195);
    for (std::size_t i = 0; i < 195; ++i) {
        const auto unit = [i](std::size_t multiplier) {
            return -0.75 + 1.5 * static_cast<double>((i * multiplier) % 197) / 196.0;
        };
        const double x0 = unit(31), x1 = unit(47), x2 = unit(71), x3 = unit(89);
        rows4.push_back({{x0, x1, x2, x3}, std::sin(x0 * x1) + std::cos(x2 - x3)});
    }
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add,    ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Divide, ExpressionKind::Sin,      ExpressionKind::Cos,
                         ExpressionKind::Exp,    ExpressionKind::Log,      ExpressionKind::Sqrt};
    const auto problem4 = RegressionProblem::create(rows4, limits);
    ConstructiveInitializerConfig memory;
    const bool sanitizerSmoke = argc > 1;
    if (sanitizerSmoke) {
        memory.maximumFeatureNodes = 3;
        memory.maximumFeaturePool = 4;
        memory.retainedProducts = 4;
        memory.maximumPairCandidates = 28;
        memory.beamWidth = 1;
    }
    memory.maximumFeatureBytes = 64 * 1024 * 1024;
    const auto direct = genetik_constructive_detail::buildJointCandidates(*problem4, grammar,
                                                                          memory.seed, 2, memory);
    if (!check(direct.batch.status == "resource_limit",
               "four-variable memory fixture did not fall back before exceeding the cap") ||
        !check(direct.batch.workUnits <= memory.maximumWorkUnits,
               "memory fixture exceeded work cap") ||
        !check(sanitizerSmoke ||
                   direct.stats.estimatedWorkspaceBytes > memory.maximumFeatureBytes,
               "memory fixture fallback did not identify an over-cap live workspace"))
        return 1;

    SymbolicRegressionConfig memorySearch;
    memorySearch.population = 8;
    memorySearch.elites = 1;
    memorySearch.maxGenerationAttempts = 2;
    memorySearch.maxEvaluations = 24;
    memorySearch.maxTrainingLossAttempts = 512;
    memorySearch.grammar = grammar;
    memorySearch.initialExpressionSlots = 2;
    memorySearch.maximumInitializerWorkUnits = memory.maximumWorkUnits;
    RandomContext memoryRng(271828);
    const auto memoryResult = symbolicRegression(
        problem4, memorySearch, memoryRng, {},
        constructiveInitialExpressionProvider(grammar, memory));
    if (!check(memoryResult.best.has_value(), "public search failed after memory fallback") ||
        !check(memoryResult.initializerStatus == "resource_limit",
               "public search did not preserve the memory fallback status") ||
        !check(memoryResult.initializerWorkUnits <= memory.maximumWorkUnits,
               "public search received over-budget memory initializer work"))
        return 2;

    std::vector<RegressionRow> rows2;
    rows2.reserve(128);
    for (std::size_t i = 0; i < 128; ++i) {
        const double x = -1.5 + 3.0 * i / 127.0;
        const double y = -1.0 + 2.0 * ((i * 37) % 128) / 127.0;
        rows2.push_back({{x, y}, std::sin(x * y) + 0.4 * x - 0.2 * y});
    }
    const auto problem2 = RegressionProblem::create(rows2, limits);
    auto work = ConstructiveInitializerConfig{};
    work.maximumFeaturePool = 32;
    work.retainedProducts = 96;
    work.beamWidth = 1;
    work.maximumWorkUnits = 1'650'000;
    if (sanitizerSmoke)
        work.maximumEnumeratedFeatures = 1;
    const auto workProvider = constructiveInitialExpressionProvider(ExpressionGrammar{}, work);
    const auto batch = workProvider(*problem2, 2, work.maximumWorkUnits);
    if (!check(batch.status == "resource_limit", "tight work fixture did not fall back early") ||
        !check(batch.expressions.empty(), "resource fallback returned candidates") ||
        !check(batch.workUnits <= work.maximumWorkUnits, "work fixture exceeded allowance"))
        return 4;

    SymbolicRegressionConfig search;
    search.population = 8;
    search.elites = 1;
    search.maxGenerationAttempts = 2;
    search.maxEvaluations = 24;
    search.maxTrainingLossAttempts = 512;
    search.grammar = ExpressionGrammar{};
    search.initialExpressionSlots = 2;
    search.maximumInitializerWorkUnits = work.maximumWorkUnits;
    RandomContext rng(314159);
    const auto result = symbolicRegression(problem2, search, rng, {}, workProvider);
    if (!check(result.best.has_value(), "public search failed after initializer fallback") ||
        !check(result.initializerStatus == "resource_limit",
               "public search did not preserve resource fallback status") ||
        !check(result.initializerWorkUnits <= work.maximumWorkUnits,
               "public search received over-budget initializer work"))
        return 5;

    // At and just above the preflight boundary, completed work never exceeds
    // the provider's allowance and no public exception escapes.
    work.maximumWorkUnits = 1'750'000;
    const auto boundaryProvider = constructiveInitialExpressionProvider(ExpressionGrammar{}, work);
    const auto boundary = boundaryProvider(*problem2, 2, work.maximumWorkUnits);
    if (!check(boundary.workUnits <= work.maximumWorkUnits,
               "larger boundary fixture exceeded work allowance"))
        return 5;
    return 0;
}
