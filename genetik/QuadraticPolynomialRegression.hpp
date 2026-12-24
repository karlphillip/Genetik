#pragma once

// Explicit, bounded fitting for callers who already know the requested model
// family is a nonconstant polynomial of degree at most two.
#include "RationalFunctionRegression.hpp"
#include "Regression.hpp"
#include "ExpressionVariation.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <typeinfo>
#include <utility>
#include <vector>

enum class QuadraticPolynomialFitReason {
    None,
    UnsupportedObjective,
    ConstantResponseUnsupported,
    InvalidSettings,
    ResourceLimit,
    FeatureLimit,
    RankDeficient,
    IllConditioned,
    ResidualRejected,
    CoefficientLimit,
    GrammarOrExpressionLimit,
    NumericalFailure
};

inline const char* quadraticPolynomialFitReasonName(QuadraticPolynomialFitReason reason) noexcept {
    switch (reason) {
    case QuadraticPolynomialFitReason::None:
        return "none";
    case QuadraticPolynomialFitReason::UnsupportedObjective:
        return "unsupported_objective";
    case QuadraticPolynomialFitReason::ConstantResponseUnsupported:
        return "constant_response_unsupported";
    case QuadraticPolynomialFitReason::InvalidSettings:
        return "invalid_settings";
    case QuadraticPolynomialFitReason::ResourceLimit:
        return "resource_limit";
    case QuadraticPolynomialFitReason::FeatureLimit:
        return "feature_limit";
    case QuadraticPolynomialFitReason::RankDeficient:
        return "rank_deficient";
    case QuadraticPolynomialFitReason::IllConditioned:
        return "ill_conditioned";
    case QuadraticPolynomialFitReason::ResidualRejected:
        return "residual_rejected";
    case QuadraticPolynomialFitReason::CoefficientLimit:
        return "coefficient_limit";
    case QuadraticPolynomialFitReason::GrammarOrExpressionLimit:
        return "grammar_or_expression_limit";
    case QuadraticPolynomialFitReason::NumericalFailure:
        return "numerical_failure";
    }
    return "unknown";
}

struct QuadraticPolynomialFitConfig {
    // Effective limits are capped by the public hard ceilings below.
    std::uint64_t maximumWorkUnits = 100'000'000;
    std::size_t maximumWorkspaceBytes = 64 * 1024 * 1024;
    std::size_t maximumRows = 10'000;
    std::size_t maximumDimensions = 8;
    // Lower bound on the smallest/largest QR diagonal ratio.
    double minimumPivotRatio = 1e-10;
    // Strict training-only gate: SSE / centered target sum of squares.
    double maximumNormalizedTrainingSse = 1e-12;
};

struct QuadraticPolynomialFitResult {
    std::optional<Expression> expression;
    QuadraticPolynomialFitReason reason = QuadraticPolynomialFitReason::InvalidSettings;
    std::size_t featureCount = 0;
    std::size_t retainedFeatures = 0;
    std::size_t nodes = 0;
    std::size_t depth = 0;
    std::size_t estimatedWorkspaceBytes = 0;
    std::uint64_t estimatedWorkUnits = 0;
    // Conservative stage charges plus exact Householder-kernel charges.
    std::uint64_t workUnits = 0;
    std::uint64_t firstSolveWorkUnits = 0;
    std::uint64_t refitWorkUnits = 0;
    std::uint64_t scoringRows = 0;
    std::uint64_t scoringArithmeticOperations = 0;
    double minimumObservedPivotRatio = 0.0;
    double normalizedTrainingSse = std::numeric_limits<double>::quiet_NaN();

    bool succeeded() const noexcept {
        return reason == QuadraticPolynomialFitReason::None && expression.has_value();
    }
};

