#pragma once
#include "Regression.hpp"
#include <random>
#include <cstdint>

struct ExpressionGrammar {
    std::vector<ExpressionKind> operators{ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply};
    std::vector<double> constants{-2, -1, 0, 1, 2};
    std::vector<unsigned> exponents{0,1,2,3,4,5,6,7,8};
    std::size_t initialMaxDepth = 4;
    std::size_t mutationMaxDepth = 3;
    double growBinaryProbability = .65;
    std::size_t proposalLimit = 8;
    // Default preserves the original discrete-only draw sequence. With a positive continuous
    // probability, choose uniform [lower,upper) instead of a discrete terminal at that frequency.
    double continuousProbability = 0, continuousLower = -8, continuousUpper = 8;
    std::vector<unsigned> negativeExponents{1,2,3,4,5,6,7,8};
    bool powerExponentsAreConstants=true; // only affects opt-in Pow
    std::vector<double> realExponents{.5,1,2}; // initial constant exponent source, fitting remains explicit
    std::vector<CustomScalarOperator> customOperators;
};
struct VariationStatistics {
    std::uint64_t initializations = 0, mutationProposals = 0, crossoverProposals = 0;
    std::uint64_t structuralRejections = 0, mutationFallbacks = 0, crossoverFallbacks = 0;
    std::uint64_t mutationChanges = 0, crossoverChanges = 0;
    bool operator==(const VariationStatistics&) const = default;
};

struct SubtreeDonorStatistics {
    std::uint64_t insertions = 0, duplicateSubtrees = 0, evictions = 0, maintenanceNodeVisits = 0;
    std::uint64_t donorDraws = 0, donorProposals = 0, donorStructuralRejections = 0,
                  donorLegalChildren = 0;
    bool operator==(const SubtreeDonorStatistics&) const = default;
};

// Half-open postfix subtree interval; operand order is never changed by slicing.
inline std::pair<std::size_t, std::size_t> expressionSubtree(const Expression& expression,
                                                             std::size_t root) {
    const auto nodes = expression.nodes();
    if (root >= nodes.size())
        throw std::out_of_range("subtree root outside expression");
    std::vector<std::size_t> starts;
    for (std::size_t i = 0; i <= root; ++i) {
        const auto arity = expressionArity(nodes[i].kind());
        if (arity == 0) starts.push_back(i);
        else for(std::size_t j=1;j<arity;++j)starts.pop_back(); // consume right; unary/left start remains
    }
    return {starts.back(), root + 1};
}

// nullopt means a bounded structural rejection, never an unexpected exception.
inline std::optional<Expression> replaceExpressionSubtree(const Expression& parent, std::size_t root,
                          const Expression& replacement, ExpressionLimits limits) {
    if (parent.variableCount() != replacement.variableCount()) throw std::invalid_argument("subtree schemas differ");
    (void)Expression::constant(0, parent.variableCount(), limits); // reject bad configuration, not a proposal
    const auto [begin, end] = expressionSubtree(parent, root);
    const auto original = parent.nodes(), inserted = replacement.nodes();
    const auto remaining = original.size() - (end - begin);
    if (remaining > limits.maxNodes || inserted.size() > limits.maxNodes - remaining) return {};
    std::vector<ExpressionNode> next;
    next.reserve(remaining + inserted.size());
    next.insert(next.end(), original.begin(), original.begin() + begin);
    next.insert(next.end(), inserted.begin(), inserted.end());
    next.insert(next.end(), original.begin() + end, original.end());
    std::vector<std::size_t> depths;
    std::size_t work=0;
    for (const auto& node : next) {
        const auto kind = node.kind();
        if (kind == ExpressionKind::Constant) {
            if (std::abs(node.constantValue()) > limits.maxAbsConstant) return {};
            depths.push_back(1);
        } else if (kind == ExpressionKind::Variable) depths.push_back(1);
        else {
            const std::size_t cost = expressionOperationCost(kind,expressionPowerMetadata(kind)?node.exponent():0);
            if(cost>limits.maxArithmeticOperations-work)return {};
            work+=cost;
            auto child = depths.back();
            for(std::size_t j=1;j<expressionArity(kind);++j){depths.pop_back();child=std::max(depths.back(),child);}
            if (child >= limits.maxDepth) return {}; // destination depth checked in the complete tree
            depths.back() = child + 1;
        }
    }
    return Expression(next, parent.variableCount(), limits);
}

