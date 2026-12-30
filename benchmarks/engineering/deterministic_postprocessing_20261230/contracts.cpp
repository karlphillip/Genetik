#include "fold.hpp"
#include <ExpressionParsing.hpp>
#include <array>
#include <iostream>
#include <random>
#include <string>

using namespace postprocess;
constexpr auto exactPolicy = Policy::ExactArithmetic;
constexpr auto checked = Policy::CheckedBinary64;
static void check(bool ok, const char* why) {
    if (!ok)
        throw std::runtime_error(why);
}
static Expression read(const std::string& s) {
    return parseExpression(s, 1, {}, {63, 16, 10});
}
static auto bits(double x) {
    return std::bit_cast<std::uint64_t>(x);
}
static void same(const Expression& e, Policy mode) {
    auto before = e.toString();
    auto result = fold(e, mode);
    check(e.toString() == before, "input changed");
    check(result.expression.sameRepresentation(fold(result.expression, mode).expression),
          "not idempotent");
    for (double x : {-2., -1., -0., 0., 1., 2., std::numeric_limits<double>::max()}) {
        auto a = e.evaluate(std::array{x});
        auto b = result.expression.evaluate(std::array{x});
        check(a.valid() == b.valid(), "validity changed");
        if (a.valid())
            check(bits(a.value()) == bits(b.value()), "output drift");
        else
            check(*a.failedNode() == result.source.at(*b.failedNode()), "incorrect failing source");
    }
}
static void contracts() {
    for (auto mode : {exactPolicy, checked}) {
        auto nz = fold(read("((-0.0) + (-0.0))"), mode);
        check(nz.expression.nodeCount() == 1 &&
                  bits(nz.expression.nodes()[0].constantValue()) == bits(-0.),
              "signed zero");
        check(fold(read("((2.0+3.0)*x0)"), mode).expression.nodeCount() == 3, "simple fold");
        check(fold(read("((2.0+3.0)*x0)"), mode, -2, 2).expression.nodeCount() == 5,
              "narrow bounds");
        auto bounded = parseExpression("((2.0*2.0)-2.0)", 1, {}, {31, 6, 2});
        check(fold(bounded, mode).expression.nodeCount() == 1,
              "valid parent of inadmissible literal");
        for (const auto& text :
             {"(x0+(1.0/(-0.0)))", "((1.0+1.0)/x0)", "(x0*0.0)", "(x0/(2.0-2.0))",
              "((2.0*2.0)+sqrt(x0))", "log((-1.0))", "((x0+1.0)-(1.0+1.0))", "(0.1+0.2)",
              "((1.0/3.0)+x0)", "(x0*sin(1.0))", "exp((2.0*2.0))"})
            same(read(text), mode);
        const auto huge = Expression::constant(std::numeric_limits<double>::max(), 1);
        auto overflow = Expression::binary(K::Multiply, huge, huge);
        check(fold(overflow, mode).expression.sameRepresentation(overflow), "overflow");
        same(overflow, mode);
        check(fold(read("(x0*0.0)"), mode).expression.nodeCount() == 3, "removed variable");
        check(fold(read("((2.0-1.0)/(-0.0))"), mode).expression.nodeCount() == 3,
              "invalid denominator");
        auto tiny = Expression::constant(std::numeric_limits<double>::denorm_min(), 1);
        auto twice = Expression::binary(K::Add, tiny, tiny);
        check(fold(twice, mode).expression.nodeCount() == 1, "exact subnormal");
        auto under = Expression::binary(K::Multiply, tiny, Expression::constant(0.5, 1));
        check(fold(under, mode).expression.nodeCount() == (mode == checked ? 1u : 3u), "underflow");
        bool called = false;
        CustomScalarOperator custom{"test_callback",
                                    1,
                                    [&called](std::span<const double>) {
                                        called = true;
                                        return 1.;
                                    },
                                    {}};
        auto customTree =
            Expression(std::array{ExpressionNode::constant(1), ExpressionNode::custom(custom)}, 1);
        bool refused = false;
        try {
            (void)fold(customTree, mode);
        } catch (const std::invalid_argument&) {
            refused = true;
        }
        check(refused && !called, "custom operation invoked");
        bool invalid = false;
        try {
            (void)fold(read("1.0"), mode, 2, 1);
        } catch (const std::invalid_argument&) {
            invalid = true;
        }
        check(invalid, "reversed bounds");
    }
    for (const auto& text : {"(0.1+0.2)", "(1.0/3.0)", "(0.1*0.1)", "sin(1.0)", "log(1.0)"}) {
        auto e = read(text);
        check(fold(e, exactPolicy).expression.sameRepresentation(e), "incorrect exact fold");
        check(fold(e, checked).expression.nodeCount() == 1, "missed numeric fold");
    }
    auto wide = Expression::constant(1., 1);
    for (int i = 0; i < 6; ++i)
        wide = Expression::binary(K::Add, wide, wide);
    bool limit = false;
    try {
        (void)fold(wide, checked);
    } catch (const std::length_error&) {
        limit = true;
    }
    check(limit, "node cap");
    const auto one = read("1.0");
    bool refused = false;
    check(!std::fesetround(FE_DOWNWARD), "cannot set rounding");
    try {
        (void)fold(one, checked);
    } catch (const std::invalid_argument&) {
        refused = true;
    }
    check(!std::fesetround(FE_TONEAREST) && refused, "rounding guard");
}

// Stream bit-level fixtures for an independent rational oracle.
static void oracle() {
    std::mt19937_64 g(0x56);
    std::cout << std::hex;
    for (int i = 0; i < 12000; ++i) {
        double a = std::bit_cast<double>(g()), b = std::bit_cast<double>(g());
        if (!std::isfinite(a) || !std::isfinite(b))
            continue;
        if (i % 3 == 0)
            b = std::ldexp(i % 2 ? -1. : 1., int(g() % 2098) - 1074);
        if (i % 3 == 1)
            b = -a;
        for (auto k : {K::Add, K::Subtract, K::Multiply, K::Divide}) {
            auto r = genetik_detail::scalarBinary(k, a, b, [] {});
            if (!r)
                continue;
            std::cout << bits(a) << ' ' << bits(b) << ' ' << bits(*r) << ' '
                      << (k == K::Add        ? '+'
                          : k == K::Subtract ? '-'
                          : k == K::Multiply ? '*'
                                             : '/')
                      << ' ' << postprocess::detail::exact(k, a, b, *r) << '\n';
        }
    }
}
int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "oracle") {
        oracle();
        return 0;
    }
    contracts();
    std::cout << "folding contracts passed\n";
}
