// Training-only structural composition screen. No target, family, or assessment input.
#include <CoefficientReconstruction.hpp>
#include <NonlinearPairRegression.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <memory>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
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

// The eighth choice sees only completed training trials. Index 7 means
// the ordinary sixth pair, always fitted with the intercept intact.
struct History {
    std::array<double, 7> relative{};
    std::array<size_t, 7> attempts{};
    size_t choose(char arm, uint64_t draw) const {
        if (arm == 'T')
            return 7;
        for (double r : relative)
            if (r <= 1.e-12)
                return 7;
        std::array<size_t, 5> capped{};
        size_t eligible = 0;
        for (size_t i = 2; i < 7; i++)
            if (attempts[i] == 128)
                capped[eligible++] = i;
        if (!eligible)
            return 7;
        // The driver draws uniformly from [0,60). Every possible eligible
        // count divides 60, so a modulo gives an exactly balanced choice.
        if (arm == 'R')
            return capped[draw % eligible];
        if (arm == 'F')
            return capped[0];
        require(arm == 'F', "rank");
        return capped[0];
    }
    // Entries 0,2..6 retain the original shortlist indices. The deferred
    // second solo is unobserved, and pair six is covered by admitted.
    size_t deferred(bool admitted, char arm, uint64_t draw) const {
        if (admitted)
            return 1;
        auto prefix = *this;
        prefix.relative[1] = 1.;
        const auto src = prefix.choose(arm == 'D' ? 'F' : 'R', draw);
        return src == 7 ? 1 : src;
    }
};
bool better(double l2, size_t rank, double best, size_t bestRank) {
    return l2 < best || (l2 == best && rank < bestRank);
}
struct Retry {
    size_t source = 7;
    size_t allowance = 0;
};
Retry retry(const History& history, bool admitted, size_t spent) {
    require(spent <= 1024, "extension budget");
    if (admitted || spent == 1024)
        return {};
    const auto source = history.choose('F', 0);
    if (source == 7)
        return {};
    return {source, std::min<size_t>(128, 1024 - spent)};
}
void policyTest() {
    History h;
    h.relative.fill(.5);
    h.attempts = {128, 128, 127, 95, 85, 96, 98};
    require(h.deferred(false, 'D', 0) == 1 && h.deferred(false, 'W', 1) == 1, "singles ineligible");
    h.attempts[2] = h.attempts[4] = h.attempts[6] = 128;
    h.relative[1] = 0;
    require(h.choose('F', 0) == 7 && h.deferred(false, 'D', 0) == 2 &&
                h.deferred(false, 'W', 1) == 4,
            "unobserved solo");
    require(h.deferred(true, 'D', 0) == 1 && h.deferred(true, 'W', 1) == 1, "pair six admitted");
    require(better(0., 1, 0., 7) && !better(0., 1, 0., 0) && !better(1., 1, .9, 6), "T tie order");
    h.relative[1] = .5;
    for (size_t spent = 0; spent <= 1024; ++spent) {
        const auto v = retry(h, false, spent);
        require(v.allowance == std::min<size_t>(128, 1024 - spent) &&
                    v.source == (spent == 1024 ? 7u : 2u),
                "retry cap");
        require(!retry(h, true, spent).allowance, "retry admission");
    }
    const auto saved = h;
    h.attempts.fill(127);
    require(!retry(h, false, 300).allowance, "no eligible pair");
    h = saved;
    for (size_t n = 1; n <= 5; ++n) {
        for (size_t k = 2; k < 7; ++k)
            h.attempts[k] = k < 2 + n ? 128 : 127;
        std::array<size_t, 8> counts{};
        for (uint64_t j = 0; j < 60; ++j)
            ++counts.at(h.deferred(false, 'W', j));
        for (size_t k = 2; k < 2 + n; ++k)
            require(counts[k] == 60 / n, "random balance");
    }
    for (size_t k = 0; k < 7; k++) {
        auto g = h;
        g.relative[k] = 1.e-12;
        for (char arm : std::string("TRF"))
            require(g.choose(arm, 17) == 7, "preserve admission");
    }
    std::cout << "last-slot contracts passed\n";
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
    const bool guarded = arm == 'J';
    const bool defer = arm == 'D' || arm == 'W';
    require(defer || guarded || arm == 'K' || arm == 'T' || arm == 'F', "arm");
    require(seed < 60, "control draw");
    Pool pool(lib);
    const auto chosen = pool.choose();
    if (arm == 'K') {
        for (auto& s : chosen)
            std::cout << 46 * s.i + s.j << ' ';
        std::cout << '\n';
        return;
    }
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
    size_t index = 0, attempts = 0, bestRank = 9;
    for (size_t k = 0; k < chosen.size() + guarded; k++) {
        size_t source = k;
        if (defer && k > 0)
            source = k == 7 ? history.deferred(winner != ".", arm, seed) : k + 1;
        if (k == 7 && arm == 'F')
            source = history.choose(arm, seed);
        if (k == 8) {
            const Retry plan = retry(history, winner != ".", attempts);
            if (!plan.allowance)
                break;
            source = plan.source;
            cfg.maxLossAttempts = plan.allowance;
        }
        const auto& s = chosen.at(source);
        // Recreate the original seed. Never warm-start from a fitted or reconstructed value.
        const bool omit = k == 8 || (k == 7 && source != (defer ? 1u : 7u));
        const size_t rank = omit ? 8 : source;
        auto trial = materialize(lib, s, omit);
        TrainingObjective obj(p, cfg.maxLossAttempts);
        const auto f = fitConstants(trial, obj, cfg);
        attempts += obj.work().lossAttempts;
        require(obj.work().lossAttempts <= cfg.maxLossAttempts &&
                    f.lossAttempts == obj.work().lossAttempts,
                "LM budget");
        auto rec = reconstructCoefficients(*p, f.expression, recon);
        require(rec.improved() || rec.reason == CoefficientReconstructionReason::unchanged,
                "reconstruction");
        const auto& e = rec.improved() ? *rec.replacementExpression() : f.expression;
        require(rec.selected && rec.baseline && std::isfinite(rec.selected->l2), "score");
        if (k < 7 && source < 7) {
            history.relative[source] = rec.selected->relative;
            history.attempts[source] = f.lossAttempts;
        }
        const auto printed = e.toString();
        require(e.sameRepresentation(parseExpression(printed, 3, {}, limits)), "roundtrip");
        if (rec.selected->verdict == CoefficientReconstructionVerdict::admitted &&
            better(rec.selected->l2, rank, best, bestRank)) {
            bestRank = rank;
            winner = printed;
            best = rec.selected->l2;
            index = k;
        }
        std::cout << "trial\t" << (46 * s.i + s.j) << '\t' << s.rank << '\t' << s.affine << '\t'
                  << s.tangent << '\t' << obj.work().lossAttempts << '\t' << rec.baseline->relative
                  << '\t' << rec.selected->relative << '\t' << rec.selected->l2 << '\t'
                  << rec.work.evaluations() << '\t' << trial.toString() << '\t'
                  << f.expression.toString() << '\t' << printed << '\t' << cfg.maxLossAttempts
                  << '\t' << constantFitStopName(f.stop) << '\n';
    }
    require(attempts <= 1024 && chosen.size() == 8, "fit budget");
    std::cout << "final\t" << pool.visited << '\t' << pool.singular << '\t' << attempts << '\t'
              << (winner == "." ? -1 : int(index)) << '\t' << winner << '\t' << screened - start
              << '\t' << seconds() - start << '\n';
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
        return 0;
    }
    if (std::string(argv[1]) == "score") {
        screen::assess();
        return 0;
    }
    screen::require(argc == 3 && std::string(argv[1]).size() == 1, "fit mode and control seed");
    screen::fit(argv[1][0], std::stoull(argv[2]));
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
