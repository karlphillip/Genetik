#include "quadratic_polynomial_api.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <new>
#include <random>
#include <sys/resource.h>
#include <vector>

// Reuse the exact retained Q proposal plus a separate retained-support refit
// from the pinned public comparison. Its main is renamed and never called.
#include "reference/public_compare.cpp"
#undef main

namespace memprobe {
struct alignas(std::max_align_t) Header { std::size_t n; };
std::atomic<std::size_t> live{0}, peak{0}, count{0};
void* allocate(std::size_t n) {
    auto* h = static_cast<Header*>(std::malloc(n + sizeof(Header)));
    if (!h) throw std::bad_alloc();
    h->n = n;
    const auto now = live.fetch_add(n) + n;
    auto prior = peak.load();
    while (prior < now && !peak.compare_exchange_weak(prior, now)) {}
    count.fetch_add(1);
    return h + 1;
}
void release(void* p) noexcept {
    if (!p) return;
    auto* h = static_cast<Header*>(p) - 1;
    live.fetch_sub(h->n); std::free(h);
}
std::size_t begin() { peak.store(live.load()); count.store(0); return live.load(); }
std::size_t end(std::size_t base) { const auto high = peak.load(); return high > base ? high - base : 0; }
}
void* operator new(std::size_t n) { return memprobe::allocate(n); }
void* operator new[](std::size_t n) { return memprobe::allocate(n); }
void operator delete(void* p) noexcept { memprobe::release(p); }
void operator delete[](void* p) noexcept { memprobe::release(p); }
void operator delete(void* p, std::size_t) noexcept { memprobe::release(p); }
void operator delete[](void* p, std::size_t) noexcept { memprobe::release(p); }

