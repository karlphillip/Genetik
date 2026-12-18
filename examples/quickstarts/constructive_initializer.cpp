#include <ConstructiveInitializer.hpp>

#include <cmath>
#include <iostream>

int main() {
    std::vector<RegressionRow> rows;
    for (std::size_t i = 0; i < 80; ++i) {
        const double x = -1.5 + 3.0 * i / 79.0;
        const double z = -1.0 + 2.0 * ((i * 37) % 80) / 79.0;
        rows.push_back({{x, z}, std::sin(x * z) + 0.4 * x - 0.2 * z});
    }
    auto problem = RegressionProblem::create(rows, {31, 6, 2});

    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                         ExpressionKind::Multiply, ExpressionKind::Sin,
                         ExpressionKind::Cos};
    grammar.initialMaxDepth = 5;

    ConstructiveInitializerConfig initializer;
    initializer.seed = 12345;
    auto provider = constructiveInitialExpressionProvider(grammar, initializer);

    SymbolicRegressionConfig search;
    search.population = 48;
    search.elites = 2;
    search.maxGenerationAttempts = 30;
    search.maxEvaluations = 1488;
    search.maxTrainingLossAttempts = 12'000;
    search.grammar = grammar;
    search.initialExpressionSlots = 2;
    search.maximumInitializerWorkUnits = initializer.maximumWorkUnits;
    RandomContext random(9876);
    const auto result = symbolicRegression(problem, search, random, {}, provider);
    if (!result.best) return 1;

    std::cout << result.best->text() << "\ntraining MSE: "
              << result.best->fitness() << '\n';
    return 0;
}
