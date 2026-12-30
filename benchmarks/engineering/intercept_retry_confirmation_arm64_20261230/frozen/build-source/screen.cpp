// Training-only structural composition screen. No target, family, or assessment input.
#include "rescue.hpp"
#include <CoefficientReconstruction.hpp>
#include <NonlinearPairRegression.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <memory>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <sys/resource.h>
#include <vector>

namespace screen {
using K = ExpressionKind;
using Model = Expression;
using Data = std::shared_ptr<const RegressionProblem>;
constexpr ExpressionLimits limits{31, 8, 2.0};
constexpr size_t n = 128;
using Vec = std::array<double, n>;
using Rows = std::vector<RegressionRow>;
constexpr double scale = 0.625;
void require(bool ok, const char* why) {
    if (!ok)
        throw std::runtime_error(why);
}
double seconds() {
    return double(std::clock()) / CLOCKS_PER_SEC;
}
double dot(const Vec& a, const Vec& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.);
}
double center(Vec& x) {
    const double m = std::accumulate(x.begin(), x.end(), 0.) / n;
    for (double& z : x)
        z -= m;
    return m;
}
Model c(double a) {
    return Model::constant(a, 3, limits);
}
Model add(const Model& a, const Model& b) {
    return Model::binary(K::Add, a, b, limits);
}
Model mul(const Model& a, const Model& b) {
    return Model::binary(K::Multiply, a, b, limits);
}
ExpressionGrammar grammar() {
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
constexpr Spec raw{K::Variable, 1};
constexpr std::array<Spec, 5> transforms{raw, Spec{K::Sin, scale}, Spec{K::Cos, scale},
                                         Spec{K::Exp, scale}, Spec{K::Exp, -scale}};
struct Form {
    Kind kind;
    size_t i, j;
    Spec a, b;
};
double phi(K k, double x) {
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
double prime(K k, double x) {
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
Model build(const Form& f, const Basis& atoms) {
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
        require(norm > 0 && std::isfinite(norm), "invalid column");
    }
};
struct Library {
    Basis atoms;
    Vec y{};
    double avg{}, ss{};
    std::vector<Column> primary, side;
    explicit Library(const Rows& rows) {
        require(rows.size() == n, "row count");
        for (size_t r = 0; r < n; ++r)
            y[r] = rows[r].target;
        avg = center(y);
        ss = dot(y, y);
        auto push = [&](Model e) {
            Primitive p{e, {}};
            for (size_t r = 0; r < n; ++r)
                p.values[r] = e.evaluate(rows[r].inputs).value();
            atoms.push_back(p);
        };
        for (unsigned i = 0; i < 3; i++)
            push(Model::variable(i, 3, limits));
        for (unsigned i = 0; i < 3; i++)
            for (unsigned j = i; j < 3; j++)
                push(mul(atoms[i].expr, atoms[j].expr));
        primary.reserve(1152);
        side.reserve(45);
        for (size_t i = 0; i < atoms.size(); ++i) {
            for (auto a : transforms)
                side.emplace_back(Form{Kind::atom, i, i, a, raw}, atoms, y);
            for (size_t j = i + 1; j < atoms.size(); ++j)
                for (auto a : transforms) {
                    if (a.op != K::Variable)
                        for (double sign : {-1., 1.})
                            primary.emplace_back(Form{Kind::inner, i, j, a, {a.op, sign * scale}},
                                                 atoms, y);
                    for (auto b : transforms)
                        if (a.op != K::Variable || b.op != K::Variable)
                            primary.emplace_back(Form{Kind::outer, i, j, a, b}, atoms, y);
                }
        }
        require(primary.size() == 1152 && side.size() == 45, "library size");
    }
};
struct Start {
    size_t i, j; // j == side.size() denotes a single term
    double weight, second, bias, affine, tangent{};
    size_t rank{};
};
bool order(const Start& a, const Start& b) {
    return std::tie(a.affine, a.i, a.j) < std::tie(b.affine, b.i, b.j);
}
Model materialize(const Library& l, const Start& s, bool omitIntercept) {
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
double tangent(const Library& l, const Start& s) {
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
    size_t visited{}, singular{};
    explicit Pool(const Library& l) {
        // Keep separate solo and paired slots. An extra column can make the
        // linearized screen look better even when the true model has one term.
        for (size_t i = 0; i < l.primary.size(); ++i) {
            const auto& a = l.primary[i];
            for (size_t j = 0; j <= l.side.size(); ++j) {
                ++visited;
                const bool pair = j < l.side.size();
                double u = a.rhs / a.norm, v = 0, m = 0, gain = 0;
                if (pair) {
                    const auto& b = l.side[j];
                    double ab = dot(a.value, b.value);
                    const double det = a.norm * b.norm - ab * ab;
                    if (!(det > 1e-10 * a.norm * b.norm)) {
                        ++singular;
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
        require(visited == 52992 && group[0].size() == 32 && group[1].size() == 128,
                "incomplete screen");
        for (auto& g : group)
            for (size_t k = 0; k < g.size(); ++k) {
                g[k].rank = k;
                g[k].tangent = tangent(l, g[k]);
            }
    }
    std::vector<Start> choose() const {
        std::vector<Start> result;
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

// Every policy completes the same eight ordinary starts. Indices 2 to 6
// match the five eligible pairs of the earlier experiment.
struct History {
    std::array<size_t, 8> attempts{};
    size_t spent() const {
        return std::accumulate(attempts.begin(), attempts.end(), size_t(0));
    }
};
struct Retry {
    size_t source = 8;
    size_t allowance = 0;
};
size_t ceiling(char arm) {
    require(arm == 'T' || arm == 'J' || arm == 'N' || arm == 'R' || arm == 'P', "unknown schedule");
    return (arm == 'N' || arm == 'R' || arm == 'P') ? 1152 : 1024;
}
Retry retry(const History& history, char arm, bool admitted, uint64_t draw) {
    const auto limit = ceiling(arm);
    require(draw < 60, "draw");
    for (auto count : history.attempts)
        require(count >= 1 && count <= 128, "prefix counts");
    if (admitted || arm == 'T' || history.spent() == limit)
        return {};
    std::array<size_t, 5> capped{};
    size_t eligible = 0;
    for (size_t k = 2; k < 7; ++k)
        if (history.attempts[k] == 128)
            capped[eligible++] = k;
    if (!eligible)
        return {};
    // 60 is divisible by every possible nonempty eligible count.
    size_t source = capped[arm == 'R' ? draw % eligible : 0];
    return {source, std::min<size_t>(128, limit - history.spent())};
}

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

bool profileResidualAndJacobian(LMResidualEvaluation& evaluation,
                                std::size_t parameterCount,
                                double lowerBound, double upperBound,
                                std::size_t allowance,
                                InterceptProfileWork& profile) {
    if (!evaluation.valid || evaluation.residuals.empty() ||
        (parameterCount && evaluation.residuals.size() >
                               std::numeric_limits<std::size_t>::max() / parameterCount) ||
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
    const double mean = std::accumulate(evaluation.residuals.begin(),
                                        evaluation.residuals.end(), 0.0) /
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
            parameterCount > (std::numeric_limits<std::size_t>::max() - extra) /
                                 (2 * count + 1))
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
ProfiledFit fitWithProfiledIntercept(const Expression& input,
                                     const std::shared_ptr<const RegressionProblem>& problem,
                                     std::size_t maximumLossAttempts,
                                     double lowerBound, double upperBound,
                                     double gradientTolerance,
                                     std::size_t maximumMathematicalOperations = 100000000,
                                     const std::atomic<bool>* cancelled = nullptr) {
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
    LMResidualFunction profiled = [&](std::span<const double> theta, bool jac,
                                      std::size_t allowance) {
        auto evaluation = ordinary(theta, jac, allowance);
        if (!evaluation.valid)
            return evaluation;
        if (evaluation.residuals.size() != rows.size())
            throw std::logic_error("profiled-intercept residual row mismatch");
        InterceptProfileWork profile;
        const bool profiledOk = profileResidualAndJacobian(
            evaluation, jac ? selected.size() : 0, lowerBound, upperBound, allowance, profile);
        profileOperations += profile.extraOperations;
        if (profile.extraOperations)
            profileRows += evaluation.residuals.size();
        if (!profiledOk)
            return evaluation;
        if (jac && profile.interior) {
            centeredRows += evaluation.residuals.size();
            centeredColumns += selected.size();
        }
        mostRecentBias = profile.bias;
        mostRecentParameters.assign(theta.begin(), theta.end());
        return evaluation;
    };

    LMConfig config;
    config.maxObjectiveEvaluations = maximumLossAttempts;
    config.maxJacobianEvaluations = maximumLossAttempts;
    config.maxMathematicalOperations = maximumMathematicalOperations;
    config.gradientTolerance = gradientTolerance;
    const auto fit = levenbergMarquardt(
        initial, lower, upper, profiled, config, cancelled,
        [&](std::span<const double> accepted) {
            if (accepted.size() == mostRecentParameters.size() &&
                std::equal(accepted.begin(), accepted.end(), mostRecentParameters.begin())) {
                acceptedBias = mostRecentBias;
                hasAcceptedBias = true;
            }
        });
    ProfiledFit result{input, fit.work, fit.stop, 0.0, mostRecentBias, profileRows,
                       profileOperations, centeredRows, centeredColumns, hasAcceptedBias};
    if (!hasAcceptedBias)
        return result;
    Expression fitted = input;
    for (std::size_t i = 0; i < selected.size(); ++i)
        fitted = fitted.withConstant(selected[i], fit.parameters[i]);
    result.bias = acceptedBias;
    result.expression = add(fitted, c(acceptedBias));
    return result;
}

void profileContracts() {
    auto raw = [](std::span<const double> theta, std::span<const double> xs,
                  double offset, bool jacobian) {
        LMResidualEvaluation result;
        result.valid = true;
        result.residuals.reserve(xs.size());
        if (jacobian)
            result.jacobian.reserve(xs.size() * theta.size());
        for (double x : xs) {
            const double sine = std::sin(x);
            const double y = 0.7 * sine - 0.2 * x + offset;
            const double g = theta[0] * sine + theta[1] * x;
            result.residuals.push_back(g - y);
            if (jacobian) {
                result.jacobian.push_back(sine);
                result.jacobian.push_back(x);
            }
        }
        return result;
    };
    const std::array<double, 7> xs{-0.83, -0.41, -0.09, 0.17, 0.49, 0.72, 0.88};
    const std::array<double, 2> theta{0.7, -0.2};
    auto apply = [](LMResidualEvaluation& result, std::size_t p, std::size_t allowance) {
        InterceptProfileWork work;
        const bool ok = profileResidualAndJacobian(result, p, -2.0, 2.0, allowance, work);
        return std::pair<bool, InterceptProfileWork>{ok, work};
    };

    auto interior = raw(theta, xs, 0.375, true);
    auto [interiorOk, interiorWork] = apply(interior, 2, 100000);
    require(interiorOk && interiorWork.interior && std::abs(interiorWork.bias - 0.375) < 1e-14,
            "interior intercept closed form");
    require(interiorWork.extraOperations == 46,
            "interior projection arithmetic is fully charged");
    for (std::size_t column = 0; column < 2; ++column) {
        for (std::size_t row = 0; row < xs.size(); ++row) {
            const double h = 1e-6;
            auto plus = theta;
            auto minus = theta;
            plus[column] += h;
            minus[column] -= h;
            auto rp = raw(plus, xs, 0.375, false);
            auto rm = raw(minus, xs, 0.375, false);
            require(apply(rp, 0, 100000).first && apply(rm, 0, 100000).first,
                    "finite difference profile evaluations");
            const double fd = (rp.residuals[row] - rm.residuals[row]) / (2 * h);
            const double analytic = interior.jacobian[row * 2 + column];
            require(std::abs(fd - analytic) < 2e-8, "profiled Jacobian finite difference");
        }
    }
    auto zero = raw(theta, xs, 0.0, true);
    auto [zeroOk, zeroWork] = apply(zero, 2, 100000);
    require(zeroOk && zeroWork.interior && zeroWork.bias == 0.0,
            "zero intercept closed form");

    for (double offset : {2.0, 3.25, -2.0, -3.25}) {
        auto clipped = raw(theta, xs, offset, true);
        const auto uncentered = clipped.jacobian;
        auto [ok, work] = apply(clipped, 2, 100000);
        const double expected = std::clamp(offset, -2.0, 2.0);
        require(ok && !work.interior && work.bias == expected,
                "clipped intercept and exact-bound convention");
        require(work.extraOperations == 16,
                "clipped projection skips centering and charges bias arithmetic");
        require(clipped.jacobian == uncentered, "clipped Jacobian must remain uncentered");
    }
    const std::array<double, 5> degenerateX{0.25, 0.25, 0.25, 0.25, 0.25};
    auto degenerate = raw(theta, degenerateX, 0.25, true);
    auto [degenerateOk, degenerateWork] = apply(degenerate, 2, 100000);
    require(degenerateOk && degenerateWork.interior &&
                std::all_of(degenerate.jacobian.begin(), degenerate.jacobian.end(),
                            [](double value) { return std::abs(value) < 1e-14; }),
            "degenerate centered columns");
    auto nonfinite = raw(theta, xs, 0.25, true);
    nonfinite.residuals[2] = std::numeric_limits<double>::infinity();
    require(!apply(nonfinite, 2, 100000).first, "nonfinite profile refusal");
    auto exhausted = raw(theta, std::span<const double>(xs.data(), 3), 0.25, false);
    exhausted.mathematicalOperations = 10;
    auto [exhaustedOk, exhaustedWork] = apply(exhausted, 0, 15);
    require(!exhaustedOk && exhausted.operationLimitReached &&
                exhausted.mathematicalOperations == 15 && exhaustedWork.extraOperations == 5,
            "profile accounting exhaustion");

    const auto variable = Model::variable(0, 3, limits);
    const auto g = mul(c(0.5), Model::unary(K::Sin, mul(c(0.75), variable), limits));
    Rows fittingRows;
    for (double x : {-0.8, -0.3, 0.1, 0.5, 0.9}) {
        const std::array<double, 3> point{x, 0.0, 0.0};
        const auto value = g.evaluate(point);
        require(value.valid(), "contract fixture primal");
        fittingRows.push_back({{x, 0.0, 0.0}, value.value() + 0.375});
    }
    const auto problem = RegressionProblem::create(fittingRows, limits);
    std::atomic<bool> cancelled{true};
    const auto cancelledFit = fitWithProfiledIntercept(g, problem, 1, -2, 2, 1e-14,
                                                       100000000, &cancelled);
    require(cancelledFit.work.objectiveEvaluations == 0 && !cancelledFit.returnedAcceptedBias &&
                cancelledFit.stop == LMStop::Cancelled,
            "cancellation before work");
    const auto budgetFit = fitWithProfiledIntercept(g, problem, 1, -2, 2, 1e-14);
    require(budgetFit.work.objectiveEvaluations <= 1 && budgetFit.expression.nodeCount() <= 31 &&
                budgetFit.expression.depth() <= 8 &&
                budgetFit.expression.sameRepresentation(parseExpression(
                    budgetFit.expression.toString(), 3, {}, limits)),
            "fitting budget and expression limits");
    if (budgetFit.returnedAcceptedBias) {
        auto nodes = budgetFit.expression.nodes();
        require(nodes.size() >= 2 && nodes.back().kind() == K::Add &&
                    nodes[nodes.size() - 2].kind() == K::Constant,
                "fitted root intercept form");
        nodes.erase(nodes.end() - 2, nodes.end());
        const Expression fittedG(nodes, 3, limits);
        double meanResidual = 0.0;
        for (const auto& row : fittingRows) {
            const auto value = fittedG.evaluate(row.inputs);
            require(value.valid(), "fitted model remains in domain");
            meanResidual += row.target - value.value();
        }
        const double expected = std::clamp(meanResidual / fittingRows.size(), -2.0, 2.0);
        require(std::abs(expected - budgetFit.bias) < 1e-12,
                "returned intercept belongs to accepted LM point");
    }
    const auto arithmeticLimited = fitWithProfiledIntercept(g, problem, 1, -2, 2, 1e-14, 10);
    require(arithmeticLimited.stop == LMStop::EvaluationLimit &&
                arithmeticLimited.work.objectiveEvaluations == 1 &&
                arithmeticLimited.work.mathematicalOperations <= 10 &&
                !arithmeticLimited.returnedAcceptedBias,
            "existing mathematical operation limit is preserved");

    std::size_t callbackCalls = 0;
    double latestBias = 0.0, acceptedBias = 0.0;
    std::vector<double> latestTheta;
    bool hasAccepted = false;
    LMResidualFunction rejectedLastStep = [&](std::span<const double> parameters, bool jac,
                                               std::size_t allowance) {
        LMResidualEvaluation evaluation;
        evaluation.valid = true;
        ++callbackCalls;
        if (jac) {
            evaluation.residuals = {1.0, -0.5};
            evaluation.jacobian = {1.0, 0.0};
        } else {
            // Deliberately make a trial worse after its profiled bias changes.
            evaluation.residuals = {100.0, 100.0};
        }
        InterceptProfileWork work;
        if (!profileResidualAndJacobian(evaluation, jac ? 1 : 0, -2.0, 2.0,
                                        allowance, work))
            return evaluation;
        latestBias = work.bias;
        latestTheta.assign(parameters.begin(), parameters.end());
        return evaluation;
    };
    LMConfig shortConfig;
    shortConfig.maxObjectiveEvaluations = 2;
    shortConfig.maxJacobianEvaluations = 2;
    const std::array<double, 1> shortStart{0.5}, shortLower{-2.0}, shortUpper{2.0};
    const auto rejected = levenbergMarquardt(
        shortStart, shortLower, shortUpper, rejectedLastStep, shortConfig, nullptr,
        [&](std::span<const double> point) {
            if (point.size() == latestTheta.size() &&
                std::equal(point.begin(), point.end(), latestTheta.begin())) {
                acceptedBias = latestBias;
                hasAccepted = true;
            }
        });
    require(hasAccepted && rejected.work.objectiveEvaluations == 2 &&
                rejected.work.rejectedSteps > 0 && acceptedBias == -0.25 &&
                latestBias == -2.0 && acceptedBias != latestBias,
            "rejected last trial must not leak its profiled intercept");
    std::cout << "profiled intercept contracts passed\n";
}

void policyTest() {
    History h;
    h.attempts = {128, 128, 127, 127, 127, 127, 127, 128};
    for (char arm : std::string("TJNR"))
        require(!retry(h, arm, false, 0).allowance, "solos and last pair are ineligible");
    for (unsigned mask = 1; mask < 32; ++mask) {
        for (size_t k = 0; k < 5; ++k)
            h.attempts[k + 2] = (mask & (1u << k)) ? 128 : 127;
        std::array<size_t, 8> counts{};
        for (uint64_t j = 0; j < 60; ++j) {
            for (char arm : std::string("TJNR"))
                require(!retry(h, arm, true, j).allowance, "protect every admission");
            require(!retry(h, 'T', false, j).allowance, "ordinary cap");
            auto n = retry(h, 'N', false, j);
            auto first = std::find(h.attempts.begin() + 2, h.attempts.begin() + 7, 128);
            require(n.allowance == 128 && n.source == size_t(first - h.attempts.begin()),
                    "first capped");
            auto r = retry(h, 'R', false, j);
            require(r.allowance == 128 && r.source >= 2 && r.source < 7 &&
                        h.attempts[r.source] == 128,
                    "draw");
            ++counts.at(r.source);
        }
        size_t eligible = std::count(h.attempts.begin() + 2, h.attempts.begin() + 7, 128);
        for (size_t k = 2; k < 7; ++k)
            require(counts[k] == (h.attempts[k] == 128 ? 60 / eligible : 0), "random balance");
    }
    for (size_t slack = 0; slack <= 129; ++slack) {
        h.attempts.fill(128);
        h.attempts[0] -= slack / 2;
        h.attempts[1] -= slack - slack / 2;
        require(retry(h, 'J', false, 0).allowance == std::min<size_t>(128, slack),
                "adaptive budget");
        require(retry(h, 'N', false, 0).allowance == 128 &&
                    retry(h, 'R', false, 0).allowance == 128,
                "full budget");
    }
    std::cout << "protected-prefix contracts passed\n";
}

const char* lmStopName(LMStop stop) {
    switch (stop) {
    case LMStop::GradientTolerance: return "gradient_tolerance";
    case LMStop::StepTolerance: return "step_tolerance";
    case LMStop::LossTolerance: return "loss_tolerance";
    case LMStop::IterationLimit: return "iteration_limit";
    case LMStop::EvaluationLimit: return "evaluation_limit";
    case LMStop::DerivativeLimit: return "derivative_limit";
    case LMStop::WorkspaceLimit: return "workspace_limit";
    case LMStop::SingularSystem: return "singular_system";
    case LMStop::InvalidStart: return "invalid_start";
    case LMStop::DampingLimit: return "damping_limit";
    case LMStop::Cancelled: return "cancelled";
    }
    return "unknown";
}

Rows readRows() {
    Rows rows;
    double x, y, z, t;
    for (size_t r = 0; r < n; r++) {
        require(bool(std::cin >> x >> y >> z >> t) && std::isfinite(t) && std::abs(x) <= 1 &&
                    std::abs(y) <= 1 && std::abs(z) <= 1,
                "input");
        rows.push_back({{x, y, z}, t});
    }
    std::string extra;
    require(!(std::cin >> extra), "extra data");
    return rows;
}
void checkColumns(const Library& lib, const Rows& rows) {
    for (auto group : {&lib.primary, &lib.side})
        for (auto& t : *group) {
            auto e = build(t.spec, lib.atoms);
            for (size_t r = 0; r < n; ++r)
                require(std::abs(e.evaluate(rows[r].inputs).value() - t.mean - t.value[r]) < 1e-13,
                        "column disagreement");
            std::cout << (group == &lib.primary ? "main" : "side") << '\t' << e.toString() << '\n';
        }
}
void fit(char arm, uint64_t seed) {
    auto rows = readRows();
    const auto p = RegressionProblem::create(rows, limits);
    const auto g = grammar();
    CoefficientReconstructionConfig recon{CoefficientReconstructionPolicy::combined, g};
    const auto start = seconds();
    if (arm == 'B') {
        auto b = fitNonlinearPair(p, g);
        std::string before = ".", result = ".";
        if (b.succeeded()) {
            before = b.expression->toString();
            auto r = reconstructCoefficients(*p, *b.expression, recon);
            require(r.improved() || r.reason == CoefficientReconstructionReason::unchanged,
                    "baseline reconstruction");
            result = (r.improved() ? r.replacementExpression() : &*b.expression)->toString();
        }
        std::cout << "base\t" << nonlinearPairFitReasonName(b.reason) << '\t' << b.work.pairVisits
                  << '\t' << b.work.starts << '\t' << b.work.fitLossAttempts << '\t' << before
                  << '\t' << result << '\t' << seconds() - start << '\n';
        return;
    }
    Library lib(rows);
    if (arm == 'L') {
        checkColumns(lib, rows);
        return;
    }
    const bool hybrid = arm == 'S' || arm == 'U';
    const char prefix = hybrid ? 'N' : arm;
    const size_t limit = ceiling(prefix);
    require(seed < (hybrid ? 840u : 60u), "control draw");
    std::array<rescue::Start, 8> ordinary{};
    size_t executed = 0;
    Pool pool(lib);
    const auto chosen = pool.choose();
    require(chosen.size() == 8, "ordinary starts");
    History history;
    const auto screened = seconds();
    for (auto& group : pool.group) {
        std::cout << "pool";
        for (auto& s : group)
            std::cout << '\t' << 46 * s.i + s.j;
        std::cout << '\n';
    }
    ConstantFitConfig cfg;
    cfg.lower = -2;
    cfg.upper = 2;
    cfg.initialStep = 0.5;
    cfg.minimumStep = 1e-8;
    cfg.maxSweeps = 1024;
    cfg.maxProposals = 2048;
    cfg.maxLossAttempts = 128;
    cfg.method = ConstantFitMethod::LevenbergMarquardt;
    cfg.levenbergMarquardt.gradientTolerance = 1e-14;
    std::string winner = ".";
    double best = std::numeric_limits<double>::infinity();
    std::string prefixWinner = ".";
    double prefixBest = std::numeric_limits<double>::infinity();
    int prefixIndex = -1;
    size_t index = 0, attempts = 0;
    for (size_t k = 0; k < (hybrid ? 10u : 9u); ++k) {
        size_t source = k;
        if (k == 8) {
            require(attempts == history.spent(), "prefix accounting");
            const auto ninth = retry(history, prefix, winner != ".", seed % 60);
            if (!ninth.allowance)
                continue;
            source = ninth.source;
            cfg.maxLossAttempts = ninth.allowance;
        }
        if (k == 9) {
            const auto mode = arm == 'S' ? rescue::Mode::ranked : rescue::Mode::uniform;
            const auto pick = rescue::choose(ordinary, attempts, winner != ".", mode,
                                             static_cast<unsigned>(seed));
            std::cout << "route\t" << executed << '\t' << attempts << '\t'
                      << (pick ? int(*pick) : -1) << '\n';
            if (!pick)
                break;
            source = *pick;
            cfg.maxLossAttempts = 128;
        }
        require(attempts + cfg.maxLossAttempts <= limit, "before fit");
        // Start from the identical clipped affine seed. Policy P analytically
        // profiles only the root additive intercept for ordinary starts.
        const auto& s = chosen.at(source);
        auto trial = materialize(lib, s, k == 8);
        Expression fittedExpression = trial;
        std::size_t fitAttempts = 0;
        std::string fitStop;
        std::optional<ProfiledFit> profiledFit;
        if (k == 9 || (arm == 'P' && k < 8)) {
            profiledFit = fitWithProfiledIntercept(materialize(lib, s, true), p,
                                                   cfg.maxLossAttempts, cfg.lower, cfg.upper,
                                                   cfg.levenbergMarquardt.gradientTolerance,
                                                   cfg.levenbergMarquardt.maxMathematicalOperations);
            fittedExpression = profiledFit->expression;
            fitAttempts = profiledFit->work.objectiveEvaluations;
            fitStop = lmStopName(profiledFit->stop);
            if (!profiledFit->returnedAcceptedBias)
                fittedExpression = trial; // preserve the ordinary unclobbered seed on refusal
        } else {
            TrainingObjective obj(p, cfg.maxLossAttempts);
            const auto f = fitConstants(trial, obj, cfg);
            fittedExpression = f.expression;
            fitAttempts = obj.work().lossAttempts;
            fitStop = constantFitStopName(f.stop);
            require(obj.work().lossAttempts <= cfg.maxLossAttempts &&
                        f.lossAttempts == obj.work().lossAttempts,
                    "LM budget");
        }
        attempts += fitAttempts;
        require(fitAttempts <= cfg.maxLossAttempts, "LM budget");
        auto rec = reconstructCoefficients(*p, fittedExpression, recon);
        require(rec.improved() || rec.reason == CoefficientReconstructionReason::unchanged,
                "reconstruction");
        const auto& e = rec.improved() ? *rec.replacementExpression() : fittedExpression;
        require(rec.selected && rec.baseline && std::isfinite(rec.selected->l2), "score");
        if (k < 8) {
            history.attempts[k] = fitAttempts;
            ordinary[k] = {fitAttempts, rec.selected->relative};
        }
        const auto printed = e.toString();
        require(e.sameRepresentation(parseExpression(printed, 3, {}, limits)), "roundtrip");
        if (rec.selected->verdict == CoefficientReconstructionVerdict::admitted &&
            rec.selected->l2 < best) {
            winner = printed;
            best = rec.selected->l2;
            index = executed;
        }
        if (k < 8 && rec.selected->verdict == CoefficientReconstructionVerdict::admitted &&
            rec.selected->l2 < prefixBest) {
            prefixWinner = printed;
            prefixBest = rec.selected->l2;
            prefixIndex = static_cast<int>(k);
        }
        std::cout << "trial\t" << (46 * s.i + s.j) << '\t' << s.rank << '\t' << s.affine << '\t'
                  << s.tangent << '\t' << fitAttempts << '\t' << rec.baseline->relative
                  << '\t' << rec.selected->relative << '\t' << rec.selected->l2 << '\t'
                  << rec.work.evaluations() << '\t' << trial.toString() << '\t'
                  << fittedExpression.toString() << '\t' << printed << '\t'
                  << cfg.maxLossAttempts << '\t' << fitStop << '\n';
        if (profiledFit) {
            std::cout << "pwork\t" << executed << '\t' << profiledFit->work.objectiveEvaluations
                      << '\t' << profiledFit->work.jacobianEvaluations << '\t'
                      << profiledFit->work.forwardEvaluations << '\t'
                      << profiledFit->work.derivativeEvaluations << '\t'
                      << profiledFit->work.rowsProcessed << '\t'
                      << profiledFit->work.mathematicalOperations << '\t'
                      << profiledFit->work.linearAlgebraOperations << '\t'
                      << profiledFit->work.peakWorkspaceBytes << '\t'
                      << profiledFit->profileRows << '\t'
                      << profiledFit->profileOperations << '\t'
                      << profiledFit->centeredRows << '\t'
                      << profiledFit->centeredColumns << '\t'
                      << profiledFit->bias << '\t'
                      << profiledFit->lastEvaluatedBias << '\t'
                      << profiledFit->returnedAcceptedBias << '\n';
        }
        ++executed;
    }
    require(attempts <= limit && chosen.size() == 8, "fit budget");
    std::cout << "final\t" << pool.visited << '\t' << pool.singular << '\t' << attempts << '\t'
              << (winner == "." ? -1 : int(index)) << '\t' << winner << '\t' << screened - start
              << '\t' << seconds() - start << '\t' << prefixIndex << '\t' << prefixBest << '\t'
              << prefixWinner << '\n';
}

// Scoring-only mode: compares parsed generating and candidate expressions.
// This mode is never invoked by the training runner.
void comparePredictions() {
    std::string targetText, candidateText;
    require(bool(std::getline(std::cin, targetText)) &&
                bool(std::getline(std::cin, candidateText)), "comparison expressions");
    const auto target = parseExpression(targetText, 3, {}, limits);
    const auto candidate = parseExpression(candidateText, 3, {}, limits);
    std::cout << candidate.nodeCount() << '\t' << candidate.depth();
    double x, y, z, observed;
    for (unsigned count : {128, 256, 256, 27}) {
        double ss = 0;
        unsigned equal = 0, invalid = 0;
        for (unsigned j = 0; j < count; ++j) {
            require(bool(std::cin >> x >> y >> z >> observed), "comparison row");
            const std::array<double, 3> point{x, y, z};
            const auto truth = target.evaluate(point);
            const auto fitted = candidate.evaluate(point);
            if (!truth.valid() || !fitted.valid()) {
                ++invalid;
                ss = std::numeric_limits<double>::infinity();
                continue;
            }
            const double truthValue = truth.value();
            const double fittedValue = fitted.value();
            if (std::memcmp(&truthValue, &fittedValue, sizeof(double)) == 0)
                ++equal;
            const double delta = fittedValue - observed;
            ss += delta * delta;
        }
        std::cout << '\t' << ss / count << '\t' << equal << '\t' << invalid;
    }
    std::string extra;
    require(!(std::cin >> extra), "extra comparison data");
    std::cout << '\n';
}

// Assessment process. Receives only a frozen expression and rows, cannot
// return anything to a completed fit. The public evaluator is authoritative.
void assess() {
    std::string text;
    require(bool(std::getline(std::cin, text)), "expression");
    auto e = parseExpression(text, 3, {}, limits);
    std::cout << e.nodeCount() << '\t' << e.depth();
    double x, y, z, t;
    for (unsigned count : {128, 256, 256, 27}) {
        double ss = 0;
        for (unsigned j = 0; j < count; ++j) {
            require(bool(std::cin >> x >> y >> z >> t), "score input");
            const std::array<double, 3> point{x, y, z};
            auto v = e.evaluate(point);
            if (!v.valid())
                ss = std::numeric_limits<double>::infinity();
            else {
                double d = v.value() - t;
                ss += d * d;
            }
        }
        std::cout << '\t' << ss / count;
    }
    std::cout << '\n';
}
} // namespace screen
int main(int argc, char** argv) try {
    std::cout << std::setprecision(17);
    screen::require(argc >= 2, "mode");
    if (std::string(argv[1]) == "contracts") {
        screen::policyTest();
        screen::profileContracts();
        return 0;
    }
    if (std::string(argv[1]) == "score") {
        screen::assess();
        return 0;
    }
    if (std::string(argv[1]) == "binary64") {
        screen::comparePredictions();
        return 0;
    }
    screen::require(argc == 3 && std::string(argv[1]).size() == 1, "fit mode and control seed");
    screen::fit(argv[1][0], std::stoull(argv[2]));
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) != 0)
        throw std::runtime_error("getrusage failed");
    std::cout << "peakrss_kib\t" << usage.ru_maxrss << '\n';
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
