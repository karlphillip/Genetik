#include "NonlinearCompositionRegression.hpp"
#include <barrier>
#include <cmath>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <vector>

namespace {
using Rows = std::vector<RegressionRow>;
using Internal = genetik_nonlinear_composition_detail::CompositionResult;
using InternalStatus = genetik_nonlinear_composition_detail::CompositionStatus;
using InternalPlan = genetik_nonlinear_composition_detail::CompositionPlan;
using InternalPolicy = genetik_nonlinear_composition_detail::CompositionPolicy;
using InternalOptions = genetik_nonlinear_composition_detail::CompositionOptions;
using InternalObserver = genetik_nonlinear_composition_detail::composition_detail::Observer;

void check(bool value, const char* message) {
    if (!value)
        throw std::runtime_error(message);
}

ExpressionGrammar requiredGrammar() {
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Sin,
                         ExpressionKind::Cos, ExpressionKind::Exp};
    return grammar;
}

Rows baseRows() {
    Rows rows;
    rows.reserve(128);
    for (int i = 0; i < 128; ++i) {
        const double x = ((i * 17) % 137 - 68) / 80.0;
        const double y = ((i * 29) % 139 - 69) / 80.0;
        const double z = ((i * 37) % 149 - 74) / 80.0;
        rows.push_back({{x, y, z}, 0.75 * std::sin(0.625 * x + 0.625 * y) + 0.375});
    }
    return rows;
}

Rows loadFixture(const std::string& path) {
    std::ifstream input(path);
    if (!input)
        throw std::runtime_error("unable to open composition fixture");
    Rows rows;
    double x, y, z, target;
    while (input >> x >> y >> z >> target)
        rows.push_back({{x, y, z}, target});
    check(rows.size() == 128, "composition fixture must have 128 rows");
    std::string extra;
    check(!(input >> extra), "composition fixture has extra fields");
    return rows;
}

void verifyModel(const NonlinearCompositionFitResult& result, const Rows& rows) {
    check(result.succeeded() && result.expression && result.trainingMse && result.relativeResidual,
          "expected owned admitted composition expression");
    check(*result.relativeResidual <= NonlinearCompositionFitConfig::admissionRelativeResidual,
          "reported relative residual exceeds fixed admission threshold");
    long double norm = 0.0L, residual = 0.0L;
    for (const auto& row : rows) {
        const auto value = result.expression->evaluate(row.inputs);
        check(value.valid() && std::isfinite(value.value()), "result is invalid on training row");
        norm = std::hypot(norm, static_cast<long double>(row.target));
        residual = std::hypot(residual, static_cast<long double>(value.value()) - row.target);
    }
    check(norm > 0 && residual / norm <= 1.00001e-12L, "independent training residual check");
}

void audit(const genetik_nonlinear_composition_detail::CompositionWork& work) {
    check(work.primitivesBuilt == InternalPlan::primitives &&
              work.columnsBuilt == InternalPlan::primary + InternalPlan::sides &&
              work.visits == InternalPlan::visits && work.tangentsScored == InternalPlan::tangents,
          "screen ledger mismatch");
    std::size_t attempts = 0, evaluations = 0, units = 0, peak = 0;
    for (std::size_t i = 0; i < work.starts; ++i) {
        const auto& trial = work.trials.at(i);
        check(trial.attempts <= InternalPlan::attemptsPerStart, "per-start loss cap exceeded");
        attempts += trial.attempts;
        units += trial.reconstruction.units.total();
        evaluations += trial.reconstruction.evaluations();
        peak = std::max(peak, trial.reconstruction.estimatedScratchBytes);
    }
    check(attempts == work.fitLossAttempts && attempts <= InternalPlan::attempts &&
              evaluations == work.reconstructionEvaluations && units == work.reconstructionUnits &&
              peak == work.peakReconstructionEstimate &&
              peak <= InternalPlan::reconstructionScratch,
          "aggregate work counters mismatch");
    if (work.ordinaryLMComplete)
        check(attempts == work.ordinaryLM.objectiveEvaluations + work.profiledLM.objectiveEvaluations,
              "LM attempt accounting mismatch");
    check(work.ordinaryLossRows > 0 && work.ordinaryLossOperations > 0 &&
              work.ordinaryLM.peakWorkspaceBytes <= InternalPlan::lmWorkspacePerStart &&
              work.profiledLM.peakWorkspaceBytes <= InternalPlan::lmWorkspacePerStart,
          "LM resource details mismatch");
}