namespace genetik_quadratic_detail {
struct Monomial {
    std::vector<unsigned> powers;
    std::size_t degree = 0;
};

struct RankedFeature {
    std::size_t index = 0;
    double coefficient = 0.0;
    long double score = 0.0L;
};

inline constexpr std::size_t hardMaximumRows = 10'000;
inline constexpr std::size_t hardMaximumDimensions = 8;
inline constexpr std::size_t hardMaximumWorkspaceBytes = 64 * 1024 * 1024;
inline constexpr std::uint64_t hardMaximumWorkUnits = 100'000'000;

inline bool checkedAdd(std::size_t& total, std::size_t value) noexcept {
    if (value > std::numeric_limits<std::size_t>::max() - total)
        return false;
    total += value;
    return true;
}

inline bool checkedMultiply(std::size_t left, std::size_t right, std::size_t& result) noexcept {
    if (left != 0 && right > std::numeric_limits<std::size_t>::max() / left)
        return false;
    result = left * right;
    return true;
}

inline bool checkedWorkAdd(std::uint64_t& total, std::uint64_t amount,
                           std::uint64_t limit) noexcept {
    if (amount > limit || total > limit - amount)
        return false;
    total += amount;
    return true;
}

inline bool checkedWorkMultiply(std::uint64_t left, std::uint64_t right,
                                std::uint64_t& result) noexcept {
    if (left != 0 && right > std::numeric_limits<std::uint64_t>::max() / left)
        return false;
    result = left * right;
    return true;
}

inline std::optional<std::size_t> estimateWorkspace(std::size_t rows, std::size_t dimensions,
                                                    std::size_t columns,
                                                    std::size_t maximumNodes) noexcept {
    // At a QR peak, the double design and long-double QR copy coexist. Include
    // both row-vector arrays, their separately allocated row payloads and
    // allocator overhead, all response/work vectors, the monomial descriptors,
    // expression construction/evaluation scratch, 25% slack, and fixed metadata.
    std::size_t cells = 0, total = 0, bytes = 0, rowBytes = 0;
    if (!checkedMultiply(rows, columns, cells) ||
        !checkedMultiply(cells, sizeof(double) + sizeof(long double), bytes) ||
        !checkedAdd(total, bytes))
        return {};
    constexpr std::size_t rowAllocationAllowance = 64;
    if (!checkedAdd(rowBytes, sizeof(std::vector<double>)) ||
        !checkedAdd(rowBytes, sizeof(std::vector<long double>)) ||
        !checkedAdd(rowBytes, rowAllocationAllowance * 2) ||
        !checkedMultiply(rows, rowBytes, bytes) || !checkedAdd(total, bytes))
        return {};
    if (!checkedMultiply(rows, sizeof(double) + 2 * sizeof(long double), bytes) ||
        !checkedAdd(total, bytes) ||
        !checkedMultiply(columns, sizeof(double) + 3 * sizeof(long double) + sizeof(std::size_t),
                         bytes) ||
        !checkedAdd(total, bytes))
        return {};

    const std::size_t featureCount = columns - 1;
    std::size_t descriptorBytes = 0;
    if (!checkedMultiply(dimensions, sizeof(unsigned), descriptorBytes) ||
        !checkedAdd(descriptorBytes, sizeof(Monomial)) ||
        !checkedMultiply(featureCount, descriptorBytes, bytes) || !checkedAdd(total, bytes))
        return {};
    if (!checkedMultiply(maximumNodes, 8 * sizeof(ExpressionNode) + sizeof(double), bytes) ||
        !checkedAdd(total, bytes) || !checkedMultiply(maximumNodes, sizeof(double), bytes) ||
        !checkedAdd(total, bytes))
        return {};
    if (!checkedMultiply(total, 5, bytes))
        return {};
    bytes = bytes / 4 + (bytes % 4 != 0 ? 1 : 0);
    if (!checkedAdd(bytes, 32 * 1024))
        return {};
    return bytes;
}

inline bool addQrWorkBound(std::uint64_t& total, std::size_t rows, std::size_t columns) noexcept {
    // Exact upper bound for charge() calls in householderLeastSquaresDetailed:
    // data copy, pivot norm scans, reflector copy/norm, matrix and RHS updates,
    // and back substitution. The algorithm is column-pivoted Householder QR.
    std::uint64_t bound = 0;
    if (!checkedWorkMultiply(rows, columns + 1, bound))
        return false;
    std::uint64_t pivotAndUpdate = 0, reflectorAndRightHandSide = 0;
    for (std::size_t k = 0; k < columns; ++k) {
        std::uint64_t term = 0;
        if (!checkedWorkMultiply(static_cast<std::uint64_t>(columns - k),
                                 static_cast<std::uint64_t>(rows - k), term) ||
            !checkedWorkAdd(pivotAndUpdate, term, std::numeric_limits<std::uint64_t>::max()) ||
            !checkedWorkMultiply(static_cast<std::uint64_t>(rows - k), 4, term) ||
            !checkedWorkAdd(reflectorAndRightHandSide, term,
                            std::numeric_limits<std::uint64_t>::max()))
            return false;
    }
    if (!checkedWorkMultiply(pivotAndUpdate, 3, pivotAndUpdate) ||
        !checkedWorkAdd(bound, pivotAndUpdate, std::numeric_limits<std::uint64_t>::max()) ||
        !checkedWorkAdd(bound, reflectorAndRightHandSide,
                        std::numeric_limits<std::uint64_t>::max()))
        return false;
    std::uint64_t triangular = 0;
    if (!checkedWorkMultiply(static_cast<std::uint64_t>(columns),
                             static_cast<std::uint64_t>(columns + 1), triangular))
        return false;
    triangular = triangular / 2 + columns;
    return checkedWorkAdd(total, bound, std::numeric_limits<std::uint64_t>::max()) &&
           checkedWorkAdd(total, triangular, std::numeric_limits<std::uint64_t>::max());
}

inline std::optional<std::uint64_t> estimateMaximumWork(std::size_t rows, std::size_t dimensions,
                                                        std::size_t columns,
                                                        std::size_t maximumNodes) noexcept {
    if (maximumNodes == std::numeric_limits<std::size_t>::max())
        return {};
    std::uint64_t total = static_cast<std::uint64_t>(rows); // response scan
    const auto featureCount = columns - 1;
    std::uint64_t featureUnitsPerRow = 0;
    for (std::size_t i = 0; i < featureCount; ++i) {
        const std::size_t degree = i < dimensions ? 1 : 2;
        std::uint64_t term = static_cast<std::uint64_t>(2 * degree + 1);
        if (!checkedWorkAdd(featureUnitsPerRow, term, std::numeric_limits<std::uint64_t>::max()))
            return {};
    }
    std::uint64_t featureStage = 0, scaling = 0;
    if (!checkedWorkMultiply(static_cast<std::uint64_t>(rows), featureUnitsPerRow, featureStage) ||
        !checkedWorkMultiply(static_cast<std::uint64_t>(rows), static_cast<std::uint64_t>(columns),
                             scaling) ||
        !checkedWorkAdd(total, featureStage, std::numeric_limits<std::uint64_t>::max()) ||
        !checkedWorkAdd(total, scaling, std::numeric_limits<std::uint64_t>::max()) ||
        !addQrWorkBound(total, rows, columns))
        return {};

    // Ranking re-evaluates each feature; this includes those products and
    // deterministic pairwise tie/ordering work. All legal supported terms are
    // degree one or two.
    std::uint64_t ranking = 0, rankingRows = 0;
    if (!checkedWorkMultiply(static_cast<std::uint64_t>(featureCount),
                             static_cast<std::uint64_t>(featureCount), ranking))
        return {};
    for (std::size_t i = 0; i < featureCount; ++i) {
        const std::uint64_t units = static_cast<std::uint64_t>(rows) *
                                    static_cast<std::uint64_t>((i < dimensions ? 1 : 2) + 1);
        if (!checkedWorkAdd(rankingRows, units, std::numeric_limits<std::uint64_t>::max()))
            return {};
    }
    if (!checkedWorkAdd(ranking, rankingRows, std::numeric_limits<std::uint64_t>::max()) ||
        !checkedWorkAdd(total, ranking, std::numeric_limits<std::uint64_t>::max()))
        return {};

    // Worst legal support construction, placeholder replacement, basis
    // evaluation for every retained coefficient, a full-width second QR solve,
    // public-problem scoring and the scaled residual pass.
    std::uint64_t construction = 0, temporary = 0;
    if (!checkedWorkMultiply(static_cast<std::uint64_t>(featureCount),
                             static_cast<std::uint64_t>(featureCount), temporary) ||
        !checkedWorkMultiply(temporary, static_cast<std::uint64_t>(dimensions), construction) ||
        !checkedWorkMultiply(construction, static_cast<std::uint64_t>(maximumNodes + 1),
                             construction) ||
        !checkedWorkAdd(total, construction, std::numeric_limits<std::uint64_t>::max()))
        return {};
    const std::size_t coefficientColumns = std::min(columns, maximumNodes);
    std::uint64_t replacement = 0, basisEvaluation = 0, finalScore = 0;
    if (!checkedWorkMultiply(static_cast<std::uint64_t>(coefficientColumns), 3, replacement) ||
        !checkedWorkMultiply(replacement, static_cast<std::uint64_t>(maximumNodes), replacement) ||
        !checkedWorkMultiply(static_cast<std::uint64_t>(rows),
                             static_cast<std::uint64_t>(coefficientColumns), basisEvaluation) ||
        !checkedWorkMultiply(basisEvaluation, static_cast<std::uint64_t>(maximumNodes),
                             basisEvaluation) ||
        !checkedWorkMultiply(static_cast<std::uint64_t>(rows),
                             static_cast<std::uint64_t>(maximumNodes), finalScore) ||
        !checkedWorkAdd(total, replacement, std::numeric_limits<std::uint64_t>::max()) ||
        !checkedWorkAdd(total, basisEvaluation, std::numeric_limits<std::uint64_t>::max()) ||
        !addQrWorkBound(total, rows, coefficientColumns) ||
        !checkedWorkMultiply(finalScore, 2, finalScore) ||
        !checkedWorkAdd(total, finalScore, std::numeric_limits<std::uint64_t>::max()))
        return {};
    return total;
}

inline std::vector<Monomial> makeBasis(std::size_t dimensions) {
    const std::size_t count = dimensions + dimensions * (dimensions + 1) / 2;
    std::vector<Monomial> result;
    result.reserve(count);
    for (std::size_t variable = 0; variable < dimensions; ++variable) {
        Monomial item;
        item.powers.assign(dimensions, 0);
        item.powers[variable] = 1;
        item.degree = 1;
        result.push_back(std::move(item));
    }
    for (std::size_t left = 0; left < dimensions; ++left) {
        for (std::size_t right = left; right < dimensions; ++right) {
            Monomial item;
            item.powers.assign(dimensions, 0);
            ++item.powers[left];
            ++item.powers[right];
            item.degree = 2;
            result.push_back(std::move(item));
        }
    }
    return result;
}

inline std::optional<Expression> makeMonomial(const Monomial& feature, std::size_t dimensions,
                                              ExpressionLimits limits) {
    std::optional<Expression> result;
    for (std::size_t variable = 0; variable < dimensions; ++variable) {
        for (unsigned power = 0; power < feature.powers[variable]; ++power) {
            auto next = Expression::variable(variable, dimensions, limits);
            if (!result)
                result.emplace(std::move(next));
            else
                result.emplace(Expression::binary(ExpressionKind::Multiply, *result, next, limits));
        }
    }
    return result;
}

inline std::optional<Expression> materialize(const std::vector<Monomial>& features,
                                             const std::vector<std::size_t>& selected,
                                             const std::vector<double>& coefficients,
                                             bool hasIntercept, std::size_t dimensions,
                                             ExpressionLimits limits) {
    std::vector<Expression> terms;
    terms.reserve(selected.size() + (hasIntercept ? 1 : 0));
    if (hasIntercept)
        terms.push_back(
            Expression::constant(std::copysign(1.0, coefficients[0]), dimensions, limits));
    for (const auto featureIndex : selected) {
        auto monomial = makeMonomial(features[featureIndex], dimensions, limits);
        if (!monomial)
            return {};
        auto coefficient = Expression::constant(std::copysign(1.0, coefficients[featureIndex + 1]),
                                                dimensions, limits);
        terms.push_back(
            Expression::binary(ExpressionKind::Multiply, coefficient, *monomial, limits));
    }
    if (terms.empty())
        return {};
    while (terms.size() > 1) {
        std::vector<Expression> next;
        next.reserve((terms.size() + 1) / 2);
        for (std::size_t i = 0; i < terms.size(); i += 2) {
            if (i + 1 == terms.size())
                next.push_back(std::move(terms[i]));
            else
                next.push_back(
                    Expression::binary(ExpressionKind::Add, terms[i], terms[i + 1], limits));
        }
        terms = std::move(next);
    }
    return std::move(terms.front());
}

inline bool grammarAccepts(const Expression& expression, const ExpressionGrammar& grammar,
                           ExpressionLimits limits) {
    const auto nodes = expression.nodes();
    for (const auto& node : nodes) {
        if (node.kind() == ExpressionKind::Constant) {
            if (!std::isfinite(node.constantValue()) ||
                std::abs(node.constantValue()) > limits.maxAbsConstant)
                return false;
        } else if (node.kind() != ExpressionKind::Variable &&
                   (node.kind() != ExpressionKind::Add &&
                    node.kind() != ExpressionKind::Multiply)) {
            return false;
        }
        if (node.kind() == ExpressionKind::Add || node.kind() == ExpressionKind::Multiply) {
            if (std::find(grammar.operators.begin(), grammar.operators.end(), node.kind()) ==
                grammar.operators.end())
                return false;
        }
    }
    return expression.nodeCount() <= limits.maxNodes && expression.depth() <= limits.maxDepth;
}

// Binary64 MSE can round to zero even with large relative errors. Reuse
// the same evaluator and scale both norms before forming any squares.
inline std::optional<long double> normalizedResidual(const RegressionProblem& training,
                                                     const Expression& expression,
                                                     double responseScale) {
    int exponent = 0;
    std::frexp(responseScale, &exponent);
    const auto scaled = [exponent](double value) {
        return std::scalbn(static_cast<long double>(value), -exponent);
    };
    // Subtract a fixed origin before online centering for nearly flat targets.
    const auto origin = scaled(training.trainingRows().front().target);
    long double mean = 0.0L, centeredSquares = 0.0L, residualNorm = 0.0L;
    std::size_t count = 0;
    genetik_detail::EvaluationWorkspace workspace;
    for (const auto& row : training.trainingRows()) {
        const auto prediction = workspace.evaluate(expression, row.inputs);
        if (!prediction.valid())
            return {};
        const auto value = scaled(row.target) - origin;
        const auto delta = value - mean;
        ++count;
        mean += delta / static_cast<long double>(count);
        centeredSquares += delta * (value - mean);
        residualNorm = std::hypot(residualNorm, scaled(prediction.value() - row.target));
    }
    if (!(centeredSquares > 0.0L) || !std::isfinite(centeredSquares))
        return {};
    const auto ratio = residualNorm / std::sqrt(centeredSquares);
    return ratio * ratio;
}
} // namespace genetik_quadratic_detail

