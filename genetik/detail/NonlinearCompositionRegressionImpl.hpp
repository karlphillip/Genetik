#pragma once
// Private implementation of the explicitly invoked nonlinear composition fitter.
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <limits>
#include <memory>
#include <numeric>
#include <optional>
#include <span>
#include <stdexcept>
#include <tuple>
#include <type_traits>
#include <typeinfo>
#include <utility>
#include <vector>
namespace genetik_nonlinear_composition_detail {
enum class CompositionPolicy { original, ranked };
using CompositionStatus = NonlinearCompositionFitReason;
struct CompositionPlan {
    static constexpr std::size_t rows = 128, variables = 3;
    static constexpr std::size_t primitives = 9, primary = 1152, sides = 45;
    static constexpr std::size_t visits = primary * (sides + 1), tangents = 32 + 128;
    static constexpr std::size_t prefix = 8, starts = prefix + 2, attemptsPerStart = 128;
    static constexpr std::size_t attempts = 9 * attemptsPerStart;
    static constexpr std::size_t lastStart = attempts - attemptsPerStart;
    static constexpr std::size_t reconstructionUnitsPerStart = 4'000'000;
    static constexpr std::size_t reconstructionEvaluationsPerStart = 100'000;
    static constexpr std::size_t reconstructionScratch = 65536;
    static constexpr std::size_t lmOperationsPerStart = 100'000'000;
    static constexpr std::size_t lmWorkspacePerStart = 64 * 1024 * 1024;
    [[nodiscard]] static constexpr std::size_t estimatedScreenBytes() noexcept;
};
struct CompositionOptions {
    std::size_t maxScreenVisits = CompositionPlan::visits;
    std::size_t maxFitLossAttempts = CompositionPlan::attempts;
    const ExecutionContext* cancellation = nullptr;
    std::size_t maxEstimatedScreenBytes = 2 * 1024 * 1024;
    std::size_t maxReconstructionUnits =
        CompositionPlan::starts * CompositionPlan::reconstructionUnitsPerStart;
    std::size_t maxReconstructionEvaluations =
        CompositionPlan::starts * CompositionPlan::reconstructionEvaluationsPerStart;
};
enum class StartKind { ordinary, withoutOffset, profiled };
struct StartRecord {
    StartKind kind{};
    std::size_t sourceSlot{}, featurePair{}, affineRank{}, attempts{};
    CoefficientReconstructionScore score{};
    CoefficientReconstructionWork reconstruction{};
};
struct CompositionWork {
    std::size_t visits{}, singularPairs{}, starts{}, fitLossAttempts{};
    std::size_t reconstructionEvaluations{}, reconstructionUnits{};
    std::size_t profileRows{}, profileOperations{}, centeredRows{}, centeredColumns{};
    std::size_t primitivesBuilt{}, columnsBuilt{}, tangentsScored{};
    std::size_t ordinaryLossRows{}, ordinaryLossOperations{}, peakReconstructionEstimate{};
    bool ordinaryLMComplete = true;
    LMWork ordinaryLM{}, profiledLM{};
    std::array<StartRecord, CompositionPlan::starts> trials{};
};
struct CompositionResult {
    CompositionStatus status = CompositionStatus::unsupported;
    CompositionWork work{};
    std::optional<Expression> expression;
    std::optional<std::size_t> winner;
    bool succeeded() const noexcept {
        return status == CompositionStatus::accepted && expression && winner;
    }
};
namespace composition_detail {
using std::size_t;
// Test synchronization only. The observer is an internal template parameter,
// so the production no-op observer is compiled away and no callback surface or
// global mutable hook is present in the supported API.
struct NoopObserver {
    static constexpr bool captureDiagnostics = false;
    void ordinaryReady(size_t) const noexcept {}
    void profiledEvaluation() const noexcept {}
};
struct Declined {
    CompositionStatus status;
};
inline void poll(const CompositionOptions& options) {
    if (options.cancellation && options.cancellation->stopRequested())
        throw Declined{CompositionStatus::cancelled};
}
using K = ExpressionKind;
using Model = Expression;

inline constexpr ExpressionLimits limits{31, 8, 2.0};
inline constexpr size_t n = CompositionPlan::rows;
using Vec = std::array<double, n>;
using Rows = std::vector<RegressionRow>;
inline constexpr double scale = 0.625;
inline void require(bool ok, const char* why) {
    if (!ok)
        throw std::logic_error(why);
}
inline double dot(const Vec& a, const Vec& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.);
}
inline double center(Vec& x) {
    const double m = std::accumulate(x.begin(), x.end(), 0.) / n;
    for (double& z : x)
        z -= m;
    return m;
}
inline Model c(double a) {
    return Model::constant(a, 3, limits);
}
inline Model add(const Model& a, const Model& b) {
    return Model::binary(K::Add, a, b, limits);
}
inline Model mul(const Model& a, const Model& b) {
    return Model::binary(K::Multiply, a, b, limits);
}
inline ExpressionGrammar grammar() {
    ExpressionGrammar g;
    g.operators = {K::Add, K::Subtract, K::Multiply, K::Sin, K::Cos, K::Exp, K::Log, K::Sqrt};
    return g;
}

// Atoms are the three inputs, all squares and all pair products. A term has
// either a sum inside one call, a product of two calls (possibly one raw
// factor), or just a single raw or transformed atom.
enum class Kind { atom, inner, outer };
struct Primitive {
    Model expr;
    Vec values;
};
struct Spec {
    K op;
    double slope;
};
inline constexpr Spec raw{K::Variable, 1};
inline constexpr std::array<Spec, 5> transforms{raw, Spec{K::Sin, scale}, Spec{K::Cos, scale},
                                                Spec{K::Exp, scale}, Spec{K::Exp, -scale}};
struct Form {
    Kind kind;
    size_t i, j;
    Spec a, b;
};
inline double phi(K k, double x) {
    switch (k) {
    case K::Sin:
        return std::sin(x);
    case K::Cos:
        return std::cos(x);
    case K::Exp:
        return std::exp(x);
    case K::Variable:
        return x;
    default:
        throw std::logic_error("transform");
    }
}
inline double prime(K k, double x) {
    switch (k) {
    case K::Sin:
        return std::cos(x);
    case K::Cos:
        return -std::sin(x);
    case K::Exp:
        return std::exp(x);
    case K::Variable:
        return 0.;
    default:
        throw std::logic_error("derivative");
    }
}
using Basis = std::vector<Primitive>;
inline Model build(const Form& f, const Basis& atoms) {
    auto part = [&](Spec s, size_t i) {
        return s.op == K::Variable ? atoms[i].expr
                                   : Model::unary(s.op, mul(c(s.slope), atoms[i].expr), limits);
    };
    if (f.kind == Kind::atom)
        return part(f.a, f.i);
    if (f.kind == Kind::outer)
        return mul(part(f.a, f.i), part(f.b, f.j));
    return Model::unary(f.a.op,
                        add(mul(c(f.a.slope), atoms[f.i].expr), mul(c(f.b.slope), atoms[f.j].expr)),
                        limits);
}
struct Column {
    Form spec;
    Vec value{};
    double mean{}, norm{}, rhs{};
    Column(Form f, const Basis& atoms, const Vec& y) : spec(f) {
        for (size_t r = 0; r < n; r++) {
            double u = f.a.slope * atoms[f.i].values[r], v = f.b.slope * atoms[f.j].values[r];
            if (f.kind == Kind::atom)
                value[r] = phi(f.a.op, u);
            if (f.kind == Kind::inner)
                value[r] = phi(f.a.op, u + v);
            if (f.kind == Kind::outer)
                value[r] = phi(f.a.op, u) * phi(f.b.op, v);
        }
        mean = center(value);
        norm = dot(value, value);
        rhs = dot(value, y);
        // Do not divide by a constant or numerically vanishing dictionary column.
        if (!(norm > 1e-22) || !std::isfinite(norm))
            throw Declined{CompositionStatus::degenerateDesign};
    }
};
struct Library {
    Basis atoms;
    Vec y{};
    double avg{}, ss{};
    std::vector<Column> primary, side;
    template <bool CaptureDiagnostics>
    Library(const Rows& rows, const CompositionOptions& options, CompositionWork& work,
            std::bool_constant<CaptureDiagnostics>) {
        require(rows.size() == n, "row count");
        for (size_t r = 0; r < n; ++r)
            y[r] = rows[r].target;
        avg = center(y);
        ss = dot(y, y);
        atoms.reserve(CompositionPlan::primitives);
        auto push = [&](Model e) {
            poll(options);
            Primitive p{e, {}};
            for (size_t r = 0; r < n; ++r)
                p.values[r] = e.evaluate(rows[r].inputs).value();
            atoms.push_back(p);
            if constexpr (CaptureDiagnostics)
                ++work.primitivesBuilt;
        };
        for (unsigned i = 0; i < CompositionPlan::variables; i++)
            push(Model::variable(i, 3, limits));
        for (unsigned i = 0; i < CompositionPlan::variables; i++)
            for (unsigned j = i; j < CompositionPlan::variables; j++)
                push(mul(atoms[i].expr, atoms[j].expr));
        primary.reserve(CompositionPlan::primary);
        side.reserve(CompositionPlan::sides);
        auto build = [&](std::vector<Column>& dest, Form form) {
            poll(options);
            dest.emplace_back(form, atoms, y);
            if constexpr (CaptureDiagnostics)
                ++work.columnsBuilt;
        };
        for (size_t i = 0; i < atoms.size(); ++i) {
            for (auto a : transforms)
                build(side, Form{Kind::atom, i, i, a, raw});
            for (size_t j = i + 1; j < atoms.size(); ++j)
                for (auto a : transforms) {
                    if (a.op != K::Variable)
                        for (double sign : {-1., 1.})
                            build(primary, Form{Kind::inner, i, j, a, {a.op, sign * scale}});
                    for (auto b : transforms)
                        if (a.op != K::Variable || b.op != K::Variable)
                            build(primary, Form{Kind::outer, i, j, a, b});
                }
        }
        require(primary.size() == CompositionPlan::primary && side.size() == CompositionPlan::sides,
                "library size");
    }
};
struct Start {
    size_t i, j; // j == side.size() denotes a single term
    double weight, second, bias, affine, tangent{};
    size_t rank{};
};
inline bool order(const Start& a, const Start& b) {
    return std::tie(a.affine, a.i, a.j) < std::tie(b.affine, b.i, b.j);
}
inline Model materialize(const Library& l, const Start& s, bool omitIntercept) {
    auto m = mul(c(s.weight), build(l.primary[s.i].spec, l.atoms));
    if (s.j < l.side.size())
        m = add(m, mul(c(s.second), build(l.side[s.j].spec, l.atoms)));
    return omitIntercept ? m : add(m, c(s.bias));
}

// Orthogonally project the centered response on a term, its optional partner
// and their independent slope derivatives. This is an optimistic ranking
// score only. No derivative column is legal in a returned expression.
struct Projection {
    Vec residual;
    std::array<Vec, 5> basis{};
    size_t count{};
    void offer(Vec v) {
        center(v);
        double initial = dot(v, v);
        if (initial <= 1e-22)
            return;
        for (int pass = 0; pass < 2; ++pass)
            for (size_t i = 0; i < count; ++i) {
                const auto t = dot(basis[i], v);
                for (size_t r = 0; r < n; r++)
                    v[r] -= t * basis[i][r];
            }
        double norm = std::sqrt(dot(v, v));
        if (norm <= 1e-9 * std::sqrt(initial))
            return;
        for (auto& x : v)
            x /= norm;
        const double t = dot(residual, v);
        for (size_t r = 0; r < n; r++)
            residual[r] -= t * v[r];
        basis.at(count++) = v;
    }
    void slopes(const Library& l, Form f) {
        Vec da{}, db{};
        for (size_t r = 0; r < n; r++) {
            const double x = l.atoms[f.i].values[r], y = l.atoms[f.j].values[r];
            const double u = f.a.slope * x, v = f.b.slope * y;
            if (f.kind == Kind::inner) {
                const double t = prime(f.a.op, u + v);
                da[r] = t * x;
                db[r] = t * y;
            } else {
                da[r] = x * prime(f.a.op, u) * (f.kind == Kind::atom ? 1 : phi(f.b.op, v));
                if (f.kind == Kind::outer)
                    db[r] = y * prime(f.b.op, v) * phi(f.a.op, u);
            }
        }
        if (f.a.op != K::Variable)
            offer(da);
        if (f.kind != Kind::atom && f.b.op != K::Variable)
            offer(db);
    }
};
inline double tangent(const Library& l, const Start& s) {
    Projection p{l.y};
    p.offer(l.primary[s.i].value);
    if (s.j < l.side.size())
        p.offer(l.side[s.j].value);
    p.slopes(l, l.primary[s.i].spec);
    if (s.j < l.side.size())
        p.slopes(l, l.side[s.j].spec);
    return dot(p.residual, p.residual);
}
struct Pool {
    std::array<std::vector<Start>, 2> group;

