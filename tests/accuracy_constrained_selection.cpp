#include <SymbolicRegression.hpp>
#include <ExpressionParsing.hpp>

#include <cmath>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
void require(bool condition, const char* message) {
    if (!condition)
        throw std::runtime_error(message);
}
Expression parse(const char* text) {
    return parseExpression(text, 1, {}, {31, 8, 8});
}
} // namespace

int main() {
    try {
        std::vector<RegressionRow> rows{{{-1}, 1}, {{0}, 0}, {{1}, 1}};
        auto problem = RegressionProblem::create(rows, {31, 8, 8});
        const FiniteBox box{{-1}, {1}};

        // A smaller domain-certified candidate qualifies while the incumbent
        // remains available as the lowest-loss model.
        std::vector<ScoredSymbolicModel> smaller{{parse("powi(x0,2)"), 1e-8},
                                                 {parse("0.5"), 0.0025}};
        const auto selected = selectAccuracyConstrainedModels(smaller, *problem, box, 0.06);
        require(selected.lowestTrainingLoss &&
                    selected.lowestTrainingLoss->expression.toString() == "powi(x0,2)",
                "lowest-loss model retained");
        require(selected.qualifierFound && selected.smallestQualified &&
                    selected.smallestQualified->expression.toString() == "0.5" &&
                    selected.smallestQualified->physicalNodes == 1,
                "smaller qualifying model selected");

        // Equal physical size breaks first by MSE and then by canonical text.
        std::vector<ScoredSymbolicModel> tied{
            {parse("(x0 + 1)"), 0.001}, {parse("(1 + x0)"), 0.001}, {parse("(x0 - 1)"), 0.0005}};
        const auto tie = selectAccuracyConstrainedModels(tied, *problem, box, 0.04);
        require(tie.smallestQualified &&
                    tie.smallestQualified->expression.toString() == "(x0 - 1.0)",
                "equal-size selection breaks by MSE");
        std::vector<ScoredSymbolicModel> canonicalTie{{parse("(x0 + 1)"), 0.001},
                                                      {parse("(1 + x0)"), 0.001}};
        const auto canonical = selectAccuracyConstrainedModels(canonicalTie, *problem, box, 0.04);
        require(canonical.smallestQualified &&
                    canonical.smallestQualified->expression.toString() ==
                        std::min(parse("(x0 + 1)").toString(), parse("(1 + x0)").toString()),
                "equal-size equal-loss selection breaks by canonical expression text");

        const auto noQualifier = selectAccuracyConstrainedModels(smaller, *problem, box, 0.00001);
        require(!noQualifier.qualifierFound && !noQualifier.smallestQualified &&
                    noQualifier.outcome == "no_qualifying_domain_certified_model" &&
                    noQualifier.lowestTrainingLoss,
                "no qualifier is explicit and lowest-loss remains available");

        std::vector<ScoredSymbolicModel> safeQuotient{{parse("(1 / (2 + x0))"), 0.0}};
        const auto safe = selectAccuracyConstrainedModels(safeQuotient, *problem, box, 0.0);
        require(safe.smallestQualified &&
                    safe.smallestQualified->domain.status == DivisionDomainStatus::Certified &&
                    safe.smallestQualified->domain.originalDivisors == 1,
                "positive denominator control receives a strict domain certificate");

        // Algebraic cancellation cannot erase the original x0-1 divisor hole.
        const auto removableHole = parse("((powi(x0,2) - 1) / (x0 - 1))");
        std::vector<ScoredSymbolicModel> hole{{removableHole, 0.0}};
        const auto rejected = selectAccuracyConstrainedModels(hole, *problem, box, 1e-6);
        require(rejected.lowestTrainingLoss && !rejected.qualifierFound &&
                    rejected.lowestTrainingLoss->domain.status ==
                        DivisionDomainStatus::Uncertified &&
                    rejected.lowestTrainingLoss->domain.originalDivisors == 1,
                "removable source-domain hole stays out of strict selection");

        // The convenience overload consumes the incumbent and saved Pareto
        // scores. This focused contract also confirms MSE normalization uses
        // max(1, training-target RMS), independent of candidate predictions.
        SymbolicRegressionResult search;
        search.best.emplace(parse("powi(x0,2)"), problem);
        search.best->calculateFitness();
        const auto publicResult = selectAccuracyConstrainedModels(search, *problem, box, 0.0);
        require(publicResult.lowestTrainingLoss &&
                    publicResult.lowestTrainingLoss->trainingMSE == 0.0,
                "search-result overload accepts already-scored incumbent");

        std::cout << "accuracy-constrained selection contracts passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
