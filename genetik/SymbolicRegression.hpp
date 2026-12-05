#pragma once
#include "ExpressionVariation.hpp"
#include "ConstantFitting.hpp"
#include "GeneticAlgorithm.hpp"
#include "Population.hpp"
#include "SymbolicSelection.hpp"
#include "PolynomialBounds.hpp"

#include <type_traits>
#include <functional>
#include <bit>
#include <cstdint>
#include <map>

// Optional snapshot of a committed search state. The callback receives the
// already-scored best-so-far member and committed population; it must not alter
// search state. Returning true requests cancellation at that committed
// boundary (including generation zero after initialization). The result keeps
// the incumbent and committed generation counters. The default empty callback
// preserves ordinary search behavior.
struct SymbolicRegressionSnapshot {
    std::uint64_t generation;
    ExpressionCandidate best;
    std::vector<ExpressionCandidate> committedCandidates;
    SymbolicRegressionSnapshot(std::uint64_t g, ExpressionCandidate b,
                               std::vector<ExpressionCandidate> candidates)
        : generation(g), best(std::move(b)), committedCandidates(std::move(candidates)) {}
};

struct InitialExpressionBatch {
    std::vector<Expression> expressions;
    std::uint64_t workUnits = 0;
    std::string status = "success", detail;
};

struct ResidualAdditiveProposalConfig {
    double probability = 0.15;
    ConstantFitConfig fitting = [] {
        ConstantFitConfig value;
        value.method = ConstantFitMethod::LevenbergMarquardt;
        value.maxLossAttempts = 64;
        value.levenbergMarquardt.maxObjectiveEvaluations = 64;
        value.levenbergMarquardt.maxJacobianEvaluations = 64;
        value.levenbergMarquardt.maxIterations = 64;
        value.levenbergMarquardt.maxMathematicalOperations = 1'000'000;
        return value;
    }();
};

struct ResidualProposalStatistics {
    std::uint64_t attempts = 0, generated = 0, fitted = 0, useful = 0;
    std::uint64_t grammarOrLimitRejections = 0, invalidFits = 0, fittingLossAttempts = 0;
    std::uint64_t proposalNodeVisits = 0, fittingRowAttempts = 0;
    LMWork optimizerWork{};
    std::string winnerLineage = "unavailable";
};

// Build and fit the mechanism's complete additive tree. This public helper is
// useful for deterministic mechanism tests with a supplied parent and term;
// ordinary search calls the same path with an ordinary grammar draw.
struct ResidualAdditiveProposal {
    Expression startingExpression;
    ConstantFitResult fit;
};
inline std::pair<Expression, std::size_t> makeResidualAdditiveExpression(const Expression& parent,
                                                                         const Expression& term,
                                                                         ExpressionLimits limits) {
    if (parent.variableCount() != term.variableCount())
        throw std::invalid_argument("residual additive term schema differs from parent");
    const auto parentNodes = parent.nodes();
    const auto termNodes = term.nodes();
    std::vector<ExpressionNode> nodes;
    nodes.reserve(parentNodes.size() + termNodes.size() + 3);
    nodes.insert(nodes.end(), parentNodes.begin(), parentNodes.end());
    nodes.insert(nodes.end(), termNodes.begin(), termNodes.end());
    const std::size_t coefficient = nodes.size();
    nodes.push_back(ExpressionNode::constant(0.0));
    nodes.push_back(ExpressionNode::binary(ExpressionKind::Multiply));
    nodes.push_back(ExpressionNode::binary(ExpressionKind::Add));
    return {Expression(nodes, parent.variableCount(), limits), coefficient};
}
inline ResidualAdditiveProposal fitResidualAdditiveTerm(const Expression& parent,
                                                        const Expression& term,
                                                        TrainingObjective& objective,
                                                        const ConstantFitConfig& config = {}) {
    const auto checkedParent = objective.problem()->checkedExpression(parent);
    const auto checkedTerm = objective.problem()->checkedExpression(term);
    if (checkedParent.variableCount() != checkedTerm.variableCount())
        throw std::invalid_argument("residual additive term schema differs from parent");
    auto [proposed, coefficient] =
        makeResidualAdditiveExpression(checkedParent, checkedTerm, objective.problem()->limits());
    const std::array<std::size_t, 1> selected{coefficient};
    auto boundedConfig = config;
    boundedConfig.lower =
        std::max(boundedConfig.lower, -objective.problem()->limits().maxAbsConstant);
    boundedConfig.upper =
        std::min(boundedConfig.upper, objective.problem()->limits().maxAbsConstant);
    if (boundedConfig.lower > 0 || boundedConfig.upper < 0 ||
        boundedConfig.lower > boundedConfig.upper)
        throw std::invalid_argument(
            "residual coefficient bounds must include zero and an admissible value");
    auto fit = fitSelectedConstants(proposed, objective, selected, boundedConfig);
    return {std::move(proposed), std::move(fit)};
}
using InitialExpressionProvider =
    std::function<InitialExpressionBatch(const RegressionProblem&, std::size_t, std::uint64_t)>;

