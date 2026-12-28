#include "NonlinearPairRegression.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <thread>
#include <limits>
#include <map>
#include <random>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

const char* nonlinearPairReasonInSecondTranslationUnit(NonlinearPairFitReason reason);

namespace {
using Reason = NonlinearPairFitReason;
using Result = NonlinearPairFitResult;

void require(bool condition, const char* message) {
    if (!condition)
        throw std::logic_error(message);
}

std::vector<RegressionRow> rows() {
    std::vector<RegressionRow> result;
    result.reserve(128);
    for (int i = 0; i < 128; ++i) {
        const double x = ((i % 16) - 7.5) / 10.0;
        const double y = ((i / 16) - 3.5) / 5.0;
        const double z = ((i * 43) % 127 - 63) / 88.0;
        result.push_back({{x, y, z}, 0.625 * std::cos(0.5 * (x * y)) + 0.75 * std::sin(0.5 * z)});
    }
    return result;
}

ExpressionGrammar allDictionaryOperators() {
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Log,
                         ExpressionKind::Sqrt, ExpressionKind::Exp};
    return grammar;
}

Result fit(const std::shared_ptr<const RegressionProblem>& problem,
           NonlinearPairFitConfig config = {}) {
    return fitNonlinearPair(problem, allDictionaryOperators(), config);
}

void rankedShortlistAndQr() {
    using namespace genetik_nonlinear_pair_detail;
    std::mt19937 engine(1776);
    for (unsigned n : {3, 5, 11, 144}) {
        for (int repetition = 0; repetition < 40; ++repetition) {
            std::map<Shortlist::Key, Trial> reference;
            Shortlist actual;
            for (std::size_t i = 1; i <= 4096; ++i) {
                const auto key = std::pair<std::size_t, std::size_t>{engine() % n, engine() % n};
                const Trial trial{static_cast<double>(engine() % 100), i, i - 1, 0, 0, 0};
                auto [it, fresh] = reference.try_emplace(key, trial);
                if (!fresh && earlierTrial(trial, it->second))
                    it->second = trial;
                actual.offer(key, trial);
            }
            std::vector<Trial> ordered;
            for (const auto& entry : reference)
                ordered.push_back(entry.second);
            std::sort(ordered.begin(), ordered.end(), earlierTrial);
            require(actual.size == std::min(ordered.size(), actual.trials.size()), "shortlist size");
            for (std::size_t i = 0; i < actual.size; ++i)
                require(actual.trials[i].i == ordered[i].i, "shortlist order differs from full sort");
        }
    }

    Matrix design, nearlySingular;
    std::vector<double> target;
    for (int i = 0; i < 128; ++i) {
        const double x = (i - 64) / 64.0;
        const double z = i % 2 ? 1.0 : -1.0;
        design.push_back({x, z, 1.0});
        nearlySingular.push_back({x, x + z * 1e-12, 1.0});
        target.push_back(0.25 * x - 0.75 * z + 0.125);
    }
    Trial projected{0, 1, 0, 0.25, -0.75, 0.125};
    require(verified(projected, design, target, true), "reference QR should accept exact solve");
    require(!verified(projected, nearlySingular, target, true), "reference QR must reject ill-conditioned columns");
    projected.offset += 1e-4;
    require(!verified(projected, design, target, true), "reference QR must reject wrong intercept");
}

void winnerUsesDocumentedTieBreak() {
    using namespace genetik_nonlinear_pair_detail;
    const auto p = RegressionProblem::create({{{0.0, 0.0}, 1.0}, {{1.0, 1.0}, 1.0}}, {31, 8, 2.0});
    const ExpressionLimits limits{31, 8, 2.0};
    Winner winner;
    auto complex = Expression::binary(ExpressionKind::Add,
        Expression::constant(1.0, 2, limits),
        Expression::binary(ExpressionKind::Multiply, Expression::constant(0.0, 2, limits),
                           Expression::variable(0, 2, limits), limits), limits);
    auto simple = Expression::constant(1.0, 2, limits);
    require(score(complex, p->trainingRows()) == score(simple, p->trainingRows()),
            "tie-break fixture requires identical losses");
    winner.offer(complex, p, Stage::original);
    winner.offer(simple, p, Stage::zeroIntercept);
    require(winner.best && winner.best->expression.sameRepresentation(simple),
            "equal loss must prefer the smaller expression");
    require(winner.stage == Stage::zeroIntercept, "winning stage must track tie-break replacement");
}

