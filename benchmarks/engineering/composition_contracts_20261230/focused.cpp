// Engineering checks only. The profile test takes fixed case 141900100 on stdin.
#include "Composition.hpp"
#include <barrier>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <thread>

namespace {
using namespace genetik_experiment;
using Data = std::shared_ptr<const RegressionProblem>;
using Rows = std::vector<RegressionRow>;
using Status = CompositionStatus;
using Plan = CompositionPlan;
constexpr auto ranked = CompositionPolicy::ranked;

void check(bool value, const char* message) {
    if (!value)
        throw std::runtime_error(message);
}

void noWinner(const CompositionResult& r, Status s) {
    check(r.status == s && !r.expression && !r.winner && !r.succeeded(), "escaped partial result");
}

void audit(const CompositionWork& w) {
    check(w.primitivesBuilt == Plan::primitives && w.columnsBuilt == Plan::primary + Plan::sides &&
              w.visits == Plan::visits && w.tangentsScored == Plan::tangents,
          "screen ledger");
    size_t attempts = 0, evaluations = 0, units = 0, peak = 0;
    for (size_t i = 0; i < w.starts; ++i) {
        const auto& t = w.trials.at(i);
        check(t.attempts <= Plan::attemptsPerStart, "fit exceeds cap");
        attempts += t.attempts;
        units += t.reconstruction.units.total();
        evaluations += t.reconstruction.evaluations();
        peak = std::max(peak, t.reconstruction.estimatedScratchBytes);
    }
    check(attempts == w.fitLossAttempts && attempts <= Plan::attempts &&
              evaluations == w.reconstructionEvaluations && units == w.reconstructionUnits &&
              peak == w.peakReconstructionEstimate && peak <= Plan::reconstructionScratch,
          "aggregate counters");
    if (w.ordinaryLMComplete)
        check(attempts == w.ordinaryLM.objectiveEvaluations + w.profiledLM.objectiveEvaluations,
              "LM work reconciliation");
    check(w.ordinaryLossRows > 0 && w.ordinaryLossOperations > 0 &&
              w.ordinaryLM.peakWorkspaceBytes <= Plan::lmWorkspacePerStart &&
              w.profiledLM.peakWorkspaceBytes <= Plan::lmWorkspacePerStart,
          "native work");
}

void verifyTraining(const CompositionResult& r, const Rows& rows) {
    if (!r.succeeded()) {
        noWinner(r, Status::residual);
        return;
    }
    long double l2 = 0, norm = 0;
    for (const auto& row : rows) {
        const auto value = r.expression->evaluate(row.inputs);
        check(value.valid() && std::isfinite(value.value()), "invalid selection");
        l2 = std::hypot(l2, static_cast<long double>(value.value()) - row.target);
        norm = std::hypot(norm, static_cast<long double>(row.target));
    }
    check(norm > 0 && l2 / norm <= 1.00001e-12L, "screen admitted bad fit");
}

struct StopSecond final : composition_detail::Observer {
    ExecutionContext context;
    void ordinaryReady(size_t slot) noexcept override {
        if (slot == 1)
            context.requestStop();
    }
};

Rows fixture() {
    Rows rows;
    for (int i = 0; i < 128; ++i) {
        const double a = ((i * 17) % 137 - 68) / 80.;
        const double b = ((i * 29) % 139 - 69) / 80.;
        const double c = ((i * 37) % 149 - 74) / 80.;
        rows.push_back({{a, b, c}, 0.75 * std::sin(0.625 * a + 0.625 * b) + 0.375});
    }
    return rows;
}

void limits() {
    const auto p = RegressionProblem::create(fixture(), {31, 8, 2});
    CompositionOptions opt;
    opt.maxEstimatedScreenBytes = Plan::estimatedScreenBytes() - 1;
    const auto shortMemory = fitNonlinearComposition(p, ranked, opt);
    noWinner(shortMemory, Status::budget);
    check(shortMemory.work.primitivesBuilt == 0 && shortMemory.work.columnsBuilt == 0 &&
              shortMemory.work.starts == 0,
          "screen budget late");
    ++opt.maxEstimatedScreenBytes;
    const auto full = fitNonlinearComposition(p, ranked, opt);
    check(full.succeeded() && *full.winner + 1 < full.work.starts, "early winner fixture");
    audit(full.work);
    verifyTraining(full, p->trainingRows());
    opt.maxReconstructionUnits = full.work.reconstructionUnits;
    opt.maxReconstructionEvaluations = full.work.reconstructionEvaluations;
    const auto exact = fitNonlinearComposition(p, ranked, opt);
    check(exact.succeeded() && exact.expression->sameRepresentation(*full.expression),
          "exact cumulative boundary");
    audit(exact.work);
    for (const bool units : {false, true}) {
        auto less = opt;
        if (units)
            --less.maxReconstructionUnits;
        else
            --less.maxReconstructionEvaluations;
        const auto r = fitNonlinearComposition(p, ranked, less);
        noWinner(r, Status::budget);
        audit(r.work);
        check(r.work.starts == full.work.starts &&
                  r.work.reconstructionUnits <= less.maxReconstructionUnits &&
                  r.work.reconstructionEvaluations <= less.maxReconstructionEvaluations &&
                  r.work.trials[r.work.starts - 1].reconstruction.units.total() > 0,
              "missing partial reconstruction");
        (units ? less.maxReconstructionUnits : less.maxReconstructionEvaluations) = 0;
        const auto none = fitNonlinearComposition(p, ranked, less);
        noWinner(none, Status::budget);
        check(!none.work.primitivesBuilt && !none.work.starts, "zero allowance");
    }
    StopSecond stop;
    opt.cancellation = &stop.context;
    const auto r = composition_detail::invoke(p, ranked, opt, &stop);
    noWinner(r, Status::cancelled);
    audit(r.work);
    check(!r.work.ordinaryLMComplete && r.work.starts == 2 && !r.work.trials[1].attempts &&
              r.work.fitLossAttempts == full.work.trials[0].attempts &&
              r.work.reconstructionUnits == full.work.trials[0].reconstruction.units.total(),
          "ordinary cancellation counters");
    std::cout << "screen_bytes=" << Plan::estimatedScreenBytes()
              << " reconstruction_units=" << full.work.reconstructionUnits
              << " evaluations=" << full.work.reconstructionEvaluations
              << " measured_loss_rows=" << full.work.ordinaryLossRows << '\n';
}

void edgeCases() {
    auto rows = fixture();
    for (auto& row : rows)
        row.inputs[1] *= 1e-14;
    const auto bad = fitNonlinearComposition(RegressionProblem::create(rows, {31, 8, 2}), ranked);
    noWinner(bad, Status::degenerateDesign);
    check(!bad.work.starts && !bad.work.visits && bad.work.columnsBuilt > 0, "degenerate column");
    rows = fixture();
    for (auto& row : rows) {
        row.inputs[2] =
            std::sin(.625 * row.inputs[0]) * std::sin(.625 * row.inputs[1]) + 1e-8 * row.inputs[2];
        row.target =
            std::sin(.625 * row.inputs[0]) * std::sin(.625 * row.inputs[1]) - row.inputs[2];
    }
    const auto near = fitNonlinearComposition(RegressionProblem::create(rows, {31, 8, 2}), ranked);
    audit(near.work);
    verifyTraining(near, rows);
    check(near.work.singularPairs > 0, "near collinear pair");
    rows = fixture();
    for (auto& row : rows)
        row.target = std::ldexp(row.inputs[0] * row.inputs[1] * row.inputs[2], -600);
    const auto tiny = fitNonlinearComposition(RegressionProblem::create(rows, {31, 8, 2}), ranked);
    noWinner(tiny, Status::residual);
    audit(tiny.work);
    std::cout << "singular_pairs=" << near.work.singularPairs
              << " near_selected=" << near.succeeded() << " tiny_refused=1\n";
}

// Force an overlap inside the first live profiled evaluation of two independent
// solves. One caller requests cancellation of its peer before either can resume.
struct Overlap final : composition_detail::Observer {
    std::barrier<>& sync;
    ExecutionContext* peer;
    size_t calls{};
    Overlap(std::barrier<>& gate, ExecutionContext* other) : sync(gate), peer(other) {}
    void profiledEvaluation() noexcept override {
        if (++calls == 1) {
            sync.arrive_and_wait();
            if (peer)
                peer->requestStop();
            sync.arrive_and_wait();
        }
    }
};

void concurrent() {
    Rows rows;
    double x, y, z, t;
    while (std::cin >> x >> y >> z >> t)
        rows.push_back({{x, y, z}, t});
    check(rows.size() == 128, "fixed input missing");
    const auto p = RegressionProblem::create(rows, {31, 8, 2});
    ExecutionContext left, right;
    std::barrier gate(2);
    Overlap a(gate, nullptr), b(gate, &left);
    CompositionResult interrupted, complete;
    auto run = [&](ExecutionContext& c, Overlap& observer) {
        CompositionOptions o;
        o.cancellation = &c;
        return composition_detail::invoke(p, ranked, o, &observer);
    };
    {
        std::jthread worker([&] { interrupted = run(left, a); });
        complete = run(right, b);
    }
    noWinner(interrupted, Status::cancelled);
    check(!right.stopRequested() && complete.succeeded() && complete.winner == 9, "peer changed");
    audit(interrupted.work);
    audit(complete.work);
    verifyTraining(complete, rows);
    const auto& w = interrupted.work;
    check(a.calls == 1 && w.starts == 10 && w.profiledLM.objectiveEvaluations == 1 &&
              w.trials[9].attempts == 1 && w.profileRows == 128 && w.profileOperations > 0 &&
              !w.trials[9].reconstruction.evaluations(),
          "profile stop");
    check(b.calls == 95 && complete.work.fitLossAttempts == 948 && w.fitLossAttempts == 854,
          "independent profile counts");
    std::cout << "profile_cancelled_after=" << a.calls << " peer_evaluations=" << b.calls
              << " charged_attempts=" << w.fitLossAttempts << '\n';
}
} // namespace

int main(int argc, char** argv) try {
    if (argc != 2)
        return 2;
    const std::string_view mode = argv[1];
    if (mode == "limits")
        limits();
    else if (mode == "edge")
        edgeCases();
    else if (mode == "concurrent")
        concurrent();
    else
        return 2;
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