struct SymbolicRegressionConfig {
    std::size_t population = 128;
    std::uint32_t maxGenerationAttempts = 250;
    std::uint64_t maxEvaluations = 32128;
    std::size_t elites = 2;
    float crossoverRate = .9f, mutationRate = .35f;
    ExpressionGrammar grammar;
    std::optional<ConstantFitConfig> fitting; // disabled retains discrete mode
    std::uint64_t maxTrainingLossAttempts = std::numeric_limits<std::uint64_t>::max();
    double trainingLossThreshold = 0;
    std::uint64_t fitEveryGenerations=1; // positive; generation zero always eligible
    std::shared_ptr<RefinementDiagnostics> diagnostics; // optional, fresh bounded observer
    enum class SelectionStrategy { PredictionLoss, ComplexityPenalty, Pareto };
    SelectionStrategy selectionStrategy = SelectionStrategy::PredictionLoss;
    double complexityPenalty = 0.0;
    ExpressionComplexityCosts complexityCosts{};
    std::uint64_t maximumParetoComparisons = 10'000'000;
    std::size_t maximumParetoEstimatedMemoryBytes = 64 * 1024 * 1024;
    std::size_t maximumParetoFrontier = 64;
    // Optional finite minimization vector. Its size is capped and configured
    // complexity remains an additional Pareto dimension.
    std::function<std::vector<double>(const Expression&, const RegressionProblem&)>
        paretoObjectives;
    std::size_t maximumParetoObjectives = 4;
    std::size_t initialExpressionSlots = 0;
    std::uint64_t maximumInitializerWorkUnits = 0;
    std::function<bool(const SymbolicRegressionSnapshot&)> generationSnapshot;
    std::optional<ResidualAdditiveProposalConfig> residualAdditiveProposal;
};
enum class SearchStop {
    ExactTrainingFit,
    GenerationLimit,
    EvaluationBudget,
    NoViableCandidates,
    TrainingLossThreshold,
    Cancelled,
    SelectionResourceLimit
};
inline const char* searchStopName(SearchStop stop) {
    switch (stop) {
    case SearchStop::Cancelled: return "cancelled";
    case SearchStop::TrainingLossThreshold: return "training_loss_threshold";
    case SearchStop::ExactTrainingFit: return "exact_training_fit";
    case SearchStop::GenerationLimit: return "generation_limit";
    case SearchStop::EvaluationBudget: return "evaluation_budget";
    case SearchStop::NoViableCandidates: return "no_viable_candidates";
    case SearchStop::SelectionResourceLimit:
        return "selection_resource_limit";
    }
    throw std::logic_error("unknown search stop");
}
struct SymbolicParetoPoint {
    ExpressionCandidate candidate;
    double predictionLoss;
    std::size_t structuralComplexity;
    long double configuredComplexity = 0.0L;
    std::vector<double> objectives;
};
struct SymbolicRegressionResult {
    std::optional<ExpressionCandidate> best;
    std::optional<double> initialBestMSE;
    std::optional<double> initialBestObjective;
    std::optional<std::uint64_t> bestGeneration;
    std::uint64_t attemptedGenerations = 0, publishedGenerations = 0, candidateEvaluations = 0;
    VariationStatistics variation;
    TrainingWork trainingWork;
    RegressionSupplementalWork supplementalWork;
    LMWork optimizerWork;
    RankSelectionWork rankSelectionWork{};
    PreparationStatistics preparationWork;
    std::uint64_t initializerWorkUnits = 0;
    std::string initializerStatus = "disabled", initializerDetail;
    TrainingWork initialWork;
    std::vector<std::string> preparedInitialExpressions;
    std::vector<Fitness> preparedInitialFitness;
    std::uint64_t unpublishedLossAttempts=0,unpublishedRowAttempts=0,unpublishedCandidateRequests=0;
    std::optional<double> rawInitialBestMSE;
    std::optional<double> rawInitialBestObjective;
    std::vector<std::string> rawInitialExpressions; // exact pre-refinement audit, in slot order
    struct Improvement { std::uint64_t lossAttempts, generation; double mse; };
    std::vector<Improvement> improvements; // committed best only, at publication boundaries
    struct ObjectiveImprovement {
        std::uint64_t lossAttempts, generation;
        double value;
    };
    std::vector<ObjectiveImprovement> objectiveImprovements;
    SearchStop stoppingReason = SearchStop::GenerationLimit;
    std::optional<long double> bestSelectionScore;
    std::optional<long double> bestConfiguredComplexity;
    ParetoSelectionWork paretoWork;
    std::vector<SymbolicParetoPoint> paretoFrontier;
    RankAwareFallbackStatistics rankAwareFallbackWork;
    ResidualProposalStatistics residualProposalWork;
};

namespace genetik_detail {
class ResidualGuidedExpressionVariation {
public:
    ResidualGuidedExpressionVariation(std::shared_ptr<const RegressionProblem> problem,
                                      ExpressionGrammar grammar,
                                      std::shared_ptr<RegressionPreparation> preparation,
                                      std::shared_ptr<TrainingObjective> objective,
                                      ResidualAdditiveProposalConfig config)
        : base_(problem, grammar, std::move(preparation)), problem_(std::move(problem)),
          objective_(std::move(objective)), config_(std::move(config)),
          grammar_(std::move(grammar)) {
        config_.fitting.lower = std::max(config_.fitting.lower, -problem_->limits().maxAbsConstant);
        config_.fitting.upper = std::min(config_.fitting.upper, problem_->limits().maxAbsConstant);
    }
    ExpressionCandidate initialize(std::mt19937& rng) {
        auto candidate = base_.initialize(rng);
        note(candidate.text(), false);
        return candidate;
    }
    ExpressionCandidate initializeFrom(const Expression& expression) {
        auto candidate = base_.initializeFrom(expression);
        note(candidate.text(), false);
        return candidate;
    }
    void markElite(ExpressionCandidate& candidate) const {
        base_.markElite(candidate);
    }
    void markOffspring(ExpressionCandidate& candidate, const ExpressionCandidate& parent) const {
        base_.markOffspring(candidate, parent);
    }
    ExpressionCandidate mutation(const ExpressionCandidate& parent, float rate, std::mt19937& rng) {
        auto child = base_.mutation(parent, rate, rng);
        bool descendant = inherited(parent.text());
        note(child.text(), descendant);
        if (config_.probability > 0 && std::bernoulli_distribution(config_.probability)(rng)) {
            ++statistics_.attempts;
            try {
                auto term = genetik_detail::generateExpression(rng, baseGrammar().mutationMaxDepth,
                                                               problem_->dimensions(),
                                                               problem_->limits(), baseGrammar());
                const auto before = objective_->work().lossAttempts;
                const auto beforeRows = objective_->work().rowAttempts;
                auto [starting, coefficient] =
                    makeResidualAdditiveExpression(child.expression(), term, problem_->limits());
                statistics_.proposalNodeVisits +=
                    child.expression().nodeCount() + term.nodeCount() + 3;
                if (!base_.grammarAccepts(starting)) {
                    ++statistics_.grammarOrLimitRejections;
                    return child;
                }
                (void)coefficient;
                ResidualAdditiveProposal proposal = [&] {
                    try {
                        return fitResidualAdditiveTerm(child.expression(), term, *objective_,
                                                       config_.fitting);
                    } catch (...) {
                        statistics_.fittingLossAttempts += objective_->work().lossAttempts - before;
                        statistics_.fittingRowAttempts +=
                            objective_->work().rowAttempts - beforeRows;
                        throw;
                    }
                }();
                ++statistics_.generated;
                ++statistics_.fitted;
                const auto& fit = proposal.fit;
                statistics_.fittingLossAttempts += fit.lossAttempts;
                statistics_.fittingRowAttempts += objective_->work().rowAttempts - beforeRows;
                mergeLMWork(statistics_.optimizerWork, fit.optimizerWork);
                if (fit.loss.state() != FitnessState::Valid ||
                    fit.stop == ConstantFitStop::InvalidStart) {
                    ++statistics_.invalidFits;
                } else if (fit.improved && base_.grammarAccepts(fit.expression)) {
                    child.replaceExpression(fit.expression);
                    descendant = true;
                    ++statistics_.useful;
                } else if (!base_.grammarAccepts(fit.expression)) {
                    ++statistics_.grammarOrLimitRejections;
                }
            } catch (const std::length_error&) {
                ++statistics_.grammarOrLimitRejections;
            }
        }
        note(child.text(), descendant);
        return child;
    }
    void crossover(const ExpressionCandidate& father, const ExpressionCandidate& mother,
                   ExpressionCandidate& a, ExpressionCandidate& b, float rate, std::mt19937& rng) {
        base_.crossover(father, mother, a, b, rate, rng);
        note(a.text(), inherited(father.text()) || inherited(mother.text()));
        note(b.text(), inherited(father.text()) || inherited(mother.text()));
    }
    VariationStatistics statistics() const noexcept {
        return base_.statistics();
    }
    ResidualProposalStatistics residualStatistics(const ExpressionCandidate* best = nullptr) const {
        auto result = statistics_;
        if (best) {
            const auto it = lineage_.find(best->text());
            result.winnerLineage = it == lineage_.end() ? "no"
                                   : it->second == 2    ? "uncertain"
                                   : it->second == 1    ? "yes"
                                                        : "no";
        }
        return result;
    }

private:
    const ExpressionGrammar& baseGrammar() const noexcept {
        return grammar_;
    }
    bool inherited(const std::string& text) const {
        const auto it = lineage_.find(text);
        return it != lineage_.end() && it->second == 1;
    }
    void note(const std::string& text, bool guided) {
        const int value = guided ? 1 : 0;
        const auto [it, inserted] = lineage_.emplace(text, value);
        if (!inserted && it->second != value)
            it->second = 2;
    }
    ExpressionVariation base_;
    std::shared_ptr<const RegressionProblem> problem_;
    std::shared_ptr<TrainingObjective> objective_;
    ResidualAdditiveProposalConfig config_;
    ExpressionGrammar grammar_ = {};
    mutable ResidualProposalStatistics statistics_;
    std::map<std::string, int> lineage_;
};
} // namespace genetik_detail

