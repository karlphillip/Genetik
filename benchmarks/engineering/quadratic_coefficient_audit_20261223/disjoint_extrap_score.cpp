#include <ExpressionParsing.hpp>

#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <limits>
#include <random>
#include <sstream>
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
    if (argc != 2) { std::cerr << "usage: disjoint_extrap_score RAW_QUALIFICATION.tsv\n"; return 2; }
    std::ifstream in(argv[1]);
    if (!in) return 2;
    std::string line;
    std::getline(in, line);
    const auto header = split(line);
    std::map<std::string, std::size_t> index;
    for (std::size_t i = 0; i < header.size(); ++i) index.emplace(header[i], i);
    for (const auto* required : {"case", "family", "dimensions", "dataset_seed", "method", "target_expression", "candidate_expression"})
        if (!index.contains(required)) throw std::runtime_error(std::string("missing column: ") + required);
    std::cout << "case\tfamily\tmethod\tseed\tdimensions\tassessment_rows\tcandidate_present\tinvalid_predictions\tmse\tnormalized_mse\n";
    while (std::getline(in, line)) {
        const auto f = split(line);
        if (f.size() != header.size()) throw std::runtime_error("unexpected qualification TSV column count");
        const auto id = std::stoull(f[index.at("case")]);
        const auto dimensions = std::stoull(f[index.at("dimensions")]);
        const auto seed = std::stoull(f[index.at("dataset_seed")]);
        const auto& candidateText = f[index.at("candidate_expression")];
        const auto& targetText = f[index.at("target_expression")];
        if (candidateText.empty()) {
            std::cout << f[index.at("case")] << '\t' << f[index.at("family")] << '\t' << f[index.at("method")] << '\t' << seed << '\t' << dimensions
                      << "\t128\t0\t0\tNA\tNA\n";
            continue;
        }
        const double lower = id < 160 ? 1.1 : 1.1;
        const double upper = id < 160 ? 1.7 : 1.8;
        std::mt19937_64 rng(seed ^ 0xE18A5EED9B3C2741ULL);
        std::uniform_real_distribution<double> u(lower, upper);
        const ExpressionLimits limits{31, 6, 8.0};
        const auto target = parseExpression(targetText, dimensions, {}, limits);
        const auto candidate = parseExpression(candidateText, dimensions, {}, {31, 6, 2.0});
        long double mean = 0, m2 = 0, sse = 0;
        std::size_t invalid = 0, count = 0;
        for (std::size_t row = 0; row < 128; ++row) {
            std::vector<double> x(dimensions);
            for (auto& value : x) value = u(rng);
            const auto y = target.evaluate(x);
            const auto p = candidate.evaluate(x);
            if (!y.valid() || !p.valid() || !std::isfinite(y.value()) || !std::isfinite(p.value())) {
                ++invalid; continue;
            }
            const long double value = y.value();
            ++count;
            const auto delta = value - mean;
            mean += delta / static_cast<long double>(count);
            m2 += delta * (value - mean);
            const long double error = static_cast<long double>(p.value()) - value;
            sse += error * error;
        }
        const auto mse = count ? static_cast<double>(sse / count) : std::numeric_limits<double>::infinity();
        const auto normalized = m2 > 0 && count == 128 ? static_cast<double>(sse / m2) : std::numeric_limits<double>::infinity();
        std::cout << f[index.at("case")] << '\t' << f[index.at("family")] << '\t' << f[index.at("method")] << '\t' << seed << '\t' << dimensions
                  << "\t128\t1\t" << invalid << '\t' << std::setprecision(17) << mse << '\t' << normalized << '\n';
    }
}
