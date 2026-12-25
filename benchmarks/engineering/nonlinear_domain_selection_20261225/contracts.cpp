#include "experiment.hpp"
#include <ExpressionParsing.hpp>
#include <set>
#include <string>

void require(bool ok) {
    if (!ok) throw std::runtime_error("diagnostic contract failed");
}

auto proposals(std::size_t n, bool random) {
    std::set<std::string> terms;
    comparison::propose(n, 31418010, random, ExpressionLimits{31, 8, 2},
        [&](Expression e, auto i, auto j, auto inner, auto) {
            require(i < j && j < n && e.nodeCount() == 4);
            require(random || inner == ExpressionKind::Multiply);
            require(terms.insert(e.toString()).second);
        });
    return terms;
}

int main() {
    using namespace comparison;
    const auto box = probes({{{-1, -1}, 0}, {{2, 1}, 1}});
    require(box.size() == 7 && std::signbit(box.back()[0]) && std::signbit(box.back()[1]));
    require(!valid(parseExpression("x0 / (-2 / x1)", 2), box));
    require(!valid(parseExpression("1 / x0", 2), box));
    require(valid(parseExpression("exp(x0 * x1)", 2), box));
    require(shape(parseExpression("sin(x0 * 1.0)", 2)) == shape(parseExpression("sin(x0 * 0.3)", 2)));
    require(shape(parseExpression("sin(x0)", 2)) != shape(parseExpression("sin(x1)", 2)));
    require(shape(parseExpression("exp(x0 * x1)", 2)) != shape(parseExpression("exp(x0 * x1 + 1)", 2)));
    const auto positive = probes({{{0.1, 0.1}, 0}, {{2, 2}, 1}});
    require(positive.size() == 1 && valid(parseExpression("1 / x0", 2), positive));
    require(probes({{{-1, -1}, 5}, {{2, 1}, -3}}) == box);
    require(proposals(2, false).size() == 3 && proposals(3, false).size() == 9);
    const auto control = proposals(3, true);
    require(control.size() == 9 && proposals(3, true) == control);
    try { proposals(4, false); } catch (const std::invalid_argument&) { return 0; }
    throw std::runtime_error("unsupported dimension accepted");
}