namespace genetik_detail {
inline bool extendedGrammarAccepts(const Expression& expression,const ExpressionGrammar& grammar){
    if(!grammar.powerExponentsAreConstants||std::find(grammar.operators.begin(),grammar.operators.end(),ExpressionKind::Pow)==grammar.operators.end())return true;
    const auto nodes=expression.nodes();for(std::size_t i=0;i<nodes.size();++i)if(nodes[i].kind()==ExpressionKind::Pow&&(i==0||nodes[i-1].kind()!=ExpressionKind::Constant))return false;
    return true;
}
inline void validateExpressionGrammar(std::size_t dimensions,ExpressionLimits limits,const ExpressionGrammar& grammar) {
        if ((grammar.constants.empty() && grammar.continuousProbability == 0 && dimensions == 0) || grammar.initialMaxDepth == 0 ||
            grammar.mutationMaxDepth == 0 || grammar.proposalLimit == 0 ||
            !std::isfinite(grammar.growBinaryProbability) || grammar.growBinaryProbability < 0 || grammar.growBinaryProbability > 1)
            throw std::invalid_argument("invalid expression grammar");
        if (!std::isfinite(grammar.continuousProbability) || grammar.continuousProbability < 0 || grammar.continuousProbability > 1 ||
            (grammar.continuousProbability > 0 && (!std::isfinite(grammar.continuousLower) || !std::isfinite(grammar.continuousUpper) ||
             grammar.continuousLower > grammar.continuousUpper || std::abs(grammar.continuousLower) > limits.maxAbsConstant ||
             std::abs(grammar.continuousUpper) > limits.maxAbsConstant ||
             !std::isfinite(grammar.continuousUpper - grammar.continuousLower))) ||
            (grammar.constants.empty() && grammar.continuousProbability > 0 && grammar.continuousProbability < 1))
            throw std::invalid_argument("invalid continuous constant source");
        genetik_detail::validateExponents(grammar.exponents);
        if(grammar.negativeExponents.empty()||grammar.negativeExponents.size()>8)throw std::invalid_argument("negative power source needs1..8 distinct magnitudes");
        for(std::size_t i=0;i<grammar.negativeExponents.size();++i)if(!grammar.negativeExponents[i]||grammar.negativeExponents[i]>8||std::find(grammar.negativeExponents.begin(),grammar.negativeExponents.begin()+i,grammar.negativeExponents[i])!=grammar.negativeExponents.begin()+i)throw std::invalid_argument("invalid negative power magnitude");
        if(grammar.realExponents.size()>256||(grammar.powerExponentsAreConstants&&std::find(grammar.operators.begin(),grammar.operators.end(),ExpressionKind::Pow)!=grammar.operators.end()&&grammar.realExponents.empty()))throw std::invalid_argument("constant real-power exponent source");
        if(std::find(grammar.operators.begin(),grammar.operators.end(),ExpressionKind::Pow)!=grammar.operators.end())for(auto e:grammar.realExponents)if(!std::isfinite(e)||std::abs(e)>limits.maxAbsConstant)throw std::invalid_argument("real-power exponent bound");
        for (auto kind : grammar.operators)
            if (expressionArity(kind) == 0 || isCustomScalarOperator(kind))
                throw std::invalid_argument("grammar operators must be built-ins; register custom "
                                            "operators with customOperators");
        for (std::size_t i = 0; i < grammar.customOperators.size(); ++i) {
            grammar.customOperators[i].validate();
            for (std::size_t j = 0; j < i; ++j)
                if (grammar.customOperators[i].id == grammar.customOperators[j].id)
                    throw std::invalid_argument("duplicate custom operator ID");
        }
        for (double value : grammar.constants)
            if (!std::isfinite(value) || std::abs(value) > limits.maxAbsConstant)
                throw std::invalid_argument("terminal outside problem constant bound");
}
inline Expression generateExpression(std::mt19937& rng, std::size_t maximumDepth,
                                     std::size_t dimensions, ExpressionLimits limits,
                                     const ExpressionGrammar& grammar,
                                     const std::vector<std::size_t>* allowed = nullptr) {
    struct Task {
        std::size_t budget, depth;
        bool emit;
        ExpressionKind kind;
        unsigned exponent = 0;
        std::size_t work = std::numeric_limits<std::size_t>::max();
        bool literal = false;
        double value = 0;
        std::shared_ptr<const CustomScalarOperator> custom;
    };
        const auto variableCount=allowed ? allowed->size():dimensions;
        const auto index=[](std::size_t n,std::mt19937& engine){return std::uniform_int_distribution<std::size_t>(0,n-1)(engine);};
        const auto depth = 1 + index(std::min(maximumDepth, limits.maxDepth), rng);
        const bool full = std::bernoulli_distribution(.5)(rng);
        std::vector<Task> tasks{{limits.maxNodes,
                                 depth,
                                 false,
                                 ExpressionKind::Add,
                                 0,
                                 limits.maxArithmeticOperations,
                                 false,
                                 0,
                                 {}}};
        std::vector<ExpressionNode> nodes;
        while (!tasks.empty()) {
            const auto task = tasks.back();
            tasks.pop_back();
            if(task.literal){nodes.push_back(ExpressionNode::constant(task.value));continue;}
            if (task.emit) {
                nodes.push_back(
                    task.custom ? ExpressionNode::custom(*task.custom)
                    : expressionPowerMetadata(task.kind)
                        ? (task.kind == ExpressionKind::Powi
                               ? ExpressionNode::power(task.exponent)
                               : ExpressionNode::signedPower(-static_cast<int>(task.exponent)))
                    : expressionArity(task.kind) == 1 ? ExpressionNode::unary(task.kind)
                    : expressionArity(task.kind) == 2 ? ExpressionNode::binary(task.kind)
                                                      : ExpressionNode::ternary(task.kind));
                continue;
            }
            std::vector<ExpressionKind> feasible;
            if (task.depth > 1)
                for (const auto& custom : grammar.customOperators) {
                    const auto kind = customScalarOperatorKind(custom.arity);
                    if (task.budget > custom.arity && task.work > 0 &&
                        std::find(feasible.begin(), feasible.end(), kind) == feasible.end())
                        feasible.push_back(kind);
                }
            if (task.depth > 1) for (auto kind : grammar.operators)
                if (task.budget > expressionArity(kind) && (expressionPowerMetadata(kind)?(kind==ExpressionKind::Powi?std::any_of(grammar.exponents.begin(),grammar.exponents.end(),[&](unsigned e){return expressionOperationCost(kind,e)<=task.work;}):std::any_of(grammar.negativeExponents.begin(),grammar.negativeExponents.end(),[&](unsigned e){return expressionOperationCost(kind,e)<=task.work;})):task.work>0)) feasible.push_back(kind);
            const bool operation = !feasible.empty() &&
                (full || std::bernoulli_distribution(grammar.growBinaryProbability)(rng));
            if (operation) {
                const auto kind = feasible[index(feasible.size(), rng)];
                std::shared_ptr<const CustomScalarOperator> custom;
                if (isCustomScalarOperator(kind)) {
                    std::vector<const CustomScalarOperator*> choices;
                    for (const auto& op : grammar.customOperators)
                        if (op.arity == expressionArity(kind))
                            choices.push_back(&op);
                    custom = std::make_shared<const CustomScalarOperator>(
                        *choices[index(choices.size(), rng)]);
                }
                unsigned exponent=0;
                if(expressionPowerMetadata(kind)) {
                    const auto& source=kind==ExpressionKind::Powi?grammar.exponents:grammar.negativeExponents;std::vector<unsigned> options;for(auto e:source)if(expressionOperationCost(kind,e)<=task.work)options.push_back(e);
                    exponent=options[index(options.size(),rng)];
                }
                const auto cost=expressionOperationCost(kind,exponent);
                const auto remainingWork=task.work-cost;
                tasks.push_back({0, 0, true, kind, exponent,
                                 std::numeric_limits<std::size_t>::max(), false, 0,
                                 std::move(custom)});
                if (expressionArity(kind) == 1)
                    tasks.push_back({task.budget - 1,
                                     task.depth - 1,
                                     false,
                                     kind,
                                     0,
                                     remainingWork,
                                     false,
                                     0,
                                     {}});
                else if(expressionArity(kind)==3){
                    // Deterministic left/middle/right budget partition; this branch is opt-in only.
                    const auto first=1+index(task.budget-3,rng);const auto second=1+index(task.budget-2-first,rng);const auto third=task.budget-1-first-second;
                    const auto w=limits.maxArithmeticOperations==std::numeric_limits<std::size_t>::max()?remainingWork:remainingWork/3;
                    tasks.push_back({third, task.depth - 1, false, kind, 0, w, false, 0, {}});
                    tasks.push_back({second, task.depth - 1, false, kind, 0, w, false, 0, {}});
                    tasks.push_back({first, task.depth - 1, false, kind, 0, w, false, 0, {}});
                } else if (kind == ExpressionKind::Pow && grammar.powerExponentsAreConstants) {
                    const auto exponentValue=grammar.realExponents[index(grammar.realExponents.size(),rng)];
                    tasks.push_back({1, 1, false, kind, 0, 0, true, exponentValue, {}});
                    tasks.push_back({task.budget - 2,
                                     task.depth - 1,
                                     false,
                                     kind,
                                     0,
                                     remainingWork,
                                     false,
                                     0,
                                     {}});
                } else {
                    const auto left = 1 + index(task.budget - 2, rng);
                    const auto leftWork=limits.maxArithmeticOperations==std::numeric_limits<std::size_t>::max() ? remainingWork : remainingWork/2;
                    const auto rightWork=limits.maxArithmeticOperations==std::numeric_limits<std::size_t>::max() ? remainingWork : remainingWork-leftWork;
                    tasks.push_back({task.budget - 1 - left,
                                     task.depth - 1,
                                     false,
                                     kind,
                                     0,
                                     rightWork,
                                     false,
                                     0,
                                     {}});
                    tasks.push_back({left, task.depth - 1, false, kind, 0, leftWork, false, 0, {}});
                }
            } else if (variableCount && ((grammar.constants.empty() && grammar.continuousProbability == 0) || std::bernoulli_distribution(.5)(rng)))
                nodes.push_back(ExpressionNode::variable(allowed ? (*allowed)[index(variableCount,rng)]:index(dimensions,rng)));
            else {
                const bool continuous = grammar.continuousProbability > 0 && std::bernoulli_distribution(grammar.continuousProbability)(rng);
                const double value = continuous ? std::uniform_real_distribution<double>(grammar.continuousLower, grammar.continuousUpper)(rng)
                                                : grammar.constants[index(grammar.constants.size(), rng)];
                nodes.push_back(ExpressionNode::constant(value));
            }
        }
        return Expression(nodes, dimensions, limits);
}
}

