#define main compact_probe_original_main
#include "compact_api_probe_reference.cpp"
#undef main

namespace {
std::vector<double> retainedCoefficients;
struct PolyProposal {
    std::optional<Expression> expression;
    std::string status = "declined";
    std::size_t featureCount = 0;
    std::size_t workspaceBytes = 0;
    std::uint64_t workUnits = 0;
    double cpuSeconds = 0;
};

std::vector<std::vector<unsigned>> quadraticBasis(std::size_t dimensions) {
    std::vector<std::vector<unsigned>> result;
    for (std::size_t i = 0; i < dimensions; ++i) {
        std::vector<unsigned> power(dimensions);
        power[i] = 1;
        result.push_back(power);
    }
    for (std::size_t i = 0; i < dimensions; ++i)
        for (std::size_t j = i; j < dimensions; ++j) {
            std::vector<unsigned> power(dimensions);
            ++power[i];
            ++power[j];
            result.push_back(power);
        }
    return result;
}

std::vector<std::vector<unsigned>> randomMonomialBasis(std::size_t dimensions,
                                                      std::size_t count,
                                                      std::uint64_t seed) {
    auto pool = quadraticBasis(dimensions);
    for (std::size_t i = 0; i < dimensions; ++i)
        for (std::size_t j = i; j < dimensions; ++j)
            for (std::size_t k = j; k < dimensions; ++k) {
                std::vector<unsigned> power(dimensions);
                ++power[i];
                ++power[j];
                ++power[k];
                pool.push_back(std::move(power));
            }
    if (count > pool.size())
        throw std::invalid_argument("random basis is smaller than the selected quadratic basis");
    std::mt19937_64 rng(seed);
    std::shuffle(pool.begin(), pool.end(), rng);
    pool.resize(count);
    return pool;
}

std::size_t checkedWorkspace(std::size_t rows, std::size_t columns,
                             std::size_t dimensions, std::size_t basisCount,
                             std::size_t maxNodes) {
    // Account for contiguous design elements, row-vector headers, targets,
    // the long-double Householder copy and row headers, RHS, reflector, and
    // returned coefficient/permutation storage simultaneously.
    const auto checkedMul = [](std::size_t a, std::size_t b) {
        if (a && b > std::numeric_limits<std::size_t>::max() / a)
            throw std::length_error("workspace overflow");
        return a * b;
    };
    const auto checkedAdd = [](std::size_t a, std::size_t b) {
        if (b > std::numeric_limits<std::size_t>::max() - a)
            throw std::length_error("workspace overflow");
        return a + b;
    };
    auto total = checkedMul(checkedMul(rows, columns), sizeof(double));
    total = checkedAdd(total, checkedMul(rows, sizeof(std::vector<double>)));
    total = checkedAdd(total, checkedMul(rows, sizeof(double)));
    total = checkedAdd(total, checkedMul(checkedMul(rows, columns), sizeof(long double)));
    total = checkedAdd(total, checkedMul(rows, sizeof(std::vector<long double>)));
    total = checkedAdd(total, checkedMul(rows, 2 * sizeof(long double)));
    total = checkedAdd(total, checkedMul(columns, sizeof(std::size_t) + 2 * sizeof(long double) + sizeof(double)));
    total = checkedAdd(total, checkedMul(basisCount,
                                         sizeof(std::vector<unsigned>) +
                                             checkedMul(dimensions, sizeof(unsigned))));
    total = checkedAdd(total, checkedMul(basisCount, sizeof(std::pair<double, std::size_t>) +
                                                        sizeof(std::size_t)));
    total = checkedAdd(total, checkedMul(maxNodes, sizeof(ExpressionNode) + sizeof(Expression)));
    total = checkedAdd(total, 16 * 1024); // bounded temporary containers and allocator slack
    return total;
}

PolyProposal buildPolynomialProposal(const RegressionProblem& problem,
                                     const ExpressionGrammar& grammar,
                                     const std::vector<std::vector<unsigned>>& basis,
                                     std::uint64_t availableWork) {
    PolyProposal out;
    const auto start = std::clock();
    const auto rows = problem.trainingRows();
    const auto dimensions = problem.dimensions();
    const auto columns = basis.size() + 1; // One affine intercept column.
    out.featureCount = basis.size();
    try {
        out.workspaceBytes = checkedWorkspace(rows.size(), columns, problem.dimensions(),
                                              basis.size(), problem.limits().maxNodes);
    } catch (const std::exception&) {
        out.status = "resource_limit";
        return out;
    }
    if (rows.empty() || columns > rows.size() || out.workspaceBytes > 64 * 1024 * 1024) {
        out.status = "resource_limit";
        return out;
    }
    std::uint64_t featureWork = 0;
    for (const auto& power : basis) {
        const auto degree = std::accumulate(power.begin(), power.end(), std::size_t{0});
        const auto units = static_cast<std::uint64_t>(rows.size()) * degree;
        if (units > availableWork - std::min(availableWork, featureWork)) {
            out.status = "resource_limit";
            return out;
        }
        featureWork += units;
    }
    std::vector<std::vector<double>> design(rows.size(), std::vector<double>(columns, 1.0));
    std::vector<double> target;
    target.reserve(rows.size());
    for (std::size_t r = 0; r < rows.size(); ++r) {
        target.push_back(rows[r].target);
        for (std::size_t j = 0; j < basis.size(); ++j) {
            double value = 1.0;
            for (std::size_t v = 0; v < dimensions; ++v)
                for (unsigned degree = 0; degree < basis[j][v]; ++degree)
                    value *= rows[r].inputs[v];
            if (!std::isfinite(value)) {
                out.status = "invalid_feature";
                return out;
            }
            design[r][j + 1] = value;
        }
    }
    out.workUnits = featureWork;
    std::vector<double> coefficients;
    try {
        std::uint64_t qrWork = 0;
        coefficients = genetik_rational_detail::householderLeastSquaresDetailed(
                           design, target, 10000, columns, 64 * 1024 * 1024,
                           &qrWork, availableWork - featureWork)
                           .coefficients;
        if (qrWork > availableWork - featureWork) {
            out.status = "resource_limit";
            return out;
        }
        out.workUnits += qrWork;
    } catch (const std::length_error&) {
        out.status = "resource_limit";
        return out;
    } catch (const std::exception&) {
        out.status = "rank_deficient";
        return out;
    }

    double scale = 1.0;
    for (double coefficient : coefficients)
        scale = std::max(scale, std::abs(coefficient));
    const double zeroTolerance = 1e-10 * scale; // Fixed before any held-out scoring.
    if (featureWork > availableWork - out.workUnits) {
        out.status = "resource_limit";
        return out;
    }
    out.workUnits += featureWork; // second pass for training-only contribution ranking
    std::vector<std::pair<double, std::size_t>> ranked;
    for (std::size_t j = 0; j < basis.size(); ++j) {
        const double coefficient = coefficients[j + 1];
        if (std::abs(coefficient) <= zeroTolerance)
            continue;
        double meanSquare = 0;
        for (const auto& row : rows) {
            double value = 1;
            for (std::size_t v = 0; v < dimensions; ++v)
                for (unsigned degree = 0; degree < basis[j][v]; ++degree)
                    value *= row.inputs[v];
            meanSquare += value * value;
        }
        meanSquare /= static_cast<double>(rows.size());
        ranked.emplace_back(std::abs(coefficient) * std::sqrt(meanSquare), j);
    }
    std::stable_sort(ranked.begin(), ranked.end(), [](const auto& a, const auto& b) {
        if (a.first != b.first)
            return a.first > b.first;
        return a.second < b.second;
    });
    const bool hasIntercept = std::abs(coefficients[0]) > zeroTolerance;
    std::vector<std::size_t> selected;
    std::size_t selectedTermNodes = hasIntercept ? 1 : 0;
    std::size_t maximumTermDepth = hasIntercept ? 1 : 0;
    auto fitsLimits = [&](std::size_t termNodes, std::size_t termDepth) {
        const auto termCount = selected.size() + (hasIntercept ? 1 : 0) + 1;
        if (termNodes > std::numeric_limits<std::size_t>::max() - selectedTermNodes ||
            selectedTermNodes + termNodes + termCount - 1 > problem.limits().maxNodes)
            return false;
        std::size_t addDepth = 0;
        for (auto count = termCount; count > 1; count = (count + 1) / 2)
            ++addDepth;
        return std::max(maximumTermDepth, termDepth) + addDepth <= problem.limits().maxDepth;
    };
    for (const auto& [priority, j] : ranked) {
        (void)priority;
        const auto degree = std::accumulate(basis[j].begin(), basis[j].end(), std::size_t{0});
        if (degree > (std::numeric_limits<std::size_t>::max() - 1) / 2) {
            continue;
        }
        const auto termNodes = 2 * degree + 1;
        if (fitsLimits(termNodes, degree + 1)) {
            selected.push_back(j);
            selectedTermNodes += termNodes;
            maximumTermDepth = std::max(maximumTermDepth, degree + 1);
        }
    }
    retainedCoefficients.clear();
    if (hasIntercept)
        retainedCoefficients.push_back(coefficients[0]);
    for (auto index : selected)
        retainedCoefficients.push_back(coefficients[index + 1]);
    const auto activeTerms = selected.size() + (hasIntercept ? 1 : 0);
    if (!activeTerms) {
        out.status = "expression_limits_or_grammar";
        return out;
    }
    std::vector<Expression> terms;
    const auto limits = problem.limits();
    if (hasIntercept)
        terms.push_back(Expression::constant(std::copysign(1.0, coefficients[0]), dimensions, limits));
    for (const auto j : selected) {
        const double coefficient = coefficients[j + 1];
        std::optional<Expression> monomial;
        for (std::size_t v = 0; v < dimensions; ++v)
            for (unsigned degree = 0; degree < basis[j][v]; ++degree) {
                auto variable = Expression::variable(v, dimensions, limits);
                if (!monomial)
                    monomial.emplace(std::move(variable));
                else
                    monomial.emplace(Expression::binary(ExpressionKind::Multiply, *monomial,
                                                        variable, limits));
            }
        auto scaled = Expression::binary(ExpressionKind::Multiply,
                                         Expression::constant(std::copysign(1.0, coefficient), dimensions, limits),
                                         *monomial, limits);
        terms.push_back(std::move(scaled));
    }
    while (terms.size() > 1) {
        std::vector<Expression> next;
        next.reserve((terms.size() + 1) / 2);
        for (std::size_t i = 0; i < terms.size(); i += 2) {
            if (i + 1 == terms.size())
                next.push_back(std::move(terms[i]));
            else
                next.push_back(Expression::binary(ExpressionKind::Add, terms[i], terms[i + 1], limits));
        }
        terms = std::move(next);
    }
    auto candidate = std::move(terms.front());
    out.workUnits += candidate.nodeCount();
    if (out.workUnits > availableWork) {
        out.status = "resource_limit";
        return out;
    }
    if (!genetik_constructive_detail::expressionAllowedBy(candidate, grammar, limits)) {
        out.status = "expression_limits_or_grammar";
        return out;
    }
    out.expression.emplace(std::move(candidate));
    out.status = "success";
    out.cpuSeconds = static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC;
    return out;
}

InitialExpressionBatch makeBatch(std::shared_ptr<const RegressionProblem> problem,
                                 const ExpressionGrammar& g,
                                 const std::string& arm,
                                 std::uint64_t initSeed,
                                 std::size_t slots,
                                 std::uint64_t allowance,
                                 std::size_t& featureCount,
                                 std::size_t& workspaceBytes,
                                 std::uint64_t& challengerWork,
                                 double& challengerCpu,
                                 std::string& detail,
                                 RandomContext& rng) {
    const auto& training = *problem;
    ConstructiveInitializerConfig cc;
    cc.seed = initSeed;
    const auto released = constructiveInitialExpressionProvider(g, cc);
    const auto reserve = std::uint64_t{2'000'000};
    auto b = released(training, slots, allowance);
    if (arm == "B")
        return b;
    const auto available = b.workUnits <= allowance && allowance - b.workUnits > reserve
                               ? allowance - b.workUnits
                               : std::uint64_t{0};
    if (!available) {
        detail = "released=" + b.status + ";challenger=resource_limit_no_reserved_work";
        return b;
    }
    const auto quadratic = quadraticBasis(training.dimensions());
    const auto basis = arm == "P" ? quadratic
                                   : randomMonomialBasis(training.dimensions(), quadratic.size(),
                                                         initSeed ^ 0x7f4a7c159e3779b9ULL);
    const auto proposal = buildPolynomialProposal(training, g, basis, available);
    featureCount = proposal.featureCount;
    workspaceBytes = proposal.workspaceBytes;
    challengerWork = proposal.workUnits;
    challengerCpu = proposal.cpuSeconds;
    detail = "released=" + b.status + ";challenger=" + proposal.status;
    if (!proposal.expression)
        return b;
    InitialExpressionBatch combined;
    if (!b.expressions.empty())
        combined.expressions.push_back(b.expressions.front());
    combined.expressions.push_back(*proposal.expression);
    const auto extraInitializations = combined.expressions.size() > b.expressions.size()
                                          ? combined.expressions.size() - b.expressions.size()
                                          : 0;
    if (extraInitializations) {
        ExpressionVariation variation(problem, g);
        for (std::size_t i = 0; i < extraInitializations; ++i)
            (void)variation.initialize(rng.engine());
    }
    combined.workUnits = b.workUnits + proposal.workUnits;
    combined.status = detail;
    if (combined.workUnits > allowance || combined.expressions.size() > slots)
        throw std::logic_error("combined provider exceeded declared resource allowance");
    return combined;
}

} // namespace
namespace {
struct Refit {
    std::optional<Expression> expression;
    std::string status = "declined";
    std::uint64_t work = 0;
    std::size_t workspace = 0;
    double cpu = 0;
    std::size_t coefficients = 0;
};

std::string hashTextLocal(const std::string& value) {
    std::uint64_t h = 1469598103934665603ULL;
    for (unsigned char c : value) { h ^= c; h *= 1099511628211ULL; }
    std::ostringstream s; s << std::hex << std::setw(16) << std::setfill('0') << h;
    return s.str();
}

Refit refitRetainedTerms(const RegressionProblem& problem, const ExpressionGrammar& g,
                         const Expression& scaffold, std::uint64_t workAllowance,
                         std::size_t workspaceAllowance) {
    Refit out;
    const auto started = std::clock();
    const auto rows = problem.trainingRows();
    const auto limits = problem.limits();
    std::vector<std::size_t> indices;
    for (std::size_t i = 0; i < scaffold.nodes().size(); ++i) {
        if (scaffold.nodes()[i].kind() == ExpressionKind::Constant) {
            if (std::abs(std::abs(scaffold.nodes()[i].constantValue()) - 1.0) > 0.0) {
                out.status = "not_signed_unit_scaffold"; return out;
            }
            indices.push_back(i);
        }
    }
    if (indices.empty()) { out.status = "no_coefficients"; return out; }
    out.coefficients = indices.size();
    try {
        out.workspace = checkedWorkspace(rows.size(), indices.size(), problem.dimensions(),
                                         indices.size(), scaffold.nodeCount());
    } catch (...) { out.status = "workspace_overflow"; return out; }
    if (rows.empty() || indices.size() > rows.size() || out.workspace > workspaceAllowance) {
        out.status = "resource_limit"; return out;
    }
    const auto nodeEvals = static_cast<std::uint64_t>(rows.size()) * indices.size() * scaffold.nodeCount();
    if (nodeEvals > workAllowance) { out.status = "work_limit"; return out; }
    auto zero = scaffold;
    for (const auto i : indices) zero = zero.withConstant(i, 0.0);
    out.work = nodeEvals;
    std::vector<std::vector<double>> design(rows.size(), std::vector<double>(indices.size()));
    std::vector<double> target; target.reserve(rows.size());
    for (const auto& row : rows) target.push_back(row.target);
    for (std::size_t col = 0; col < indices.size(); ++col) {
        auto one = zero.withConstant(indices[col], 1.0);
        for (std::size_t r = 0; r < rows.size(); ++r) {
            const auto v = one.evaluate(rows[r].inputs);
            if (!v.valid() || !std::isfinite(v.value())) { out.status = "invalid_feature"; return out; }
            design[r][col] = v.value();
        }
    }
    std::uint64_t qrWork = 0;
    auto addQrWork = [&] {
        if (qrWork > std::numeric_limits<std::uint64_t>::max() - out.work)
            out.work = std::numeric_limits<std::uint64_t>::max();
        else out.work += qrWork;
    };
    try {
        const auto fit = genetik_rational_detail::householderLeastSquaresDetailed(
            design, target, 10000, indices.size(), workspaceAllowance, &qrWork,
            workAllowance - nodeEvals);
        addQrWork();
        if (out.work > workAllowance) { out.status = "work_limit"; return out; }
        if (fit.coefficients.size() != indices.size()) { out.status = "rank_deficient"; return out; }
        auto fitted = zero;
        for (std::size_t i = 0; i < indices.size(); ++i) {
            const double c = fit.coefficients[i];
            if (!std::isfinite(c) || std::abs(c) > limits.maxAbsConstant) {
                out.status = "coefficient_bound"; return out;
            }
            fitted = fitted.withConstant(indices[i], c);
        }
        if (!genetik_constructive_detail::expressionAllowedBy(fitted, g, limits)) {
            out.status = "grammar_or_expression_limit"; return out;
        }
        if (fitted.nodeCount() > std::numeric_limits<std::uint64_t>::max() - out.work)
            { out.work=std::numeric_limits<std::uint64_t>::max(); out.status="work_limit"; return out; }
        out.work += fitted.nodeCount();
        if (out.work > workAllowance) { out.status = "work_limit"; return out; }
        out.expression.emplace(std::move(fitted));
        out.status = "success";
    } catch (const std::length_error&) {
        addQrWork(); out.status = "resource_limit";
    } catch (const std::invalid_argument& e) {
        addQrWork();
        const std::string reason=e.what();
        if (reason.find("rank-deficient")!=std::string::npos ||
            reason.find("rank deficient")!=std::string::npos ||
            reason.find("ill-conditioned")!=std::string::npos) out.status="rank_deficient";
        else throw;
    }
    out.cpu = static_cast<double>(std::clock() - started) / CLOCKS_PER_SEC;
    return out;
}

struct Trace {
    std::vector<std::string> raw;
    std::vector<std::string> prepared;
    std::string generation0Hash, generation0Best, rngHash, traceHash;
    std::uint64_t losses = 0, candidates = 0, generations = 0;
};

struct RunResult {
    std::string workload, arm, stop, target, evoExpression, evolutionIncumbent, finalExpression, proposal, refitExpression;
    std::string rawHash, preparedHash, generation0RngHash, endRngHash, traceHash;
    std::string rawExpressions, preparedExpressions, generation0Best;
    std::string initStatus, proposalStatus, refitStatus, choice;
    double cpu = 0, elapsed = 0, initCpu = 0, proposalCpu = 0, refitCpu = 0;
    double train = INFINITY, interpolation = INFINITY, extrapolation = INFINITY;
    double proposalTrain = INFINITY, baselineTrain = INFINITY, evolutionIncumbentTrain = INFINITY;
    double publicSearchCpu = 0, finalRefinementCpu = 0;
    std::uint64_t initWork = 0, proposalWork = 0, refitWork = 0, allLosses = 0;
    std::uint64_t searchLosses = 0, refineLosses = 0, candidateEvaluations = 0, generations = 0;
    std::size_t workspace = 0, nodes = 0, depth = 0, proposalNodes = 0, fitCoefficients = 0;
    std::size_t uniqueStructures = 0;
    std::string final;
};

RunResult runOne(std::size_t wi, char arm, double budget, std::uint64_t dataset,
                 std::uint64_t searchSeed, bool fixed = false) {
    const auto& spec = specs[wi];
    const auto law = makeLaw(wi, dataset);
    const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, dataset, dataset, 0), {31,6,2});
    const auto interp = RegressionProblem::create(rowsFor(wi,512,dataset+100000,dataset,1), {31,6,2});
    const auto extra = RegressionProblem::create(rowsFor(wi,512,dataset+200000,dataset,2), {31,6,2});
    auto g = grammar();
    SymbolicRegressionConfig cfg;
    cfg.population=48; cfg.elites=2; cfg.grammar=g;
    cfg.fitting.emplace(); cfg.fitting->lower=-2; cfg.fitting->upper=2;
    cfg.fitting->initialStep=.5; cfg.fitting->minimumStep=1e-8;
    cfg.fitting->maxSweeps=4; cfg.fitting->maxProposals=64; cfg.fitting->maxLossAttempts=64;
    cfg.initialExpressionSlots=arm=='A'?0:2;
    cfg.maximumInitializerWorkUnits=100'000'000;
    const std::uint64_t lossCap=600'000, reserve=1'200;
    cfg.maxTrainingLossAttempts=lossCap; cfg.maxEvaluations=lossCap;
    cfg.maxGenerationAttempts=fixed?4:static_cast<std::uint32_t>(lossCap/cfg.population+2);
    cfg.fitEveryGenerations=1;
    SymbolicFinalRefinementConfig rf; rf.maxLossAttempts=reserve; rf.fitting.emplace();
    rf.fitting->lower=-2; rf.fitting->upper=2; rf.fitting->initialStep=.5;
    rf.fitting->minimumStep=1e-10; rf.fitting->maxSweeps=128;
    rf.fitting->maxProposals=8192; rf.fitting->maxLossAttempts=400;
    cfg.finalRefinement=rf;

    const auto initSeed=searchSeed^0x9e3779b97f4a7c15ULL;
    std::string initStatus="disabled", initDetail, proposalText, proposalStatus="not_requested";
    std::size_t proposalFeatures=0, proposalWorkspace=0, proposalNodes=0;
    std::uint64_t proposalUnits=0; double proposalCpu=0, initCpu=0;
    RandomContext rng(static_cast<std::uint32_t>(searchSeed));
    InitialExpressionProvider provider;
    if (arm=='B' || arm=='Q' || arm=='R') {
        ConstructiveInitializerConfig cc; cc.seed=initSeed;
        auto released=constructiveInitialExpressionProvider(g,cc);
        provider=[&,released](const RegressionProblem& p,std::size_t slots,std::uint64_t allowance) {
            const auto t=std::clock(); auto batch=released(p,slots,allowance);
            initCpu=static_cast<double>(std::clock()-t)/CLOCKS_PER_SEC;
            initStatus=batch.status; initDetail=batch.detail;
            return batch;
        };
    } else if (arm=='P') {
        provider=[&](const RegressionProblem& p,std::size_t slots,std::uint64_t allowance) {
            const auto t=std::clock();
            std::string detail;
            auto batch=makeBatch(train,g,"P",initSeed,slots,allowance,proposalFeatures,
                                 proposalWorkspace,proposalUnits,proposalCpu,detail,rng);
            initCpu=static_cast<double>(std::clock()-t)/CLOCKS_PER_SEC;
            initStatus=batch.status+";"+detail;
            proposalStatus=detail.find("challenger=success")!=std::string::npos?"success":"not_success";
            if (!batch.expressions.empty()) proposalText=batch.expressions.back().toString();
            return batch;
        };
    }
    auto objective=std::make_shared<TrainingObjective>(train,lossCap);
    Trace trace;
    const auto cpuStart=std::clock(); const auto wallStart=std::chrono::steady_clock::now();
    bool phaseStopped=false;
    std::set<std::string> allStructures;
    cfg.generationSnapshot=[&](const SymbolicRegressionSnapshot& s) {
        if (s.generation==0) {
            std::ostringstream state; state<<rng.engine(); trace.generation0Hash=hashTextLocal(state.str());
            trace.generation0Best=s.best.text();
        }
        std::ostringstream step; step<<s.generation<<':'<<std::setprecision(17)<<s.best.fitness()<<':'<<s.best.text()<<'|';
        for (const auto& c:s.committedCandidates) {
            step<<c.text()<<';'; allStructures.insert(genetik_detail::expressionStructureKey(c.expression()));
        }
        trace.traceHash+=step.str();
        if (!fixed && static_cast<double>(std::clock()-cpuStart)/CLOCKS_PER_SEC >= budget-1.25 &&
            objective->work().lossAttempts < cfg.maxTrainingLossAttempts-reserve && !phaseStopped) {
            objective->setPhaseMaximum(objective->work().lossAttempts);
            phaseStopped=true;
        }
        return false;
    };
    const auto result=symbolicRegression(train,cfg,rng,objective,provider);
    const auto searchCpu=static_cast<double>(std::clock()-cpuStart)/CLOCKS_PER_SEC;
    double proposalTrain=INFINITY, baselineTrain=result.best?result.best->fitness():INFINITY;
    std::string selected=result.best?result.best->expression().toString():"";
    std::string choice="baseline", refitStatus="not_requested";
    double refitCpu=0; std::uint64_t refitWork=0; std::size_t refitWorkspace=0, fitCoefficients=0;
    std::string refitText;
    if (arm=='Q' || arm=='R') {
        const auto start=std::clock();
        constexpr std::uint64_t retainedProviderReserve=2'000'000;
        const auto remainingAfterReleased = cfg.maximumInitializerWorkUnits > result.initializerWorkUnits
                               ? cfg.maximumInitializerWorkUnits-result.initializerWorkUnits : 0;
        const auto available=remainingAfterReleased>retainedProviderReserve
                               ? remainingAfterReleased-retainedProviderReserve : 0;
        const auto basis=arm=='Q'?quadraticBasis(train->dimensions()):
             randomMonomialBasis(train->dimensions(),quadraticBasis(train->dimensions()).size(),
                                 initSeed^0x7f4a7c159e3779b9ULL);
        const auto pp=buildPolynomialProposal(*train,g,basis,available);
        proposalStatus=pp.status; proposalFeatures=pp.featureCount; proposalWorkspace=pp.workspaceBytes;
        proposalUnits=pp.workUnits; proposalCpu=pp.cpuSeconds;
        if (pp.expression) {
            proposalText=pp.expression->toString(); proposalNodes=pp.expression->nodeCount();
            const auto refitStarted=std::clock();
            const auto fitted=refitRetainedTerms(*train,g,*pp.expression,
                available>pp.workUnits?available-pp.workUnits:0,64*1024*1024);
            refitCpu=static_cast<double>(std::clock()-refitStarted)/CLOCKS_PER_SEC;
            refitStatus=fitted.status; refitWork=fitted.work;
            refitWorkspace=fitted.workspace; fitCoefficients=fitted.coefficients;
            if (fitted.expression) {
                refitText=fitted.expression->toString();
                // The baseline run is complete. This is the only full objective check
                // and is charged to its existing 600,000-loss budget.
                try {
                    const auto scored=objective->measure(*fitted.expression).loss;
                    if (scored.state()==FitnessState::Valid) proposalTrain=scored.score();
                    if (std::isfinite(proposalTrain) && proposalTrain < baselineTrain && proposalTrain <= 1e-12) {
                        selected=refitText; choice="refit";
                    } else choice="baseline_threshold_or_loss";
                } catch (const TrainingLossBudgetExceeded&) { refitStatus="loss_budget_exhausted"; }
            }
        }
        (void)start;
    }
    const double cpu=static_cast<double>(std::clock()-cpuStart)/CLOCKS_PER_SEC;
    const double elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-wallStart).count();
    std::string stop=searchStopName(result.stoppingReason);
    double trainMse=INFINITY, interpolation=INFINITY, extrap=INFINITY;
    std::size_t nodes=0, depth=0;
    if (selected.size()) {
        const auto e=parseExpression(selected,spec.dimensions,{},train->limits());
        trainMse=choice=="refit"?proposalTrain:baselineTrain;
        const auto b=interp->measure(e).loss, c=extra->measure(e).loss;
        interpolation=b.state()==FitnessState::Valid?b.score():INFINITY;
        extrap=c.state()==FitnessState::Valid?c.score():INFINITY;
        nodes=e.nodeCount(); depth=e.depth();
    }
    std::ostringstream raw, prepared, rngState;
    for (const auto& s:result.rawInitialExpressions) raw<<s<<'\n';
    for (const auto& s:result.preparedInitialExpressions) prepared<<s<<'\n';
    rngState<<rng.engine();
    RunResult rr;
    rr.workload=spec.name; rr.arm=std::string(1,arm); rr.stop=stop; rr.target=law.targetText;
    rr.evoExpression=result.best?result.best->expression().toString():"";
    rr.evolutionIncumbent=result.finalRefinementWork.incumbentExpression;
    rr.finalExpression=selected; rr.proposal=proposalText; rr.refitExpression=refitText;
    rr.rawHash=hashTextLocal(raw.str()); rr.preparedHash=hashTextLocal(prepared.str());
    rr.rawExpressions=raw.str(); rr.preparedExpressions=prepared.str(); rr.generation0Best=trace.generation0Best;
    rr.generation0RngHash=trace.generation0Hash; rr.endRngHash=hashTextLocal(rngState.str());
    rr.traceHash=hashTextLocal(trace.traceHash); rr.initStatus=initStatus;
    rr.proposalStatus=proposalStatus; rr.refitStatus=refitStatus; rr.choice=choice;
    rr.cpu=cpu; rr.elapsed=elapsed; rr.initCpu=initCpu; rr.proposalCpu=proposalCpu; rr.refitCpu=refitCpu;
    rr.train=trainMse; rr.interpolation=interpolation; rr.extrapolation=extrap;
    rr.proposalTrain=proposalTrain; rr.baselineTrain=baselineTrain;
    rr.evolutionIncumbentTrain=result.finalRefinementWork.incumbentFitness.value_or(INFINITY);
    rr.publicSearchCpu=searchCpu; rr.finalRefinementCpu=result.finalRefinementWork.cpuSeconds;
    rr.initWork=result.initializerWorkUnits; rr.proposalWork=proposalUnits; rr.refitWork=refitWork;
    rr.allLosses=objective->work().lossAttempts; rr.searchLosses=result.trainingWork.lossAttempts;
    rr.refineLosses=result.finalRefinementWork.lossAttempts;
    rr.candidateEvaluations=result.candidateEvaluations; rr.generations=result.publishedGenerations;
    rr.workspace=std::max(proposalWorkspace,refitWorkspace); rr.nodes=nodes; rr.depth=depth; rr.proposalNodes=proposalNodes;
    rr.fitCoefficients=fitCoefficients; rr.uniqueStructures=allStructures.size();
    return rr;
}