// Fits the complete degree-at-most-two monomial family to the training rows,
// deterministically retains a legal compact support, then refits that support.
// It never starts or modifies evolutionary search.
inline QuadraticPolynomialFitResult
fitQuadraticPolynomial(const RegressionProblem& training, const ExpressionGrammar& grammar,
                       const QuadraticPolynomialFitConfig& config = {}) {
    using Reason = QuadraticPolynomialFitReason;
    QuadraticPolynomialFitResult result;
    std::uint64_t work = 0;
    const auto decline = [&](Reason reason) {
        result.reason = reason;
        result.workUnits = work;
        return result;
    };

    if (typeid(training) != typeid(RegressionProblem) ||
        training.objective().loss != RegressionLoss::MeanSquaredError)
        return decline(Reason::UnsupportedObjective);
    if (config.maximumWorkUnits == 0 || config.maximumWorkspaceBytes == 0 ||
        config.maximumRows == 0 || config.maximumDimensions == 0 ||
        !std::isfinite(config.minimumPivotRatio) || config.minimumPivotRatio < 0.0 ||
        config.minimumPivotRatio > 1.0 || !std::isfinite(config.maximumNormalizedTrainingSse) ||
        config.maximumNormalizedTrainingSse < 0.0)
        return decline(Reason::InvalidSettings);

    const auto rows = training.trainingRows().size();
    const auto dimensions = training.dimensions();
    const auto limits = training.limits();
    const auto rowLimit = std::min(config.maximumRows, genetik_quadratic_detail::hardMaximumRows);
    const auto dimensionLimit =
        std::min(config.maximumDimensions, genetik_quadratic_detail::hardMaximumDimensions);
    const auto workspaceLimit =
        std::min(config.maximumWorkspaceBytes, genetik_quadratic_detail::hardMaximumWorkspaceBytes);
    const auto workLimit =
        std::min(config.maximumWorkUnits, genetik_quadratic_detail::hardMaximumWorkUnits);
    if (rows == 0 || dimensions == 0 || rows > rowLimit || dimensions > dimensionLimit)
        return decline(Reason::FeatureLimit);
    if (std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Add) ==
            grammar.operators.end() ||
        std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Multiply) ==
            grammar.operators.end())
        return decline(Reason::GrammarOrExpressionLimit);

    const auto columns = 1 + dimensions + dimensions * (dimensions + 1) / 2;
    result.featureCount = columns - 1;
    if (columns > rows)
        return decline(Reason::RankDeficient);
    const auto workspace =
        genetik_quadratic_detail::estimateWorkspace(rows, dimensions, columns, limits.maxNodes);
    const auto maximumWork =
        genetik_quadratic_detail::estimateMaximumWork(rows, dimensions, columns, limits.maxNodes);
    if (!workspace || !maximumWork)
        return decline(Reason::ResourceLimit);
    result.estimatedWorkspaceBytes = *workspace;
    result.estimatedWorkUnits = *maximumWork;
    if (*workspace > workspaceLimit || *maximumWork > workLimit)
        return decline(Reason::ResourceLimit);

    // The full bounded pipeline has passed conservative work and memory
    // preflight. Every stage below charges before it allocates or evaluates.
    if (!genetik_quadratic_detail::checkedWorkAdd(work, static_cast<std::uint64_t>(rows),
                                                  workLimit))
        return decline(Reason::ResourceLimit);
    double responseScale = 0.0;
    const double firstTarget = training.trainingRows().front().target;
    bool constantResponse = true;
    for (const auto& row : training.trainingRows()) {
        responseScale = std::max(responseScale, std::abs(row.target));
        constantResponse = constantResponse && row.target == firstTarget;
    }
    if (constantResponse)
        return decline(Reason::ConstantResponseUnsupported);
    if (!(responseScale > 0.0) || !std::isfinite(responseScale))
        return decline(Reason::NumericalFailure);

    const auto features = genetik_quadratic_detail::makeBasis(dimensions);
    std::uint64_t featureUnitsPerRow = 0;
    for (const auto& feature : features) {
        const auto perFeature = static_cast<std::uint64_t>(2 * feature.degree + 1);
        if (!genetik_quadratic_detail::checkedWorkAdd(featureUnitsPerRow, perFeature,
                                                      std::numeric_limits<std::uint64_t>::max()))
            return decline(Reason::ResourceLimit);
    }
    std::uint64_t featureUnits = 0, scalingUnits = 0;
    if (!genetik_quadratic_detail::checkedWorkMultiply(rows, featureUnitsPerRow, featureUnits) ||
        !genetik_quadratic_detail::checkedWorkMultiply(rows, columns, scalingUnits) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, featureUnits, workLimit) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, scalingUnits, workLimit))
        return decline(Reason::ResourceLimit);

    std::vector<std::vector<double>> design(rows, std::vector<double>(columns, 0.0));
    std::vector<double> targets(rows);
    std::vector<double> columnScales(columns, 0.0);
    columnScales[0] = 1.0;
    for (std::size_t rowIndex = 0; rowIndex < rows; ++rowIndex) {
        const auto& row = training.trainingRows()[rowIndex];
        design[rowIndex][0] = 1.0;
        targets[rowIndex] = row.target / responseScale;
        for (std::size_t featureIndex = 0; featureIndex < features.size(); ++featureIndex) {
            double value = 1.0;
            for (std::size_t variable = 0; variable < dimensions; ++variable)
                for (unsigned power = 0; power < features[featureIndex].powers[variable]; ++power)
                    value *= row.inputs[variable];
            if (!std::isfinite(value))
                return decline(Reason::NumericalFailure);
            design[rowIndex][featureIndex + 1] = value;
            columnScales[featureIndex + 1] =
                std::max(columnScales[featureIndex + 1], std::abs(value));
        }
    }
    for (std::size_t column = 1; column < columns; ++column) {
        if (!(columnScales[column] > 0.0) || !std::isfinite(columnScales[column]))
            return decline(Reason::RankDeficient);
    }
    for (std::size_t column = 0; column < columns; ++column)
        for (std::size_t row = 0; row < rows; ++row)
            design[row][column] /= columnScales[column];

    genetik_rational_detail::LeastSquaresResult firstFit;
    const auto firstSolveStart = work;
    try {
        firstFit = genetik_rational_detail::householderLeastSquaresDetailed(
            design, targets, rowLimit, 64, workspaceLimit, &work, workLimit);
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        result.firstSolveWorkUnits = work - firstSolveStart;
        return decline(Reason::ResourceLimit);
    } catch (const std::invalid_argument&) {
        result.firstSolveWorkUnits = work - firstSolveStart;
        return decline(Reason::RankDeficient);
    } catch (const std::overflow_error&) {
        result.firstSolveWorkUnits = work - firstSolveStart;
        return decline(Reason::NumericalFailure);
    }
    result.firstSolveWorkUnits = work - firstSolveStart;
    result.minimumObservedPivotRatio = firstFit.pivotRatio;
    if (!std::isfinite(firstFit.pivotRatio) || firstFit.pivotRatio < config.minimumPivotRatio)
        return decline(Reason::IllConditioned);
    for (std::size_t column = 0; column < columns; ++column) {
        firstFit.coefficients[column] *= responseScale / columnScales[column];
        if (!std::isfinite(firstFit.coefficients[column]))
            return decline(Reason::NumericalFailure);
    }
    std::vector<std::vector<double>>().swap(design);
    std::vector<double>().swap(targets);

    double coefficientScale = 0.0;
    for (const auto coefficient : firstFit.coefficients)
        coefficientScale = std::max(coefficientScale, std::abs(coefficient));
    const double zero =
        std::max(std::numeric_limits<double>::denorm_min(), coefficientScale * 1e-10);
    std::uint64_t rankingUnits = static_cast<std::uint64_t>(features.size()) * features.size();
    for (const auto& feature : features) {
        std::uint64_t featureRows = 0;
        if (!genetik_quadratic_detail::checkedWorkMultiply(
                rows, static_cast<std::uint64_t>(feature.degree + 1), featureRows) ||
            !genetik_quadratic_detail::checkedWorkAdd(rankingUnits, featureRows, workLimit))
            return decline(Reason::ResourceLimit);
    }
    if (!genetik_quadratic_detail::checkedWorkAdd(work, rankingUnits, workLimit))
        return decline(Reason::ResourceLimit);
    std::vector<genetik_quadratic_detail::RankedFeature> ranked;
    ranked.reserve(features.size());
    for (std::size_t featureIndex = 0; featureIndex < features.size(); ++featureIndex) {
        const auto coefficient = firstFit.coefficients[featureIndex + 1];
        if (std::abs(coefficient) <= zero)
            continue;
        long double squareSum = 0.0L;
        for (const auto& row : training.trainingRows()) {
            long double value = 1.0L;
            for (std::size_t variable = 0; variable < dimensions; ++variable)
                for (unsigned power = 0; power < features[featureIndex].powers[variable]; ++power)
                    value *= static_cast<long double>(row.inputs[variable]);
            squareSum += value * value;
        }
        const auto score = std::abs(static_cast<long double>(coefficient)) *
                           std::sqrt(squareSum / static_cast<long double>(rows));
        if (!std::isfinite(score))
            return decline(Reason::NumericalFailure);
        ranked.push_back({featureIndex, coefficient, score});
    }
    std::stable_sort(ranked.begin(), ranked.end(), [](const auto& left, const auto& right) {
        if (left.score != right.score)
            return left.score > right.score;
        return left.index < right.index;
    });

    const auto intercept = firstFit.coefficients[0];
    const bool hasIntercept = std::abs(intercept) > zero;
    auto modelCoefficients = firstFit.coefficients;
    if (!hasIntercept)
        modelCoefficients[0] = 0.0;
    std::vector<std::size_t> selected;
    selected.reserve(ranked.size());
    std::size_t estimatedNodes = hasIntercept ? 1 : 0;
    for (const auto& candidate : ranked) {
        const auto termNodes = 2 * features[candidate.index].degree + 1;
        const auto proposed =
            estimatedNodes + termNodes + ((selected.empty() && !hasIntercept) ? 0 : 1);
        if (proposed <= limits.maxNodes) {
            selected.push_back(candidate.index);
            estimatedNodes = proposed;
        }
    }
    if (selected.empty())
        return decline(Reason::GrammarOrExpressionLimit);
    std::uint64_t constructionBase = 0, constructionUnits = 0;
    if (!genetik_quadratic_detail::checkedWorkMultiply(selected.size(), selected.size(),
                                                       constructionBase) ||
        !genetik_quadratic_detail::checkedWorkMultiply(constructionBase, dimensions,
                                                       constructionUnits) ||
        !genetik_quadratic_detail::checkedWorkMultiply(constructionUnits, limits.maxNodes + 1,
                                                       constructionUnits) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, constructionUnits, workLimit))
        return decline(Reason::ResourceLimit);

    // The temporary basis uses unit coefficients only to expose each linear
    // coefficient to the second solve. Final output is rebuilt under the
    // caller's actual constant bound before public validation and scoring.
    auto scratchLimits = limits;
    scratchLimits.maxAbsConstant = std::max(1.0, limits.maxAbsConstant);
    std::optional<Expression> scaffold;
    try {
        scaffold = genetik_quadratic_detail::materialize(features, selected, modelCoefficients,
                                                         hasIntercept, dimensions, scratchLimits);
    } catch (const std::length_error&) {
        return decline(Reason::GrammarOrExpressionLimit);
    }
    if (!scaffold)
        return decline(Reason::GrammarOrExpressionLimit);
    result.retainedFeatures = selected.size();
    const auto scaffoldNodes = scaffold->nodes();
    std::vector<std::size_t> constantNodes;
    constantNodes.reserve(selected.size() + (hasIntercept ? 1 : 0));
    for (std::size_t index = 0; index < scaffoldNodes.size(); ++index)
        if (scaffoldNodes[index].kind() == ExpressionKind::Constant)
            constantNodes.push_back(index);
    if (constantNodes.empty() || constantNodes.size() > rows)
        return decline(Reason::RankDeficient);

    std::uint64_t replacementUnits = 0, basisEvaluationUnits = 0;
    if (!genetik_quadratic_detail::checkedWorkMultiply(constantNodes.size(), 3, replacementUnits) ||
        !genetik_quadratic_detail::checkedWorkMultiply(replacementUnits, scaffold->nodeCount(),
                                                       replacementUnits) ||
        !genetik_quadratic_detail::checkedWorkMultiply(rows, constantNodes.size(),
                                                       basisEvaluationUnits) ||
        !genetik_quadratic_detail::checkedWorkMultiply(basisEvaluationUnits, scaffold->nodeCount(),
                                                       basisEvaluationUnits) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, replacementUnits, workLimit) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, basisEvaluationUnits, workLimit))
        return decline(Reason::ResourceLimit);

    auto zeroExpression = *scaffold;
    for (const auto nodeIndex : constantNodes)
        zeroExpression = zeroExpression.withConstant(nodeIndex, 0.0);
    std::vector<std::vector<double>> refitDesign(rows,
                                                 std::vector<double>(constantNodes.size(), 0.0));
    for (std::size_t coefficientIndex = 0; coefficientIndex < constantNodes.size();
         ++coefficientIndex) {
        const auto basisExpression =
            zeroExpression.withConstant(constantNodes[coefficientIndex], 1.0);
        for (std::size_t rowIndex = 0; rowIndex < rows; ++rowIndex) {
            const auto prediction =
                basisExpression.evaluate(training.trainingRows()[rowIndex].inputs);
            if (!prediction.valid() || !std::isfinite(prediction.value()))
                return decline(Reason::NumericalFailure);
            refitDesign[rowIndex][coefficientIndex] = prediction.value();
        }
    }
    std::vector<double> refitTargets;
    refitTargets.reserve(rows);
    for (const auto& row : training.trainingRows())
        refitTargets.push_back(row.target);

    genetik_rational_detail::LeastSquaresResult refit;
    const auto refitStartWork = work;
    try {
        refit = genetik_rational_detail::householderLeastSquaresDetailed(
            refitDesign, refitTargets, rowLimit, 64, workspaceLimit, &work, workLimit);
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        result.refitWorkUnits = work - refitStartWork;
        return decline(Reason::ResourceLimit);
    } catch (const std::invalid_argument&) {
        result.refitWorkUnits = work - refitStartWork;
        return decline(Reason::RankDeficient);
    } catch (const std::overflow_error&) {
        result.refitWorkUnits = work - refitStartWork;
        return decline(Reason::NumericalFailure);
    }
    result.refitWorkUnits = work - refitStartWork;
    result.minimumObservedPivotRatio = std::min(result.minimumObservedPivotRatio, refit.pivotRatio);
    if (!std::isfinite(refit.pivotRatio) || refit.pivotRatio < config.minimumPivotRatio)
        return decline(Reason::IllConditioned);

    auto fitted = zeroExpression;
    for (std::size_t coefficientIndex = 0; coefficientIndex < constantNodes.size();
         ++coefficientIndex) {
        const auto coefficient = refit.coefficients[coefficientIndex];
        if (!std::isfinite(coefficient))
            return decline(Reason::NumericalFailure);
        if (std::abs(coefficient) > limits.maxAbsConstant)
            return decline(Reason::CoefficientLimit);
        fitted = fitted.withConstant(constantNodes[coefficientIndex], coefficient);
    }

    Expression checked = training.checkedExpression(fitted);
    if (!genetik_quadratic_detail::grammarAccepts(checked, grammar, limits))
        return decline(Reason::GrammarOrExpressionLimit);
    const auto nodeCount = checked.nodeCount();
    std::uint64_t publicScoreUnits = 0;
    if (!genetik_quadratic_detail::checkedWorkMultiply(rows, nodeCount, publicScoreUnits) ||
        !genetik_quadratic_detail::checkedWorkAdd(work, publicScoreUnits, workLimit))
        return decline(Reason::ResourceLimit);
    std::uint64_t scoredRows = 0;
    RegressionSupplementalWork scoredWork;
    const auto metrics = training.measureWithWork(checked, &scoredRows, scoredWork);
    result.scoringRows = scoredRows;
    result.scoringArithmeticOperations = scoredWork.mathematicalOperations;
    if (metrics.loss.state() != FitnessState::Valid || !std::isfinite(metrics.loss.score()))
        return decline(Reason::NumericalFailure);

    if (!genetik_quadratic_detail::checkedWorkAdd(work, publicScoreUnits, workLimit))
        return decline(Reason::ResourceLimit);
    const auto normalized =
        genetik_quadratic_detail::normalizedResidual(training, checked, responseScale);
    if (!normalized)
        return decline(Reason::NumericalFailure);
    result.normalizedTrainingSse = static_cast<double>(*normalized);
    if (!std::isfinite(*normalized) ||
        *normalized > static_cast<long double>(config.maximumNormalizedTrainingSse) ||
        (config.maximumNormalizedTrainingSse == 0.0 && metrics.maxAbsoluteError != 0.0))
        return decline(Reason::ResidualRejected);

    result.nodes = checked.nodeCount();
    result.depth = checked.depth();
    result.expression.emplace(std::move(checked));
    result.reason = Reason::None;
    result.workUnits = work;
    return result;
}
