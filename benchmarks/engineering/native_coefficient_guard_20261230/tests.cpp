#include "Guard.hpp"
#include <ExpressionParsing.hpp>
#include <future>
#include <iostream>
#include <stdexcept>
using namespace probe;
void check(bool ok, const char* message) {
    if (!ok)
        throw std::runtime_error(message);
}
Expression expr(const std::string& s) {
    return parseExpression(s, 3, {}, envelope);
}
Rows linear() {
    Rows out{};
    for (unsigned i = 0; i < out.size(); ++i) {
        double x = (double(i) - 64) / 128;
        out[i] = {x, 0.25, 0.5, x * 0.5 + 0.25};
    }
    return out;
}
void testArithmetic() {
    const Wide delta = std::ldexp(1., -70);
    check(((1 + delta) - 1).hi == delta.hi, "cancellation");
    check(std::abs(((Wide(1) / 3) * 3 - 1).hi) < 1e-30, "division");
    for (int i = -80; i <= 80; ++i) {
        double x = i / 20.;
        auto [s, c] = sinCos(x);
        check(std::abs(s.hi - std::sin(x)) < 3e-16 && std::abs(c.hi - std::cos(x)) < 3e-16, "trig");
        check(std::abs((s * s + c * c - 1).hi) < 1e-29, "unit circle");
        check(std::abs((exponential(x) * exponential(-x) - 1).hi) < 1e-29, "reciprocal");
        check(std::abs(exponential(x).hi / std::exp(x) - 1) < 4e-16, "exp");
    }
}
void testContracts() {
    auto data = linear();
    auto old = expr("0.46*x0 + 0.21"), copy = old;
    auto exact = expr("0.5*x0 + 0.25");
    auto result = reconstruct(old, data);
    check(result.g == Status::matched && result.selected(old).sameRepresentation(exact),
          "known fit");
    check(result.guardTrials == 4 && result.validationRows == 128 &&
              result.modes[0].iterations == 3 && result.modes[0].rows == 384,
          "work");
    auto keep = reconstruct(exact, data);
    check(keep.g == Status::keep && keep.exact == 128 && keep.modes[0].rows == 0 && !keep.proposed,
          "zero extra work");
    auto declined = [&](Limits lim, Status why) {
        auto r = reconstruct(old, data, lim);
        check(r.g == why && !r.proposed && r.selected(old).sameRepresentation(copy),
              "preservation");
        return r;
    };
    check(declined({1}, Status::limit).modes[0].checks == 1, "one row");
    check(declined({5000000, 0}, Status::limit).guardChecks == 0, "no incomplete guard");
    declined({5000001}, Status::limit);
    declined({5000000, 1537}, Status::limit);
    auto boundary = reconstruct(old, data, {result.modes[0].checks, result.guardChecks});
    check(boundary.g == Status::matched, "inclusive work");
    declined({result.modes[0].checks - 1}, Status::limit);
    declined({5000000, result.guardChecks - 1}, Status::limit);
    std::stop_source src;
    src.request_stop();
    declined({5000000, 1536, src.get_token()}, Status::cancelled);
    check(reconstruct(expr("x0/0.8"), data).g == Status::unsupported, "grammar");
    check(reconstruct(expr("x0"), data).g == Status::unsupported, "missing parameter");
    check(reconstruct(expr("((0.2+0.2)+(0.2+0.2))+((0.2+0.2)+0.2)"), data).g == Status::unsupported,
          "seven literals");
    check(reconstruct(expr("0.4*x0 + 0.3*x0"), data).g == Status::numeric, "rank failure");
    check(reconstruct(expr("0.1*exp(2*(2*(x2+x2+x2)))"), data).g == Status::numeric,
          "argument bound");
    check(!detail::equal(0., -0.), "zero sign");
    auto neg = data;
    neg[0][3] = NAN;
    check(reconstruct(old, neg).g == Status::unsupported, "nonfinite target");
    neg[0][0] = INFINITY;
    check(reconstruct(old, neg).g == Status::unsupported, "nonfinite feature");
    check(old.sameRepresentation(copy), "incumbent mutated");
    auto task = [&]() {
        auto r = reconstruct(old, data);
        return r.selected(old).sameRepresentation(exact);
    };
    auto future = std::async(std::launch::async, task);
    check(task() && future.get(), "independent workspaces");
}
void testAmbiguity() {
    Rows zeros{};
    for (auto& row : zeros)
        row = {0.0, 0.0, 0.0, 1.0};
    Params p{1.0, 0.5};
    detail::Code layout = {
        {K::Constant, 0}, {K::Constant, 1}, {K::Variable, 0}, {K::Multiply}, {K::Add}};
    Result r;
    detail::checkGuard(layout, p, 2, zeros, r, {});
    check(r.collisions == std::vector<unsigned>{1, 1} && r.guardTrials == 4,
          "single-step neighbors");
    r.g = Status::veto;
    auto existing = expr("0.8*x0+0.9");
    r.proposed = expr("1.0+0.5*x0");
    check(r.selected(existing).sameRepresentation(existing), "veto retained incumbent");
    for (auto& row : zeros)
        row[3] = 0.0;
    detail::Code difference = {{K::Constant, 0}, {K::Constant, 1}, {K::Subtract}};
    Result multi;
    detail::checkGuard(difference, {0.5, 0.5}, 2, zeros, multi, {});
    check(multi.collisions.empty() && multi.guardTrials == 4,
          "simultaneous perturbation is outside G");
}
int main() try {
    testArithmetic();
    testContracts();
    testAmbiguity();
    std::cout << "native coefficient guard contracts passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
