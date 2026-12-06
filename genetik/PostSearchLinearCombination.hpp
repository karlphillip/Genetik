#pragma once

#include "RationalFunctionRegression.hpp"
#include "SymbolicRegression.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct PostSearchCombinationConfig {
    std::size_t maximumCandidatePool = 32;
    std::size_t maximumPairsConsidered = 256;
    std::size_t maximumRows = 10'000;
    std::size_t maximumWorkspaceBytes = 32 * 1024 * 1024;
    std::uint64_t maximumWorkUnits = 1'000'000;
    std::optional<FiniteBox> certificationDomain;
};

struct PostSearchCombinationWork {
    std::size_t candidatesSeen = 0;
    std::size_t candidatePoolSize = 0;
    std::size_t duplicateTermsRemoved = 0;
    std::size_t invalidTermsSkipped = 0;
    std::size_t uncertifiedDomainTermsSkipped = 0;
    std::size_t singleTermFits = 0;
    std::size_t twoTermFits = 0;
    std::size_t pairsConsidered = 0;
    std::size_t rankDeficientFits = 0;
    std::size_t combinationsScored = 0;
    std::size_t invalidCombinationScores = 0;
    std::size_t expressionBuildRejections = 0;
    std::uint64_t grammarValidationUnits = 0;
    std::uint64_t termEvaluationUnits = 0;
    std::uint64_t targetPreparationUnits = 0;
    std::uint64_t designPreparationUnits = 0;
    std::uint64_t leastSquaresWorkUnits = 0;
    std::uint64_t scoreEvaluationUnits = 0;
    std::uint64_t totalWorkUnits = 0;
    bool candidatePoolTruncated = false;
    bool workLimitReached = false;
};

struct LinearCombinationModel {
    Expression expression;
    double trainingMSE = 0.0;
    double intercept = 0.0;
    std::vector<Expression> terms;
    std::vector<double> coefficients;
};

struct PostSearchCombinationResult {
    std::optional<Expression> originalWinner;
    std::optional<double> originalTrainingMSE;
    std::optional<LinearCombinationModel> bestCombined;
    std::optional<Expression> selectedExpression;
    std::optional<double> selectedTrainingMSE;
    bool replacedIncumbent = false;
    std::string status = "no_candidates";
    PostSearchCombinationWork work;
};

