#include <ExpressionParsing.hpp>
#include <cstddef>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        const auto tab = line.find('\t');
        if (tab == std::string::npos) throw std::invalid_argument("expected dimension tab expression");
        const auto dimensions = static_cast<std::size_t>(std::stoull(line.substr(0, tab)));
        const auto expression = line.substr(tab + 1);
        const auto parsed = parseExpression(expression, dimensions, {}, ExpressionLimits{31, 8, 2.0});
        std::cout << parsed.nodeCount() << '\t' << parsed.depth() << '\n';
    }
}
