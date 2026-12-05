#include <SymbolicRegression.hpp>
#include <ExpressionParsing.hpp>

#include <cmath>
#include <iostream>
#include <limits>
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

        // Inclusive threshold comparison must not use a blanket epsilon.
        const auto boundaryProblem =
            RegressionProblem::create({{{0}, 2.0}, {{1}, 2.0}}, {31, 8, 8});
        const auto zero = parse("0");
        const auto atBoundary =
            selectAccuracyConstrainedModels(std::vector<ScoredSymbolicModel>{{zero, 4.0}},
                                            *boundaryProblem, FiniteBox{{0}, {1}}, 1.0);
        require(atBoundary.smallestQualified &&
                    atBoundary.smallestQualified->trainingNormalizedRMSE == 1.0,
                "exact normalized-RMSE boundary is inclusive");
        const auto belowBoundary = selectAccuracyConstrainedModels(
            std::vector<ScoredSymbolicModel>{{zero, 4.0}}, *boundaryProblem, FiniteBox{{0}, {1}},
            std::nextafter(1.0, 0.0));
        require(!belowBoundary.smallestQualified,
                "next representable tolerance below boundary is rejected");

        // Independent public-result regression over all ordered small integer
        // target pairs. The zero model is exactly on the tolerance-1 boundary;
        // the proportional model is exactly on the 2^-20 boundary.
        const auto proportionalModel = parse("(x0 * 1.00000095367431640625)");
        const double relativeError = std::ldexp(1.0, -20);
        auto resultDecision = [&](const std::vector<int>& targets, const Expression& model,
                                  double tolerance) {
            std::vector<RegressionRow> pairRows;
            for (const int target : targets)
                pairRows.push_back({{static_cast<double>(target)}, static_cast<double>(target)});
            const auto pairProblem = RegressionProblem::create(pairRows, {31, 8, 8});
            ExpressionCandidate scored(model, pairProblem);
            scored.calculateFitness();
            require(scored.fitnessState() == FitnessState::Valid,
                    "public result fixture receives a valid MSE score");
            SymbolicRegressionResult result;
            result.best = std::move(scored);
            const double lower = targets.front(), upper = targets.back();
            return selectAccuracyConstrainedModels(
                       result, *pairProblem,
                       FiniteBox{{std::min(lower, upper)}, {std::max(lower, upper)}}, tolerance)
                .smallestQualified.has_value();
        };
        for (int first = 1; first <= 16; ++first)
            for (int second = 1; second <= 16; ++second) {
                const std::vector<int> pair{first, second};
                require(resultDecision(pair, zero, 1.0),
                        "zero model accepted at exact tolerance-1 boundary");
                require(!resultDecision(pair, zero, std::nextafter(1.0, 0.0)),
                        "zero model rejected immediately below tolerance-1 boundary");
                require(resultDecision(pair, proportionalModel, relativeError),
                        "proportional model accepted at exact 2^-20 boundary");
                require(
                    !resultDecision(pair, proportionalModel, std::nextafter(relativeError, 0.0)),
                    "proportional model rejected immediately below 2^-20 boundary");
            }
        const std::vector<int> ordered{1, 2, 7}, reversed{7, 2, 1};
        for (const double tolerance :
             {1.0, std::nextafter(1.0, 0.0), relativeError, std::nextafter(relativeError, 0.0)}) {
            const Expression& model = tolerance > 0.5 ? zero : proportionalModel;
            require(resultDecision(ordered, model, tolerance) ==
                        resultDecision(reversed, model, tolerance),
                    "target-row permutation leaves exact eligibility unchanged");
        }

        // Unequal targets exercise the squared cutoff directly. Scaling both
        // observations by (1 + 2^-20) gives an exact relative RMSE of 2^-20;
        // the adjacent smaller tolerance must not pass due to sqrt/RMS rounding.
        for (const std::vector<double>& targets :
             {std::vector<double>{3.0, 5.0}, std::vector<double>{1.0, 5.0}}) {
            std::vector<RegressionRow> proportionalRows;
            double targetSquares = 0.0;
            double low = targets.front(), high = targets.front();
            for (double target : targets) {
                proportionalRows.push_back({{target}, target});
                targetSquares += target * target;
                low = std::min(low, target);
                high = std::max(high, target);
            }
            const auto proportionalProblem =
                RegressionProblem::create(proportionalRows, {31, 8, 8});
            ExpressionCandidate proportionalCandidate(proportionalModel, proportionalProblem);
            proportionalCandidate.calculateFitness();
            const double expectedMSE = std::ldexp(targetSquares / targets.size(), -40);
            require(proportionalCandidate.fitnessState() == FitnessState::Valid &&
                        proportionalCandidate.fitness() == expectedMSE,
                    "public scorer preserves exact 2^-20 proportional-error MSE");
            const std::vector<ScoredSymbolicModel> proportionalScore{
                {proportionalModel, proportionalCandidate.fitness()}};
            const FiniteBox proportionalDomain{{low}, {high}};
            const auto exactRelativeCutoff = selectAccuracyConstrainedModels(
                proportionalScore, *proportionalProblem, proportionalDomain, relativeError);
            const auto belowRelativeCutoff = selectAccuracyConstrainedModels(
                proportionalScore, *proportionalProblem, proportionalDomain,
                std::nextafter(relativeError, 0.0));
            require(exactRelativeCutoff.smallestQualified.has_value(),
                    "unequal-target exact normalized-RMSE cutoff is inclusive");
            require(!belowRelativeCutoff.smallestQualified,
                    "unequal-target next representable lower cutoff is rejected");
        }

        // The displayed normalized error can underflow to zero even though the
        // scorer returned positive MSE. Eligibility must use scaled comparison.
        const double huge = std::ldexp(1.0, 1000);
        const double tinyTarget = std::ldexp(1.0, -500);
        const auto scaledProblem =
            RegressionProblem::create({{{huge}, huge}, {{0}, tinyTarget}}, {31, 8, 8});
        const auto identity = parse("x0");
        ExpressionCandidate scaledCandidate(identity, scaledProblem);
        scaledCandidate.calculateFitness();
        require(scaledCandidate.fitnessState() == FitnessState::Valid &&
                    scaledCandidate.fitness() > 0.0,
                "scale fixture produces positive public MSE");
        SymbolicRegressionResult scaledSearch;
        scaledSearch.best = scaledCandidate;
        const auto underflowDisplay = selectAccuracyConstrainedModels(scaledSearch, *scaledProblem,
                                                                      FiniteBox{{0}, {huge}}, 0.0);
        require(underflowDisplay.lowestTrainingLoss &&
                    underflowDisplay.lowestTrainingLoss->trainingNormalizedRMSE == 0.0 &&
                    !underflowDisplay.smallestQualified,
                "zero tolerance rejects positive MSE despite underflowed display error");

        const double maximum = std::numeric_limits<double>::max();
        const auto maximumTargets =
            RegressionProblem::create({{{0}, maximum}, {{1}, maximum}, {{2}, maximum}}, {31, 8, 8});
        const double maximumRMS = genetik_selection_detail::trainingTargetRMS(*maximumTargets);
        require(std::isfinite(maximumRMS) && maximumRMS == maximum,
                "scaled target RMS remains finite at DBL_MAX");

        // The result overload must not reinterpret a cached MAE as MSE, or use
        // an MSE score computed on a different row set. The pre-scored span
        // overload intentionally remains available for caller-owned MSE rows.
        const auto maeProblem =
            RegressionProblem::create(rows, {31, 8, 8}, RegressionLoss::MeanAbsoluteError);
        SymbolicRegressionResult maeSearch;
        maeSearch.best.emplace(parse("powi(x0,2)"), maeProblem);
        maeSearch.best->calculateFitness();
        bool rejectedMAE = false;
        try {
            (void)selectAccuracyConstrainedModels(maeSearch, *problem, box, 0.0);
        } catch (const std::invalid_argument&) {
            rejectedMAE = true;
        }
        require(rejectedMAE, "result overload rejects cached MAE as MSE");

        SymbolicRegressionResult paretoMAE;
        paretoMAE.paretoFrontier.push_back(
            {*maeSearch.best, maeSearch.best->fitness(), 3, 0.0L, {maeSearch.best->fitness()}});
        bool rejectedParetoMAE = false;
        try {
            (void)selectAccuracyConstrainedModels(paretoMAE, *problem, box, 0.0);
        } catch (const std::invalid_argument&) {
            rejectedParetoMAE = true;
        }
        require(rejectedParetoMAE, "result overload validates Pareto candidate objective");

        const auto differentRows =
            RegressionProblem::create({{{-1}, 2}, {{0}, 1}, {{1}, 2}}, {31, 8, 8});
        bool rejectedDifferentRows = false;
        try {
            (void)selectAccuracyConstrainedModels(search, *differentRows, box, 0.0);
        } catch (const std::invalid_argument&) {
            rejectedDifferentRows = true;
        }
        require(rejectedDifferentRows, "result overload rejects a different training row set");
        const auto explicitlyScored = selectAccuracyConstrainedModels(
            std::vector<ScoredSymbolicModel>{{parse("powi(x0,2)"), 0.0}}, *differentRows, box, 0.0);
        require(explicitlyScored.smallestQualified.has_value(),
                "explicit pre-scored MSE span remains caller-controlled");

        std::cout << "accuracy-constrained selection contracts passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
