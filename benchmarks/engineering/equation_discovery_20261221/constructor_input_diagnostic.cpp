#include <ConstructiveInitializer.hpp>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <random>
#include <vector>

int main(int argc, char **argv) {
    if (argc < 3 || argc > 5) return 2;
    const std::uint64_t datasetSeed = std::stoull(argv[1]);
    const std::uint64_t initSeed = std::stoull(argv[2]);
    const std::uint64_t dataSeed = datasetSeed + 0x10000;
    std::mt19937_64 g(dataSeed);
    std::mt19937_64 parameterGen(datasetSeed ^ 0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> coefficient(0.3, 0.9);
    const double a = coefficient(parameterGen), b = coefficient(parameterGen),
                 c0 = coefficient(parameterGen), c1 = coefficient(parameterGen);
    constexpr double lo = 0.15, hi = 1.6;
    std::vector<RegressionRow> rows;
    rows.reserve(128);
    const unsigned mode = argc >= 4 ? std::stoul(argv[3]) : dataSeed % 3;
    const std::size_t maxDepth = argc == 5 ? std::stoull(argv[4]) : 8;
    for (std::size_t i = 0; i < 128; ++i) {
        std::vector<double> x(2);
        for (auto &v : x) {
            std::uniform_real_distribution<double> u(lo, hi);
            v = u(g);
            if (mode == 1) v = 0.5 * (u(g) + u(g));
            else if (mode == 2) {
                // Match driver.cpp::rows. Sharing the distribution across draws
                // would reuse its cached second variate and shift the RNG stream.
                std::normal_distribution<double> normal((lo + hi) / 2, (hi - lo) / 5);
                v = std::clamp(normal(g), lo, hi);
            }
        }
        const double y = a * std::log(x[0] + 1.1) + b * std::sqrt(x[1] + 1.2) + c0;
        rows.push_back({std::move(x), y});
    }
    auto problem = RegressionProblem::create(rows, {31, maxDepth, 2});
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Divide, ExpressionKind::Sin, ExpressionKind::Cos,
                         ExpressionKind::Exp, ExpressionKind::Log, ExpressionKind::Sqrt};
    grammar.initialMaxDepth = 5;
    ConstructiveInitializerConfig c;
    c.seed = initSeed;
    c.maximumFeatureNodes = 6;
    c.maximumFeaturePool = 320;
    c.retainedProducts = 96;
    c.beamWidth = 4;
    c.maximumWorkUnits = 100'000'000;
    c.maximumFeatureBytes = 64 * 1024 * 1024;
    c.maximumPairCandidates = 2'000'000;
    c.maximumEnumeratedFeatures = 100'000;
    auto result = genetik_constructive_detail::buildJointCandidates(*problem, grammar, initSeed, 2, c);
    const auto &s = result.stats;
    std::cout << std::setprecision(17) << "status=" << result.batch.status << " detail=" << result.batch.detail
              << " reported_work=" << result.batch.workUnits << " mode=" << mode
              << " generated=" << s.generated << " evaluated=" << s.evaluated
              << " valid=" << s.valid << " rows=" << s.featureRows
              << " retained_pool=" << s.selectedFeatureExpressions.size()
              << " pair_count=" << s.estimatedPairCount
              << " pair_attempts=" << s.compositionAttempts
              << " peak_feature_bytes=" << s.peakFeatureBytes
              << " estimate_workspace=" << s.estimatedWorkspaceBytes
              << " estimated_work=" << s.estimatedWork << " max_depth=" << maxDepth
              << " coeffs=" << a << ',' << b << ',' << c0 << ',' << c1
              << " expressions=" << result.batch.expressions.size() << '\n';
}