namespace {
using Poly = std::map<std::vector<unsigned>, double>;
struct Case {
    std::size_t id = 0, dimensions = 0, rows = 128;
    std::uint64_t datasetSeed = 0;
    std::string family, targetText;
    bool polynomial = false, intendedRepresentable = false, nearLimit = false;
    RegressionLoss loss = RegressionLoss::MeanSquaredError;
    std::vector<RegressionRow> train, interpolation, extrapolation;
};
struct Fit {
    std::string status, detail, expression;
    std::uint64_t work = 0, firstSolveWork = 0, retainedRefitWork = 0;
    std::size_t workspace = 0, nodes = 0, depth = 0, allocationPeak = 0;
    double fitCpu = 0, trainMse = INFINITY, interpolationMse = INFINITY,
           extrapolationMse = INFINITY, normalizedJoint = INFINITY, publicScoreCpu = 0,
           assessmentCpu = 0, endToEndCpu = 0;
    bool factor = false;
};

std::vector<std::vector<unsigned>> basis(std::size_t d) {
    std::vector<std::vector<unsigned>> out;
    for (std::size_t i = 0; i < d; ++i) { std::vector<unsigned> p(d); ++p[i]; out.push_back(p); }
    for (std::size_t i = 0; i < d; ++i)
        for (std::size_t j = i; j < d; ++j) { std::vector<unsigned> p(d); ++p[i]; ++p[j]; out.push_back(p); }
    return out;
}
std::size_t degree(const std::vector<unsigned>& p) { return std::accumulate(p.begin(), p.end(), std::size_t{}); }
double coefficient(std::mt19937_64& rng, unsigned kind, std::size_t term) {
    std::uniform_int_distribution<int> sign(0, 1);
    const double s = sign(rng) ? 1.0 : -1.0;
    switch (kind % 4) {
    case 0: return term == 0 ? s : (sign(rng) ? 1.0 : -1.0); // exact integer
    case 1: { std::uniform_int_distribution<int> num(1, 7); return s * num(rng) / 8.0; } // dyadic
    case 2: { constexpr double values[]{.1, .2, .3, .7, .9}; return s * values[term % 5]; }
    default: { std::uniform_real_distribution<double> real(.08, .92); return s * real(rng); }
    }
}
Expression monomial(const std::vector<unsigned>& p, std::size_t d, ExpressionLimits limits) {
    std::optional<Expression> e;
    for (std::size_t v = 0; v < d; ++v)
        for (unsigned k = 0; k < p[v]; ++k) {
            auto x = Expression::variable(v, d, limits);
            if (!e) e.emplace(std::move(x));
            else e.emplace(Expression::binary(ExpressionKind::Multiply, *e, x, limits));
        }
    if (!e) throw std::logic_error("zero-degree monomial is represented by intercept separately");
    return std::move(*e);
}
Expression sumBalanced(std::vector<Expression> terms, ExpressionLimits limits) {
    if (terms.empty()) return Expression::constant(0.0, 1, limits);
    while (terms.size() > 1) {
        std::vector<Expression> next; next.reserve((terms.size() + 1) / 2);
        for (std::size_t i = 0; i < terms.size(); i += 2) {
            if (i + 1 == terms.size()) next.push_back(std::move(terms[i]));
            else next.push_back(Expression::binary(ExpressionKind::Add, terms[i], terms[i + 1], limits));
        }
        terms = std::move(next);
    }
    return std::move(terms.front());
}
Expression polynomialExpression(const std::vector<std::vector<unsigned>>& powers,
                                const std::vector<double>& coefficients, bool intercept,
                                double interceptValue, std::size_t d, ExpressionLimits limits) {
    std::vector<Expression> terms;
    if (intercept) terms.push_back(Expression::constant(interceptValue, d, limits));
    for (std::size_t i = 0; i < powers.size(); ++i)
        terms.push_back(Expression::binary(ExpressionKind::Multiply,
            Expression::constant(coefficients[i], d, limits), monomial(powers[i], d, limits), limits));
    return sumBalanced(std::move(terms), limits);
}
std::string statusName(genetik_quadratic_probe::Decline d) { return genetik_quadratic_probe::declineName(d); }

double mse(const std::vector<RegressionRow>& rows, const Expression& e) {
    long double s = 0;
    for (const auto& r : rows) {
        const auto p = e.evaluate(r.inputs);
        if (!p.valid() || !std::isfinite(p.value())) return INFINITY;
        const long double delta = static_cast<long double>(p.value()) - r.target;
        s += delta * delta;
    }
    return static_cast<double>(s / rows.size());
}
double variance(const std::vector<RegressionRow>& rows) {
    long double mean = 0, m2 = 0; std::size_t n = 0;
    for (const auto& r : rows) { ++n; const long double y = r.target; const auto d = y - mean; mean += d / n; m2 += d * (y - mean); }
    return n ? static_cast<double>(m2 / n) : 0.0;
}
double normalized(const std::vector<RegressionRow>& rows, const Expression& e) {
    const auto v = variance(rows);
    return v > 0 && std::isfinite(v) ? mse(rows, e) / v : INFINITY;
}
std::vector<RegressionRow> sampleRows(const Expression& target, std::size_t d, std::size_t n,
                                      std::uint64_t seed, double lo, double hi,
                                      bool correlated = false, bool repeated = false, double noise = 0) {
    std::mt19937_64 rng(seed);
    std::uniform_real_distribution<double> u(lo, hi);
    std::normal_distribution<double> z(0.0, 1.0), eps(0.0, noise);
    std::vector<RegressionRow> out; out.reserve(n);
    std::vector<std::vector<double>> sites;
    if (repeated) for (int k = 0; k < 9; ++k) { std::vector<double> x(d); for (auto& v : x) v = u(rng); sites.push_back(std::move(x)); }
    for (std::size_t i = 0; i < n; ++i) {
        std::vector<double> x(d);
        if (repeated) x = sites[i % sites.size()];
        else for (auto& v : x) v = u(rng);
        if (correlated && d >= 2) x[1] = x[0] + z(rng) * 1e-9;
        const auto y = target.evaluate(x);
        if (!y.valid()) throw std::runtime_error("generated target is invalid in declared domain");
        out.push_back({std::move(x), y.value() + eps(rng)});
    }
    return out;
}
ExpressionGrammar polynomialGrammar() {
    ExpressionGrammar g; g.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    g.constants = {-1.0, 0.0, 1.0}; return g;
}
bool allowed(const Expression& e, const ExpressionGrammar& g) {
    return genetik_constructive_detail::expressionAllowedBy(e, g, e.limits());
}

Case makePositive(std::size_t id) {
    const std::size_t d = 1 + (id % 8);
    const std::uint64_t seed = 0x7F3A5C91ULL + id * 0x9e3779b97f4a7c15ULL;
    std::mt19937_64 rng(seed ^ 0x6a09e667f3bcc909ULL);
    auto all = basis(d); std::shuffle(all.begin(), all.end(), rng);
    std::size_t nearRank = 0;
    for (std::size_t prior = 0; prior < id; ++prior) if (1 + prior % 8 >= 3) ++nearRank;
    const bool nearLimit = d >= 3 && nearRank < 20;
    std::size_t terms = std::min<std::size_t>(all.size(), 1 + ((id * 7 + 3) % 4));
    if (nearLimit) {
        all.erase(std::remove_if(all.begin(), all.end(), [](const auto& p) { return degree(p) != 2; }), all.end());
        if (all.size() < 5) throw std::logic_error("near-limit support has fewer than five quadratics");
        terms = 5;
    }
    all.resize(terms);
    std::vector<double> coeffs; coeffs.reserve(terms);
    for (std::size_t j = 0; j < terms; ++j) coeffs.push_back(coefficient(rng, static_cast<unsigned>(id % 4), j));
    const bool intercept = !nearLimit && (id % 2) != 0;
    const double interceptValue = intercept ? coefficient(rng, static_cast<unsigned>((id + 1) % 4), 0) : 0.0;
    const ExpressionLimits limits{31, 6, 2.0};
    Expression target = polynomialExpression(all, coeffs, intercept, interceptValue, d, limits);
    const auto g = polynomialGrammar();
    if (!allowed(target, g)) throw std::logic_error("positive target generator violated grammar or limits");
    Case c; c.id = id; c.dimensions = d; c.datasetSeed = seed; c.family = "quadratic_well_conditioned";
    c.polynomial = true; c.intendedRepresentable = true; c.nearLimit = nearLimit; c.targetText = target.toString();
    if (nearLimit && (target.nodeCount() != 29 || target.depth() != 6))
        throw std::logic_error("near-limit target schedule did not construct the frozen 29-node/depth-6 family");
    c.train = sampleRows(target, d, 128, seed ^ 0x01, -.7, .7);
    c.interpolation = sampleRows(target, d, 128, seed ^ 0x02, -.7, .7);
    c.extrapolation = sampleRows(target, d, 128, seed ^ 0x03, -1.35, 1.35);
    return c;
}

Case makeChallenge(std::size_t id) {
    const std::size_t local = id - 160;
    const std::size_t group = local / 10;
    const std::size_t d = group == 2 ? 5 : (group == 3 ? 8 : (group == 0 || group == 1 ? 3 : 2));
    const std::uint64_t seed = 0xC0FFEE129ULL + id * 0x94d049bb133111ebULL;
    const ExpressionLimits limits{31, 6, 2.0};
    Expression target = Expression::variable(0, d, limits);
    bool polynomial = true, correlated = false, repeated = false;
    std::size_t n = 128; double noise = 0;
    std::string family;
    auto p = basis(d);
    std::vector<std::vector<unsigned>> terms{p.front(), p.back()};
    std::vector<double> cs{.5, -.375};
    switch (group) {
    case 0: family = "near_collinear"; correlated = true; break;
    case 1: family = "duplicated_sites"; repeated = true; break;
    case 2: family = "rank_deficient"; n = 16; repeated = true; break;
    case 3: family = "underdetermined"; n = 12; break;
    case 4: family = "noisy_quadratic"; noise = .025; break;
    case 5: {
        family = "weak_cubic_perturbation"; polynomial = false;
        // A degree-three perturbation is deliberately outside the requested model family.
        auto quad = polynomialExpression(terms, cs, true, .25, d, limits);
        auto cubic = Expression::binary(ExpressionKind::Multiply,
            Expression::constant(1e-5, d, limits),
            Expression::binary(ExpressionKind::Multiply,
                Expression::binary(ExpressionKind::Multiply, Expression::variable(0, d, limits),
                                   Expression::variable(0, d, limits), limits),
                Expression::variable(0, d, limits), limits), limits);
        target = Expression::binary(ExpressionKind::Add, quad, cubic, limits); break;
    }
    case 6: {
        family = "out_of_family_trigonometric"; polynomial = false;
        target = Expression::binary(ExpressionKind::Add,
            Expression::unary(ExpressionKind::Sin,
                Expression::binary(ExpressionKind::Multiply, Expression::variable(0, d, limits),
                                   Expression::variable(1, d, limits), limits), limits),
            Expression::binary(ExpressionKind::Multiply, Expression::constant(.2, d, limits),
                               Expression::variable(1, d, limits), limits), limits); break;
    }
    case 7: {
        const auto sub = local % 10;
        if (sub < 3) {
            family = "near_constant_response"; polynomial = false;
            target = Expression::binary(ExpressionKind::Add, Expression::constant(1.0, d, limits),
                Expression::binary(ExpressionKind::Multiply, Expression::constant(1e-11, d, limits),
                                   Expression::variable(0, d, limits), limits), limits);
        } else if (sub < 5) {
            family = "constant_only"; polynomial = true;
            target = Expression::constant(.75, d, limits);
        } else if (sub < 7) {
            family = "coefficient_over_bound"; polynomial = true;
            const ExpressionLimits targetLimits{31, 6, 8.0};
            target = Expression::binary(ExpressionKind::Multiply, Expression::constant(3.0, d, targetLimits),
                                        Expression::variable(0, d, targetLimits), targetLimits);
        } else {
            family = "unsupported_objective"; polynomial = true;
            target = polynomialExpression(terms, cs, true, .25, d, limits);
        }
        break;
    }
    default: throw std::logic_error("challenge group");
    }
    Case c; c.id = id; c.dimensions = d; c.datasetSeed = seed; c.family = family;
    c.polynomial = polynomial; c.intendedRepresentable = false; c.nearLimit = false; c.targetText = target.toString(); c.rows = n;
    if (group == 7 && local % 10 >= 7) c.loss = RegressionLoss::MeanAbsoluteError;
    const double lo = group == 7 ? .1 : -.8, hi = group == 7 ? .9 : .8;
    c.train = sampleRows(target, d, n, seed ^ 0x11, lo, hi, correlated, repeated, noise);
    c.interpolation = sampleRows(target, d, 128, seed ^ 0x12, lo, hi, correlated, repeated, noise);
    c.extrapolation = sampleRows(target, d, 128, seed ^ 0x13, lo * 1.7, hi * 1.7, correlated, false, 0);
    if (group == 4) { c.interpolation = sampleRows(target, d, 128, seed ^ 0x12, lo, hi, false, false, 0); }
    return c;
}

Fit solveQ(const RegressionProblem& problem, const ExpressionGrammar& g) {
    Fit out;
    const auto started = std::clock();
    if (problem.objective().loss != RegressionLoss::MeanSquaredError) { out.status = "unsupported_objective"; return out; }
    const auto proposal = buildPolynomialProposal(problem, g, quadraticBasis(problem.dimensions()), 100'000'000);
    out.work = proposal.workUnits; out.workspace = proposal.workspaceBytes; out.status = proposal.status;
    out.firstSolveWork = proposal.workUnits;
    if (!proposal.expression) { out.fitCpu = double(std::clock() - started) / CLOCKS_PER_SEC; return out; }
    const auto remaining = proposal.workUnits <= 100'000'000 ? 100'000'000 - proposal.workUnits : 0;
    const auto refit = refitRetainedTerms(problem, g, *proposal.expression, remaining, 64 * 1024 * 1024);
    out.work += refit.work; out.workspace = std::max(out.workspace, refit.workspace);
    out.retainedRefitWork = refit.work;
    out.status = refit.status; out.factor = false;
    if (refit.expression) {
        out.expression = refit.expression->toString(); out.nodes = refit.expression->nodeCount(); out.depth = refit.expression->depth();
        out.trainMse = mse(problem.trainingRows(), *refit.expression);
        out.interpolationMse = INFINITY; // filled by main after fitting
        out.extrapolationMse = INFINITY;
    }
    out.fitCpu = double(std::clock() - started) / CLOCKS_PER_SEC;
    return out;
}

Fit solveF(const RegressionProblem& problem, const ExpressionGrammar& g, bool factor) {
    Fit out; const auto start = std::clock();
    genetik_quadratic_audit::Config config; config.allowOneSharedFactor = factor;
    const auto result = genetik_quadratic_audit::fitQuadraticPolynomial(problem, g, config);
    out.status = statusName(result.decline); out.work = result.workUnits; out.workspace = result.estimatedWorkspaceBytes;
    out.detail = result.detail;
    if (out.detail.starts_with("unsupported_objective:")) out.status = "unsupported_objective";
    else if (out.detail.starts_with("constant_only_unsupported:")) out.status = "constant_only_unsupported";
    out.firstSolveWork = result.firstSolveWork; out.retainedRefitWork = result.refitWork;
    out.nodes = result.nodes; out.depth = result.depth; out.factor = result.factored;
    if (result.expression) { out.expression = result.expression->toString(); out.trainMse = mse(problem.trainingRows(), *result.expression); }
    out.fitCpu = double(std::clock() - start) / CLOCKS_PER_SEC;
    return out;
}

void score(Fit& f, const Case& c, const RegressionProblem& p) {
    if (f.expression.empty()) return;
    auto e = parseExpression(f.expression, c.dimensions, {}, p.limits());
    const auto publicStarted = std::clock();
    const auto publicLoss = p.measure(e).loss;
    f.publicScoreCpu = double(std::clock() - publicStarted) / CLOCKS_PER_SEC;
    if (publicLoss.state() != FitnessState::Valid) throw std::runtime_error("public training scorer rejected returned expression");
    f.trainMse = publicLoss.score();
    const auto assessmentStarted = std::clock();
    f.interpolationMse = mse(c.interpolation, e); f.extrapolationMse = mse(c.extrapolation, e);
    const auto a = variance(c.train), b = variance(c.interpolation), d = variance(c.extrapolation);
    f.normalizedJoint = std::max({a > 0 ? f.trainMse / a : INFINITY,
                                  b > 0 ? f.interpolationMse / b : INFINITY,
                                  d > 0 ? f.extrapolationMse / d : INFINITY});
    f.assessmentCpu = double(std::clock() - assessmentStarted) / CLOCKS_PER_SEC;
}

void emit(const Case& c, const char* method, Fit f, std::size_t allocated) {
    std::cout << c.id << '\t' << c.family << '\t' << c.dimensions << '\t' << c.rows << '\t'
              << c.datasetSeed << '\t' << method << '\t' << f.status << '\t' << c.intendedRepresentable << '\t'
              << c.polynomial << '\t' << c.nearLimit << '\t' << f.factor << '\t' << f.detail << '\t'
              << f.nodes << '\t' << f.depth << '\t' << f.work << '\t'
              << f.firstSolveWork << '\t' << f.retainedRefitWork << '\t'
              << f.workspace << '\t' << allocated << '\t' << std::setprecision(17) << f.fitCpu << '\t'
              << f.trainMse << '\t' << f.interpolationMse << '\t' << f.extrapolationMse << '\t'
              << f.normalizedJoint << '\t' << f.publicScoreCpu << '\t' << f.assessmentCpu << '\t'
              << f.endToEndCpu << '\t' << c.targetText << '\t' << f.expression << '\n';
}
} // namespace