class ExpressionVariation {
public:
    ExpressionVariation(std::shared_ptr<const RegressionProblem> problem,
                        ExpressionGrammar grammar = {},
                        std::shared_ptr<RegressionPreparation> preparation = {},
                        bool subtreeDonorArchive = false,
                        std::shared_ptr<CandidateLineageTrace> lineage = {})
        : problem_(std::move(problem)), grammar_(std::move(grammar)),
          preparation_(std::move(preparation)), subtreeDonorArchive_(subtreeDonorArchive),
          lineage_(std::move(lineage)) {
        if (!problem_)
            throw std::invalid_argument("expression problem required");
        genetik_detail::validateExpressionGrammar(problem_->dimensions(), problem_->limits(),
                                                  grammar_);
    }
    void markElite(ExpressionCandidate& candidate) const {
        candidate.setPreparationOrigin(PreparationOrigin::Elite);
    }
    void markOffspring(ExpressionCandidate& candidate, const ExpressionCandidate& parent) const {
        candidate.setPreparationOrigin(
            candidate.expression().sameRepresentation(parent.expression())
                ? PreparationOrigin::UnchangedOffspring
                : PreparationOrigin::ChangedOffspring);
    }
    VariationStatistics statistics() const noexcept {
        return statistics_;
    }
    SubtreeDonorStatistics subtreeDonorStatistics() const noexcept {
        return donorStatistics_;
    }
    std::size_t subtreeDonorCount() const noexcept {
        return donors_.size();
    }
    void observeCommittedPopulation(const std::vector<ExpressionCandidate>& members,
                                    std::uint64_t generation) {
        const auto recordCommit = [&] {
            if (lineage_)
                for (const auto& member : members) {
                    CandidateLineageEvent event;
                    event.candidateId = member.candidateId();
                    event.parentId = member.lineageParentId();
                    event.donorId = member.lineageDonorId();
                    event.generation = generation;
                    event.stage = "committed";
                    event.expression = member.text();
                    event.fitnessState =
                        member.fitnessState() == FitnessState::Valid ? "valid" : "invalid";
                    if (member.fitnessState() == FitnessState::Valid)
                        event.trainingMse = member.fitness();
                    lineage_->record(std::move(event));
                }
        };
        if (!subtreeDonorArchive_) {
            recordCommit();
            return;
        }
        for (const auto& parent : members) {
            if (parent.fitnessState() != FitnessState::Valid || !std::isfinite(parent.fitness()))
                continue;
            const auto& expression = parent.expression();
            for (std::size_t root = 0; root < expression.nodeCount(); ++root) {
                increment(donorStatistics_.maintenanceNodeVisits);
                const auto [begin, end] = expressionSubtree(expression, root);
                const auto nodeCount = end - begin;
                if (nodeCount < 2 || nodeCount > 12)
                    continue;
                const auto nodes = expression.nodes();
                Expression subtree(std::span(nodes.data() + begin, nodeCount),
                                   expression.variableCount(), expression.limits());
                if (!grammarAccepts(subtree))
                    continue;
                const auto key = subtree.toString();
                if (std::any_of(donors_.begin(), donors_.end(),
                                [&](const auto& d) { return d.key == key; })) {
                    increment(donorStatistics_.duplicateSubtrees);
                    continue;
                }
                if (donors_.size() == DonorCapacity) {
                    donors_.erase(donors_.begin());
                    increment(donorStatistics_.evictions);
                }
                DonorRecord record{
                    allocate(nextDonorId_), std::move(subtree), key,        parent.candidateId(),
                    parent.text(),          parent.fitness(),   generation, root};
                if (lineage_) {
                    CandidateLineageEvent event;
                    event.donorId = record.id;
                    event.parentId = record.sourceParentId;
                    event.generation = generation;
                    event.stage = "donor_archived";
                    event.expression = record.key;
                    event.sourceParentExpression = record.sourceParent;
                    event.fitnessState = "source_parent_training_mse";
                    event.trainingMse = record.sourceParentFitness;
                    lineage_->record(std::move(event));
                }
                donors_.push_back(std::move(record));
                increment(donorStatistics_.insertions);
            }
        }
        recordCommit();
    }
    static constexpr std::size_t donorCapacity() noexcept {
        return DonorCapacity;
    }
    static constexpr double donorReplacementProbability() noexcept {
        return DonorReplacementProbability;
    }
    void restoreStatistics(const VariationStatistics& state) {
        if (statistics_ != VariationStatistics{} ||
            state.mutationChanges > state.mutationProposals ||
            state.crossoverProposals > std::numeric_limits<std::uint64_t>::max() / 2 ||
            state.crossoverChanges > state.crossoverProposals * 2)
            throw std::invalid_argument("invalid variation checkpoint state");
        statistics_ = state;
    }
    ExpressionCandidate initialize(std::mt19937& rng) {
        count(statistics_.initializations);
        ExpressionCandidate candidate(randomExpression(rng, grammar_.initialMaxDepth), problem_,
                                      preparation_);
        if (subtreeDonorArchive_ || lineage_) {
            candidate.setLineage(lineage_, allocate(nextCandidateId_));
        }
        return candidate;
    }
    ExpressionCandidate initializeFrom(const Expression& expression) {
        count(statistics_.initializations);
        const auto checked = problem_->checkedExpression(expression);
        if (!grammarAccepts(checked))
            throw std::invalid_argument("initial expression is outside the configured grammar");
        ExpressionCandidate candidate(checked, problem_, preparation_);
        if (subtreeDonorArchive_ || lineage_)
            candidate.setLineage(lineage_, allocate(nextCandidateId_));
        return candidate;
    }
    bool grammarAccepts(const Expression& expression) const {
        const auto nodes = expression.nodes();
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            const auto kind = nodes[i].kind();
            if (isCustomScalarOperator(kind)) {
                const auto& id = nodes[i].customOperator().id;
                auto it = std::find_if(grammar_.customOperators.begin(),
                                       grammar_.customOperators.end(), [&](const auto& op) {
                                           return op.id == id && op.arity == expressionArity(kind);
                                       });
                if (it == grammar_.customOperators.end())
                    return false;
                continue;
            }
            if (kind == ExpressionKind::Constant) {
                if (std::abs(nodes[i].constantValue()) > problem_->limits().maxAbsConstant)
                    return false;
            } else if (kind != ExpressionKind::Variable) {
                if (std::find(grammar_.operators.begin(), grammar_.operators.end(), kind) ==
                    grammar_.operators.end())
                    return false;
                if (expressionPowerMetadata(kind)) {
                    const auto& allowed = kind == ExpressionKind::Powi
                                              ? grammar_.exponents
                                              : grammar_.negativeExponents;
                    if (std::find(allowed.begin(), allowed.end(), nodes[i].exponent()) ==
                        allowed.end())
                        return false;
                }
            }
        }
        return genetik_detail::extendedGrammarAccepts(expression, grammar_);
    }
    ExpressionCandidate mutation(const ExpressionCandidate& parent, float rate, std::mt19937& rng) {
        requireProblem(parent);
        ExpressionCandidate child = parent;
        if (std::uniform_real_distribution<float>(0, 1)(rng) >= rate) return child;
        for (std::size_t i = 0; i < grammar_.proposalLimit; ++i) {
            count(statistics_.mutationProposals);
            const auto root = index(parent.expression().nodeCount(), rng);
            if (std::find(grammar_.operators.begin(),grammar_.operators.end(),ExpressionKind::Powi)!=grammar_.operators.end() &&
                parent.expression().nodes()[root].kind() == ExpressionKind::Powi &&
                std::bernoulli_distribution(.5)(rng)) {
                std::optional<Expression> changed;
                try { changed=parent.expression().withExponent(root,grammar_.exponents[index(grammar_.exponents.size(),rng)]); }
                catch(const std::length_error&){count(statistics_.structuralRejections);continue;}
                child.replaceExpression(*changed);
                count(statistics_.mutationChanges, child.text()!=parent.text()); return child;
            }
            const auto subtree = randomExpression(rng, grammar_.mutationMaxDepth);
            auto next = replaceExpressionSubtree(parent.expression(), root, subtree, problem_->limits());
            if (!next||!genetik_detail::extendedGrammarAccepts(*next,grammar_)) { count(statistics_.structuralRejections); continue; }
            child.replaceExpression(*next);
            count(statistics_.mutationChanges, child.text() != parent.text());
            return child;
        }
        count(statistics_.mutationFallbacks);
        return child;
    }
    void crossover(const ExpressionCandidate& father, const ExpressionCandidate& mother,
                   ExpressionCandidate& a, ExpressionCandidate& b, float rate, std::mt19937& rng) {
        requireProblem(father);
        requireProblem(mother);
        ExpressionCandidate left = father, right = mother;
        if (std::uniform_real_distribution<float>(0, 1)(rng) < rate) {
            bool donorAccepted = false;
            if (subtreeDonorArchive_ && !donors_.empty() &&
                std::bernoulli_distribution(DonorReplacementProbability)(rng)) {
                increment(donorStatistics_.donorDraws);
                const bool replaceLeft = std::bernoulli_distribution(.5)(rng);
                const auto& recipient = replaceLeft ? father : mother;
                const auto root = index(recipient.expression().nodeCount(), rng);
                const auto donorIndex = index(donors_.size(), rng);
                const auto& donor = donors_[donorIndex];
                increment(donorStatistics_.donorProposals);
                auto changed = replaceExpressionSubtree(recipient.expression(), root,
                                                        donor.expression, problem_->limits());
                if (changed && grammarAccepts(*changed)) {
                    auto& child = replaceLeft ? left : right;
                    child.replaceExpression(*changed);
                    const auto id = allocate(nextCandidateId_);
                    child.setLineage(lineage_, id, recipient.candidateId(), donor.id);
                    auto& unchanged = replaceLeft ? right : left;
                    const auto unchangedParent =
                        replaceLeft ? mother.candidateId() : father.candidateId();
                    unchanged.setLineage(lineage_, allocate(nextCandidateId_), unchangedParent);
                    increment(donorStatistics_.donorLegalChildren);
                    donorAccepted = true;
                    if (lineage_) {
                        CandidateLineageEvent event;
                        event.candidateId = id;
                        event.parentId = recipient.candidateId();
                        event.donorId = donor.id;
                        event.stage = "donor_child_proposed";
                        event.expression = child.text();
                        lineage_->record(std::move(event));
                    }
                } else
                    increment(donorStatistics_.donorStructuralRejections);
            }
            if (donorAccepted) {
                a = std::move(left);
                b = std::move(right);
                return;
            }
            bool accepted = false;
            for (std::size_t i = 0; i < grammar_.proposalLimit; ++i) {
                count(statistics_.crossoverProposals);
                const auto fr = index(father.expression().nodeCount(), rng),
                           mr = index(mother.expression().nodeCount(), rng);
                const auto fs = subtree(father.expression(), fr),
                           ms = subtree(mother.expression(), mr);
                auto la = replaceExpressionSubtree(father.expression(), fr, ms, problem_->limits());
                auto rb = replaceExpressionSubtree(mother.expression(), mr, fs, problem_->limits());
                if (!la || !rb || !genetik_detail::extendedGrammarAccepts(*la, grammar_) ||
                    !genetik_detail::extendedGrammarAccepts(*rb, grammar_)) {
                    count(statistics_.structuralRejections);
                    continue;
                }
                left.replaceExpression(*la);
                right.replaceExpression(*rb);
                if (subtreeDonorArchive_ || lineage_) {
                    left.setLineage(lineage_, allocate(nextCandidateId_), father.candidateId());
                    right.setLineage(lineage_, allocate(nextCandidateId_), mother.candidateId());
                }
                count(statistics_.crossoverChanges,
                      (left.text() != father.text()) + (right.text() != mother.text()));
                accepted = true;
                break;
            }
            if (!accepted)
                count(statistics_.crossoverFallbacks);
        }
        if ((subtreeDonorArchive_ || lineage_) && left.candidateId() == father.candidateId())
            left.setLineage(lineage_, allocate(nextCandidateId_), father.candidateId());
        if ((subtreeDonorArchive_ || lineage_) && right.candidateId() == mother.candidateId())
            right.setLineage(lineage_, allocate(nextCandidateId_), mother.candidateId());
        a = std::move(left);
        b = std::move(right);
    }