struct StopBeforeSecondOrdinary final : InternalObserver {
    ExecutionContext context;
    void ordinaryReady(std::size_t slot) noexcept override {
        if (slot == 1)
            context.requestStop();
    }
};

struct ProfileOverlap final : InternalObserver {
    std::barrier<>& gate;
    ExecutionContext* peer;
    std::size_t calls{};
    ProfileOverlap(std::barrier<>& rendezvous, ExecutionContext* cancellationTarget)
        : gate(rendezvous), peer(cancellationTarget) {}
    void profiledEvaluation() noexcept override {
        if (++calls == 1) {
            gate.arrive_and_wait();
            if (peer)
                peer->requestStop();
            gate.arrive_and_wait();
        }
    }
};

void contracts() {
    const auto grammar = requiredGrammar();
    const auto rows = baseRows();
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    NonlinearCompositionFitConfig config;
    check(config.policy == NonlinearCompositionFitPolicy::residualRankedProfiledRetry,
          "default policy is not residual-ranked");
    const auto fit = fitNonlinearComposition(problem, grammar, config);
    verifyModel(fit, rows);
    check(fit.work.screenVisits == 52'992 && fit.work.tangentsScored == 160 &&
              fit.work.starts <= 10 && fit.work.fitLossAttempts <= 1'152 &&
              fit.work.estimatedScreenBytes >= 1'360'000,
          "public resource diagnostics");
    check(nonlinearCompositionFitReasonName(fit.reason) == std::string_view("accepted"),
          "stable accepted reason name");

    const auto original = fitNonlinearComposition(
        problem, grammar, NonlinearCompositionFitConfig{.policy =
            NonlinearCompositionFitPolicy::original});
    check(original.succeeded() && original.work.fitLossAttempts <= 1'152,
          "original strategy not available");
    const auto privateOriginal = genetik_nonlinear_composition_detail::composition_detail::invoke(
        problem, InternalPolicy::original, InternalOptions{}, grammar, nullptr);
    check(privateOriginal.status == original.reason &&
              privateOriginal.expression->sameRepresentation(*original.expression) &&
              privateOriginal.work.visits == original.work.screenVisits &&
              privateOriginal.work.fitLossAttempts == original.work.fitLossAttempts,
          "public wrapper changed original strategy");

    NonlinearCompositionFitConfig shortScreen = config;
    shortScreen.maxEstimatedScreenBytes = fit.work.estimatedScreenBytes - 1;
    const auto refusedMemory = fitNonlinearComposition(problem, grammar, shortScreen);
    check(refusedMemory.reason == NonlinearCompositionFitReason::budget &&
              !refusedMemory.expression && refusedMemory.work.starts == 0 &&
              refusedMemory.work.columnsBuilt == 0,
          "screen workspace preflight did not refuse early");
    NonlinearCompositionFitConfig shortVisits = config;
    shortVisits.maxScreenVisits = NonlinearCompositionFitConfig::maximumScreenVisits - 1;
    const auto refusedVisits = fitNonlinearComposition(problem, grammar, shortVisits);
    check(refusedVisits.reason == NonlinearCompositionFitReason::budget &&
              !refusedVisits.expression && refusedVisits.work.screenVisits == 0,
          "screen visit preflight did not refuse early");
    NonlinearCompositionFitConfig shortFit = config;
    shortFit.maxFitLossAttempts = 1'151;
    const auto refusedFit = fitNonlinearComposition(problem, grammar, shortFit);
    check(refusedFit.reason == NonlinearCompositionFitReason::budget &&
              !refusedFit.expression && refusedFit.work.screenVisits == 0,
          "fit allowance preflight did not refuse early");
    NonlinearCompositionFitConfig noReconstruction = config;
    noReconstruction.maxReconstructionUnits = 0;
    const auto refusedReconstruction = fitNonlinearComposition(problem, grammar, noReconstruction);
    check(refusedReconstruction.reason == NonlinearCompositionFitReason::budget &&
              !refusedReconstruction.expression && refusedReconstruction.work.starts == 0,
          "zero reconstruction allowance was not refused early");

    NonlinearCompositionFitConfig exact = config;
    exact.maxEstimatedScreenBytes = fit.work.estimatedScreenBytes;
    exact.maxReconstructionUnits = fit.work.reconstructionUnits;
    exact.maxReconstructionEvaluations = fit.work.reconstructionEvaluations;
    const auto exactFit = fitNonlinearComposition(problem, grammar, exact);
    check(exactFit.succeeded() && exactFit.expression->sameRepresentation(*fit.expression) &&
              exactFit.work.reconstructionUnits == fit.work.reconstructionUnits &&
              exactFit.work.reconstructionEvaluations == fit.work.reconstructionEvaluations,
          "exact cumulative reconstruction boundary");
    for (const bool units : {false, true}) {
        auto oneLess = exact;
        if (units) {
            check(oneLess.maxReconstructionUnits > 1, "unexpected tiny unit count");
            --oneLess.maxReconstructionUnits;
        } else {
            check(oneLess.maxReconstructionEvaluations > 1, "unexpected tiny evaluation count");
            --oneLess.maxReconstructionEvaluations;
        }
        const auto stopped = fitNonlinearComposition(problem, grammar, oneLess);
        check(stopped.reason == NonlinearCompositionFitReason::budget && !stopped.expression &&
                  stopped.work.reconstructionUnits <= oneLess.maxReconstructionUnits &&
                  stopped.work.reconstructionEvaluations <= oneLess.maxReconstructionEvaluations,
              "partial reconstruction budget leaked a candidate");
    }

    ExpressionGrammar unsupported;
    const auto rejectedGrammar = fitNonlinearComposition(problem, unsupported);
    check(rejectedGrammar.reason == NonlinearCompositionFitReason::invalidGrammar &&
              !rejectedGrammar.expression && rejectedGrammar.work.starts == 0,
          "incompatible grammar was not rejected");
    ExpressionGrammar invalid = grammar;
    invalid.growBinaryProbability = std::numeric_limits<double>::quiet_NaN();
    const auto invalidGrammar = fitNonlinearComposition(problem, invalid);
    check(invalidGrammar.reason == NonlinearCompositionFitReason::invalidGrammar,
          "malformed grammar was not rejected");
    const auto invalidPolicy = fitNonlinearComposition(
        problem, grammar,
        NonlinearCompositionFitConfig{.policy = static_cast<NonlinearCompositionFitPolicy>(99)});
    check(invalidPolicy.reason == NonlinearCompositionFitReason::invalidPolicy,
          "invalid policy was not rejected");

    auto lowNodeProblem = RegressionProblem::create(rows, {30, 8, 2.0});
    check(fitNonlinearComposition(lowNodeProblem, grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "insufficient expression node limit was accepted");
    auto lowDepthProblem = RegressionProblem::create(rows, {31, 7, 2.0});
    check(fitNonlinearComposition(lowDepthProblem, grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "insufficient expression depth was accepted");
    auto lowConstantProblem = RegressionProblem::create(rows, {31, 8, 1.99});
    check(fitNonlinearComposition(lowConstantProblem, grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "insufficient constant bound was accepted");
    auto lowArithmeticProblem = RegressionProblem::create(rows, {31, 8, 2.0, 29});
    check(fitNonlinearComposition(lowArithmeticProblem, grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "insufficient arithmetic-operation bound was accepted");
    Rows wrongRows(rows.begin(), rows.end() - 1);
    check(fitNonlinearComposition(RegressionProblem::create(wrongRows, {31, 8, 2}), grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "wrong sample count was accepted");
    Rows twoVariables = rows;
    for (auto& row : twoVariables)
        row.inputs.pop_back();
    check(fitNonlinearComposition(RegressionProblem::create(twoVariables, {31, 8, 2}), grammar).reason ==
              NonlinearCompositionFitReason::unsupported,
          "wrong variable count was accepted");

    Rows outside = rows;
    outside[0].inputs[0] = 1.01;
    check(fitNonlinearComposition(RegressionProblem::create(outside, {31, 8, 2}), grammar).reason ==
              NonlinearCompositionFitReason::inputRange,
          "out-of-range input was accepted");
    Rows constant = rows;
    for (auto& row : constant)
        row.target = 3.0;
    check(fitNonlinearComposition(RegressionProblem::create(constant, {31, 8, 2}), grammar).reason ==
              NonlinearCompositionFitReason::constantResponse,
          "constant target was accepted");
    Rows deficient = rows;
    for (auto& row : deficient)
        row.inputs[1] *= 1e-14;
    const auto degenerate = fitNonlinearComposition(RegressionProblem::create(deficient, {31, 8, 2}),
                                                     grammar);
    check(degenerate.reason == NonlinearCompositionFitReason::degenerateDesign &&
              !degenerate.expression && degenerate.work.starts == 0,
          "degenerate dictionary was not refused");

    Rows tinyScale = rows;
    for (auto& row : tinyScale)
        row.target *= 1e-100;
    const auto tinyFit = fitNonlinearComposition(
        RegressionProblem::create(tinyScale, {31, 8, 2}), grammar);
    if (tinyFit.succeeded()) {
        check(tinyFit.trainingMse && std::isfinite(*tinyFit.trainingMse) && tinyFit.relativeResidual &&
                  std::isfinite(*tinyFit.relativeResidual) &&
                  *tinyFit.relativeResidual <= NonlinearCompositionFitConfig::admissionRelativeResidual,
              "tiny-scale fit returned invalid training diagnostics");
    } else {
        check(!tinyFit.expression &&
                  (tinyFit.reason == NonlinearCompositionFitReason::residualRejected ||
                   tinyFit.reason == NonlinearCompositionFitReason::degenerateDesign),
              "tiny-scale fit returned an untyped or provisional result");
    }

    ExecutionContext cancelled;
    cancelled.requestStop();
    NonlinearCompositionFitConfig cancelledConfig = config;
    cancelledConfig.cancellation = &cancelled;
    const auto cancelledResult = fitNonlinearComposition(problem, grammar, cancelledConfig);
    check(cancelledResult.reason == NonlinearCompositionFitReason::cancelled &&
              !cancelledResult.expression && cancelledResult.work.starts == 0,
          "pre-requested cancellation leaked work/result");

    StopBeforeSecondOrdinary stop;
    InternalOptions internalOptions;
    internalOptions.cancellation = &stop.context;
    const auto partial = genetik_nonlinear_composition_detail::composition_detail::invoke(
        problem, InternalPolicy::ranked, internalOptions, grammar, &stop);
    check(partial.status == InternalStatus::cancelled && !partial.expression &&
              !partial.work.ordinaryLMComplete && partial.work.starts == 2 &&
              partial.work.fitLossAttempts == partial.work.trials[0].attempts,
          "partial ordinary cancellation accounting");
    audit(partial.work);
    std::cout << "nonlinear composition contracts passed; screen_bytes="
              << fit.work.estimatedScreenBytes << " attempts=" << fit.work.fitLossAttempts
              << " reconstruction_units=" << fit.work.reconstructionUnits
              << " tiny_scale=" << nonlinearCompositionFitReasonName(tinyFit.reason) << '\n';
}

void archivedFixture(const std::string& inputPath, std::size_t expectedAttempts,
                     std::size_t expectedProfileEvaluations) {
    const auto rows = loadFixture(inputPath);
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    const auto grammar = requiredGrammar();
    const auto result = fitNonlinearComposition(problem, grammar);
    verifyModel(result, rows);
    check(result.winningStart == 9 && result.work.starts == 10 &&
              result.work.fitLossAttempts == expectedAttempts &&
              result.work.profiledLM.objectiveEvaluations == expectedProfileEvaluations,
          "archived profiled-retry output changed");
    const auto exact = genetik_nonlinear_composition_detail::composition_detail::invoke(
        problem, InternalPolicy::ranked, InternalOptions{}, grammar, nullptr);
    check(exact.succeeded() && exact.winner == result.winningStart &&
              exact.expression->sameRepresentation(*result.expression) &&
              exact.work.fitLossAttempts == result.work.fitLossAttempts &&
              exact.work.profiledLM.objectiveEvaluations == expectedProfileEvaluations,
          "public API and private qualified execution disagree");
}

void concurrent(const std::string& inputPath) {
    const auto rows = loadFixture(inputPath);
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    const auto grammar = requiredGrammar();
    ExecutionContext left, right;
    std::barrier gate(2);
    ProfileOverlap stop(gate, nullptr), peer(gate, &left);
    Internal interrupted, complete;
    InternalOptions leftOptions, rightOptions;
    leftOptions.cancellation = &left;
    rightOptions.cancellation = &right;
    {
        std::jthread worker([&] {
            interrupted = genetik_nonlinear_composition_detail::composition_detail::invoke(
                problem, InternalPolicy::ranked, leftOptions, grammar, &stop);
        });
        complete = genetik_nonlinear_composition_detail::composition_detail::invoke(
            problem, InternalPolicy::ranked, rightOptions, grammar, &peer);
    }
    check(interrupted.status == InternalStatus::cancelled && !interrupted.expression,
          "interrupted composition returned a provisional expression");
    check(!right.stopRequested() && complete.succeeded() && complete.winner == 9,
          "peer composition changed or failed");
    audit(interrupted.work);
    audit(complete.work);
    check(stop.calls == 1 && complete.work.profiledLM.objectiveEvaluations == 95 &&
              complete.work.fitLossAttempts == 948 && interrupted.work.fitLossAttempts == 854 &&
              interrupted.work.profiledLM.objectiveEvaluations == 1 &&
              interrupted.work.profileRows == 128 && interrupted.work.profileOperations > 0 &&
              interrupted.work.trials[9].reconstruction.evaluations() == 0,
          "profile cancellation partial work mismatch");
    const auto publicPeer = fitNonlinearComposition(problem, grammar);
    check(publicPeer.succeeded() && publicPeer.work.fitLossAttempts == 948 &&
              publicPeer.work.profiledLM.objectiveEvaluations == 95,
          "public API did not preserve successful profiled retry accounting");
    std::cout << "profile_cancelled_after=" << stop.calls << " peer_evaluations="
              << peer.calls << " charged_attempts=" << interrupted.work.fitLossAttempts << '\n';
}
} // namespace

int main(int argc, char** argv) try {
    if (argc == 2 && std::string_view(argv[1]) == "contracts")
        contracts();
    else if (argc == 4 && std::string_view(argv[1]) == "fixture")
        archivedFixture(argv[3], static_cast<std::size_t>(std::stoul(argv[2])),
                        std::string_view(argv[2]) == "948" ? 95 : 47);
    else if (argc == 3 && std::string_view(argv[1]) == "concurrent")
        concurrent(argv[2]);
    else
        return 2;
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
