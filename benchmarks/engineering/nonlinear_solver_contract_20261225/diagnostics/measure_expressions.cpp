#include <ExpressionParsing.hpp>
#include <iostream>
#include <string>
int main() {
    unsigned dimensions;
    std::string text;
    while (std::cin >> dimensions && std::getline(std::cin >> std::ws, text)) {
        try {
            auto expression = parseExpression(text, dimensions, {}, ExpressionLimits{31, 8, 2.0});
            std::cout << expression.nodeCount() << '\t' << expression.depth() << '\n';
        } catch (const std::exception&) {
            std::cout << "invalid\tinvalid\n";
        }
    }
}