private:
    static constexpr std::size_t DonorCapacity = 128;
    static constexpr double DonorReplacementProbability = .25;
    struct DonorRecord {
        std::uint64_t id;
        Expression expression;
        std::string key;
        std::uint64_t sourceParentId;
        std::string sourceParent;
        double sourceParentFitness;
        std::uint64_t generation;
        std::size_t sourceRoot;
    };
    static void increment(std::uint64_t& value) {
        if (value == UINT64_MAX)
            throw std::overflow_error("subtree donor counter exhausted");
        ++value;
    }
    static std::uint64_t allocate(std::uint64_t& next) {
        if (next == UINT64_MAX)
            throw std::overflow_error("subtree donor identity exhausted");
        return next++;
    }
    static void count(std::uint64_t& value, std::uint64_t amount = 1) {
        if (amount > std::numeric_limits<std::uint64_t>::max() - value)
            throw std::overflow_error("variation counter exhausted");
        value += amount;
    }
    static std::size_t index(std::size_t count, std::mt19937& rng) {
        return std::uniform_int_distribution<std::size_t>(0, count - 1)(rng);
    }
    void requireProblem(const ExpressionCandidate& c) const {
        if (c.problem() != problem_) throw std::invalid_argument("variation problem differs from candidate");
    }
    static Expression subtree(const Expression& e, std::size_t root) {
        const auto [begin, end] = expressionSubtree(e, root);
        const auto nodes = e.nodes();
        return Expression(std::span(nodes.data() + begin, end - begin), e.variableCount(), e.limits());
    }
    Expression randomExpression(std::mt19937& rng, std::size_t maximumDepth) const {
        return genetik_detail::generateExpression(rng,maximumDepth,problem_->dimensions(),problem_->limits(),grammar_);
    }
    std::shared_ptr<const RegressionProblem> problem_;
    const ExpressionGrammar grammar_;
    VariationStatistics statistics_;
    std::shared_ptr<RegressionPreparation> preparation_;
    bool subtreeDonorArchive_ = false;
    std::shared_ptr<CandidateLineageTrace> lineage_;
    std::vector<DonorRecord> donors_;
    SubtreeDonorStatistics donorStatistics_;
    std::uint64_t nextCandidateId_ = 1, nextDonorId_ = 1;
};