namespace post_search_combination_detail {

inline void charge(PostSearchCombinationWork& work, std::uint64_t units, std::uint64_t limit) {
    if (units > limit - work.totalWorkUnits)
        throw genetik_rational_detail::LeastSquaresWorkLimitExceeded();
    work.totalWorkUnits += units;
}

inline std::optional<std::uint64_t> expressionEvaluationBound(const Expression& expression) {
    const auto arithmetic = expression.arithmeticCost();
    if (arithmetic >= std::numeric_limits<std::uint64_t>::max())
        return {};
    return 1 + static_cast<std::uint64_t>(arithmetic);
}

inline bool constantAllowed(double value, const ExpressionGrammar& grammar) {
    if (std::find(grammar.constants.begin(), grammar.constants.end(), value) !=
        grammar.constants.end())
        return true;
    return grammar.continuousProbability > 0.0 && value >= grammar.continuousLower &&
           (value < grammar.continuousUpper ||
            (grammar.continuousLower == grammar.continuousUpper &&
             value == grammar.continuousLower));
}

inline bool exponentLiteralAllowed(double value, const ExpressionGrammar& grammar) {
    return std::find(grammar.realExponents.begin(), grammar.realExponents.end(), value) !=
           grammar.realExponents.end();
}

inline bool expressionAllowed(const Expression& expression, const ExpressionGrammar& grammar) {
    if (!genetik_detail::extendedGrammarAccepts(expression, grammar))
        return false;
    const auto nodes = expression.nodes();
    for (std::size_t index = 0; index < nodes.size(); ++index) {
        const auto& node = nodes[index];
        const auto kind = node.kind();
        if (kind == ExpressionKind::Variable)
            continue;
        if (kind == ExpressionKind::Constant) {
            // In postfix Pow expressions, the immediately preceding literal is
            // the exponent. Admit it from the exponent source without making
            // that value available as an ordinary fitted coefficient.
            const bool isExponent =
                index + 1 < nodes.size() && nodes[index + 1].kind() == ExpressionKind::Pow;
            if (!(isExponent && exponentLiteralAllowed(node.constantValue(), grammar)) &&
                !constantAllowed(node.constantValue(), grammar))
                return false;
            continue;
        }
        if (isCustomScalarOperator(kind)) {
            const auto& id = node.customOperator().id;
            const auto found =
                std::find_if(grammar.customOperators.begin(), grammar.customOperators.end(),
                             [&](const auto& op) {
                                 return op.id == id && op.arity == node.customOperator().arity;
                             });
            if (found == grammar.customOperators.end())
                return false;
            continue;
        }
        if (std::find(grammar.operators.begin(), grammar.operators.end(), kind) ==
            grammar.operators.end())
            return false;
        if (expressionPowerMetadata(kind)) {
            const auto& source = kind == ExpressionKind::NegativePowi ? grammar.negativeExponents
                                                                      : grammar.exponents;
            if (std::find(source.begin(), source.end(), node.exponent()) == source.end())
                return false;
        }
    }
    return true;
}

inline bool checkedAdd(std::size_t left, std::size_t right, std::size_t& result) {
    if (right > std::numeric_limits<std::size_t>::max() - left)
        return false;
    result = left + right;
    return true;
}

inline bool checkedMultiply(std::size_t left, std::size_t right, std::size_t& result) {
    if (left != 0 && right > std::numeric_limits<std::size_t>::max() / left)
        return false;
    result = left * right;
    return true;
}

inline bool workspaceFits(std::size_t rows, std::size_t termCount, std::size_t columns,
                          std::size_t byteLimit) {
    // All term prediction vectors and targets remain live while a design and
    // the Householder solver's matrix, RHS, reflector, and small work vectors
    // are allocated. Count both row-vector tables and each matrix's element
    // buffer, along with the solver's simultaneously live row buffers.
    std::size_t predictions = 0, targets = 0, designCells = 0, designBytes = 0;
    std::size_t solverCells = 0, solverBytes = 0, solverVectors = 0, designVectors = 0, total = 0;
    if (!checkedMultiply(termCount, rows, predictions) ||
        !checkedMultiply(predictions, sizeof(double), predictions) ||
        !checkedMultiply(rows, sizeof(double), targets) ||
        !checkedMultiply(rows, columns, designCells) ||
        !checkedMultiply(designCells, sizeof(double), designBytes) ||
        (columns != 0 && (!checkedMultiply(rows, sizeof(std::vector<long double>), solverVectors) ||
                          !checkedMultiply(rows, sizeof(std::vector<double>), designVectors))) ||
        !checkedMultiply(rows, columns, solverCells) ||
        !checkedMultiply(solverCells, sizeof(long double), solverBytes))
        return false;
    std::size_t solverRhs = 0, solverReflector = 0;
    if (!checkedMultiply(rows, 2 * sizeof(long double), solverRhs) ||
        !checkedAdd(solverBytes, solverRhs, solverBytes) ||
        !checkedMultiply(columns, sizeof(std::size_t) + 2 * sizeof(long double) + sizeof(double),
                         solverReflector) ||
        !checkedAdd(solverBytes, solverReflector, solverBytes) ||
        !checkedAdd(solverBytes, solverVectors, solverBytes) ||
        !checkedAdd(designBytes, designVectors, designBytes) ||
        !checkedAdd(predictions, targets, total) || !checkedAdd(total, designBytes, total) ||
        !checkedAdd(total, solverBytes, total))
        return false;
    return total <= byteLimit;
}

inline std::optional<Expression> build(const std::vector<Expression>& terms,
                                       const std::vector<double>& coefficients, double intercept,
                                       std::size_t dimensions, ExpressionLimits limits,
                                       const ExpressionGrammar& grammar,
                                       PostSearchCombinationWork& work,
                                       std::uint64_t maximumWorkUnits) {
    if (terms.empty() || terms.size() != coefficients.size() ||
        std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Add) ==
            grammar.operators.end() ||
        std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Multiply) ==
            grammar.operators.end() ||
        !constantAllowed(intercept, grammar))
        return {};
    try {
        auto result = Expression::constant(intercept, dimensions, limits);
        for (std::size_t i = 0; i < terms.size(); ++i) {
            if (!constantAllowed(coefficients[i], grammar))
                return {};
            auto coefficient = Expression::constant(coefficients[i], dimensions, limits);
            auto scaled =
                Expression::binary(ExpressionKind::Multiply, coefficient, terms[i], limits);
            result = Expression::binary(ExpressionKind::Add, result, scaled, limits);
        }
        charge(work, static_cast<std::uint64_t>(result.nodeCount()), maximumWorkUnits);
        if (!expressionAllowed(result, grammar))
            return {};
        return result;
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        throw;
    } catch (const std::length_error&) {
        return {};
    }
}

