#include <ExpressionParsing.hpp>

#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <random>
#include <string>
#include <vector>

namespace {
std::vector<std::string> split(const std::string& line) {
    std::vector<std::string> out;
    std::size_t start = 0;
    while (true) {
        const auto tab = line.find('\t', start);
        out.push_back(line.substr(start, tab == std::string::npos ? tab : tab - start));
        if (tab == std::string::npos) break;
        start = tab + 1;
    }
    return out;
}
}
int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "usage: identity_challenge_score RAW_QUALIFICATION.tsv\n"; return 2; }
    std::ifstream in(argv[1]);
    if (!in) return 2;
    std::string line; std::getline(in, line);
    const auto header = split(line);
    std::map<std::string, std::size_t> index;
    for (std::size_t i = 0; i < header.size(); ++i) index.emplace(header[i], i);
    for (const auto* required : {"case", "family", "dimensions", "dataset_seed", "method", "target_expression", "candidate_expression"})
        if (!index.contains(required)) throw std::runtime_error(std::string("missing column: ") + required);
    std::cout << "case\tfamily\tmethod\tseed\tdimensions\tchallenge_rows\tcandidate_present\tinvalid\tmse\tmax_abs_error\n";
    while (std::getline(in, line)) {
        const auto f = split(line);
        if (f.size() != header.size()) throw std::runtime_error("unexpected qualification TSV column count");
        const auto id = std::stoull(f[index.at("case")]);
        const auto dimensions = std::stoull(f[index.at("dimensions")]);
        const auto seed = std::stoull(f[index.at("dataset_seed")]);
        const auto& candidateText = f[index.at("candidate_expression")];
        const auto& targetText = f[index.at("target_expression")];
        if (candidateText.empty()) {
            std::cout << f[index.at("case")] << '\t' << f[index.at("family")] << '\t' << f[index.at("method")]
                      << '\t' << seed << '\t' << dimensions << "\t128\t0\t0\tNA\tNA\n";
            continue;
        }
        const auto target = parseExpression(targetText, dimensions, {}, {31, 6, 8.0});
        const auto candidate = parseExpression(candidateText, dimensions, {}, {31, 6, 2.0});
        std::vector<std::vector<double>> inputs;
        inputs.reserve(128);
        inputs.emplace_back(dimensions, 0.0);
        constexpr double anchors[]{-2.0, -1.0, -.25, .25, 1.0, 2.0};
        for (std::size_t v = 0; v < dimensions && inputs.size() < 128; ++v)
            for (double a : anchors) {
                std::vector<double> x(dimensions); x[v] = a; inputs.push_back(std::move(x));
            }
        constexpr double pairAnchors[][2]{{-1.5, -1.25}, {-1.5, 1.25}, {1.5, -1.25}, {1.5, 1.25}};
        for (std::size_t i = 0; i < dimensions && inputs.size() < 128; ++i)
            for (std::size_t j = i + 1; j < dimensions && inputs.size() < 128; ++j)
                for (const auto& pair : pairAnchors) {
                    if (inputs.size() >= 128) break;
                    std::vector<double> x(dimensions); x[i] = pair[0]; x[j] = pair[1]; inputs.push_back(std::move(x));
                }
        std::mt19937_64 rng(seed ^ 0xD6E8FEB86659FD93ULL ^ id);
        std::uniform_real_distribution<double> u(-2.0, 2.0);
        while (inputs.size() < 128) {
            std::vector<double> x(dimensions); for (auto& v : x) v = u(rng); inputs.push_back(std::move(x));
        }
        long double sse = 0; double maxAbs = 0; std::size_t invalid = 0;
        for (const auto& x : inputs) {
            const auto y = target.evaluate(x), p = candidate.evaluate(x);
            if (!y.valid() || !p.valid() || !std::isfinite(y.value()) || !std::isfinite(p.value())) { ++invalid; continue; }
            const auto error = std::abs(y.value() - p.value()); maxAbs = std::max(maxAbs, error);
            sse += static_cast<long double>(error) * error;
        }
        std::cout << f[index.at("case")] << '\t' << f[index.at("family")] << '\t' << f[index.at("method")]
                  << '\t' << seed << '\t' << dimensions << "\t128\t1\t" << invalid << '\t'
                  << std::setprecision(17) << (invalid ? INFINITY : static_cast<double>(sse / inputs.size()))
                  << '\t' << maxAbs << '\n';
    }
}