// A frozen, already-scored scalar MSE model. Construct these from the incumbent
// and Pareto points returned by symbolicRegression; selection never fits or
// evaluates a candidate again.
struct ScoredSymbolicModel {
    Expression expression;
    double trainingMSE;
};

enum class DivisionDomainStatus { Certified, Uncertified };
struct DivisionDomainAssessment {
    DivisionDomainStatus status = DivisionDomainStatus::Uncertified;
    std::size_t originalDivisors = 0;
    std::string reason;
};
struct AccuracyConstrainedModel {
    Expression expression;
    double trainingMSE = 0;
    double trainingNormalizedRMSE = 0;
    std::size_t physicalNodes = 0;
    DivisionDomainAssessment domain;
};
struct AccuracyConstrainedSelection {
    std::optional<AccuracyConstrainedModel> lowestTrainingLoss;
    std::optional<AccuracyConstrainedModel> smallestQualified;
    bool qualifierFound = false;
    std::string outcome = "no_candidates";
};

namespace genetik_selection_detail {
inline std::optional<genetik_bounds_detail::Interval>
encloseDivisorArithmetic(const Expression& expression, const FiniteBox& box) {
    using I = genetik_bounds_detail::Interval;
    if (box.lower.size() != expression.variableCount() ||
        box.upper.size() != expression.variableCount())
        return {};
    std::vector<I> stack;
    stack.reserve(expression.nodeCount());
    for (const auto& node : expression.nodes()) {
        const auto kind = node.kind();
        if (kind == ExpressionKind::Variable) {
            const auto index = node.variableIndex();
            stack.push_back({box.lower[index], box.upper[index]});
        } else if (kind == ExpressionKind::Constant) {
            stack.push_back({node.constantValue(), node.constantValue()});
        } else if (kind == ExpressionKind::Powi) {
            if (stack.empty())
                return {};
            const auto base = stack.back();
            stack.pop_back();
            I value{1.0, 1.0};
            for (unsigned power = 0; power < node.exponent(); ++power)
                value = genetik_bounds_detail::multiply(value, base);
            stack.push_back(value);
        } else if (kind == ExpressionKind::Sin || kind == ExpressionKind::Cos) {
            if (stack.empty())
                return {};
            stack.back() = {-1.0, 1.0};
        } else {
            if (stack.size() < 2)
                return {};
            const auto right = stack.back();
            stack.pop_back();
            const auto left = stack.back();
            stack.pop_back();
            if (kind == ExpressionKind::Add)
                stack.push_back(genetik_bounds_detail::add(left, right));
            else if (kind == ExpressionKind::Subtract)
                stack.push_back(genetik_bounds_detail::subtract(left, right));
            else if (kind == ExpressionKind::Multiply)
                stack.push_back(genetik_bounds_detail::multiply(left, right));
            else if (kind == ExpressionKind::Divide) {
                if (!(right.hi < 0 || right.lo > 0))
                    return {};
                const std::array<double, 4> quotients{left.lo / right.lo, left.lo / right.hi,
                                                      left.hi / right.lo, left.hi / right.hi};
                if (std::any_of(quotients.begin(), quotients.end(),
                                [](double value) { return !std::isfinite(value); }))
                    stack.push_back({-std::numeric_limits<double>::infinity(),
                                     std::numeric_limits<double>::infinity()});
                else {
                    const auto [low, high] =
                        std::minmax_element(quotients.begin(), quotients.end());
                    stack.push_back(
                        {genetik_bounds_detail::down(*low), genetik_bounds_detail::up(*high)});
                }
            } else
                return {};
        }
    }
    if (stack.size() != 1)
        return {};
    return stack.back();
}

inline double trainingTargetRMS(const RegressionProblem& problem) {
    // Scaled sum of squares (LAPACK's lassq pattern) stays within binary64 even
    // when long double has the same exponent range as double.
    double scale = 0.0;
    double sumSquares = 1.0;
    for (const auto& row : problem.trainingRows()) {
        const double magnitude = std::abs(row.target);
        if (magnitude == 0.0)
            continue;
        if (scale < magnitude) {
            const double ratio = scale / magnitude;
            sumSquares = 1.0 + sumSquares * ratio * ratio;
            scale = magnitude;
        } else {
            const double ratio = magnitude / scale;
            sumSquares += ratio * ratio;
        }
    }
    if (scale == 0.0)
        return 0.0;
    const double rmsFactor =
        std::min(1.0, std::sqrt(sumSquares / static_cast<double>(problem.trainingRows().size())));
    return scale * rmsFactor;
}

// Small unsigned integer arithmetic for exact dyadic comparisons. This keeps
// the public header dependency-free while covering the full binary64 exponent
// range (including sums of squares) without rounded intermediate products.
struct ExactUInt {
    std::vector<std::uint32_t> limbs;
};

inline void trim(ExactUInt& value) {
    while (!value.limbs.empty() && value.limbs.back() == 0)
        value.limbs.pop_back();
}

inline ExactUInt exactUInt(std::uint64_t value) {
    ExactUInt result;
    if (value) {
        result.limbs.push_back(static_cast<std::uint32_t>(value));
        const auto high = static_cast<std::uint32_t>(value >> 32);
        if (high)
            result.limbs.push_back(high);
    }
    return result;
}

inline ExactUInt shiftLeft(ExactUInt value, unsigned bits) {
    if (value.limbs.empty() || bits == 0)
        return value;
    const unsigned words = bits / 32, remainder = bits % 32;
    std::vector<std::uint32_t> shifted(words, 0);
    std::uint64_t carry = 0;
    for (const auto limb : value.limbs) {
        const std::uint64_t part = (static_cast<std::uint64_t>(limb) << remainder) | carry;
        shifted.push_back(static_cast<std::uint32_t>(part));
        carry = part >> 32;
    }
    if (carry)
        shifted.push_back(static_cast<std::uint32_t>(carry));
    value.limbs = std::move(shifted);
    return value;
}

inline ExactUInt addExact(ExactUInt lhs, const ExactUInt& rhs) {
    lhs.limbs.resize(std::max(lhs.limbs.size(), rhs.limbs.size()), 0);
    std::uint64_t carry = 0;
    for (std::size_t i = 0; i < lhs.limbs.size(); ++i) {
        const std::uint64_t sum = static_cast<std::uint64_t>(lhs.limbs[i]) +
                                  (i < rhs.limbs.size() ? rhs.limbs[i] : 0) + carry;
        lhs.limbs[i] = static_cast<std::uint32_t>(sum);
        carry = sum >> 32;
    }
    if (carry)
        lhs.limbs.push_back(static_cast<std::uint32_t>(carry));
    return lhs;
}

inline ExactUInt multiplyExact(const ExactUInt& lhs, const ExactUInt& rhs) {
    ExactUInt result;
    if (lhs.limbs.empty() || rhs.limbs.empty())
        return result;
    result.limbs.assign(lhs.limbs.size() + rhs.limbs.size(), 0);
    for (std::size_t i = 0; i < lhs.limbs.size(); ++i) {
        std::uint64_t carry = 0;
        for (std::size_t j = 0; j < rhs.limbs.size(); ++j) {
            const std::uint64_t product = static_cast<std::uint64_t>(lhs.limbs[i]) * rhs.limbs[j] +
                                          result.limbs[i + j] + carry;
            result.limbs[i + j] = static_cast<std::uint32_t>(product);
            carry = product >> 32;
        }
        std::size_t position = i + rhs.limbs.size();
        while (carry) {
            if (position == result.limbs.size())
                result.limbs.push_back(0);
            const std::uint64_t sum = static_cast<std::uint64_t>(result.limbs[position]) + carry;
            result.limbs[position++] = static_cast<std::uint32_t>(sum);
            carry = sum >> 32;
        }
    }
    trim(result);
    return result;
}

inline int compareExact(const ExactUInt& lhs, const ExactUInt& rhs) {
    if (lhs.limbs.size() != rhs.limbs.size())
        return lhs.limbs.size() < rhs.limbs.size() ? -1 : 1;
    for (std::size_t i = lhs.limbs.size(); i-- > 0;)
        if (lhs.limbs[i] != rhs.limbs[i])
            return lhs.limbs[i] < rhs.limbs[i] ? -1 : 1;
    return 0;
}

struct ExactDyadic {
    ExactUInt significand;
    int exponent = 0;
};

inline ExactDyadic exactDyadic(double value) {
    static_assert(sizeof(double) == sizeof(std::uint64_t) &&
                      std::numeric_limits<double>::is_iec559 &&
                      std::numeric_limits<double>::digits == 53 &&
                      std::numeric_limits<double>::max_exponent == 1024,
                  "exact selector cutoffs require IEEE-754 binary64 doubles");
    const std::uint64_t bits = std::bit_cast<std::uint64_t>(std::abs(value));
    const std::uint64_t fraction = bits & ((std::uint64_t{1} << 52) - 1);
    const unsigned encodedExponent = static_cast<unsigned>((bits >> 52) & 0x7ff);
    if (encodedExponent == 0)
        return {exactUInt(fraction), -1074};
    return {exactUInt((std::uint64_t{1} << 52) | fraction),
            static_cast<int>(encodedExponent) - 1023 - 52};
}

inline ExactDyadic multiplyDyadic(const ExactDyadic& lhs, const ExactDyadic& rhs) {
    return {multiplyExact(lhs.significand, rhs.significand), lhs.exponent + rhs.exponent};
}

inline ExactDyadic addDyadic(const ExactDyadic& lhs, const ExactDyadic& rhs) {
    if (lhs.significand.limbs.empty())
        return rhs;
    if (rhs.significand.limbs.empty())
        return lhs;
    const int exponent = std::min(lhs.exponent, rhs.exponent);
    return {addExact(shiftLeft(lhs.significand, static_cast<unsigned>(lhs.exponent - exponent)),
                     shiftLeft(rhs.significand, static_cast<unsigned>(rhs.exponent - exponent))),
            exponent};
}

inline int compareDyadic(const ExactDyadic& lhs, const ExactDyadic& rhs) {
    if (lhs.significand.limbs.empty() || rhs.significand.limbs.empty())
        return compareExact(lhs.significand, rhs.significand);
    const int exponent = std::min(lhs.exponent, rhs.exponent);
    return compareExact(shiftLeft(lhs.significand, static_cast<unsigned>(lhs.exponent - exponent)),
                        shiftLeft(rhs.significand, static_cast<unsigned>(rhs.exponent - exponent)));
}

inline ExactDyadic trainingTargetSquaredSum(const RegressionProblem& problem) {
    ExactDyadic sum;
    for (const auto& row : problem.trainingRows()) {
        const auto target = exactDyadic(row.target);
        sum = addDyadic(sum, multiplyDyadic(target, target));
    }
    return sum;
}

// Compare the exact dyadic values represented by the supplied binary64 MSE,
// tolerance, and targets: n*MSE <= tolerance^2*max(n,sum(target_i^2)).
inline bool normalizedRMSEAtMost(double mse, const ExactDyadic& targetSquaredSum,
                                 std::size_t rowCount, double tolerance) {
    const auto n = ExactDyadic{exactUInt(static_cast<std::uint64_t>(rowCount)), 0};
    const auto denominator = compareDyadic(n, targetSquaredSum) >= 0 ? n : targetSquaredSum;
    const auto lhs = multiplyDyadic(n, exactDyadic(mse));
    const auto tol = exactDyadic(tolerance);
    const auto rhs = multiplyDyadic(multiplyDyadic(tol, tol), denominator);
    return compareDyadic(lhs, rhs) <= 0;
}

inline double normalizedRMSEForDisplay(double mse, double scale) {
    return std::sqrt(mse) / scale;
}

inline bool sameTrainingRows(const RegressionProblem& lhs, const RegressionProblem& rhs) {
    const auto& left = lhs.trainingRows();
    const auto& right = rhs.trainingRows();
    if (left.size() != right.size() || lhs.dimensions() != rhs.dimensions())
        return false;
    for (std::size_t row = 0; row < left.size(); ++row) {
        if (left[row].target != right[row].target || left[row].inputs != right[row].inputs)
            return false;
    }
    return true;
}

inline void validateMSEOrigin(const ExpressionCandidate& candidate,
                              const RegressionProblem& requestedTraining) {
    const auto origin = candidate.problem();
    if (!origin || origin->objective().loss != RegressionLoss::MeanSquaredError ||
        !sameTrainingRows(*origin, requestedTraining))
        throw std::invalid_argument(
            "search result candidate was not scored on the supplied MSE training data");
}

inline DivisionDomainAssessment certifyOriginalDivisors(const Expression& expression,
                                                        const FiniteBox& box) {
    DivisionDomainAssessment result;
    if (box.lower.size() != expression.variableCount() ||
        box.upper.size() != expression.variableCount()) {
        result.reason = "domain_schema_mismatch";
        return result;
    }
    for (std::size_t i = 0; i < box.lower.size(); ++i) {
        if (!std::isfinite(box.lower[i]) || !std::isfinite(box.upper[i]) ||
            box.lower[i] > box.upper[i]) {
            result.reason = "invalid_finite_domain_box";
            return result;
        }
    }
    const auto nodes = expression.nodes();
    for (std::size_t i = 0; i < nodes.size(); ++i) {
        const auto kind = nodes[i].kind();
        const bool supported = kind == ExpressionKind::Variable ||
                               kind == ExpressionKind::Constant || kind == ExpressionKind::Add ||
                               kind == ExpressionKind::Subtract ||
                               kind == ExpressionKind::Multiply || kind == ExpressionKind::Divide ||
                               kind == ExpressionKind::Sin || kind == ExpressionKind::Cos ||
                               kind == ExpressionKind::Exp ||
                               (kind == ExpressionKind::Powi && nodes[i].exponent() <= 8);
        if (!supported) {
            result.reason = "unsupported_operator_for_division_domain_certificate";
            return result;
        }
        if (kind == ExpressionKind::Divide) {
            ++result.originalDivisors;
            const auto [begin, end] = expressionSubtree(expression, i - 1);
            Expression divisor(std::span<const ExpressionNode>(nodes).subspan(begin, end - begin),
                               expression.variableCount(), expression.limits());
            // This enclosure is over the unmodified source subtree. Arithmetic
            // division inside it is evaluated only after its own denominator
            // interval has been separated from zero.
            const auto enclosure = encloseDivisorArithmetic(divisor, box);
            if (!enclosure || !(enclosure->hi < 0 || enclosure->lo > 0)) {
                result.reason = enclosure ? "original_divisor_not_separated_from_zero"
                                          : "unsupported_or_inconclusive_original_divisor";
                return result;
            }
        }
    }
    result.status = DivisionDomainStatus::Certified;
    result.reason =
        result.originalDivisors ? "all_original_divisors_separated_from_zero" : "no_division_nodes";
    return result;
}
} // namespace genetik_selection_detail

