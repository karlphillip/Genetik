#define main compact_probe_original_main
#include "compact_api_probe_reference.cpp"
#undef main

namespace {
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

int main(int argc, char** argv) {
    if (argc != 6) {
        std::cerr << "usage: polynomial_challenger_probe workload-index A|B|C|P|R budget dataset-seed search-seed\n";
        return 2;
    }
    const auto wi = std::stoull(argv[1]);
    const std::string arm = argv[2];
    const double budget = std::stod(argv[3]);
    const auto dataset = std::stoull(argv[4]);
    const auto searchSeed = std::stoull(argv[5]);
    if (wi >= std::size(specs) || arm.size() != 1 || std::string("ABCPR").find(arm[0]) == std::string::npos)
        return 2;
    const auto& spec = specs[wi];
    const auto law = makeLaw(wi, dataset);
    const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, dataset, dataset, 0), {31, 6, 2});
    const auto interpolation = RegressionProblem::create(rowsFor(wi, 512, dataset + 100000, dataset, 1), {31, 6, 2});
    const auto extrapolation = RegressionProblem::create(rowsFor(wi, 512, dataset + 200000, dataset, 2), {31, 6, 2});
    auto g = grammar();
    SymbolicRegressionConfig cfg;
    cfg.population = 48;
    cfg.elites = 2;
    cfg.grammar = g;
    cfg.fitting.emplace();
    cfg.fitting->lower = -2;
    cfg.fitting->upper = 2;
    cfg.fitting->initialStep = .5;
    cfg.fitting->minimumStep = 1e-8;
    cfg.fitting->maxSweeps = 4;
    cfg.fitting->maxProposals = 64;
    cfg.fitting->maxLossAttempts = 64;
    cfg.initialExpressionSlots = arm == "A" ? 0 : 2;
    cfg.maximumInitializerWorkUnits = 100'000'000;
    const auto lossCap = static_cast<std::uint64_t>(600000.0 * budget / 10.0);
    const auto reserve = std::min<std::uint64_t>(1200, lossCap / 4);
    cfg.maxTrainingLossAttempts = std::max<std::uint64_t>(lossCap, cfg.population + reserve);
    cfg.maxEvaluations = std::max<std::uint64_t>(cfg.population, lossCap);
    cfg.maxGenerationAttempts = static_cast<std::uint32_t>(cfg.maxEvaluations / cfg.population + 2);
    cfg.fitEveryGenerations = 1;
    SymbolicFinalRefinementConfig rf;
    rf.maxLossAttempts = reserve;
    rf.fitting.emplace();
    rf.fitting->lower = -2;
    rf.fitting->upper = 2;
    rf.fitting->initialStep = .5;
    rf.fitting->minimumStep = 1e-10;
    rf.fitting->maxSweeps = 128;
    rf.fitting->maxProposals = 8192;
    rf.fitting->maxLossAttempts = 400;
    cfg.finalRefinement = rf;
    RandomContext rng(static_cast<std::uint32_t>(searchSeed));
    const auto initSeed = searchSeed ^ 0x9e3779b97f4a7c15ULL;
    std::size_t challengerFeatures = 0, challengerWorkspace = 0;
    std::uint64_t challengerWork = 0;
    double challengerCpu = 0;
    std::string initializerDetail;
    InitialExpressionProvider provider;
    std::vector<std::string> providedExpressions;
    std::string generationZeroBest;
    std::string generationZeroEngineHash;
    if (arm == "B" || arm == "P" || arm == "R") {
        provider = [&, arm](const RegressionProblem& p, std::size_t slots, std::uint64_t allowance) {
            auto batch = makeBatch(train, g, arm, initSeed, slots, allowance, challengerFeatures,
                                   challengerWorkspace, challengerWork, challengerCpu,
                                   initializerDetail, rng);
            for (const auto& expression : batch.expressions)
                providedExpressions.push_back(expression.toString());
            initializerDetail += ";provider_expression_count=" + std::to_string(batch.expressions.size());
            return batch;
        };
    } else if (arm == "C") {
        provider = [&, initSeed](const RegressionProblem& p, std::size_t slots, std::uint64_t allowance) {
            ConstructiveInitializerConfig cc;
            cc.seed = initSeed;
            auto batch = constructiveInitialExpressionProvider(g, cc)(p, slots, allowance);
            for (const auto& expression : batch.expressions)
                providedExpressions.push_back(expression.toString());
            return batch;
        };
    }
    const auto cpuStart = std::clock();
    const auto wallStart = std::chrono::steady_clock::now();
    double firstThreshold = -1;
    auto objective = std::make_shared<TrainingObjective>(train, cfg.maxTrainingLossAttempts);
    cfg.generationSnapshot = [&](const SymbolicRegressionSnapshot& snapshot) {
        if (snapshot.generation == 0) {
            generationZeroBest = snapshot.best.text();
            generationZeroEngineHash = hashText([&] {
                std::ostringstream stream;
                stream << rng.engine();
                return stream.str();
            }());
        }
        if (firstThreshold < 0 && snapshot.best.fitnessState() == FitnessState::Valid &&
            snapshot.best.fitness() <= 1e-4)
            firstThreshold = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
        if (static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC >= budget - .65 &&
            objective->work().lossAttempts < cfg.maxTrainingLossAttempts - reserve)
            return true;
        return false;
    };
    auto result = symbolicRegression(train, cfg, rng, objective, provider);
    const double cpu = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
    const double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - wallStart).count();
    double trainMse = INFINITY, interpolationMse = INFINITY, extrapolationMse = INFINITY;
    std::string expression;
    std::size_t nodes = 0, depth = 0;
    if (result.best) {
        expression = result.best->text();
        nodes = result.best->expression().nodeCount();
        depth = result.best->expression().depth();
        const auto a = train->measure(result.best->expression()).loss;
        const auto b = interpolation->measure(result.best->expression()).loss;
        const auto c = extrapolation->measure(result.best->expression()).loss;
        if (a.state() == FitnessState::Valid) trainMse = a.score();
        if (b.state() == FitnessState::Valid) interpolationMse = b.score();
        if (c.state() == FitnessState::Valid) extrapolationMse = c.score();
    }
    std::ostringstream state;
    state << rng.engine();
    std::cout << std::setprecision(17)
              << "RUN\t" << spec.name << '\t' << arm << '\t' << budget << '\t' << dataset << '\t'
              << searchSeed << '\t' << cpu << '\t' << elapsed << '\t' << result.initializerStatus << '\t'
              << result.initializerWorkUnits << '\t' << challengerFeatures << '\t' << challengerWorkspace << '\t'
              << challengerWork << '\t' << challengerCpu << '\t' << result.rawInitialExpressions.size() << '\t'
              << result.finalRefinementWork.lossAttempts << '\t' << result.candidateEvaluations << '\t'
              << result.publishedGenerations << '\t' << result.trainingWork.lossAttempts << '\t'
              << firstThreshold << '\t' << generationZeroEngineHash << '\t' << trainMse << '\t' << interpolationMse << '\t'
              << extrapolationMse << '\t' << nodes << '\t' << depth << '\t' << hashText(state.str()) << '\t'
              << law.targetText << '\t' << expression << '\t' << generationZeroBest << '\t'
              << initializerDetail << '\t';
    for (std::size_t i = 0; i < providedExpressions.size(); ++i) {
        if (i)
            std::cout << " || ";
        std::cout << providedExpressions[i];
    }
    std::cout << '\n';
}
