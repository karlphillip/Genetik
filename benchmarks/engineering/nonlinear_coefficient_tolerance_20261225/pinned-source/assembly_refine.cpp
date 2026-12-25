#include <ConstantFitting.hpp>
#include <ExpressionParsing.hpp>
#include <RationalFunctionRegression.hpp>
#include <Regression.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <random>
#include <tuple>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
constexpr ExpressionLimits limits{31, 8, 2.0};
constexpr double outerBound = 2.0;
constexpr std::uint64_t totalCpuLimit = 300;
constexpr std::uint64_t totalElapsedLimit = 600;

struct Law { double a, b, c, d, e; };
struct BatchKey {
    std::uint64_t seed{};
    std::size_t generation{};
    bool operator<(const BatchKey& rhs) const {
        return std::tie(seed, generation) < std::tie(rhs.seed, rhs.generation);
    }
};
struct PairInput {
    BatchKey key;
    std::size_t trialRank{};
    std::size_t dimensions{};
    std::string family;
    std::string leftText, rightText, initialText;
    double storedMse{};
    double replayMse{};
};
struct Scored {
    Expression expression;
    double loss = std::numeric_limits<double>::infinity();
    std::string text;
};
struct ArmResult {
    std::string arm;
    Scored scored;
    double cpuSeconds{};
    double elapsedSeconds{};
    std::uint64_t attempts{};
    std::uint64_t proposals{};
    std::uint64_t accepted{};
    std::uint64_t rejected{};
    std::uint64_t qrSolves{};
    std::uint64_t qrWorkUnits{};
    std::uint64_t termRowEvaluations{};
    std::uint64_t publicScoreRows{};
    std::string stop;
};
struct DTrace {
    std::uint64_t seed{};
    std::size_t generation{};
    std::string arm;
    std::size_t trial{};
    double cpuSeconds{};
    double elapsedSeconds{};
    std::string status;
    double candidateMse = std::numeric_limits<double>::infinity();
    double bestMse = std::numeric_limits<double>::infinity();
    std::string bestExpression;
    std::uint64_t proposals{};
    std::uint64_t accepted{};
    std::uint64_t rejected{};
    std::uint64_t qrSolves{};
    std::uint64_t qrWorkUnits{};
    std::uint64_t termRowEvaluations{};
    std::uint64_t publicScoreRows{};
};
struct TrajectoryWinner {
    std::uint64_t seed{};
    std::size_t dimensions{};
    std::string family;
    std::string arm;
    std::size_t generation{};
    Scored scored;
    std::uint64_t attempts{};
    double cpuSeconds{};
};
ArmResult emptyArm(std::string arm, std::size_t dimensions) {
    return {std::move(arm), {Expression::constant(0.0, dimensions, limits),
                             std::numeric_limits<double>::infinity(), ""}};
}