void contractTest() {
    const std::vector<RegressionRow> rows{{{-1.0},std::sin(-1.0)+.7},{{-.5},std::sin(-.5)+.175},{{0.0},0.0},{{.5},std::sin(.5)+.175},{{1.0},std::sin(1.0)+.7}};
    const auto p=RegressionProblem::create(rows,{31,6,2});
    auto base=SymbolicRegressionConfig{}; base.population=8; base.elites=1;
    base.maxGenerationAttempts=10; base.maxEvaluations=1000; base.maxTrainingLossAttempts=1000;
    base.fitting.emplace(); base.fitting->lower=-2; base.fitting->upper=2;
    base.fitting->maxSweeps=2; base.fitting->maxProposals=16; base.fitting->maxLossAttempts=16;
    SymbolicFinalRefinementConfig rf; rf.maxLossAttempts=120; rf.fitting=base.fitting;
    rf.fitting->maxSweeps=8; rf.fitting->maxProposals=256; rf.fitting->maxLossAttempts=40;
    base.finalRefinement=rf;
    // Phase-limit stop is a budget boundary, not external cancellation. Reserve is restored and fitting runs.
    auto o=std::make_shared<TrainingObjective>(p,1000); bool limited=false;
    base.generationSnapshot=[&](const SymbolicRegressionSnapshot& s) {
        if (!limited) { o->setPhaseMaximum(o->work().lossAttempts); limited=true; }
        return false;
    };
    RandomContext r1(8811); const auto phased=symbolicRegression(p,base,r1,o);
    if (!limited || phased.stoppingReason!=SearchStop::EvaluationBudget ||
        !phased.finalRefinementWork.lossAttempts || !phased.finalRefinementWork.incumbentFitness ||
        *phased.finalRefinementWork.incumbentFitness<=0.0)
        throw std::runtime_error(std::string("phase-limit failure stop=")+searchStopName(phased.stoppingReason)+" attempts="+std::to_string(phased.finalRefinementWork.lossAttempts)+" inc="+(phased.finalRefinementWork.incumbentFitness?std::to_string(*phased.finalRefinementWork.incumbentFitness):"none")+" limited="+std::to_string(limited));
    // Exact-fit skip: the public API receives an exact legal initial expression.
    auto exactCfg=base; exactCfg.generationSnapshot={}; exactCfg.initialExpressionSlots=1;
    exactCfg.maximumInitializerWorkUnits=1000;
    auto exactProvider=[&](const RegressionProblem& q,std::size_t,std::uint64_t) {
        return InitialExpressionBatch{{Expression::variable(0,q.dimensions(),q.limits())},1,"success",{}};
    };
    const auto linear=RegressionProblem::create(rows,{31,6,2});
    const std::vector<RegressionRow> exactRows{{{-1.0},-1.0},{{-.5},-.5},{{0.0},0.0},{{.5},.5},{{1.0},1.0}};
    const auto exactProblem=RegressionProblem::create(exactRows,{31,6,2});
    auto exactObj=std::make_shared<TrainingObjective>(exactProblem,1000); RandomContext r2(8812);
    const auto exact=symbolicRegression(exactProblem,exactCfg,r2,exactObj,exactProvider);
    if (!exact.best || exact.best->fitness()!=0.0 || exact.finalRefinementWork.lossAttempts!=0)
        throw std::runtime_error("exact fit did not skip final refinement");
    // Genuine callback cancellation remains distinct and suppresses refinement.
    auto cancelCfg=base; auto cancelObj=std::make_shared<TrainingObjective>(p,1000);
    cancelCfg.generationSnapshot=[](const SymbolicRegressionSnapshot&) { return true; };
    RandomContext r3(8813); const auto cancelled=symbolicRegression(p,cancelCfg,r3,cancelObj);
    if (cancelled.stoppingReason!=SearchStop::Cancelled || cancelled.finalRefinementWork.lossAttempts!=0)
        throw std::runtime_error("genuine cancellation was not preserved");
    std::cout<<"CONTRACT\tphase_limit="<<searchStopName(phased.stoppingReason)
             <<"\tphase_refine="<<phased.finalRefinementWork.lossAttempts
             <<"\texact="<<searchStopName(exact.stoppingReason)
             <<"\texact_refine="<<exact.finalRefinementWork.lossAttempts
             <<"\tcancel="<<searchStopName(cancelled.stoppingReason)
             <<"\tcancel_refine="<<cancelled.finalRefinementWork.lossAttempts<<'\n';
}