struct EvaluatedTerm {
    Expression expression;
    std::vector<double> values;
};

} // namespace post_search_combination_detail

// Select and fit only from the ordinary search's already-scored incumbent and
// returned Pareto frontier. The target, rows, grammar, and work limits are
// training-only. The ordinary winner is always retained in the result.
inline PostSearchCombinationResult
postSearchLinearCombination(const SymbolicRegressionResult& search,
                            const RegressionProblem& training, const ExpressionGrammar& grammar,
                            PostSearchCombinationConfig config = {}) {
    using namespace post_search_combination_detail;
    if (training.objective().loss != RegressionLoss::MeanSquaredError)
        throw std::invalid_argument("post-search linear combination requires ordinary MSE");
    if (!config.maximumCandidatePool || !config.maximumRows || !config.maximumWorkspaceBytes ||
        !config.maximumWorkUnits)
        throw std::invalid_argument("post-search combination limits must be positive");
    genetik_detail::validateExpressionGrammar(training.dimensions(), training.limits(), grammar);

    PostSearchCombinationResult result;
    auto& work = result.work;
    if (search.best && search.best->fitnessState() == FitnessState::Valid) {
        genetik_selection_detail::validateMSEOrigin(*search.best, training);
        if (search.best->fitness() < 0.0 || !std::isfinite(search.best->fitness()))
            throw std::invalid_argument("ordinary winner does not contain finite MSE");
        result.originalWinner = search.best->expression();
        result.originalTrainingMSE = search.best->fitness();
        result.selectedExpression = result.originalWinner;
        result.selectedTrainingMSE = result.originalTrainingMSE;
    }
    if (training.trainingRows().size() > config.maximumRows) {
        work.workLimitReached = true;
        result.status = "resource_limit";
        return result;
    }

    std::vector<Expression> pool;
    bool recordLimitReached = false;
    const auto append = [&](const ExpressionCandidate& candidate, double recordedLoss) {
        if (work.candidatesSeen >= config.maximumCandidatePool) {
            work.candidatePoolTruncated = true;
            recordLimitReached = true;
            return;
        }
        ++work.candidatesSeen;
        if (candidate.fitnessState() != FitnessState::Valid) {
            ++work.invalidTermsSkipped;
            return;
        }
        genetik_selection_detail::validateMSEOrigin(candidate, training);
        if (recordedLoss != candidate.fitness() || !std::isfinite(recordedLoss) ||
            recordedLoss < 0.0)
            throw std::invalid_argument("candidate archive score is not its training MSE");
        const auto expression = training.checkedExpression(candidate.expression());
        const auto validationUnits = static_cast<std::uint64_t>(expression.nodeCount());
        try {
            charge(work, validationUnits, config.maximumWorkUnits);
        } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
            work.workLimitReached = true;
            recordLimitReached = true;
            return;
        }
        work.grammarValidationUnits += validationUnits;
        if (!expressionAllowed(expression, grammar))
            return;
        if (config.certificationDomain && genetik_selection_detail::certifyOriginalDivisors(
                                              expression, *config.certificationDomain)
                                                  .status != DivisionDomainStatus::Certified) {
            ++work.uncertifiedDomainTermsSkipped;
            return;
        }
        if (std::any_of(pool.begin(), pool.end(), [&](const Expression& old) {
                return old.sameRepresentation(expression);
            })) {
            ++work.duplicateTermsRemoved;
            return;
        }
        if (pool.size() == config.maximumCandidatePool) {
            work.candidatePoolTruncated = true;
            return;
        }
        pool.push_back(expression);
    };
    if (search.best && search.best->fitnessState() == FitnessState::Valid)
        append(*search.best, search.best->fitness());
    for (const auto& point : search.paretoFrontier) {
        if (recordLimitReached)
            break;
        append(point.candidate, point.predictionLoss);
    }
    work.candidatePoolSize = pool.size();
    if (work.workLimitReached) {
        result.status = "resource_limit";
        return result;
    }
    if (pool.empty()) {
        result.status = result.originalWinner ? "no_eligible_terms" : "no_candidates";
        return result;
    }

    const auto rows = training.trainingRows().size();
    std::vector<EvaluatedTerm> terms;
    if (!workspaceFits(rows, pool.size(), 0, config.maximumWorkspaceBytes)) {
        work.workLimitReached = true;
        result.status = "resource_limit";
        return result;
    }
    terms.reserve(pool.size());
    for (auto& expression : pool) {
        EvaluatedTerm term{expression, {}};
        term.values.reserve(rows);
        bool valid = true;
        for (const auto& row : training.trainingRows()) {
            const auto evaluationBound = expressionEvaluationBound(expression);
            if (!evaluationBound ||
                *evaluationBound > config.maximumWorkUnits - work.totalWorkUnits) {
                work.workLimitReached = true;
                result.status = "resource_limit";
                return result;
            }
            const auto value = expression.evaluate(row.inputs);
            const auto units = 1 + static_cast<std::uint64_t>(value.arithmeticOperations());
            if (units > config.maximumWorkUnits - work.totalWorkUnits) {
                work.workLimitReached = true;
                result.status = "resource_limit";
                return result;
            }
            charge(work, units, config.maximumWorkUnits);
            work.termEvaluationUnits += units;
            if (!value.valid()) {
                valid = false;
                break;
            }
            term.values.push_back(value.value());
        }
        if (valid && term.values.size() == rows)
            terms.push_back(std::move(term));
        else
            ++work.invalidTermsSkipped;
    }

    std::vector<double> targets;
    if (!workspaceFits(rows, terms.size(), 0, config.maximumWorkspaceBytes)) {
        work.workLimitReached = true;
        result.status = "resource_limit";
        return result;
    }
    targets.reserve(rows);
    for (const auto& row : training.trainingRows()) {
        if (work.totalWorkUnits == config.maximumWorkUnits) {
            work.workLimitReached = true;
            result.status = "resource_limit";
            return result;
        }
        charge(work, 1, config.maximumWorkUnits);
        ++work.targetPreparationUnits;
        targets.push_back(row.target);
    }
    const auto consider = [&](std::size_t first, std::optional<std::size_t> second,
                              PostSearchCombinationResult& output) -> bool {
        const std::size_t columns = second ? 3 : 2;
        if (rows < columns)
            return true;
        if (second) {
            if (work.pairsConsidered >= config.maximumPairsConsidered) {
                output.status = "pair_limit";
                return false;
            }
            ++work.pairsConsidered;
            ++work.twoTermFits;
        } else
            ++work.singleTermFits;
        if (!workspaceFits(rows, terms.size(), columns, config.maximumWorkspaceBytes)) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        std::vector<std::vector<double>> design(rows, std::vector<double>(columns, 0.0));
        for (std::size_t row = 0; row < rows; ++row) {
            try {
                charge(work, static_cast<std::uint64_t>(columns), config.maximumWorkUnits);
            } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
                work.workLimitReached = true;
                output.status = "resource_limit";
                return false;
            }
            work.designPreparationUnits += static_cast<std::uint64_t>(columns);
            design[row][0] = 1.0;
            design[row][1] = terms[first].values[row];
            if (second)
                design[row][2] = terms[*second].values[row];
        }
        std::vector<double> coefficients;
        const auto before = work.totalWorkUnits;
        try {
            coefficients = genetik_rational_detail::householderLeastSquaresDetailed(
                               design, targets, config.maximumRows, 3, config.maximumWorkspaceBytes,
                               &work.totalWorkUnits, config.maximumWorkUnits)
                               .coefficients;
            work.leastSquaresWorkUnits += work.totalWorkUnits - before;
        } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
            work.leastSquaresWorkUnits += work.totalWorkUnits - before;
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        } catch (const std::invalid_argument&) {
            work.leastSquaresWorkUnits += work.totalWorkUnits - before;
            ++work.rankDeficientFits;
            return true;
        } catch (const std::length_error&) {
            work.leastSquaresWorkUnits += work.totalWorkUnits - before;
            output.status = "resource_limit";
            work.workLimitReached = true;
            return false;
        }
        const double intercept = coefficients[0];
        std::vector<Expression> selectedTerms{terms[first].expression};
        std::vector<double> selectedCoefficients{coefficients[1]};
        if (second) {
            selectedTerms.push_back(terms[*second].expression);
            selectedCoefficients.push_back(coefficients[2]);
        }
        std::optional<Expression> expression;
        try {
            expression =
                build(selectedTerms, selectedCoefficients, intercept, training.dimensions(),
                      training.limits(), grammar, work, config.maximumWorkUnits);
        } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        if (!expression) {
            ++work.expressionBuildRejections;
            return true;
        }
        const auto scoreRow = expressionEvaluationBound(*expression);
        if (!scoreRow || rows > std::numeric_limits<std::uint64_t>::max() / *scoreRow) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        const auto maximumScoreUnits = static_cast<std::uint64_t>(rows) * *scoreRow;
        if (maximumScoreUnits > config.maximumWorkUnits - work.totalWorkUnits) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        ++work.combinationsScored;
        std::uint64_t rowAttempts = 0;
        RegressionSupplementalWork supplemental;
        const auto measured = training.measureWithWork(*expression, &rowAttempts, supplemental);
        if (supplemental.mathematicalOperations >
            std::numeric_limits<std::uint64_t>::max() - rowAttempts) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        const auto scoreUnits = rowAttempts + supplemental.mathematicalOperations;
        if (scoreUnits > config.maximumWorkUnits - work.totalWorkUnits) {
            work.workLimitReached = true;
            output.status = "resource_limit";
            return false;
        }
        charge(work, scoreUnits, config.maximumWorkUnits);
        work.scoreEvaluationUnits += scoreUnits;
        if (measured.loss.state() != FitnessState::Valid) {
            ++work.invalidCombinationScores;
            return true;
        }
        LinearCombinationModel model{*expression, measured.loss.score(), intercept,
                                     std::move(selectedTerms), std::move(selectedCoefficients)};
        const auto better = [&](const LinearCombinationModel& left,
                                const LinearCombinationModel& right) {
            if (left.trainingMSE != right.trainingMSE)
                return left.trainingMSE < right.trainingMSE;
            if (left.expression.nodeCount() != right.expression.nodeCount())
                return left.expression.nodeCount() < right.expression.nodeCount();
            return left.expression.toString() < right.expression.toString();
        };
        if (!output.bestCombined || better(model, *output.bestCombined))
            output.bestCombined = std::move(model);
        return true;
    };

    // Always evaluate every eligible singleton. The pair budget is only for
    // two-term models and cannot starve the cheaper intercept-plus-one fits.
    for (std::size_t i = 0; i < terms.size(); ++i) {
        if (!consider(i, std::nullopt, result) || result.status == "resource_limit")
            break;
    }
    if (result.status != "resource_limit") {
        for (std::size_t i = 0; i < terms.size(); ++i) {
            for (std::size_t j = i + 1; j < terms.size(); ++j) {
                if (!consider(i, j, result))
                    break;
            }
            if (result.status == "resource_limit" || result.status == "pair_limit")
                break;
        }
    }
    if (result.status != "resource_limit" && result.bestCombined && result.originalTrainingMSE &&
        result.bestCombined->trainingMSE < *result.originalTrainingMSE) {
        result.selectedExpression = result.bestCombined->expression;
        result.selectedTrainingMSE = result.bestCombined->trainingMSE;
        result.replacedIncumbent = true;
    } else if (!result.originalWinner && result.bestCombined && result.status != "resource_limit") {
        result.selectedExpression = result.bestCombined->expression;
        result.selectedTrainingMSE = result.bestCombined->trainingMSE;
    }
    if (result.status == "no_candidates")
        result.status = result.bestCombined ? "complete" : "no_improvement";
    else if (result.status != "resource_limit" && result.status != "pair_limit")
        result.status = result.replacedIncumbent ? "improved" : "no_improvement";
    return result;
}
