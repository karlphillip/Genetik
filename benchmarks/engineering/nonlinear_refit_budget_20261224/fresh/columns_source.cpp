// Recover only the four archived training matrices. No target information
// enters the pair ranking except via the original training response vector.
#include <ExpressionParsing.hpp>
#include <Regression.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <random>
#include <RationalFunctionRegression.hpp>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
std::vector<RegressionRow> training(std::uint64_t seed) {
    const bool logFamily = seed == 2026127101 || seed == 2026127102;
    if (!logFamily && seed != 2026128101 && seed != 2026128102)
        throw std::invalid_argument("unrecognized seed");
    std::mt19937_64 parameters(seed ^ 0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> parameter(0.3, 0.9);
    const double a = parameter(parameters), b = parameter(parameters);
    const double c = parameter(parameters), d = parameter(parameters);
    const double lo = logFamily ? 0.15 : -0.8;
    const double hi = logFamily ? 1.6 : 0.8;
    seed += 0x10000;
    std::mt19937_64 generator(seed);
    std::vector<RegressionRow> rows;
    for (int i = 0; i < 128; ++i) {
        std::vector<double> x(logFamily ? 2 : 3);
        for (auto& value : x) {
            std::uniform_real_distribution<double> u(lo, hi);
            value = u(generator); // Includes original generator's discarded first draw.
            if (seed % 3 == 1) {
                const auto first = u(generator);
                value = 0.5 * (first + u(generator));
            } else if (seed % 3 == 2) {
                std::normal_distribution<double> normal((lo + hi) / 2, (hi - lo) / 5);
                value = std::clamp(normal(generator), lo, hi);
            }
        }
        const double y = logFamily
            ? a * std::log(x[0] + 1.1) + b * std::sqrt(x[1] + 1.2) + c
            : a * std::exp(b * x[0] * x[1]) + c * std::sin(d * x[2]);
        rows.push_back({x, y});
    }
    return rows;
}
void scorePair(const std::string& first, const std::string& second,
               const std::vector<RegressionRow>& rows) {
    constexpr ExpressionLimits limits{31, 8, 2.0};
    const auto dims = rows.front().inputs.size();
    const auto a = parseExpression(first, dims, {}, limits);
    const auto b = parseExpression(second, dims, {}, limits);
    std::vector<std::vector<double>> design;
    std::vector<double> y;
    for (const auto& row : rows) {
        design.push_back({1.0, a.evaluate(row.inputs).value(), b.evaluate(row.inputs).value()});
        y.push_back(row.target);
    }
    genetik_rational_detail::LeastSquaresResult qr;
    try {
        qr = genetik_rational_detail::householderLeastSquaresDetailed(design, y, 10000, 3);
    } catch (const std::invalid_argument&) {
        std::cout << "rank\n";
        return;
    }
    const auto& c = qr.coefficients;
    if (!std::isfinite(qr.pivotRatio) || qr.pivotRatio < 1e-10) {
        std::cout << "pivot\n";
        return;
    }
    for (double v : c) {
        if (!std::isfinite(v) || std::abs(v) > 2.0) {
            std::cout << "bound\n";
            return;
        }
    }
    auto expr = Expression::constant(c[0], dims, limits);
    try {
        std::size_t i = 1;
        for (auto term : {&a, &b}) {
            auto scale = Expression::constant(c[i++], dims, limits);
            auto product = Expression::binary(ExpressionKind::Multiply, scale, *term, limits);
            expr = Expression::binary(ExpressionKind::Add, expr, product, limits);
        }
    } catch (const std::length_error&) {
        std::cout << "size\n";
        return;
    }
    const RegressionProblem problem(rows, limits);
    const auto result = problem.measure(problem.checkedExpression(expr));
    if (result.loss.state() != FitnessState::Valid)
        throw std::runtime_error("invalid public score");
    std::cout << "ok\t" << result.loss.score() << '\t' << expr.toString() << '\n';
}
} // namespace

int main() {
    std::cout << std::setprecision(17);
    std::string line;
    std::uint64_t previous = 0;
    std::vector<RegressionRow> rows;
    while (std::getline(std::cin, line)) {
        const auto pos = line.find('\t');
        if (pos == std::string::npos)
            throw std::invalid_argument("expected seed and expression");
        const auto seed = std::stoull(line.substr(0, pos));
        if (seed != previous || rows.empty()) {
            rows = training(seed);
            previous = seed;
        }
        const auto text = line.substr(pos + 1);
        const auto separator = text.find('\t');
        if (separator != std::string::npos) {
            scorePair(text.substr(0, separator), text.substr(separator + 1), rows);
            continue;
        }
        if (text == "target") {
            for (const auto& row : rows)
                std::cout << row.target << ' ';
        } else {
            const auto expr = parseExpression(text, rows.front().inputs.size(), {}, {31, 8, 2});
            for (const auto& row : rows) {
                const auto v = expr.evaluate(row.inputs);
                if (!v.valid() || !std::isfinite(v.value()))
                    throw std::runtime_error("invalid retained expression");
                std::cout << v.value() << ' ';
            }
        }
        std::cout << '\n';
    }
}