std::string flatten(std::string value) {
    for (std::size_t p=0; (p=value.find('\n',p))!=std::string::npos; ) {
        value.replace(p,1," || "); p+=4;
    }
    while (value.size()>=4 && value.substr(value.size()-4)==" || ") value.resize(value.size()-4);
    return value;
}
void print(const RunResult& r) {
    std::cout<<std::setprecision(17)<<"RUN\t"<<r.workload<<'\t'<<r.arm<<'\t'<<r.cpu<<'\t'<<r.elapsed
      <<'\t'<<r.stop<<'\t'<<r.initStatus<<'\t'<<r.initWork<<'\t'<<r.proposalStatus<<'\t'<<r.proposalWork
      <<'\t'<<r.refitStatus<<'\t'<<r.refitWork<<'\t'<<r.workspace<<'\t'<<r.initCpu<<'\t'<<r.proposalCpu
      <<'\t'<<r.refitCpu<<'\t'<<r.publicSearchCpu<<'\t'<<r.finalRefinementCpu
      <<'\t'<<r.searchLosses<<'\t'<<r.allLosses<<'\t'<<r.refineLosses<<'\t'<<r.candidateEvaluations<<'\t'<<r.generations
      <<'\t'<<r.uniqueStructures<<'\t'<<r.evolutionIncumbentTrain<<'\t'<<r.baselineTrain<<'\t'<<r.proposalTrain<<'\t'<<r.train
      <<'\t'<<r.interpolation<<'\t'<<r.extrapolation<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.fitCoefficients
      <<'\t'<<r.choice<<'\t'<<r.generation0RngHash<<'\t'<<r.rawHash<<'\t'<<r.preparedHash<<'\t'<<r.traceHash
      <<'\t'<<r.endRngHash<<'\t'<<r.target<<'\t'<<r.generation0Best<<'\t'<<r.evolutionIncumbent
      <<'\t'<<r.evoExpression<<'\t'<<r.proposal<<'\t'<<r.refitExpression<<'\t'<<r.finalExpression
      <<'\t'<<flatten(r.rawExpressions)<<'\t'<<flatten(r.preparedExpressions)<<'\n';
}
}

