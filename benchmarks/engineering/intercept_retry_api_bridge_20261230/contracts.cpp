#include "Composition.hpp"
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace genetik_experiment;
using Data = std::shared_ptr<const RegressionProblem>;
using Rows = std::vector<RegressionRow>;
using Status = CompositionStatus;
constexpr auto ranked = CompositionPolicy::ranked;

void check(bool value, const char* what) {
    if (!value)
        throw std::runtime_error(what);
}

Rows fixture() {
    Rows rows;
    for (int i = 0; i < 128; ++i) {
        const double a = ((i * 17) % 137 - 68) / 80.0;
        const double b = ((i * 29) % 139 - 69) / 80.0;
        const double c = ((i * 37) % 149 - 74) / 80.0;
        rows.push_back({{a, b, c}, 0.75 * std::sin(0.625 * a + 0.625 * b) + 0.375});
    }
    return rows;
}

Data make(const Rows& rows) {
    return RegressionProblem::create(rows, {31, 8, 2});
}

void refuse(Status expected, const Data& p, CompositionOptions options = {},
            CompositionPolicy policy = ranked) {
    const auto r = fitNonlinearComposition(p, policy, options);
    check(r.status == expected && !r.succeeded() && !r.winner && !r.expression, "refusal");
    check(!r.work.visits && !r.work.starts && !r.work.fitLossAttempts &&
              !r.work.reconstructionEvaluations,
          "unexpected work");
}

void refusalTests() {
    auto rows = fixture();
    const auto p = make(rows);
    refuse(Status::unsupported, {});
    refuse(Status::unsupported, RegressionProblem::create(rows, {31, 7, 2}));
    refuse(Status::unsupported, RegressionProblem::create(rows, {30, 8, 2}));
    refuse(Status::unsupported, RegressionProblem::create(rows, {31, 8, 1.9}));
    refuse(Status::unsupported, RegressionProblem::create(rows, {31, 8, 2, 29}));
    refuse(Status::unsupported,
           RegressionProblem::create(rows, {31, 8, 2}, RegressionLoss::MeanAbsoluteError));
    refuse(Status::invalidPolicy, p, {}, static_cast<CompositionPolicy>(55));
    refuse(Status::budget, p, {52991, 1152});
    refuse(Status::budget, p, {52992, 1151});
    ExecutionContext cancel;
    cancel.requestStop();
    refuse(Status::cancelled, p, {52992, 1152, &cancel});
    rows.pop_back();
    refuse(Status::unsupported, make(rows));
    rows = fixture();
    for (auto& row : rows)
        row.inputs.pop_back();
    refuse(Status::unsupported, make(rows));
    rows = fixture();
    rows[0].inputs[1] = std::nextafter(1., 2.);
    refuse(Status::inputRange, make(rows));
    rows = fixture();
    rows[0].target = 1.01e8;
    refuse(Status::inputRange, make(rows));
    rows = fixture();
    for (auto& row : rows)
        row.inputs[1] = 0;
    refuse(Status::degenerateDesign, make(rows));
    for (auto& row : rows)
        row.target = 0.5;
    refuse(Status::constantResponse, make(rows));
}

void routeTests() {
    using namespace composition_detail;
    CompositionWork w{};
    w.starts = 8;
    w.fitLossAttempts = 1024;
    check(!firstExhaustedPair(w) && !bestExhausted(w), "nonexhausted");
    for (auto& t : w.trials) {
        t.attempts = 128;
        t.score.relative = 0.01;
    }
    check(firstExhaustedPair(w) == 2 && bestExhausted(w) == 0, "stable tie");
    w.trials[7].score.relative = 0.001;
    w.trials[2].score.relative = std::numeric_limits<double>::quiet_NaN();
    w.trials[3].score.relative = -0.1;
    check(bestExhausted(w) == 7, "finite residual");
    w.fitLossAttempts = 1025;
    check(!bestExhausted(w), "insufficient headroom");
    w.fitLossAttempts = 1152;
    check(!bestExhausted(w), "zero headroom");
}

void successfulFit() {
    const auto rows = fixture();
    const auto problem = make(rows);
    const auto n = fitNonlinearComposition(problem, CompositionPolicy::original);
    const auto s = fitNonlinearComposition(problem, ranked);
    check(n.succeeded() && s.succeeded() && s.expression->sameRepresentation(*n.expression),
          "incumbent changed");
    check(s.winner == n.winner && s.work.starts == 8 && s.work.visits == 52992 &&
              s.work.fitLossAttempts == n.work.fitLossAttempts && s.work.profileRows == 0,
          "prefix");
    std::size_t attempts = 0, evaluations = 0, units = 0;
    for (std::size_t i = 0; i < s.work.starts; ++i) {
        const auto& t = s.work.trials.at(i);
        check(t.kind == StartKind::ordinary && t.sourceSlot == i && t.attempts > 0 &&
                  t.attempts <= 128,
              "start");
        attempts += t.attempts;
        evaluations += t.reconstruction.evaluations();
        units += t.reconstruction.units.total();
    }
    check(attempts == s.work.fitLossAttempts && attempts <= 1152 &&
              evaluations == s.work.reconstructionEvaluations &&
              units == s.work.reconstructionUnits,
          "accounting");
    check(s.work.trials.at(*s.winner).score.relative <= 1e-12, "admission");
    const auto copy = s;
    for (const auto& row : rows)
        check(std::abs(copy.expression->evaluate(row.inputs).value() - row.target) <= 1e-11,
              "predictions");
}
} // namespace

int main() try {
    refusalTests();
    routeTests();
    successfulFit();
    std::cout << "Composition contracts passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
