#include <ExpressionParsing.hpp>

#include <cmath>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

int main() {
    std::string line;
    std::cout << "seed\tvalid\tchecked\n";
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string seedText, target, expression, extra;
        if (!std::getline(in, seedText, '\t') || !std::getline(in, target, '\t') ||
            !std::getline(in, expression, '\t') || std::getline(in, extra, '\t')) return 2;
        const auto seed = std::stoull(seedText);
        const bool logarithmic = seed < 2026129500ULL;
        const std::size_t dims = logarithmic ? 2 : 3;
        const auto e = parseExpression(expression, dims, ExpressionParseLimits{},
                                       ExpressionLimits{31, 8, 2.0});
        const auto t = parseExpression(target, dims, ExpressionParseLimits{},
                                       ExpressionLimits{31, 8, 2.0});
        const double lo = logarithmic ? 0.02 : -1.44;
        const double hi = logarithmic ? 2.5 : 1.44;
        std::vector<std::vector<double>> points;
        points.emplace_back(dims, (lo + hi) / 2.0);
        for (std::size_t j = 0; j < dims; ++j) {
            auto p = std::vector<double>(dims, (lo + hi) / 2.0);
            p[j] = lo;
            points.push_back(p);
            p[j] = hi;
            points.push_back(p);
        }
        if (!logarithmic) {
            points.emplace_back(std::initializer_list<double>{0.0, 0.0, 0.0});
            points.emplace_back(std::initializer_list<double>{0.0, +0.0, 0.0});
            points.emplace_back(std::initializer_list<double>{0.0, -0.0, 0.0});
            for (std::size_t j = 0; j < dims; ++j) {
                auto p = std::vector<double>(dims, 0.0);
                p[j] = 0.5;
                points.push_back(p);
            }
        }
        bool valid = true;
        for (const auto& p : points) {
            const auto v = e.evaluate(p);
            const auto y = t.evaluate(p);
            valid = valid && v.valid() && y.valid() && std::isfinite(v.value()) &&
                    std::isfinite(y.value());
        }
        std::cout << seed << '\t' << (valid ? 1 : 0) << '\t' << points.size() << '\n';
    }
}