// Select from immutable training scores only. The strict result is the fewest
// physical nodes meeting normalized training RMSE <= tolerance and having a
// certified original-division domain. Equal sizes break by MSE then canonical
// Expression::toString(). Native constants are their stored binary64 values;
// this API does not parse source-decimal literals or simplify expressions.
inline AccuracyConstrainedSelection
selectAccuracyConstrainedModels(std::span<const ScoredSymbolicModel> candidates,
                                const RegressionProblem& training, const FiniteBox& domain,
                                double trainingTolerance) {
    if (training.objective().loss != RegressionLoss::MeanSquaredError ||
        training.trainingRows().empty() || !std::isfinite(trainingTolerance) ||
        trainingTolerance < 0)
        throw std::invalid_argument("accuracy-constrained selection requires scalar MSE and a "
                                    "finite nonnegative tolerance");
    const double scale = std::max(1.0, genetik_selection_detail::trainingTargetRMS(training));
    const std::size_t rowCount = training.trainingRows().size();
    const auto targetSquaredSum = genetik_selection_detail::trainingTargetSquaredSum(training);
    AccuracyConstrainedSelection result;
    auto betterLoss = [](const AccuracyConstrainedModel& a, const AccuracyConstrainedModel& b) {
        if (a.trainingMSE != b.trainingMSE)
            return a.trainingMSE < b.trainingMSE;
        if (a.physicalNodes != b.physicalNodes)
            return a.physicalNodes < b.physicalNodes;
        return a.expression.toString() < b.expression.toString();
    };
    auto betterQualified = [](const AccuracyConstrainedModel& a,
                              const AccuracyConstrainedModel& b) {
        if (a.physicalNodes != b.physicalNodes)
            return a.physicalNodes < b.physicalNodes;
        if (a.trainingMSE != b.trainingMSE)
            return a.trainingMSE < b.trainingMSE;
        return a.expression.toString() < b.expression.toString();
    };
    for (const auto& candidate : candidates) {
        if (!std::isfinite(candidate.trainingMSE) || candidate.trainingMSE < 0 ||
            candidate.expression.variableCount() != training.dimensions())
            throw std::invalid_argument("invalid pre-scored symbolic candidate");
        AccuracyConstrainedModel model{
            candidate.expression, candidate.trainingMSE,
            genetik_selection_detail::normalizedRMSEForDisplay(candidate.trainingMSE, scale),
            candidate.expression.nodeCount(),
            genetik_selection_detail::certifyOriginalDivisors(candidate.expression, domain)};
        if (!result.lowestTrainingLoss || betterLoss(model, *result.lowestTrainingLoss))
            result.lowestTrainingLoss = model;
        if (genetik_selection_detail::normalizedRMSEAtMost(candidate.trainingMSE, targetSquaredSum,
                                                           rowCount, trainingTolerance) &&
            model.domain.status == DivisionDomainStatus::Certified &&
            (!result.smallestQualified || betterQualified(model, *result.smallestQualified)))
            result.smallestQualified = std::move(model);
    }
    result.qualifierFound = result.smallestQualified.has_value();
    result.outcome = result.qualifierFound       ? "qualifier_found"
                     : result.lowestTrainingLoss ? "no_qualifying_domain_certified_model"
                                                 : "no_candidates";
    return result;
}

