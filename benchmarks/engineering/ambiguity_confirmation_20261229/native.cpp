// Independent validation through Genetik's released parser and evaluator.
#include <ExpressionParsing.hpp>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>
#include <vector>

using Row = std::array<double, 4>;
int main() try {
    unsigned models = 0;
    if (!(std::cin >> models) || models < 1 || models > 64)
        throw std::runtime_error("model count");
    std::array<Row, 667> rows{};
    for (auto& row : rows)
        for (auto& x : row)
            if (!(std::cin >> x) || !std::isfinite(x))
                throw std::runtime_error("row");
    std::string text;
    std::getline(std::cin, text);
    std::cout << std::setprecision(17);
    for (unsigned m = 0; m < models; ++m) {
        if (!std::getline(std::cin, text) || text.empty() || text.size() > 2048)
            throw std::runtime_error("missing expression");
        auto e = parseExpression(text, 3, {}, ExpressionLimits{31, 8, 2.0});
        if (!e.sameRepresentation(
                parseExpression(e.toString(), 3, {}, ExpressionLimits{31, 8, 2.0})))
            throw std::runtime_error("parse round trip");
        std::cout << e.nodeCount() << ' ' << e.depth();
        unsigned i = 0;
        for (unsigned n : {128, 256, 256, 27}) {
            double loss = 0;
            unsigned equal = 0;
            for (unsigned k = 0; k < n; ++k) {
                auto r = rows.at(i++);
                auto v = e.evaluate(std::array{r[0], r[1], r[2]});
                if (!v.valid() || !std::isfinite(v.value()))
                    throw std::runtime_error("invalid prediction");
                double d = v.value() - r[3];
                loss += d * d;
                equal += std::bit_cast<uint64_t>(v.value()) == std::bit_cast<uint64_t>(r[3]);
            }
            if (!std::isfinite(loss))
                throw std::runtime_error("invalid loss");
            std::cout << ' ' << equal << ' ' << loss / n;
        }
        std::cout << '\n';
    }
    std::cin >> std::ws;
    if (!std::cin.eof())
        throw std::runtime_error("extra data");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