// Append to the instrumented copy of the archived probe via prepare.py.
// No call to symbolicRegression. Evaluate only the archived development inputs.
int main() {
    std::cout << std::setprecision(17);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        std::string workload, seedText, expectedSupport;
        if (!std::getline(input, workload, '\t') || !std::getline(input, seedText, '\t') ||
            !std::getline(input, expectedSupport))
            throw std::invalid_argument("missing archived support");
        const auto seed = std::stoull(seedText);
        std::size_t wi = 0;
        while (wi < std::size(specs) && workload != specs[wi].name)
            ++wi;
        if (wi == std::size(specs))
            throw std::invalid_argument("unknown workload");

        const auto& spec = specs[wi];
        const ExpressionLimits limits{31, 6, 2};
        const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, seed, seed, 0), limits);
        const auto basis = quadraticBasis(spec.dimensions);
        const auto pp = buildPolynomialProposal(*train, grammar(), basis, 100000000);
        if (!pp.expression || pp.expression->toString() != expectedSupport)
            throw std::runtime_error("support differs for " + workload + " " + seedText);
        const auto& scaffold = *pp.expression;
        const auto nodes = scaffold.nodes();
        auto direct = scaffold;
        std::size_t k = 0;
        bool legal = true;
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (nodes[i].kind() != ExpressionKind::Constant)
                continue;
            const double c = retainedCoefficients.at(k++);
            if (std::copysign(1., c) != nodes[i].constantValue())
                throw std::runtime_error("coefficient order mismatch");
            if (!std::isfinite(c) || std::abs(c) > limits.maxAbsConstant)
                legal = false;
            else
                direct = direct.withConstant(i, c);
        }
        if (k != retainedCoefficients.size())
            throw std::runtime_error("wrong column count");
        legal = legal && genetik_constructive_detail::expressionAllowedBy(direct, grammar(), limits);
        const auto second = refitRetainedTerms(*train, grammar(), scaffold,
                                               100000000 - pp.workUnits, 64 * 1024 * 1024);
        if (!second.expression)
            throw std::runtime_error("unexpected second-solve failure");

        // Predictions on both validation sets are produced only after both fits.
        const auto interp = RegressionProblem::create(rowsFor(wi, 512, seed + 100000, seed, 1), limits);
        const auto wider = RegressionProblem::create(rowsFor(wi, 512, seed + 200000, seed, 2), limits);
        const auto emit = [&](const Expression& model) {
            for (const auto& data : {train, interp, wider}) {
                const auto f = data->measure(model).loss;
                if (f.state() != FitnessState::Valid)
                    throw std::runtime_error("invalid MSE");
                std::cout << '\t' << f.score();
            }
            std::cout << '\t' << model.toString();
        };
        std::cout << workload << '\t' << seedText;
        if (legal)
            emit(direct);
        else
            std::cout << "\tinf\tinf\tinf\tdeclined";
        emit(*second.expression);
        std::cout << '\n';
    }
}