    template <bool CaptureDiagnostics>
    Pool(const Library& l, const CompositionOptions& options, CompositionWork& work,
         std::bool_constant<CaptureDiagnostics>) {
        group[0].reserve(33);
        group[1].reserve(129);
        // Keep separate solo and paired slots. An extra column can make the
        // linearized screen look better even when the true model has one term.
        for (size_t i = 0; i < l.primary.size(); ++i) {
            poll(options);
            const auto& a = l.primary[i];
            for (size_t j = 0; j <= l.side.size(); ++j) {
                ++work.visits;
                const bool pair = j < l.side.size();
                double u = a.rhs / a.norm, v = 0, m = 0, gain = 0;
                if (pair) {
                    const auto& b = l.side[j];
                    double ab = dot(a.value, b.value);
                    const double det = a.norm * b.norm - ab * ab;
                    if (!(det > 1e-10 * a.norm * b.norm)) {
                        if constexpr (CaptureDiagnostics)
                            ++work.singularPairs;
                        continue;
                    }
                    u = (a.rhs * b.norm - b.rhs * ab) / det;
                    v = (b.rhs * a.norm - a.rhs * ab) / det;
                    m = v * b.mean;
                    gain = v * b.rhs;
                }
                // Ranking uses unconstrained affine error. Only the numerical
                // starting literals are clipped to the expression envelope.
                auto clip = [](double t) { return std::clamp(t, -1.99, 1.99); };
                const double error = std::max(0., l.ss - u * a.rhs - gain);
                Start s{i, j, clip(u), clip(v), clip(l.avg - u * a.mean - m), error};
                auto& g = group[pair];
                const size_t cap = pair ? 128 : 32;
                if (g.size() == cap && !order(s, g.back()))
                    continue;
                g.insert(std::lower_bound(g.begin(), g.end(), s, order), s);
                if (g.size() > cap)
                    g.pop_back();
            }
        }
        require(work.visits == CompositionPlan::visits && group[0].size() == 32 &&
                    group[1].size() == 128,
                "incomplete screen");
        for (auto& g : group)
            for (size_t k = 0; k < g.size(); ++k) {
                poll(options);
                g[k].rank = k;
                g[k].tangent = tangent(l, g[k]);
                if constexpr (CaptureDiagnostics)
                    ++work.tangentsScored;
            }
    }
    std::vector<Start> choose() const {
        std::vector<Start> result;
        result.reserve(CompositionPlan::prefix);
        for (size_t z = 0; z < 2; z++) {
            auto g = group[z];
            std::sort(g.begin(), g.end(), [](auto& a, auto& b) {
                return std::tie(a.tangent, a.rank) < std::tie(b.tangent, b.rank);
            });
            result.insert(result.end(), g.begin(), g.begin() + (z ? 6 : 2));
        }
        return result;
    }
};

} // namespace composition_detail

