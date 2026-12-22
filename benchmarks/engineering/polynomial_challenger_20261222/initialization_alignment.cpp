// Public-API diagnostic only. This never changes the library's RNG policy.
#include <SymbolicRegression.hpp>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
constexpr std::size_t slots = 2;
constexpr std::size_t population = 48;
enum class Mode { ordinary, empty, inserted, aligned, replay };
struct Observation {
    std::vector<std::string> raw;
    std::vector<std::string> prepared;
    std::mt19937 engine;
};

Observation observe(std::uint32_t seed, std::size_t dimensions, Mode mode) {
    std::vector<RegressionRow> rows;
    for (unsigned i = 0; i < 32; ++i) {
        std::vector<double> x;
        for (std::size_t j = 0; j < dimensions; ++j)
            x.push_back(static_cast<double>((i * (7 + 4 * j) + 3 * j) % 37) / 37.0 - 0.5);
        rows.push_back({x, x.front() + x.back() * x.back()});
    }
    const auto problem = RegressionProblem::create(rows, {31, 8, 2});
    SymbolicRegressionConfig cfg;
    cfg.population = population;
    cfg.maxGenerationAttempts = 0;
    cfg.maxEvaluations = population;
    cfg.maxTrainingLossAttempts = population;
    RandomContext rng(seed);
    InitialExpressionProvider provider;
    if (mode != Mode::ordinary) {
        cfg.initialExpressionSlots = slots;
        cfg.maximumInitializerWorkUnits = slots;
        std::vector<Expression> supplied;
        if (mode == Mode::aligned || mode == Mode::replay) {
            // Advance by complete random initializations, not a fixed number of draws.
            ExpressionVariation variation(problem, cfg.grammar);
            for (std::size_t i = 0; i < slots; ++i) {
                auto candidate = variation.initialize(rng.engine());
                supplied.push_back(candidate.expression());
            }
        }
        if (mode == Mode::inserted || mode == Mode::aligned) {
            supplied = {Expression::variable(0, dimensions, problem->limits()),
                        Expression::variable(1, dimensions, problem->limits())};
        }
        provider = [supplied](const RegressionProblem&, std::size_t, std::uint64_t) {
            return InitialExpressionBatch{supplied, supplied.size(),
                                          supplied.empty() ? "resource_limit" : "success", {}};
        };
    }
    const auto result = symbolicRegression(problem, cfg, rng, {}, provider);
    if (result.rawInitialExpressions.size() != population ||
        result.preparedInitialExpressions.size() != population || result.publishedGenerations != 0)
        throw std::runtime_error("incomplete or unexpected generation");
    return {result.rawInitialExpressions, result.preparedInitialExpressions, rng.engine()};
}

bool same(const Observation& a, const Observation& b) {
    return a.raw == b.raw && a.prepared == b.prepared && a.engine == b.engine;
}
} // namespace

int main() {
    unsigned failures = 0;
    std::cout << "dimensions\tseed\tempty_matches\tshifted_46_match\tinserted_rng_differs"
                 "\taligned_tail_matches\taligned_rng_matches\treplay_matches\n";
    for (const std::size_t d : {3, 5}) {
        for (std::uint32_t seed = 42001; seed <= 42020; ++seed) {
            const auto base = observe(seed, d, Mode::ordinary);
            const auto empty = observe(seed, d, Mode::empty);
            const auto inserted = observe(seed, d, Mode::inserted);
            const auto aligned = observe(seed, d, Mode::aligned);
            const auto replay = observe(seed, d, Mode::replay);
            const bool shifted = std::equal(inserted.raw.begin() + slots, inserted.raw.end(),
                                            base.raw.begin());
            const bool tail = std::equal(aligned.raw.begin() + slots, aligned.raw.end(),
                                         base.raw.begin() + slots);
            std::cout << d << '\t' << seed;
            for (bool ok : {same(base, empty), shifted, inserted.engine != base.engine, tail,
                            aligned.engine == base.engine, same(base, replay)}) {
                std::cout << '\t' << ok;
                failures += !ok;
            }
            std::cout << '\n';
        }
    }
    return failures == 0 ? 0 : 1;
}
