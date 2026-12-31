#include "ExpressionVariation.hpp"
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
using K = ExpressionKind;
using E = Expression;

E add(const E& a, const E& b, const ExpressionLimits& l) { return E::binary(K::Add, a, b, l); }
E mul(const E& a, const E& b, const ExpressionLimits& l) { return E::binary(K::Multiply, a, b, l); }
E sin(const E& a, const ExpressionLimits& l) { return E::unary(K::Sin, a, l); }
E cos(const E& a, const ExpressionLimits& l) { return E::unary(K::Cos, a, l); }
E exp(const E& a, const ExpressionLimits& l) { return E::unary(K::Exp, a, l); }
E c(double value, const ExpressionLimits& l) { return E::constant(value, 3, l); }
E x(std::size_t i, const ExpressionLimits& l) { return E::variable(i, 3, l); }

struct Target { std::string_view name; E expression; std::string_view dictionary; };
}

int main() {
    try {
        const ExpressionLimits limits{31, 8, 2.0, 2048};
        ExpressionGrammar grammar;
        grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Divide, K::Sin, K::Cos, K::Exp};
        grammar.constants = {-2.0, -1.0, 0.0, 1.0, 2.0};
        grammar.initialMaxDepth = 4;
        grammar.mutationMaxDepth = 3;
        const auto x0 = x(0, limits), x1 = x(1, limits), x2 = x(2, limits);
        const auto a = c(0.4, limits), b = c(-0.6, limits), cc = c(0.25, limits), d = c(0.8, limits);
        const auto x0sq = mul(x0, x0, limits);
        const auto t1 = add(add(mul(a, x0sq, limits), mul(b, mul(x0, x1, limits), limits), limits),
                            add(mul(cc, x2, limits), d, limits), limits);
        const auto t2 = add(mul(a, sin(mul(b, mul(x0, x1, limits), limits), limits), limits),
                            mul(d, exp(mul(cc, x2, limits), limits), limits), limits);
        const auto t3 = add(mul(a, sin(add(mul(b, x0, limits), mul(cc, x1, limits), limits), limits), limits),
                            mul(d, exp(mul(cc, x2, limits), limits), limits), limits);
        const auto inner4 = add(mul(x0, x1, limits), x2, limits);
        const auto t4 = add(mul(a, exp(mul(b, inner4, limits), limits), limits),
                            mul(cc, cos(mul(d, x0, limits), limits), limits), limits);
        const auto t5 = add(mul(mul(a, sin(mul(b, x0, limits), limits), limits),
                                cos(mul(cc, x1, limits), limits), limits), mul(d, x2, limits), limits);
        const auto triple = mul(mul(x0, x1, limits), x2, limits);
        const auto t6 = add(mul(a, sin(mul(b, triple, limits), limits), limits),
                            mul(d, exp(mul(cc, x0, limits), limits), limits), limits);
        const std::array<Target, 6> targets{{
            {"quadratic", t1, "quadratic"}, {"nonlinear_pair", t2, "pair"},
            {"supported_composition", t3, "composition"}, {"historical_exponential_argument", t4, "composition"},
            {"historical_trigonometric_product", t5, "composition"}, {"higher_order_transfer", t6, "transfer"}}};
        auto problem = RegressionProblem::create({{{0.1, -0.2, 0.3}, 0.0}}, limits);
        ExpressionVariation variation(problem, grammar);
        for (const auto& target : targets) {
            if (target.expression.nodeCount() > limits.maxNodes || target.expression.depth() > limits.maxDepth)
                throw std::runtime_error(std::string(target.name) + " violates expression node/depth limits");
            for (const auto& node : target.expression.nodes()) {
                if (node.kind() == K::Constant && std::abs(node.constantValue()) > limits.maxAbsConstant)
                    throw std::runtime_error(std::string(target.name) + " violates coefficient/literal bounds");
            }
            if (!variation.grammarAccepts(target.expression))
                throw std::runtime_error(std::string(target.name) + " violates common grammar");
            std::size_t finiteDomainProbes = 0;
            for (double x0Value : {-1.0, 0.0, 1.0})
                for (double x1Value : {-1.0, 0.0, 1.0})
                    for (double x2Value : {-1.0, 0.0, 1.0}) {
                        const std::array<double, 3> point{x0Value, x1Value, x2Value};
                        const auto value = target.expression.evaluate(point);
                        if (!value.valid() || !std::isfinite(value.value()))
                            throw std::runtime_error(std::string(target.name) +
                                                     " is invalid on the common input-domain corner grid");
                        ++finiteDomainProbes;
                    }
            std::cout << target.name << " nodes=" << target.expression.nodeCount()
                      << " depth=" << target.expression.depth()
                      << " finite_domain_probes=" << finiteDomainProbes
                      << " common_grammar=valid declared_solver_scope=" << target.dictionary << '\n';
        }
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
