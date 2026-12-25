#include <ExpressionParsing.hpp>
#include <charconv>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>

int main(int argc, char** argv) try {
    if (argc != 2) throw std::invalid_argument("usage: candidate_stats DIMENSIONS");
    const std::string text(argv[1]);
    std::size_t dimensions{};
    auto [end,error]=std::from_chars(text.data(),text.data()+text.size(),dimensions);
    if (error!=std::errc{} || end!=text.data()+text.size() || dimensions<1 || dimensions>64)
        throw std::invalid_argument("invalid dimensions");
    std::string line;
    std::cout << "nodes\tdepth\n";
    while (std::getline(std::cin,line)) {
        auto e=parseExpression(line,dimensions,{},ExpressionLimits{31,8,2});
        std::cout << e.nodeCount() << '\t' << e.depth() << '\n';
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