std::vector<std::string> splitTab(const std::string& line) {
    std::vector<std::string> fields;
    std::size_t begin = 0;
    for (;;) {
        const auto end = line.find('\t', begin);
        if (end == std::string::npos) { fields.push_back(line.substr(begin)); return fields; }
        fields.push_back(line.substr(begin, end - begin));
        begin = end + 1;
    }
}
std::string csvQuote(std::string value) {
    std::string result;
    result.reserve(value.size() + 2);
    result.push_back('"');
    for (char c : value) { if (c == '"') result.push_back('"'); result.push_back(c); }
    result.push_back('"');
    return result;
}
std::string familyFor(std::uint64_t seed) {
    if ((seed >= 2026127101ULL && seed <= 2026127220ULL) ||
        (seed >= 2026129401ULL && seed <= 2026129440ULL)) return "log_radical";
    if ((seed >= 2026128101ULL && seed <= 2026128220ULL) ||
        (seed >= 2026129501ULL && seed <= 2026129540ULL)) return "exp_product3";
    throw std::invalid_argument("unrecognized archived seed");
}
std::size_t dimensionsFor(const std::string& family) { return family == "log_radical" ? 2 : 3; }
Law lawFor(std::uint64_t seed) {
    std::mt19937_64 g(seed ^ 0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> u(0.3, 0.9);
    return {u(g), u(g), u(g), u(g), u(g)};
}
double target(std::uint64_t seed, const Law& p, const std::vector<double>& x) {
    if (familyFor(seed) == "log_radical")
        return p.a * std::log(x[0] + 1.1) + p.b * std::sqrt(x[1] + 1.2) + p.c;
    return p.a * std::exp(p.b * x[0] * x[1]) + p.c * std::sin(p.d * x[2]);
}
std::pair<double, double> bounds(std::uint64_t seed, std::size_t, bool extrapolation) {
    if (familyFor(seed) == "log_radical") return extrapolation ? std::pair{0.02, 2.5} : std::pair{0.15, 1.6};
    return extrapolation ? std::pair{-1.44, 1.44} : std::pair{-0.8, 0.8};
}
std::vector<RegressionRow> rows(std::uint64_t seed, std::size_t count,
                                std::uint64_t dataSeed, bool extrapolation) {
    const auto p = lawFor(seed);
    const auto dims = dimensionsFor(familyFor(seed));
    std::mt19937_64 g(dataSeed);
    std::vector<RegressionRow> output;
    output.reserve(count);
    const auto mode = dataSeed % 3;
    for (std::size_t i = 0; i < count; ++i) {
        std::vector<double> x(dims);
        bool outside = false;
        do {
            outside = false;
            for (std::size_t j = 0; j < dims; ++j) {
                const auto [lo, hi] = bounds(seed, j, extrapolation);
                std::uniform_real_distribution<double> u(lo, hi);
                double value = u(g);
                if (mode == 1) value = 0.5 * (u(g) + u(g));
                else if (mode == 2) {
                    std::normal_distribution<double> n((lo + hi) / 2, (hi - lo) / 5);
                    value = std::clamp(n(g), lo, hi);
                }
                x[j] = value;
                if (extrapolation) {
                    const auto [trainLo, trainHi] = bounds(seed, j, false);
                    outside = outside || value < trainLo || value > trainHi;
                }
            }
        } while (extrapolation && !outside);
        output.push_back({x, target(seed, p, x)});
    }
    return output;
}
double score(const Expression& e, const std::vector<RegressionRow>& data) {
    long double sum = 0;
    for (const auto& row : data) {
        const auto value = e.evaluate(row.inputs);
        if (!value.valid() || !std::isfinite(value.value())) return std::numeric_limits<double>::infinity();
        const long double d = static_cast<long double>(value.value()) - row.target;
        sum += d * d;
    }
    return static_cast<double>(sum / static_cast<long double>(data.size()));
}
bool better(const Scored& a, const Scored& b) {
    if (a.loss != b.loss) return a.loss < b.loss;
    if (a.expression.nodeCount() != b.expression.nodeCount()) return a.expression.nodeCount() < b.expression.nodeCount();
    return a.text < b.text;
}
Expression materialize(const Expression& left, const Expression& right,
                       const std::vector<double>& c, std::size_t dimensions) {
    if (c.size() != 3) throw std::logic_error("projection coefficient count");
    auto out = Expression::constant(c[0], dimensions, limits);
    auto lhs = Expression::binary(ExpressionKind::Multiply,
                                  Expression::constant(c[1], dimensions, limits), left, limits);
    out = Expression::binary(ExpressionKind::Add, out, lhs, limits);
    auto rhs = Expression::binary(ExpressionKind::Multiply,
                                  Expression::constant(c[2], dimensions, limits), right, limits);
    return Expression::binary(ExpressionKind::Add, out, rhs, limits);
}
bool bounded(const std::vector<double>& c) {
    return c.size() == 3 && std::all_of(c.begin(), c.end(), [](double v) {
        return std::isfinite(v) && std::abs(v) <= outerBound;
    });
}
std::optional<Scored> projected(const Expression& left, const Expression& right,
                                std::uint64_t seed, const std::vector<RegressionRow>& training,
                                const std::shared_ptr<const RegressionProblem>& problem,
                                ArmResult& work, std::string& status) {
    std::vector<std::vector<double>> design(training.size(), std::vector<double>(3));
    std::vector<double> y(training.size());
    for (std::size_t i = 0; i < training.size(); ++i) {
        const auto a = left.evaluate(training[i].inputs);
        const auto b = right.evaluate(training[i].inputs);
        work.termRowEvaluations += 2;
        if (!a.valid() || !b.valid() || !std::isfinite(a.value()) || !std::isfinite(b.value())) {
            status = "invalid_domain";
            return std::nullopt;
        }
        design[i] = {1.0, a.value(), b.value()};
        y[i] = training[i].target;
    }
    std::vector<double> coefficients;
    try {
        ++work.qrSolves;
        auto result = genetik_rational_detail::householderLeastSquaresDetailed(
            design, y, 10000, 3, 32 * 1024 * 1024, &work.qrWorkUnits);
        if (!std::isfinite(result.pivotRatio) || result.pivotRatio < 1e-10) {
            status = "low_pivot";
            return std::nullopt;
        }
        coefficients = std::move(result.coefficients);
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        status = "qr_work_limit";
        return std::nullopt;
    } catch (const std::invalid_argument&) {
        status = "rank_deficient";
        return std::nullopt;
    } catch (const std::exception&) {
        status = "qr_failure";
        return std::nullopt;
    }
    if (!bounded(coefficients)) { status = "coefficient_bound"; return std::nullopt; }
    try {
        const auto expression = materialize(left, right, coefficients, dimensionsFor(familyFor(seed)));
        if (expression.nodeCount() > limits.maxNodes || expression.depth() > limits.maxDepth) {
            status = "expression_limit";
            return std::nullopt;
        }
        const auto checked = problem->checkedExpression(expression);
        work.publicScoreRows += training.size();
        const auto loss = problem->measure(checked).loss;
        if (loss.state() != FitnessState::Valid || !std::isfinite(loss.score())) {
            status = "public_score_invalid";
            return std::nullopt;
        }
        status = "ok";
        return Scored{checked, loss.score(), checked.toString()};
    } catch (const std::exception&) {
        status = "materialization_failure";
        return std::nullopt;
    }
}
std::vector<PairInput> loadPairs(const std::string& file) {
    std::ifstream in(file);
    if (!in) throw std::runtime_error("cannot open full-pool trials TSV");
    std::string line;
    if (!std::getline(in, line)) throw std::runtime_error("empty trials TSV");
    std::map<BatchKey, std::vector<PairInput>> groups;
    while (std::getline(in, line)) {
        auto f = splitTab(line);
        if (f.size() != 8 || f[5] != "ok") continue;
        const auto seed = std::stoull(f[0]);
        const auto family = familyFor(seed);
        PairInput p;
        p.key = {seed, static_cast<std::size_t>(std::stoull(f[1]))};
        p.trialRank = static_cast<std::size_t>(std::stoull(f[2]));
        p.dimensions = dimensionsFor(family);
        p.family = family;
        p.leftText = f[3]; p.rightText = f[4];
        p.storedMse = std::stod(f[6]); p.initialText = f[7];
        groups[p.key].push_back(std::move(p));
    }
    std::vector<PairInput> selected;
    for (auto& [key, choices] : groups) {
        if (choices.size() != 8) throw std::runtime_error("expected eight legal full-pool guided trials per batch");
        const auto seed = key.seed;
        const auto training = rows(seed, 128, seed + 0x10000, false);
        const auto problem = RegressionProblem::create(training, limits);
        std::optional<PairInput> bestPair;
        double bestLoss = std::numeric_limits<double>::infinity();
        std::size_t bestNodes = std::numeric_limits<std::size_t>::max();
        std::string bestText;
        for (const auto& c : choices) {
            auto expression = parseExpression(c.initialText, c.dimensions, {}, limits);
            const auto checked = problem->checkedExpression(expression);
            const auto actual = problem->measure(checked).loss;
            if (actual.state() != FitnessState::Valid || !std::isfinite(actual.score()) ||
                std::abs(actual.score() - c.storedMse) > 2e-12 * std::max(1.0, std::abs(c.storedMse)))
                throw std::runtime_error("full-pool trial score did not replay");
            const auto nodes = checked.nodeCount();
            const auto text = checked.toString();
            if (actual.score() < bestLoss ||
                (actual.score() == bestLoss && (nodes < bestNodes ||
                 (nodes == bestNodes && text < bestText)))) {
                bestPair = c;
                bestLoss = actual.score();
                bestNodes = nodes;
                bestText = text;
            }
        }
        if (bestPair) bestPair->replayMse = bestLoss;
        selected.push_back(*bestPair);
    }
    if (selected.size() != 80) throw std::runtime_error("expected 80 frozen batch pairs");
    return selected;
}
ArmResult noRefinement(const PairInput& pair, const std::vector<RegressionRow>& training,
                       const std::shared_ptr<const RegressionProblem>& problem) {
    const auto start = std::clock();
    const auto wall = Clock::now();
    auto expression = problem->checkedExpression(parseExpression(pair.initialText, pair.dimensions, {}, limits));
    auto loss = problem->measure(expression).loss;
    if (loss.state() != FitnessState::Valid || !std::isfinite(loss.score())) throw std::runtime_error("invalid frozen pair");
    ArmResult result{"A", {expression, loss.score(), expression.toString()}};
    result.attempts = 1;
    result.cpuSeconds = static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC;
    result.elapsedSeconds = std::chrono::duration<double>(Clock::now() - wall).count();
    result.stop = "no_refinement";
    (void)training;
    return result;
}
ArmResult coordinate(const PairInput& pair, const std::shared_ptr<const RegressionProblem>& problem,
                     bool extended) {
    const auto start = std::clock();
    const auto wall = Clock::now();
    const auto expression = problem->checkedExpression(parseExpression(pair.initialText, pair.dimensions, {}, limits));
    ConstantFitConfig config;
    config.lower = -2; config.upper = 2;
    config.initialStep = 0.5; config.minimumStep = 1e-8;
    config.maxSweeps = extended ? 1024 : 4;
    config.maxProposals = extended ? 2048 : 64;
    config.maxLossAttempts = 128;
    TrainingObjective objective(problem, 128);
    ConstantFitResult fit = [&] {
        try { return fitConstants(expression, objective, config); }
        catch (const std::exception& e) { throw std::runtime_error(std::string("coordinate fit failed: ") + e.what()); }
    }();
    if (fit.loss.state() != FitnessState::Valid || !std::isfinite(fit.loss.score()))
        throw std::runtime_error("coordinate fit returned invalid score");
    ArmResult result{extended ? "C" : "B", {fit.expression, fit.loss.score(), fit.expression.toString()}};
    result.attempts = fit.lossAttempts;
    result.proposals = fit.proposals;
    result.accepted = fit.improved ? 1 : 0;
    result.cpuSeconds = static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC;
    result.elapsedSeconds = std::chrono::duration<double>(Clock::now() - wall).count();
    result.stop = constantFitStopName(fit.stop);
    return result;
}
ArmResult variableProjection(const PairInput& pair,
                             const std::shared_ptr<const RegressionProblem>& problem,
                             const std::vector<RegressionRow>& training,
                             std::vector<DTrace>& trace) {
    const auto start = std::clock();
    const auto wall = Clock::now();
    const auto armName = "D";
    ArmResult result = emptyArm(armName, pair.dimensions);
    auto left = parseExpression(pair.leftText, pair.dimensions, {}, limits);
    auto right = parseExpression(pair.rightText, pair.dimensions, {}, limits);
    std::vector<std::pair<bool, std::size_t>> slots;
    for (std::size_t i = 0; i < left.nodes().size(); ++i)
        if (left.nodes()[i].kind() == ExpressionKind::Constant) slots.emplace_back(true, i);
    for (std::size_t i = 0; i < right.nodes().size(); ++i)
        if (right.nodes()[i].kind() == ExpressionKind::Constant) slots.emplace_back(false, i);
    std::set<std::string> visited;
    const auto original = problem->checkedExpression(parseExpression(pair.initialText, pair.dimensions, {}, limits));
    Scored incumbent{original, pair.replayMse, original.toString()};
    // Trial 1 is the already QR-fitted common frozen pair. Re-solving its
    // unchanged linear coefficients would duplicate the shared pair fit.
    ++result.attempts;
    visited.insert(incumbent.text);
    trace.push_back({pair.key.seed, pair.key.generation, armName, result.attempts,
                     static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC,
                     std::chrono::duration<double>(Clock::now() - wall).count(),
                     "frozen_projected_pair", incumbent.loss, incumbent.loss, incumbent.text,
                     result.proposals, result.accepted, result.rejected, result.qrSolves,
                     result.qrWorkUnits, result.termRowEvaluations, result.publicScoreRows});
    double step = 0.5;
    while (step >= 1e-8 && result.attempts < 128) {
        bool improvedSweep = false;
        for (const auto [isLeft, index] : slots) {
            if (result.attempts >= 128) break;
            const auto origin = isLeft ? left.nodes()[index].constantValue() : right.nodes()[index].constantValue();
            for (double direction : {1.0, -1.0}) {
                if (result.attempts >= 128) break;
                ++result.attempts;
                ++result.proposals;
                std::string status;
                double candidateLoss = std::numeric_limits<double>::infinity();
                volatile double proposedValue = origin + direction * step;
                if (!std::isfinite(proposedValue) || proposedValue < -2.0 || proposedValue > 2.0) {
                    ++result.rejected;
                    status = "constant_bound";
                } else {
                    auto trialLeft = left;
                    auto trialRight = right;
                    if (isLeft) trialLeft = left.withConstant(index, proposedValue);
                    else trialRight = right.withConstant(index, proposedValue);
                    const auto key = trialLeft.toString() + "\n" + trialRight.toString();
                    if (!visited.insert(key).second) {
                        ++result.rejected;
                        status = "duplicate_inner_pair";
                    } else {
                        auto candidate = projected(trialLeft, trialRight, pair.key.seed,
                                                   training, problem, result, status);
                        if (candidate) candidateLoss = candidate->loss;
                        if (candidate && candidate->loss < incumbent.loss) {
                            left = std::move(trialLeft);
                            right = std::move(trialRight);
                            incumbent = *candidate;
                            ++result.accepted;
                            improvedSweep = true;
                            status = "accepted";
                        } else {
                            ++result.rejected;
                        }
                    }
                }
                trace.push_back({pair.key.seed, pair.key.generation, armName, result.attempts,
                    static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC,
                    std::chrono::duration<double>(Clock::now() - wall).count(), status,
                    candidateLoss, incumbent.loss, incumbent.text, result.proposals,
                    result.accepted, result.rejected, result.qrSolves,
                    result.qrWorkUnits, result.termRowEvaluations, result.publicScoreRows});
            }
        }
        if (!improvedSweep) step *= 0.5;
    }
    if (result.stop.empty()) result.stop = result.attempts >= 128 ? "trial_limit" : "minimum_step";
    result.scored = std::move(incumbent);
    result.cpuSeconds = static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC;
    result.elapsedSeconds = std::chrono::duration<double>(Clock::now() - wall).count();
    return result;
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 3) throw std::invalid_argument("usage: assembly_refine trials.tsv output-dir");
        const std::string trialFile = argv[1], outDir = argv[2];
        const auto globalStart = std::clock();
        const auto globalWall = Clock::now();
        const auto pairPreparationStart = std::clock();
        auto pairs = loadPairs(trialFile);
        const double pairPreparationCpu = static_cast<double>(std::clock() - pairPreparationStart) / CLOCKS_PER_SEC;
        std::ofstream pairOut(outDir + "/frozen-pairs.tsv");
        std::ofstream batchOut(outDir + "/batch-results.tsv");
        std::ofstream stepOut(outDir + "/d-steps.tsv");
        std::ofstream finalOut(outDir + "/final-results.tsv");
        std::ofstream referenceOut(outDir + "/reference-targets.tsv");
        std::ofstream manifest(outDir + "/run-manifest.txt");
        if (!pairOut || !batchOut || !stepOut || !finalOut || !referenceOut || !manifest) throw std::runtime_error("cannot create outputs");
        pairOut << "family\tseed\tgeneration\ttrial_rank\tleft\tright\tinitial_mse\tinitial_expression\n";
        batchOut << "family\tseed\tgeneration\tarm\tattempts\tproposals\taccepted\trejected\tqr_solves\tqr_work_units\tterm_row_evaluations\tpublic_score_rows\ttraining_mse\tnodes\tdepth\tcpu_s\telapsed_s\tstop\texpression\n";
        stepOut << "seed\tgeneration\tarm\ttrial\tcpu_s\telapsed_s\tstatus\tcandidate_mse\tbest_mse\tbest_expression\tproposals\taccepted\trejected\tqr_solves\tqr_work_units\tterm_row_evaluations\tpublic_score_rows\n";
        finalOut << "family\tseed\tarm\tgeneration\ttraining_mse\tinterpolation_mse\textrapolation_mse\tnodes\tdepth\tattempts\tcpu_s\texpression\n";
        referenceOut << "family\tseed\ttarget_expression\n";
        std::map<std::uint64_t, std::map<std::string, std::vector<std::pair<std::size_t, ArmResult>>>> byGeneration;
        std::map<BatchKey, double> cCpuByBatch;
        std::vector<DTrace> dTrace;
        std::size_t completed = 0;
        for (std::size_t pIndex = 0; pIndex < pairs.size(); ++pIndex) {
            const auto& pair = pairs[pIndex];
            if (static_cast<double>(std::clock() - globalStart) / CLOCKS_PER_SEC >= totalCpuLimit ||
                std::chrono::duration<double>(Clock::now() - globalWall).count() >= totalElapsedLimit) break;
            const auto training = rows(pair.key.seed, 128, pair.key.seed + 0x10000, false);
            const auto problem = RegressionProblem::create(training, limits);
            const auto initial = problem->checkedExpression(parseExpression(pair.initialText, pair.dimensions, {}, limits));
            pairOut << pair.family << '\t' << pair.key.seed << '\t' << pair.key.generation << '\t' << pair.trialRank
                    << '\t' << pair.leftText << '\t' << pair.rightText << '\t' << std::setprecision(17)
                    << score(initial, training) << '\t' << initial.toString() << '\n';

            ArmResult a = emptyArm("A", pair.dimensions), b = emptyArm("B", pair.dimensions),
                      c = emptyArm("C", pair.dimensions), d = emptyArm("D", pair.dimensions);
            // C is measured before D so its actual process-CPU cost supplies a
            // per-batch matched-CPU ceiling. Other arm order rotates by batch.
            c = coordinate(pair, problem, true);
            const int rotate = static_cast<int>(pIndex % 3);
            if (rotate == 0) { b = coordinate(pair, problem, false); a = noRefinement(pair, training, problem); }
            else if (rotate == 1) { a = noRefinement(pair, training, problem); b = coordinate(pair, problem, false); }
            else { b = coordinate(pair, problem, false); a = noRefinement(pair, training, problem); }
            d = variableProjection(pair, problem, training, dTrace);
            cCpuByBatch[pair.key] = c.cpuSeconds;
            for (auto* arm : {&a, &b, &c, &d}) {
                batchOut << pair.family << '\t' << pair.key.seed << '\t' << pair.key.generation << '\t' << arm->arm
                         << '\t' << arm->attempts << '\t' << arm->proposals << '\t' << arm->accepted << '\t' << arm->rejected
                         << '\t' << arm->qrSolves << '\t' << arm->qrWorkUnits << '\t' << arm->termRowEvaluations
                         << '\t' << arm->publicScoreRows
                         << '\t' << std::setprecision(17) << arm->scored.loss << '\t' << arm->scored.expression.nodeCount()
                         << '\t' << arm->scored.expression.depth() << '\t' << arm->cpuSeconds << '\t' << arm->elapsedSeconds
                         << '\t' << arm->stop << '\t' << arm->scored.text << '\n';
                byGeneration[pair.key.seed][arm->arm].push_back({pair.key.generation, *arm});
            }
            ++completed;
        }
        // D_cpu is selected by replaying the measured D best-so-far trace at
        // the exact process-CPU amount used by C for the same batch. This
        // avoids spending a full indivisible QR step beyond the shared budget.
        for (const auto& pair : pairs) {
            ArmResult dm = emptyArm("D_cpu", pair.dimensions);
            dm.scored.expression = parseExpression(pair.initialText, pair.dimensions, {}, limits);
            dm.scored.loss = pair.replayMse;
            dm.scored.text = dm.scored.expression.toString();
            dm.stop = "frozen_pair_only_no_trace_within_C_budget";
            const auto cIt = cCpuByBatch.find(pair.key);
            if (cIt != cCpuByBatch.end()) {
                const DTrace* chosen = nullptr;
                for (const auto& trace : dTrace)
                    if (trace.arm == "D" && trace.seed == pair.key.seed &&
                        trace.generation == pair.key.generation && trace.cpuSeconds <= cIt->second)
                        chosen = &trace;
                if (chosen) {
                    dm.attempts = chosen->trial;
                    dm.proposals = chosen->proposals;
                    dm.accepted = chosen->accepted;
                    dm.rejected = chosen->rejected;
                    dm.qrSolves = chosen->qrSolves;
                    dm.qrWorkUnits = chosen->qrWorkUnits;
                    dm.termRowEvaluations = chosen->termRowEvaluations;
                    dm.publicScoreRows = chosen->publicScoreRows;
                    dm.scored.expression = parseExpression(chosen->bestExpression, pair.dimensions, {}, limits);
                    dm.scored.loss = chosen->bestMse;
                    dm.scored.text = chosen->bestExpression;
                    dm.cpuSeconds = chosen->cpuSeconds;
                    dm.elapsedSeconds = chosen->elapsedSeconds;
                    dm.stop = "matched_C_CPU_trace_prefix";
                }
            }
            batchOut << pair.family << '\t' << pair.key.seed << '\t' << pair.key.generation << '\t' << dm.arm
                     << '\t' << dm.attempts << '\t' << dm.proposals << '\t' << dm.accepted << '\t' << dm.rejected
                     << '\t' << dm.qrSolves << '\t' << dm.qrWorkUnits << '\t' << dm.termRowEvaluations
                     << '\t' << dm.publicScoreRows
                     << '\t' << std::setprecision(17) << dm.scored.loss << '\t' << dm.scored.expression.nodeCount()
                     << '\t' << dm.scored.expression.depth() << '\t' << dm.cpuSeconds << '\t' << dm.elapsedSeconds
                     << '\t' << dm.stop << '\t' << dm.scored.text << '\n';
            byGeneration[pair.key.seed][dm.arm].push_back({pair.key.generation, dm});
        }
        for (const auto& trace : dTrace)
            stepOut << trace.seed << '\t' << trace.generation << '\t' << trace.arm
                    << '\t' << trace.trial << '\t' << std::setprecision(17) << trace.cpuSeconds
                    << '\t' << trace.elapsedSeconds << '\t' << trace.status << '\t' << trace.candidateMse
                    << '\t' << trace.bestMse << '\t' << trace.bestExpression << '\t' << trace.proposals
                    << '\t' << trace.accepted << '\t' << trace.rejected << '\t' << trace.qrSolves
                    << '\t' << trace.qrWorkUnits << '\t' << trace.termRowEvaluations << '\t'
                    << trace.publicScoreRows << '\n';
        for (auto& [seed, arms] : byGeneration) {
            const auto family = familyFor(seed);
            const auto train = rows(seed, 128, seed + 0x10000, false);
            const auto interp = rows(seed, 256, seed + 0x20000, false);
            const auto extrap = rows(seed, 256, seed + 0x30000, true);
            for (auto& [armName, candidates] : arms) {
                if (candidates.empty()) continue;
                auto best = candidates.front();
                for (const auto& candidate : candidates)
                    if (better(candidate.second.scored, best.second.scored)) best = candidate;
                finalOut << family << '\t' << seed << '\t' << armName << '\t' << best.first << '\t'
                         << std::setprecision(17) << score(best.second.scored.expression, train) << '\t'
                         << score(best.second.scored.expression, interp) << '\t'
                         << score(best.second.scored.expression, extrap) << '\t'
                         << best.second.scored.expression.nodeCount() << '\t'
                         << best.second.scored.expression.depth() << '\t' << best.second.attempts << '\t'
                         << best.second.cpuSeconds << '\t' << best.second.scored.text << '\n';
            }
        }
        // This reference-only sidecar is generated after all training-selected
        // winners are frozen. It is never read by candidate construction or
        // the training-only selection code above.
        for (auto seed : {2026127101ULL, 2026127102ULL, 2026128101ULL, 2026128102ULL}) {
            const auto p = lawFor(seed);
            std::ostringstream targetText;
            targetText << std::setprecision(17);
            if (familyFor(seed) == "log_radical")
                targetText << p.a << "*log((x0+1.1))+" << p.b << "*sqrt((x1+1.2))+" << p.c;
            else
                targetText << p.a << "*exp((" << p.b << "*x0)*x1)+" << p.c << "*sin(" << p.d << "*x2)";
            referenceOut << familyFor(seed) << '\t' << seed << '\t' << targetText.str() << '\n';
        }
        manifest << "frozen_batches=" << completed << "\n"
                 << "cpu_seconds=" << std::setprecision(17) << static_cast<double>(std::clock() - globalStart) / CLOCKS_PER_SEC << "\n"
                 << "elapsed_seconds=" << std::chrono::duration<double>(Clock::now() - globalWall).count() << "\n"
                 << "cpu_limit_seconds=" << totalCpuLimit << "\n"
                 << "elapsed_limit_seconds=" << totalElapsedLimit << "\n"
                 << "shared_pair_selection_and_validation_cpu_seconds=" << pairPreparationCpu << "\n"
                 << "selected_source_trials=guided ranks 1..8; strict public training score, then nodes, then text\n"
                 << "D_cpu_budget=per_batch measured C process CPU; outcome is latest full-D best-so-far trace snapshot at or below the cap\n";
        if (completed != 80) std::cerr << "WARNING: partial execution; completed " << completed << "/80 batches\n";
        std::cerr << "completed_batches=" << completed << " cpu_s="
                  << static_cast<double>(std::clock() - globalStart) / CLOCKS_PER_SEC
                  << " elapsed_s=" << std::chrono::duration<double>(Clock::now() - globalWall).count() << '\n';
        return completed == 80 ? 0 : 3;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << '\n';
        return 1;
    }
}