void publicContracts() {
    const auto data = rows();
    const ExpressionLimits supported{31, 8, 2.0};
    const auto p = RegressionProblem::create(data, supported);
    auto decline = [](const Result& result, Reason expected) {
        require(result.reason == expected && !result.succeeded() && !result.expression,
                "expected typed refusal with no expression");
    };

    decline(fit(nullptr), Reason::unsupportedProblem);
    decline(fit(RegressionProblem::create(data)), Reason::unsupportedProblem);
    decline(fit(RegressionProblem::create(data, supported, RegressionLoss::MeanAbsoluteError)),
            Reason::unsupportedProblem);
    auto shortRows = data;
    shortRows.pop_back();
    decline(fit(RegressionProblem::create(shortRows, supported)), Reason::unsupportedProblem);
    auto fourVariables = data;
    for (auto& row : fourVariables)
        row.inputs.push_back(1.0);
    decline(fit(RegressionProblem::create(fourVariables, supported)), Reason::unsupportedProblem);
    auto deficient = data;
    for (auto& row : deficient)
        row.inputs[2] = row.inputs[0];
    decline(fit(RegressionProblem::create(deficient, supported)), Reason::deficientDesign);
    auto outOfRange = data;
    outOfRange[0].inputs[1] = 2.01;
    decline(fit(RegressionProblem::create(outOfRange, supported)), Reason::inputRange);
    decline(fit(p, {.maxRelativeResidual = -1.0}), Reason::invalidOptions);
    decline(fit(p, {.maxRelativeResidual = std::numeric_limits<double>::quiet_NaN()}), Reason::invalidOptions);

    const auto tooFewPairs = fit(p, {.maxPairVisits = 599351});
    decline(tooFewPairs, Reason::budget);
    require(tooFewPairs.work.pairVisits == 0 && tooFewPairs.work.starts == 0,
            "pair budget refusal must precede search work");
    decline(fit(p, {.maxFitLossAttempts = 1535}), Reason::budget);
    decline(fitNonlinearPair(p, ExpressionGrammar{}), Reason::operatorExcluded);

    auto constant = data;
    for (auto& row : constant)
        row.target = -0.0;
    const auto flat = fit(RegressionProblem::create(constant, supported));
    decline(flat, Reason::constantResponse);
    require(flat.work.pairVisits == 0 && flat.work.starts == 0,
            "constant-response refusal must be before enumeration");

    auto tiny = data;
    for (auto& row : tiny)
        row.target = std::ldexp(row.inputs[0] * row.inputs[0] * row.inputs[0], -600);
    const auto smallScale = fit(RegressionProblem::create(tiny, supported));
    require(!smallScale.succeeded() && !smallScale.expression,
            "tiny response must not be accepted solely from squared-error underflow");
    // This is the quickstart at a different target scale. Its first stage
    // has tiny absolute MSE but inadequate relative accuracy.
    auto scaled = data;
    for (auto& row : scaled)
        row.target = std::ldexp(row.target, -42);
    const auto scaledProblem = RegressionProblem::create(scaled, supported);
    const auto recovered = fit(scaledProblem);
    require(recovered.succeeded() && recovered.relativeResidual &&
                *recovered.relativeResidual <= 1e-12 && recovered.work.projectionChecks > 0,
            "small responses must reach expanded fitting when relative admission fails");
    double targetNorm = 0, errorNorm = 0;
    for (const auto& row : scaled) {
        const auto predicted = recovered.expression->evaluate(row.inputs);
        require(predicted.valid(), "invalid tiny-scale prediction");
        targetNorm = std::hypot(targetNorm, row.target);
        errorNorm = std::hypot(errorNorm, predicted.value() - row.target);
    }
    require(errorNorm <= 1e-12 * targetNorm, "tiny-scale training residual too large");
    const auto zeroTolerance = fit(scaledProblem, {.maxRelativeResidual = 0});
    if (zeroTolerance.succeeded()) {
        for (const auto& row : scaled)
            require(zeroTolerance.expression->evaluate(row.inputs).value() == row.target,
                    "zero tolerance requires identical predictions");
    } else {
        decline(zeroTolerance, Reason::residual);
    }
    auto illConditioned = data;
    for (auto& row : illConditioned) {
        const double x = row.inputs[0], y = row.inputs[1];
        row.inputs[0] = 2e-5 * x;
        row.target = 1e-11 * (x * x + y * y * y);
    }
    const auto stress = fit(RegressionProblem::create(illConditioned, supported));
    decline(stress, Reason::residual);
    require(stress.work.rejectedProjections > 0 && stress.trainingMse && *stress.trainingMse < 1e-22 &&
            stress.relativeResidual && *stress.relativeResidual > 0.1,
            "small response must be rejected by normalized residual after QR rejection");

    ExecutionContext preCancelled;
    preCancelled.requestStop();
    const auto cancelled = fit(p, {.cancellation = &preCancelled});
    decline(cancelled, Reason::cancelled);
    require(cancelled.work.pairVisits == 0 && cancelled.work.starts == 0,
            "pre-cancellation must not consume work");

    const auto fitted = fit(p);
    require(fitted.succeeded() && fitted.expression && fitted.trainingMse && fitted.relativeResidual,
            "representable pair fit should succeed");
    require(p->measure(*fitted.expression).loss.state() == FitnessState::Valid &&
            p->measure(*fitted.expression).loss.score() == *fitted.trainingMse,
            "reported score must match public evaluator");
    require(fitted.work.pairVisits <= 599352 && fitted.work.fitLossAttempts <= 1536 &&
            fitted.work.starts <= 12 && fitted.work.projectionChecks <= 32 && fitted.work.maxFeatures <= 768,
            "fitter work must stay within its fixed ceilings");

#ifndef GENETIK_SKIP_TIMED_NONLINEAR_CANCELLATION
    // Place real concurrent stop requests at fractions of a measured full-call
    // duration, then require partial screening and fitting work to be reported.
    // Several bounded fractions tolerate scheduler jitter without depending on
    // a particular machine's absolute speed.
    std::vector<RegressionRow> cancellationRows;
    cancellationRows.reserve(128);
    for (int i = 0; i < 128; ++i) {
        const double x = ((i % 16) - 7.5) / 10.0;
        const double y = ((i / 16) - 3.5) / 5.0;
        const double noise = 0.003 * (static_cast<int>((i * 37) % 127) - 63) / 127.0;
        cancellationRows.push_back({{x, y}, 0.625 * std::cos(0.5 * (x * y)) +
                                             0.75 * std::sin(0.5 * y) + noise});
    }
    const auto cancellationProblem = RegressionProblem::create(cancellationRows, supported);
    const auto screeningStart = std::chrono::steady_clock::now();
    const auto full = fit(cancellationProblem);
    const auto duration = std::chrono::steady_clock::now() - screeningStart;
    const auto cancelWithDelay = [&](double fraction) {
        const auto pause = std::chrono::duration_cast<std::chrono::steady_clock::duration>(
            duration * fraction);
        ExecutionContext context;
        std::jthread stopper([&] {
            std::this_thread::sleep_for(pause);
            context.requestStop();
        });
        const auto stopped = fit(cancellationProblem, {.cancellation = &context});
        stopper.join();
        return stopped;
    };
    bool interruptedScreening = false;
    for (double fraction : {0.15, 0.10, 0.20, 0.30, 0.40, 0.50}) {
        const auto stopped = cancelWithDelay(fraction);
        if (stopped.reason == Reason::cancelled && stopped.work.pairVisits > 0 &&
            stopped.work.pairVisits < full.work.pairVisits) {
            decline(stopped, Reason::cancelled);
            require(stopped.work.fitLossAttempts <= 128 * stopped.work.starts,
                    "screening cancellation accounting");
            interruptedScreening = true;
            break;
        }
    }
    require(interruptedScreening, "must observe cancellation after screening has begun");
    bool interruptedFit = false;
    for (double fraction : {0.55, 0.60, 0.65, 0.70, 0.75, 0.80}) {
        const auto stopped = cancelWithDelay(fraction);
        if (stopped.reason == Reason::cancelled && stopped.work.starts > 0 &&
            stopped.work.fitLossAttempts > 0 && stopped.work.fitLossAttempts < full.work.fitLossAttempts) {
            decline(stopped, Reason::cancelled);
            require(stopped.work.fitLossAttempts <= 128 * stopped.work.starts,
                    "LM cancellation must retain actual partial loss attempts");
            interruptedFit = true;
            break;
        }
    }
    require(interruptedFit, "must retain partial fitting work on cancellation");

#endif

    require(std::string_view(nonlinearPairReasonInSecondTranslationUnit(fitted.reason)) == "accepted",
            "multi-translation-unit API linkage");
}
} // namespace

int main() {
    try {
        rankedShortlistAndQr();
        winnerUsesDocumentedTieBreak();
        publicContracts();
        std::cout << "nonlinear pair contracts passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