// Convenience adapter for the public search result. It consumes only the
// incumbent and already-scored returned Pareto candidates.
inline AccuracyConstrainedSelection
selectAccuracyConstrainedModels(const SymbolicRegressionResult& search,
                                const RegressionProblem& training, const FiniteBox& domain,
                                double trainingTolerance) {
    std::vector<ScoredSymbolicModel> candidates;
    if (search.best && search.best->fitnessState() == FitnessState::Valid) {
        genetik_selection_detail::validateMSEOrigin(*search.best, training);
        candidates.push_back({search.best->expression(), search.best->fitness()});
    }
    for (const auto& point : search.paretoFrontier)
        if (point.candidate.fitnessState() == FitnessState::Valid) {
            genetik_selection_detail::validateMSEOrigin(point.candidate, training);
            if (point.predictionLoss != point.candidate.fitness())
                throw std::invalid_argument(
                    "Pareto prediction loss differs from cached candidate fitness");
            candidates.push_back({point.candidate.expression(), point.candidate.fitness()});
        }
    return selectAccuracyConstrainedModels(candidates, training, domain, trainingTolerance);
}

namespace genetik_detail {
template <class Variation, class Ordering>
inline SymbolicRegressionResult runSymbolicSearch(
    std::shared_ptr<const RegressionProblem> problem, const SymbolicRegressionConfig& config,
    RandomContext& random, std::shared_ptr<TrainingObjective> objective,
    std::shared_ptr<ConstantRefinement> preparation, Variation variation, Ordering ordering,
    ParetoSelectionWork* paretoWork, const InitialExpressionBatch* initialBatch = nullptr) {
    (void)problem;
    SymbolicRegressionResult result;
    if (initialBatch) {
        result.initializerWorkUnits = initialBatch->workUnits;
        result.initializerStatus = initialBatch->status;
        result.initializerDetail = initialBatch->detail;
    }
    if (config.maxEvaluations < config.population || config.maxTrainingLossAttempts < config.population) {
        result.stoppingReason = SearchStop::EvaluationBudget; return result;
    }
    std::vector<ExpressionCandidate> initial;
    initial.reserve(config.population);
    {
    genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
    for (std::size_t i = 0; i < config.population; ++i) {
        if (initialBatch && i < config.initialExpressionSlots &&
            i < initialBatch->expressions.size()) {
            if constexpr (requires { variation.initializeFrom(initialBatch->expressions[i]); })
                initial.push_back(variation.initializeFrom(initialBatch->expressions[i]));
            else
                throw std::invalid_argument(
                    "initial expressions require an expression variation policy");
        } else
            initial.push_back(variation.initialize(random.engine()));
        result.rawInitialExpressions.push_back(initial.back().text());
    }
    }
    using P = Population<ExpressionCandidate, Ordering>;
    // Recognize only the explicit allowance stop, through the engine's nested context.
    const auto budgetFailure = [](std::exception_ptr error) {
        while (error) {
            try { std::rethrow_exception(error); }
            catch (const TrainingLossBudgetExceeded&) { return true; }
            catch (const std::exception& e) {
                const auto* nested = dynamic_cast<const std::nested_exception*>(&e);
                error = nested ? nested->nested_ptr() : std::exception_ptr{};
            }
            catch (...) { return false; }
        }
        return false;
    };
    const auto selectionLimitFailure = [](std::exception_ptr error) {
        while (error) {
            try {
                std::rethrow_exception(error);
            } catch (const ParetoSelectionLimitExceeded&) {
                return true;
            } catch (const std::exception& e) {
                const auto* nested = dynamic_cast<const std::nested_exception*>(&e);
                error = nested ? nested->nested_ptr() : std::exception_ptr{};
            } catch (...) {
                return false;
            }
        }
        return false;
    };
    std::unique_ptr<P> storage;
    try {
        genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
        storage = std::make_unique<P>(initial, random, ObjectiveDirection::Minimize,
                                      static_cast<bool>(config.diagnostics), ordering);
    }
    catch (...) {
        const auto failure=std::current_exception();
        if (!budgetFailure(failure) && !selectionLimitFailure(failure) &&
            !isEvaluationCancelled(failure))
            throw;
        result.stoppingReason = budgetFailure(failure) ? SearchStop::EvaluationBudget
                                : selectionLimitFailure(failure)
                                    ? SearchStop::SelectionResourceLimit
                                    : SearchStop::Cancelled;
        result.candidateEvaluations = random.evaluationAttempts(); result.trainingWork = objective->work();
        result.initialWork=result.trainingWork;
        result.variation = variation.statistics();
        result.rawInitialBestObjective = preparation->rawInitialBest;
        if (problem->objective().loss == RegressionLoss::MeanSquaredError)
            result.rawInitialBestMSE = preparation->rawInitialBest;
        result.preparationWork=preparation->statistics();
        if constexpr (requires { variation.residualStatistics(); })
            result.residualProposalWork = variation.residualStatistics();
        result.rankAwareFallbackWork = preparation->rankAwareFallbackStatistics();
        result.rankSelectionWork = preparation->rankSelectionWork();
        result.unpublishedLossAttempts=result.trainingWork.lossAttempts;
        result.unpublishedRowAttempts=result.trainingWork.rowAttempts;
        result.unpublishedCandidateRequests=result.candidateEvaluations;
        if (paretoWork)
            result.paretoWork = *paretoWork;
        return result; // no initial generation committed
    }
    auto& population = *storage;
    preparation->initializing = false;
    result.initialWork=objective->work();
    if(population.generation()) {
        const auto prepared=population.creatures(); // retain detached snapshot through iteration in C++20
        for(const auto& candidate:*prepared) {
            result.preparedInitialExpressions.push_back(candidate.text());
            result.preparedInitialFitness.push_back(candidate.evaluation());
        }
    }
    auto committedLosses=population.generation() ? objective->work().lossAttempts:0;
    auto committedRows=population.generation() ? objective->work().rowAttempts:0;
    auto committedRequests=population.generation() ? random.evaluationAttempts():0;
    result.rawInitialBestObjective = preparation->rawInitialBest;
    if (problem->objective().loss == RegressionLoss::MeanSquaredError)
        result.rawInitialBestMSE = preparation->rawInitialBest;
    GeneticAlgorithm<P, ExpressionCandidate, Variation> ga(config.crossoverRate, config.mutationRate,
                                                                    random, std::move(variation), config.elites);
    if (population.bestSeen()) {
        result.initialBestObjective = population.bestSeen()->fitness();
        result.objectiveImprovements.push_back(
            {objective->work().lossAttempts, 0, *result.initialBestObjective});
        if (problem->objective().loss == RegressionLoss::MeanSquaredError) {
            result.initialBestMSE = population.bestSeen()->fitness();
            result.improvements.push_back(
                {objective->work().lossAttempts, 0, *result.initialBestMSE});
        }
    }
    auto previous = population.bestSeen();
    const auto publishSnapshot = [&] {
        if (!config.generationSnapshot)
            return false;
        const auto best = population.bestSeen();
        if (!best)
            return false;
        SymbolicRegressionSnapshot snapshot(population.generation().value_or(0), *best,
                                            population.selectionView());
        return config.generationSnapshot(snapshot);
    };
    const bool stopAfterInitial = publishSnapshot();
    if (stopAfterInitial)
        result.stoppingReason = SearchStop::Cancelled;
    for (; !stopAfterInitial;) {
        const auto best = population.bestSeen();
        if (!best) { result.stoppingReason = SearchStop::NoViableCandidates; break; }
        if (best->fitness() <= config.trainingLossThreshold) {
            result.stoppingReason = config.trainingLossThreshold == 0 ? SearchStop::ExactTrainingFit : SearchStop::TrainingLossThreshold;
            break;
        }
        if (ga.attempts() >= config.maxGenerationAttempts) { result.stoppingReason = SearchStop::GenerationLimit; break; }
        if (config.maxEvaluations - random.evaluationAttempts() < config.population || objective->remaining() < config.population) {
            result.stoppingReason = SearchStop::EvaluationBudget; break;
        }
        try {
            genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
            if (ga.evolve(population) == GenerationOutcome::NoViableCandidates) {
                result.stoppingReason = SearchStop::NoViableCandidates; break;
            }
        } catch (...) {
            const auto failure=std::current_exception();
            if (!budgetFailure(failure) && !selectionLimitFailure(failure) &&
                !isEvaluationCancelled(failure))
                throw;
            result.stoppingReason = budgetFailure(failure) ? SearchStop::EvaluationBudget
                                    : selectionLimitFailure(failure)
                                        ? SearchStop::SelectionResourceLimit
                                        : SearchStop::Cancelled;
            break;
        }
        committedLosses=objective->work().lossAttempts;committedRows=objective->work().rowAttempts;
        committedRequests=random.evaluationAttempts();
        const auto current = population.bestSeen();
        if (current && (!previous || current->text() != previous->text() ||
                        current->fitness() != previous->fitness())) {
            result.objectiveImprovements.push_back(
                {objective->work().lossAttempts, *population.generation(), current->fitness()});
            if (problem->objective().loss == RegressionLoss::MeanSquaredError)
                result.improvements.push_back(
                    {objective->work().lossAttempts, *population.generation(), current->fitness()});
        }
        previous = current;
        if (publishSnapshot()) {
            result.stoppingReason = SearchStop::Cancelled;
            break;
        }
    }
    result.best = population.bestSeen(); result.bestGeneration = population.bestGeneration();
    if (result.best)
        result.bestConfiguredComplexity =
            configuredExpressionComplexity(result.best->expression(), config.complexityCosts);
    result.attemptedGenerations = ga.attempts(); result.publishedGenerations = ga.evolutions();
    result.trainingWork = objective->work();
    result.supplementalWork=objective->supplementalWork();
    result.optimizerWork=preparation->optimizerWork();
    result.preparationWork=preparation->statistics();
    result.rankAwareFallbackWork = preparation->rankAwareFallbackStatistics();
    result.rankSelectionWork = preparation->rankSelectionWork();
    result.unpublishedLossAttempts=result.trainingWork.lossAttempts-committedLosses;
    result.unpublishedRowAttempts=result.trainingWork.rowAttempts-committedRows;
    result.unpublishedCandidateRequests=random.evaluationAttempts()-committedRequests;
    if(config.diagnostics)config.diagnostics->publicationSeconds=population.publicationSeconds();
    result.candidateEvaluations = random.evaluationAttempts(); result.variation = ga.variation().statistics();
    if (paretoWork)
        result.paretoWork = *paretoWork;
    if (result.best) {
        if constexpr (std::is_same_v<Ordering, ComplexityPenaltyOrdering>)
            result.bestSelectionScore = ordering.selectionScore(*result.best);
    }
    if constexpr (requires {
                      ga.variation().residualStatistics(result.best ? &*result.best : nullptr);
                  })
        result.residualProposalWork =
            ga.variation().residualStatistics(result.best ? &*result.best : nullptr);
    if constexpr (std::is_same_v<Ordering, ParetoRegressionOrdering>) {
        if (population.generation()) {
            try {
                auto frontier =
                    ordering.frontier(population.selectionView(), config.maximumParetoFrontier);
                result.paretoFrontier.reserve(frontier.size());
                for (const auto& candidate : frontier)
                    result.paretoFrontier.push_back(
                        {candidate, candidate.fitness(), candidate.expression().nodeCount(),
                         configuredExpressionComplexity(candidate.expression(),
                                                        config.complexityCosts),
                         ordering.objectiveValues(candidate)});
            } catch (const ParetoSelectionLimitExceeded&) {
                result.stoppingReason = SearchStop::SelectionResourceLimit;
            }
        }
        if (paretoWork)
            result.paretoWork = *paretoWork;
    }
    return result;
}

template <class Variation>
inline SymbolicRegressionResult
runSymbolicSearch(std::shared_ptr<const RegressionProblem> problem,
                  const SymbolicRegressionConfig& config, RandomContext& random,
                  std::shared_ptr<TrainingObjective> objective,
                  std::shared_ptr<ConstantRefinement> preparation, Variation variation) {
    return runSymbolicSearch(std::move(problem), config, random, std::move(objective),
                             std::move(preparation), std::move(variation), RegressionOrdering{},
                             nullptr);
}
} // namespace genetik_detail

