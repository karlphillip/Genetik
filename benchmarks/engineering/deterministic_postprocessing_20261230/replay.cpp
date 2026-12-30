#include "fold.hpp"
#include <ExpressionParsing.hpp>
#include <ExpressionVariation.hpp>
#include <array>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>

namespace {
using namespace postprocess;
// Same synthetic generator and targets as
// constructive_resource_qualification_20261221/qualification_driver.cpp.
struct Spec {
    const char* name;
    std::size_t d;
    double lo, hi;
};
const Spec specs[] = {{"mixed", 2, -0.8, 0.8},
                      {"nested", 3, -0.7, 0.7},
                      {"polynomial", 3, -0.8, 0.8},
                      {"transcendental", 2, -0.8, 0.8},
                      {"logradical", 2, 0.1, 1.8},
                      {"feynman5", 5, -0.8, 0.8},
                      {"nonlinear_product", 3, -0.7, 0.7},
                      {"fitted_compound", 2, -0.8, 0.8}};
double target(std::size_t w, const std::vector<double>& x) {
    switch (w) {
    case 0:
        return .4 * x[0] + std::sin(x[0] * x[1]) - .2 * x[1];
    case 1:
        return std::sin(x[0] * x[1] + .3 * x[2]) + .25 * std::cos(x[0] + x[2]);
    case 2:
        return .7 * x[0] * x[0] - .35 * x[0] * x[1] + .2 * x[2] + .1;
    case 3:
        return std::sin(1.3 * x[0]) + .25 * std::cos(x[0] * x[1]);
    case 4:
        return std::log(x[0] + 1.0) + std::sqrt(x[1] + 1.0);
    case 5:
        return x[0] * x[1] / std::sqrt(1.0 + x[2] * x[2] + x[3] * x[3] + x[4] * x[4]);
    case 6:
        return 0.6 * std::exp(x[0] * x[1]) + 0.4 * std::sin(x[2]);
    default:
        return 0.6 * std::exp(0.7 * x[0] * x[1]) + 0.4 * std::sin(1.2 * x[1]);
    }
}
std::vector<RegressionRow> rows(std::size_t w, std::size_t n, std::uint64_t seed) {
    std::mt19937_64 g(seed);
    std::uniform_real_distribution<double> u(specs[w].lo, specs[w].hi);
    std::vector<RegressionRow> r;
    r.reserve(n);
    for (std::size_t i = 0; i < n; ++i) {
        std::vector<double> x(specs[w].d);
        for (auto& v : x)
            v = u(g);
        r.push_back({x, target(w, x)});
    }
    return r;
}

constexpr ExpressionLimits limits{31, 6, 2};
constexpr std::array policies{Policy::ExactArithmetic, Policy::CheckedBinary64};
constexpr const char* names[] = {"original", "exact", "binary64"};
static void require(bool ok, const char* msg) {
    if (!ok)
        throw std::runtime_error(msg);
}
static auto bits(double x) {
    return std::bit_cast<std::uint64_t>(x);
}
using Problem = std::shared_ptr<const RegressionProblem>;
struct Case {
    Problem test;
    std::array<Expression, 3> model;
};
struct Counts {
    std::size_t valid = 0, invalid = 0, operations = 0;
};
static void probe(const Expression& original, const Result& z, const std::vector<double>& x,
                  Counts& counts) {
    auto before = original.evaluate(x);
    auto after = z.expression.evaluate(x);
    counts.operations += after.arithmeticOperations();
    require(after.valid() == before.valid(), "changed validity");
    if (before.valid()) {
        ++counts.valid;
        require(bits(before.value()) == bits(after.value()), "changed prediction");
    } else {
        ++counts.invalid;
        require(*before.failedNode() == z.source.at(*after.failedNode()),
                "changed failing source node");
    }
}
static Result baseline(const Expression& e) {
    std::vector<std::size_t> ids(e.nodeCount());
    std::iota(ids.begin(), ids.end(), 0);
    return {e, std::move(ids)};
}
static double loss(const Problem& p, const Expression& e) {
    auto f = p->measure(e).loss;
    require(f.state() == FitnessState::Valid, "unexpected invalid loss");
    return f.score();
}

static std::vector<Case> replay(std::istream& in, std::ostream& out) {
    std::vector<Case> panel;
    out << "workload\tseed\tarm\tpolicy\tnodes\tdepth\ttrain_mse\ttest_mse\ttrain_drift\ttest_"
           "drift\tvalid\tinvalid\toperations\tprobe_valid\tprobe_invalid\texpression\n";
    out << std::setprecision(17);
    std::size_t w, nodes, depth;
    std::uint64_t seed;
    char arm;
    double trainMse, testMse;
    std::string text;
    while (in >> w >> seed >> arm >> nodes >> depth >> trainMse >> testMse) {
        require(w < std::size(specs) && in.get() == '\t', "bad record");
        std::getline(in, text);
        const auto s = specs[w];
        auto train = RegressionProblem::create(rows(w, w == 5 ? 512 : 128, seed), limits);
        auto test = RegressionProblem::create(rows(w, 512, seed + 100000), limits);
        ExpressionGrammar grammar;
        grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Divide, K::Sin,
                             K::Cos, K::Exp,      K::Log,      K::Sqrt};
        grammar.initialMaxDepth = 5;
        ExpressionVariation variation(train, grammar);
        auto original = parseExpression(text, s.d, {}, limits);
        require(original.nodeCount() == nodes && original.depth() == depth,
                "archive shape mismatch");
        auto before = original.toString();
        std::array<Result, 3> variants{baseline(original), fold(original, policies[0]),
                                       fold(original, policies[1])};
        const auto a = loss(train, original), b = loss(test, original);
        for (std::size_t k = 0; k < variants.size(); ++k) {
            const Result& z = variants[k];
            const auto& e = z.expression;
            if (k) {
                auto second = fold(original, policies[k - 1]);
                require(second.expression.sameRepresentation(e) && second.source == z.source,
                        "non-deterministic");
                require(fold(e, policies[k - 1]).expression.sameRepresentation(e),
                        "not idempotent");
            }
            require(e.nodeCount() <= nodes && e.depth() <= depth && original.toString() == before,
                    "size or ownership");
            require(variation.grammarAccepts(e), "grammar rejection");
            require(parseExpression(e.toString(), s.d, {}, limits).sameRepresentation(e),
                    "serialization");
            require(bits(loss(train, e)) == bits(a) && bits(loss(test, e)) == bits(b),
                    "changed MSE");
            Counts sample, stress;
            for (const auto& p : {train, test})
                for (const auto& row : p->trainingRows())
                    probe(original, z, row.inputs, sample);
            const double values[]{s.lo, s.hi, +0., -0.};
            std::vector<double> x(s.d);
            for (unsigned id = 0; id < (1U << (2 * s.d)); ++id) {
                unsigned v = id;
                for (auto& coord : x) {
                    coord = values[v % 4];
                    v /= 4;
                }
                probe(original, z, x, stress);
            }
            out << s.name << '\t' << seed << '\t' << arm << '\t' << names[k] << '\t'
                << e.nodeCount() << '\t' << e.depth() << '\t' << a << '\t' << b << '\t'
                << (bits(trainMse) != bits(a)) << '\t' << (bits(testMse) != bits(b)) << '\t'
                << sample.valid << '\t' << sample.invalid << '\t' << sample.operations << '\t'
                << stress.valid << '\t' << stress.invalid << '\t' << e.toString() << '\n';
        }
        panel.push_back(
            {test,
             {original, std::move(variants[1].expression), std::move(variants[2].expression)}});
    }
    require(panel.size() == 510 && in.eof() && out.good(), "incomplete replay");
    return panel;
}
static double now() {
    timespec t{};
    require(clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t) == 0, "clock failed");
    return double(t.tv_sec) + double(t.tv_nsec) * 1e-9;
}
static void timePanel(const std::vector<Case>& panel, std::ostream& stream) {
    stream << "operation\tround\tpolicy\tpasses\tprocess_seconds\tchecksum\n"
           << std::setprecision(17);
    auto run = [&](bool rewrite, int round, int k) {
        const int passes = round < 0 ? 1 : (rewrite ? 32 : 8);
        std::uint64_t sum = 0;
        const double start = now();
        for (int p = 0; p < passes; ++p)
            for (auto& c : panel) {
                if (rewrite) {
                    auto result = fold(c.model[0], policies[k - 1]);
                    sum += result.expression.nodeCount() + result.source.back();
                } else {
                    auto score = loss(c.test, c.model[k]);
                    sum = std::rotl(sum, 1) ^ bits(score);
                }
            }
        const auto seconds = now() - start;
        stream << (rewrite ? "fold" : "batch") << '\t' << round << '\t' << names[k] << '\t'
               << passes << '\t' << seconds << '\t' << sum << '\n';
    };
    for (int k = 1; k <= 2; ++k)
        run(true, -1, k);
    for (int k = 0; k < 3; ++k)
        run(false, -1, k);
    for (int round = 0; round < 9; ++round) {
        for (int j = 0; j < 3; ++j)
            run(false, round, (round + j) % 3);
        for (int j = 0; j < 2; ++j)
            run(true, round, 1 + (round + j) % 2);
    }
    require(stream.good(), "failed to save timing");
}
} // namespace
int main(int argc, char** argv) {
    require(argc == 3 || argc == 4, "usage: replay input.tsv output.tsv [timing.tsv]");
    std::ifstream input(argv[1]);
    std::ofstream output(argv[2]);
    auto cases = replay(input, output);
    output.close();
    require(output.good(), "failed output");
    if (argc == 4) {
        std::ofstream t(argv[3]);
        timePanel(cases, t);
        t.close();
        require(t.good(), "failed timing");
    }
    std::cout << "checked " << cases.size() << " outputs in all three modes\n";
}