// Payload estimate includes two insert buffers, largest ranking copy, chosen
// starts and projection scratch. Scope and exclusions are described in README.
constexpr std::size_t CompositionPlan::estimatedScreenBytes() noexcept {
    using namespace composition_detail;
    return sizeof(Library) + primitives * sizeof(Primitive) + (primary + sides) * sizeof(Column) +
           sizeof(Pool) + (tangents + 2 + 128 + prefix) * sizeof(Start) + sizeof(Projection) +
           2 * sizeof(Vec);
}

namespace composition_detail {
struct ProfiledFit {
    Expression expression;
    LMWork work;
    LMStop stop = LMStop::InvalidStart;
    double bias = 0;
    double lastEvaluatedBias = 0;
    std::size_t profileRows = 0;
    std::size_t profileOperations = 0;
    std::size_t centeredRows = 0;
    std::size_t centeredColumns = 0;
    bool returnedAcceptedBias = false;
};

struct InterceptProfileWork {
    double bias = 0.0;
    std::size_t extraOperations = 0;
    bool interior = false;
};

inline bool profileResidualAndJacobian(LMResidualEvaluation& evaluation, std::size_t parameterCount,
                                       double lowerBound, double upperBound, std::size_t allowance,
                                       InterceptProfileWork& profile) {
    if (!evaluation.valid || evaluation.residuals.empty() ||
        (parameterCount &&
         evaluation.residuals.size() > std::numeric_limits<std::size_t>::max() / parameterCount) ||
        !std::all_of(evaluation.residuals.begin(), evaluation.residuals.end(),
                     [](double value) { return std::isfinite(value); }) ||
        (evaluation.jacobian.size() &&
         evaluation.jacobian.size() != evaluation.residuals.size() * parameterCount))
        return false;
    const auto count = evaluation.residuals.size();
    auto overflow = [&]() {
        evaluation.operationLimitReached = true;
        return false;
    };
    if (count > std::numeric_limits<std::size_t>::max() - 2)
        return overflow();
    const std::size_t meanCost = count + 2; // sum, divide, negate
    if (meanCost > allowance || evaluation.mathematicalOperations > allowance - meanCost)
        return overflow();
    evaluation.mathematicalOperations += meanCost;
    profile.extraOperations = meanCost;
    const double mean =
        std::accumulate(evaluation.residuals.begin(), evaluation.residuals.end(), 0.0) /
        static_cast<double>(count);
    if (!std::isfinite(mean)) {
        evaluation.valid = false;
        return false;
    }
    profile.bias = std::clamp(-mean, lowerBound, upperBound);
    profile.interior = profile.bias > lowerBound && profile.bias < upperBound;
    std::size_t extra = count; // add the fitted bias to every residual
    if (!evaluation.jacobian.empty() && profile.interior) {
        if (count == std::numeric_limits<std::size_t>::max() ||
            count > (std::numeric_limits<std::size_t>::max() - 1) / 2 ||
            parameterCount > (std::numeric_limits<std::size_t>::max() - extra) / (2 * count + 1))
            return overflow();
        extra += parameterCount * (2 * count + 1); // column sums, means, and centering
    }
    if (extra > allowance || evaluation.mathematicalOperations > allowance - extra)
        return overflow();
    evaluation.mathematicalOperations += extra;
    profile.extraOperations += extra;
    for (double& value : evaluation.residuals)
        value += profile.bias;
    if (!std::all_of(evaluation.residuals.begin(), evaluation.residuals.end(),
                     [](double value) { return std::isfinite(value); })) {
        evaluation.valid = false;
        return false;
    }
    if (!evaluation.jacobian.empty() && profile.interior) {
        for (std::size_t column = 0; column < parameterCount; ++column) {
            double meanDerivative = 0.0;
            for (std::size_t row = 0; row < count; ++row)
                meanDerivative += evaluation.jacobian[row * parameterCount + column];
            meanDerivative /= static_cast<double>(count);
            if (!std::isfinite(meanDerivative)) {
                evaluation.valid = false;
                return false;
            }
            for (std::size_t row = 0; row < count; ++row)
                evaluation.jacobian[row * parameterCount + column] -= meanDerivative;
        }
        if (!std::all_of(evaluation.jacobian.begin(), evaluation.jacobian.end(),
                         [](double value) { return std::isfinite(value); })) {
            evaluation.valid = false;
            return false;
        }
    }
    return true;
}

// Fit all ordinary constants while analytically profiling only the outer
// additive intercept. The public strict-FP evaluator and existing checked
// parameter Jacobian remain authoritative. The intercept and its Jacobian
// projection are computed from training rows alone.
template <class Observer>
inline ProfiledFit fitWithProfiledIntercept(const Expression& input,
                                            const std::shared_ptr<const RegressionProblem>& problem,
                                            std::size_t maximumLossAttempts, double lowerBound,
                                            double upperBound, double gradientTolerance,
                                            std::size_t maximumMathematicalOperations,
                                            const ExecutionContext* context, Observer& observer) {
    if (!maximumLossAttempts || !problem || !std::isfinite(lowerBound) ||
        !std::isfinite(upperBound) || lowerBound > upperBound ||
        !std::isfinite(gradientTolerance) || gradientTolerance <= 0 ||
        !maximumMathematicalOperations)
        throw std::invalid_argument("invalid profiled-intercept fit configuration");
    const auto& rows = problem->trainingRows();
    if (rows.empty() || rows.size() != problem->sampleCount())
        throw std::invalid_argument("profiled-intercept fit requires native training rows");
    const auto original = input.nodes();
    std::vector<std::size_t> selected;
    std::vector<double> initial;
    selected.reserve(original.size());
    initial.reserve(original.size());
    for (std::size_t i = 0; i < original.size(); ++i) {
        if (original[i].kind() == ExpressionKind::Constant) {
            const double value = original[i].constantValue();
            if (value < lowerBound || value > upperBound)
                throw std::invalid_argument("profiled-intercept start outside coefficient bounds");
            selected.push_back(i);
            initial.push_back(value);
        }
    }
    if (selected.empty())
        throw std::invalid_argument("profiled-intercept fit requires nonlinear coefficients");

    std::vector<ExpressionNode> parameterNodes;
    parameterNodes.reserve(original.size());
    for (std::size_t node = 0; node < original.size(); ++node) {
        const auto found = std::lower_bound(selected.begin(), selected.end(), node);
        if (found != selected.end() && *found == node)
            parameterNodes.push_back(ExpressionNode::variable(
                input.variableCount() + static_cast<std::size_t>(found - selected.begin())));
        else
            parameterNodes.push_back(original[node]);
    }
    Expression parameterExpression(parameterNodes, input.variableCount() + selected.size(),
                                   input.limits());
    std::vector<LMExpressionObservation> observations;
    observations.reserve(rows.size());
    for (const auto& row : rows) {
        auto bindings = row.inputs;
        bindings.resize(input.variableCount() + selected.size(), 0.0);
        observations.push_back({std::move(bindings), row.target});
    }
    std::vector<std::size_t> parameterBindings(selected.size());
    std::vector<double> lower(selected.size(), lowerBound), upper(selected.size(), upperBound);
    for (std::size_t i = 0; i < selected.size(); ++i)
        parameterBindings[i] = input.variableCount() + i;
    auto ordinary = expressionLeastSquares(parameterExpression, std::move(observations),
                                           parameterBindings, maximumMathematicalOperations);

    double mostRecentBias = 0.0;
    double acceptedBias = 0.0;
    std::vector<double> mostRecentParameters;
    bool hasAcceptedBias = false;
    std::size_t profileRows = 0, profileOperations = 0, centeredRows = 0;
    std::size_t centeredColumns = 0;
    auto evaluateProfile = [&](std::span<const double> theta, bool jac, std::size_t allowance) {
        auto evaluation = ordinary(theta, jac, allowance);
        if (!evaluation.valid)
            return evaluation;
        if (evaluation.residuals.size() != rows.size())
            throw std::logic_error("profiled-intercept residual row mismatch");
        InterceptProfileWork profile;
        const bool profiledOk = profileResidualAndJacobian(
            evaluation, jac ? selected.size() : 0, lowerBound, upperBound, allowance, profile);
        if constexpr (Observer::captureDiagnostics) {
            profileOperations += profile.extraOperations;
            if (profile.extraOperations)
                profileRows += evaluation.residuals.size();
        }
        if (!profiledOk)
            return evaluation;
        if constexpr (Observer::captureDiagnostics)
            if (jac && profile.interior) {
                centeredRows += evaluation.residuals.size();
                centeredColumns += selected.size();
            }
        mostRecentBias = profile.bias;
        mostRecentParameters.assign(theta.begin(), theta.end());
        return evaluation;
    };

    // Publish a cooperative stop to the native solver after the bounded
    // residual callback. Let LM return its counters, including the last call.
    std::atomic<bool> observedStop{false};
    LMResidualFunction profiled = [&](std::span<const double> theta, bool jac,
                                      std::size_t allowance) {
        auto evaluation = evaluateProfile(theta, jac, allowance);
        if constexpr (Observer::captureDiagnostics)
            observer.profiledEvaluation();
        if (context && context->stopRequested())
            observedStop.store(true, std::memory_order_relaxed);
        return evaluation;
    };
    LMConfig config;
    config.maxWorkspaceBytes = CompositionPlan::lmWorkspacePerStart;
    config.maxObjectiveEvaluations = maximumLossAttempts;
    config.maxJacobianEvaluations = maximumLossAttempts;
    config.maxMathematicalOperations = maximumMathematicalOperations;
    config.gradientTolerance = gradientTolerance;
    const auto fit = levenbergMarquardt(
        initial, lower, upper, profiled, config, &observedStop,
        [&](std::span<const double> accepted) {
            if (accepted.size() == mostRecentParameters.size() &&
                std::equal(accepted.begin(), accepted.end(), mostRecentParameters.begin())) {
                acceptedBias = mostRecentBias;
                hasAcceptedBias = true;
            }
        });
    ProfiledFit result{input,           fit.work,       fit.stop,          0.0,
                       mostRecentBias,  profileRows,    profileOperations, centeredRows,
                       centeredColumns, hasAcceptedBias};
    if (observedStop.load(std::memory_order_relaxed) || !hasAcceptedBias)
        return result;
    Expression fitted = input;
    for (std::size_t i = 0; i < selected.size(); ++i)
        fitted = fitted.withConstant(selected[i], fit.parameters[i]);
    result.bias = acceptedBias;
    result.expression = add(fitted, c(acceptedBias));
    return result;
}

// The original ninth fit uses the first exhausted pair among slots 2 through 6.
// Only a refused original policy may spend 128 remaining attempts on profiling.
inline std::optional<size_t> firstExhaustedPair(const CompositionWork& work) {
    for (size_t i = 2; i < 7; ++i)
        if (work.trials[i].attempts == CompositionPlan::attemptsPerStart)
            return i;
    return std::nullopt;
}

inline std::optional<size_t> bestExhausted(const CompositionWork& work) {
    if (work.fitLossAttempts > CompositionPlan::lastStart)
        return std::nullopt;
    std::optional<size_t> best;
    for (size_t i = 0; i < CompositionPlan::prefix; ++i) {
        const auto& t = work.trials[i];
        if (t.attempts != CompositionPlan::attemptsPerStart || !std::isfinite(t.score.relative) ||
            t.score.relative < 0)
            continue;
        if (!best || t.score.relative < work.trials[*best].score.relative)
            best = i;
    }
    return best;
}

inline void validate(const std::shared_ptr<const RegressionProblem>& problem,
                     CompositionPolicy policy, const CompositionOptions& options,
                     const ExpressionGrammar& callerGrammar) {
    using Status = CompositionStatus;
    poll(options);
    if (policy != CompositionPolicy::original && policy != CompositionPolicy::ranked)
        throw Declined{Status::invalidPolicy};
    const auto* p = problem.get();
    if (!p || typeid(*p) != typeid(RegressionProblem) ||
        p->dimensions() != CompositionPlan::variables || p->trainingRows().size() != n ||
        p->objective().loss != RegressionLoss::MeanSquaredError || p->limits().maxNodes < 31 ||
        p->limits().maxDepth < 8 || p->limits().maxAbsConstant < 2 ||
        p->limits().maxArithmeticOperations < 30)
        throw Declined{Status::unsupported};
    try {
        genetik_detail::validateExpressionGrammar(CompositionPlan::variables, p->limits(), callerGrammar);
    } catch (const std::invalid_argument&) {
        throw Declined{Status::invalidGrammar};
    }
    const auto contains = [&](ExpressionKind kind) {
        return std::find(callerGrammar.operators.begin(), callerGrammar.operators.end(), kind) !=
               callerGrammar.operators.end();
    };
    if (!contains(ExpressionKind::Add) || !contains(ExpressionKind::Multiply) ||
        !contains(ExpressionKind::Sin) || !contains(ExpressionKind::Cos) ||
        !contains(ExpressionKind::Exp))
        throw Declined{Status::invalidGrammar};
    if (options.maxScreenVisits < CompositionPlan::visits ||
        options.maxFitLossAttempts < CompositionPlan::attempts ||
        options.maxEstimatedScreenBytes < CompositionPlan::estimatedScreenBytes() ||
        !options.maxReconstructionUnits || !options.maxReconstructionEvaluations)
        throw Declined{Status::budget};
    bool constant = true;
    for (const auto& row : p->trainingRows()) {
        for (auto x : row.inputs)
            if (!std::isfinite(x) || std::abs(x) > 1)
                throw Declined{Status::inputRange};
        if (!std::isfinite(row.target) || std::abs(row.target) > 1e8)
            throw Declined{Status::inputRange};
        constant = constant && row.target == p->trainingRows().front().target;
    }
    if (constant)
        throw Declined{Status::constantResponse};
}

// The result owns its winner. A failed or interrupted run never exposes a provisional fit.
template <class Observer>
inline void run(const std::shared_ptr<const RegressionProblem>& p, CompositionPolicy policy,
                const CompositionOptions& options, const ExpressionGrammar& callerGrammar,
                CompositionResult& out, Observer& observer) {
    using Status = CompositionStatus;
    validate(p, policy, options, callerGrammar);
    auto& w = out.work;
    const auto g = grammar();
    CoefficientReconstructionConfig recon{CoefficientReconstructionPolicy::combined, g};
    recon.cancellation = options.cancellation;
    recon.maxEstimatedScratchBytes = CompositionPlan::reconstructionScratch;
    const Library lib(p->trainingRows(), options, w,
                      std::bool_constant<Observer::captureDiagnostics>{});
    const Pool pool(lib, options, w, std::bool_constant<Observer::captureDiagnostics>{});
    const auto chosen = pool.choose();
    require(chosen.size() == CompositionPlan::prefix, "ordinary starts");
    ConstantFitConfig cfg;
    cfg.lower = -2;
    cfg.upper = 2;
    cfg.initialStep = 0.5;
    cfg.minimumStep = 1e-8;
    cfg.maxSweeps = 1024;
    cfg.maxProposals = 2048;
    cfg.maxLossAttempts = CompositionPlan::attemptsPerStart;
    cfg.levenbergMarquardt.maxWorkspaceBytes = CompositionPlan::lmWorkspacePerStart;
    cfg.levenbergMarquardt.maxMathematicalOperations = CompositionPlan::lmOperationsPerStart;
    cfg.method = ConstantFitMethod::LevenbergMarquardt;
    cfg.levenbergMarquardt.gradientTolerance = 1e-14;
    std::optional<Expression> winner;
    std::optional<size_t> index;
    double best = std::numeric_limits<double>::infinity();

    auto fit = [&](size_t slot, StartKind kind) {
        poll(options);
        require(w.starts < w.trials.size() && w.fitLossAttempts <= CompositionPlan::lastStart,
                "fit allowance");
        if (w.reconstructionUnits >= options.maxReconstructionUnits ||
            w.reconstructionEvaluations >= options.maxReconstructionEvaluations)
            throw Declined{Status::budget};
        recon.maxWorkUnits = std::min(CompositionPlan::reconstructionUnitsPerStart,
                                      options.maxReconstructionUnits - w.reconstructionUnits);
        recon.maxEvaluations =
            std::min(CompositionPlan::reconstructionEvaluationsPerStart,
                     options.maxReconstructionEvaluations - w.reconstructionEvaluations);
        const auto& s = chosen.at(slot);
        auto& t = w.trials[w.starts++];
        t.kind = kind;
        t.sourceSlot = slot;
        t.featurePair = (CompositionPlan::sides + 1) * s.i + s.j;
        t.affineRank = s.rank;
        auto model = materialize(lib, s, kind == StartKind::withoutOffset);
        if (kind == StartKind::profiled) {
            // Profile the clipped original seed, never a later rejected parameter vector.
            const auto f = fitWithProfiledIntercept(
                materialize(lib, s, true), p, CompositionPlan::attemptsPerStart, cfg.lower,
                cfg.upper, cfg.levenbergMarquardt.gradientTolerance,
                cfg.levenbergMarquardt.maxMathematicalOperations, options.cancellation, observer);
            t.attempts = f.work.objectiveEvaluations;
            if constexpr (Observer::captureDiagnostics) {
                w.profiledLM = f.work;
                w.profileRows = f.profileRows;
                w.profileOperations = f.profileOperations;
                w.centeredRows = f.centeredRows;
                w.centeredColumns = f.centeredColumns;
            }
            if (f.returnedAcceptedBias)
                model = f.expression;
        } else {
            TrainingObjective objective(p, CompositionPlan::attemptsPerStart);
            objective.setExecutionContext(options.cancellation);
            if constexpr (Observer::captureDiagnostics)
                observer.ordinaryReady(slot);
            auto charge = [&] {
                t.attempts = objective.work().lossAttempts;
                if constexpr (Observer::captureDiagnostics) {
                    w.ordinaryLossRows += objective.work().rowAttempts;
                    w.ordinaryLossOperations += objective.supplementalWork().mathematicalOperations;
                }
            };
            try {
                auto fitted = fitConstants(model, objective, cfg);
                charge();
                require(t.attempts == fitted.lossAttempts, "LM accounting");
                if constexpr (Observer::captureDiagnostics)
                    mergeLMWork(w.ordinaryLM, fitted.optimizerWork);
                model = std::move(fitted.expression);
            } catch (const EvaluationCancelled&) {
                charge();
                w.fitLossAttempts += t.attempts;
                if constexpr (Observer::captureDiagnostics)
                    w.ordinaryLMComplete = false;
                throw Declined{Status::cancelled};
            }
        }
        w.fitLossAttempts += t.attempts;
        require(t.attempts <= CompositionPlan::attemptsPerStart, "LM cap");
        poll(options);
        const auto rec = reconstructCoefficients(*p, model, recon);
        if constexpr (Observer::captureDiagnostics) {
            t.reconstruction = rec.work;
            w.peakReconstructionEstimate =
                std::max(w.peakReconstructionEstimate, rec.work.estimatedScratchBytes);
        }
        w.reconstructionEvaluations += rec.work.evaluations();
        w.reconstructionUnits += rec.work.units.total();
        using Reason = CoefficientReconstructionReason;
        if (rec.reason == Reason::cancelled)
            throw Declined{Status::cancelled};
        if (rec.reason == Reason::budget)
            throw Declined{Status::budget};
        if ((!rec.improved() && rec.reason != Reason::unchanged) || !rec.selected ||
            !rec.baseline || !std::isfinite(rec.selected->l2) ||
            rec.selected->verdict == CoefficientReconstructionVerdict::invalid)
            throw Declined{Status::invalidCandidate};
        t.score = *rec.selected;
        if (t.score.verdict == CoefficientReconstructionVerdict::admitted && t.score.l2 < best) {
            winner = rec.improved() ? *rec.replacementExpression() : model;
            index = w.starts - 1;
            best = t.score.l2;
        }
    };
    for (size_t k = 0; k < CompositionPlan::prefix; ++k)
        fit(k, StartKind::ordinary);
    if (!winner)
        if (auto slot = firstExhaustedPair(w))
            fit(*slot, StartKind::withoutOffset);
    if (!winner && policy == CompositionPolicy::ranked)
        if (auto slot = bestExhausted(w))
            fit(*slot, StartKind::profiled);
    poll(options);
    out.winner = index;
    out.expression = std::move(winner);
    out.status = out.expression ? Status::accepted : Status::residualRejected;
}
template <class Observer>
[[nodiscard]] inline CompositionResult
invokeWithObserver(const std::shared_ptr<const RegressionProblem>& training,
                   CompositionPolicy policy, const CompositionOptions& options,
                   const ExpressionGrammar& callerGrammar, Observer& observer) {
    CompositionResult result;
    try {
        run(training, policy, options, callerGrammar, result, observer);
    } catch (const composition_detail::Declined& refusal) {
        result.status = refusal.status;
    }
    return result;
}
[[nodiscard]] inline CompositionResult
invoke(const std::shared_ptr<const RegressionProblem>& training, CompositionPolicy policy,
       const CompositionOptions& options, const ExpressionGrammar& callerGrammar) {
    NoopObserver observer;
    return invokeWithObserver(training, policy, options, callerGrammar, observer);
}
} // namespace composition_detail

} // namespace genetik_nonlinear_composition_detail