// Ordinary configuration retains the original construction and random draw order.
inline SymbolicRegressionResult
symbolicRegression(std::shared_ptr<const RegressionProblem> problem,
                   const SymbolicRegressionConfig& config, RandomContext& random,
                   std::shared_ptr<TrainingObjective> objective = {},
                   InitialExpressionProvider initialProvider = {}) {
    if (random.evaluationAttempts() != 0) throw std::invalid_argument("symbolic search requires a fresh run context");
    if (config.fitEveryGenerations == 0 || config.population == 0 ||
        config.population > std::numeric_limits<unsigned int>::max() ||
        config.elites >= config.population || !std::isfinite(config.crossoverRate) ||
        !std::isfinite(config.mutationRate) || config.crossoverRate < 0 ||
        config.crossoverRate > 1 || config.mutationRate < 0 || config.mutationRate > 1 ||
        !std::isfinite(config.trainingLossThreshold) || config.trainingLossThreshold < 0 ||
        !std::isfinite(config.complexityPenalty) || config.complexityPenalty < 0 ||
        (config.selectionStrategy == SymbolicRegressionConfig::SelectionStrategy::Pareto &&
         (!config.maximumParetoComparisons || !config.maximumParetoEstimatedMemoryBytes ||
          !config.maximumParetoFrontier)) ||
        (config.paretoObjectives &&
         (!config.maximumParetoObjectives || config.maximumParetoObjectives > 4)) ||
        (config.paretoObjectives &&
         config.selectionStrategy != SymbolicRegressionConfig::SelectionStrategy::Pareto))
        throw std::invalid_argument("invalid symbolic search configuration");
    config.complexityCosts.validate();
    if (config.initialExpressionSlots > std::min<std::size_t>(8, config.population / 4) ||
        (config.initialExpressionSlots &&
         (!initialProvider || !config.maximumInitializerWorkUnits)) ||
        (!config.initialExpressionSlots && initialProvider))
        throw std::invalid_argument(
            "initializer requires reserved slots and a positive work allowance");
    if (config.residualAdditiveProposal &&
        (!std::isfinite(config.residualAdditiveProposal->probability) ||
         config.residualAdditiveProposal->probability < 0 ||
         config.residualAdditiveProposal->probability > 1))
        throw std::invalid_argument("invalid residual additive proposal probability");
    if (config.residualAdditiveProposal) {
        auto residualFit = config.residualAdditiveProposal->fitting;
        residualFit.lower = std::max(residualFit.lower, -problem->limits().maxAbsConstant);
        residualFit.upper = std::min(residualFit.upper, problem->limits().maxAbsConstant);
        validateConstantFitConfig(residualFit, *problem);
    }
    if (!objective) objective = std::make_shared<TrainingObjective>(problem, config.maxTrainingLossAttempts,config.diagnostics);
    if (objective->problem() != problem || objective->maximum() != config.maxTrainingLossAttempts || objective->diagnostics()!=config.diagnostics ||
        objective->work() != TrainingWork{})
        throw std::invalid_argument("symbolic search requires a fresh objective with matching problem and loss allowance");
    if(random.execution().requested()>1 && (!objective->parallelEvaluationSafe() || config.diagnostics))
        throw std::invalid_argument("parallel search requires independent objective factories and no detailed refinement diagnostics");
    if (random.execution().requested() > 1 && config.residualAdditiveProposal)
        throw std::invalid_argument("residual additive proposals currently require serial search");
    if (random.execution().requested() > 1 && config.fitting &&
        (config.fitting->rankAware || config.fitting->rankAwareFallback))
        throw std::invalid_argument(
            "rank-aware refinement currently requires serial candidate preparation");
    if(random.execution().requested()>1)(void)objective->forkParallel(random.execution()); // validate factory before initialization
    auto preparation = std::make_shared<ConstantRefinement>(objective, config.fitting,config.fitEveryGenerations);
    InitialExpressionBatch initialBatch;
    const InitialExpressionBatch* batch = nullptr;
    if (config.maxEvaluations < config.population ||
        config.maxTrainingLossAttempts < config.population) {
        SymbolicRegressionResult stopped;
        stopped.stoppingReason = SearchStop::EvaluationBudget;
        return stopped;
    }
    if (initialProvider) {
        initialBatch = initialProvider(*problem, config.initialExpressionSlots,
                                       config.maximumInitializerWorkUnits);
        if (initialBatch.workUnits > config.maximumInitializerWorkUnits ||
            initialBatch.expressions.size() > config.initialExpressionSlots ||
            (!initialBatch.expressions.empty() && initialBatch.workUnits == 0) ||
            initialBatch.status.empty())
            throw std::invalid_argument("initializer exceeded its declared budget or slot count");
        batch = &initialBatch;
    }
    const auto execute = [&](auto variation) -> SymbolicRegressionResult {
        switch (config.selectionStrategy) {
        case SymbolicRegressionConfig::SelectionStrategy::PredictionLoss:
            return genetik_detail::runSymbolicSearch(
                problem, config, random, objective, preparation, std::move(variation),
                ConfiguredRegressionOrdering(config.complexityCosts), nullptr, batch);
        case SymbolicRegressionConfig::SelectionStrategy::ComplexityPenalty:
            return genetik_detail::runSymbolicSearch(
                problem, config, random, objective, preparation, std::move(variation),
                ComplexityPenaltyOrdering(config.complexityPenalty, config.complexityCosts),
                nullptr, batch);
        case SymbolicRegressionConfig::SelectionStrategy::Pareto: {
            ParetoSelectionWork work;
            ParetoRegressionOrdering ordering(
                config.maximumParetoComparisons, config.maximumParetoEstimatedMemoryBytes, work,
                config.complexityCosts, problem, config.paretoObjectives,
                config.maximumParetoObjectives);
            return genetik_detail::runSymbolicSearch(problem, config, random, objective,
                                                     preparation, std::move(variation),
                                                     std::move(ordering), &work, batch);
        }
        }
        throw std::invalid_argument("unknown symbolic selection strategy");
    };
    if (config.residualAdditiveProposal)
        return execute(genetik_detail::ResidualGuidedExpressionVariation(
            problem, config.grammar, preparation, objective, *config.residualAdditiveProposal));
    return execute(ExpressionVariation(problem, config.grammar, preparation));
}