int main() try {
    const auto g = polynomialGrammar();
    std::cout << "case\tfamily\tdimensions\ttrain_rows\tdataset_seed\tmethod\tstatus\tintended_representable\t"
                 "polynomial_target\tnear_limit_target\tfactored\tstatus_detail\tnodes\tdepth\twork_units\tfirst_solve_work_units\t"
                 "retained_refit_work_units\testimated_workspace_bytes\tpeak_live_new_bytes\tfit_cpu_seconds\t"
                 "train_mse\tinterpolation_mse\textrapolation_mse\tmax_normalized_mse\tpublic_score_cpu_seconds\t"
                 "heldout_score_cpu_seconds\tfit_plus_score_cpu_seconds\ttarget_expression\tcandidate_expression\n";
    double generationCpu = 0;
    const auto wallStarted = std::chrono::steady_clock::now();
    const auto processStarted = std::clock();
    for (std::size_t i = 0; i < 240; ++i) {
        const auto generationStarted = std::clock();
        const auto c = i < 160 ? makePositive(i) : makeChallenge(i);
        generationCpu += double(std::clock() - generationStarted) / CLOCKS_PER_SEC;
        auto p = c.loss == RegressionLoss::MeanSquaredError
            ? RegressionProblem::create(c.train, {31, 6, 2.0})
            : RegressionProblem::create(c.train, {31, 6, 2.0}, c.loss);
        for (int method = 0; method < 3; ++method) {
            const auto base = memprobe::begin();
            const auto e2eStart = std::clock();
            Fit f = method == 0 ? solveQ(*p, g) : solveF(*p, g, method == 2);
            if (!f.expression.empty()) score(f, c, *p);
            f.endToEndCpu = double(std::clock() - e2eStart) / CLOCKS_PER_SEC;
            const auto high = memprobe::end(base);
            emit(c, method == 0 ? "Q" : method == 1 ? "F" : "F_factor", std::move(f), high);
        }
    }
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) == 0)
        std::cerr << "PROCESS\tmaxrss_kib=" << usage.ru_maxrss
                  << "\tuser_cpu_seconds=" << usage.ru_utime.tv_sec + usage.ru_utime.tv_usec / 1e6
                  << "\tsystem_cpu_seconds=" << usage.ru_stime.tv_sec + usage.ru_stime.tv_usec / 1e6
                  << "\tclock_cpu_seconds=" << double(std::clock() - processStarted) / CLOCKS_PER_SEC
                  << "\tdataset_generation_cpu_seconds=" << generationCpu
                  << "\twall_seconds=" << std::chrono::duration<double>(std::chrono::steady_clock::now() - wallStarted).count()
                  << "\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << "qualification failed: " << e.what() << '\n';
    return 1;
}
