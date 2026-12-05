#include <SymbolicRegression.hpp>

#include <iostream>
#include <vector>

int main() {
    std::vector<RegressionRow> rows;
    for (int i = -10; i <= 10; ++i) {
        const double x = i / 10.0;
        rows.push_back({{x}, x * x});
    }
    auto problem = RegressionProblem::create(rows, {31, 8, 8});
    SymbolicRegressionConfig config;
    config.population = 24;
    config.elites = 2;
    config.maxGenerationAttempts = 20;
    config.maxEvaluations = 504;
    config.maxTrainingLossAttempts = 2000;
    config.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                ExpressionKind::Multiply};
    config.selectionStrategy = SymbolicRegressionConfig::SelectionStrategy::Pareto;
    config.maximumParetoFrontier = 32;
    RandomContext random(20261205);
    const auto search = symbolicRegression(problem, config, random);

    const auto chosen =
        selectAccuracyConstrainedModels(search, *problem, FiniteBox{{-1.0}, {1.0}}, 0.01);
    if (!chosen.lowestTrainingLoss) {
        std::cerr << "search returned no scored model\n";
        return 1;
    }
    std::cout << "lowest-loss: " << chosen.lowestTrainingLoss->expression.toString() << '\n';
    if (!chosen.qualifierFound) {
        std::cout << "no domain-certified candidate met training tolerance\n";
        return 0;
    }
    std::cout << "smallest qualifying: " << chosen.smallestQualified->expression.toString()
              << " (training normalized RMSE " << chosen.smallestQualified->trainingNormalizedRMSE
              << ")\n";
}
