#pragma once
// Explicit, training-only local refinement of a supplied expression.
// See docs/GUARDED_COEFFICIENT_REFINEMENT.md for scope and failure semantics.
#include "Execution.hpp"
#include "ExpressionVariation.hpp"
#include "Regression.hpp"
#include "detail/GuardedCoefficientArithmetic.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <typeinfo>
#include <utility>
#include <vector>

enum class GuardedCoefficientRefinementReason {
    refined,
    alreadyMatched,
    noMatch,
    ambiguous,
    neighborCollision,
    unsupported,
    invalidConfig,
    numericalFailure,
    budget,
    cancelled
};

inline const char*
guardedCoefficientRefinementReasonName(GuardedCoefficientRefinementReason reason) noexcept {
    switch (reason) {
    case GuardedCoefficientRefinementReason::refined:
        return "refined";
    case GuardedCoefficientRefinementReason::alreadyMatched:
        return "alreadyMatched";
    case GuardedCoefficientRefinementReason::noMatch:
        return "noMatch";
    case GuardedCoefficientRefinementReason::ambiguous:
        return "ambiguous";
    case GuardedCoefficientRefinementReason::neighborCollision:
        return "neighborCollision";
    case GuardedCoefficientRefinementReason::unsupported:
        return "unsupported";
    case GuardedCoefficientRefinementReason::invalidConfig:
        return "invalidConfig";
    case GuardedCoefficientRefinementReason::numericalFailure:
        return "numericalFailure";
    case GuardedCoefficientRefinementReason::budget:
        return "budget";
    case GuardedCoefficientRefinementReason::cancelled:
        return "cancelled";
    }
    return "unknown";
}

struct GuardedCoefficientRefinementConfig {
    // All references are borrowed until the synchronous call returns.
    explicit GuardedCoefficientRefinementConfig(const ExpressionGrammar& rules) : grammar(rules) {}
    GuardedCoefficientRefinementConfig(const ExpressionGrammar&&) = delete;
    static constexpr std::size_t scanCapacity = 5'000'000;
    static constexpr std::size_t guardCapacity = 12 * 128;
    // Two scans, six Jacobians, incumbent and winner validation, 27 probes and guard.
    static constexpr std::size_t capacity = 2 * scanCapacity + 8 * 128 + 27 + guardCapacity;
    const ExpressionGrammar& grammar;
    std::size_t maxRowEvaluations = capacity;
    std::size_t maxScanRowsPerMode = scanCapacity;
    std::size_t maxGuardRows = guardCapacity;
    const ExecutionContext* cancellation = nullptr;
};

struct GuardedCoefficientScanWork {
    std::size_t candidates{}, checks{}, iterations{}, rows{}, hits{};
};
struct GuardedCoefficientRefinementWork {
    std::size_t incumbentRows{}, exact{}, validationRows{}, probes{};
    unsigned literals{}, pruned{};
    std::size_t layouts{}, guardTrials{}, guardChecks{}, collisions{};
    GuardedCoefficientScanWork independent, tied;
    // Includes partial and unsuccessful work. A Jacobian row counts once.
    std::size_t evaluations() const noexcept {
        return incumbentRows + independent.rows + tied.rows + independent.checks + tied.checks +
               validationRows + guardChecks + probes;
    }
};

struct GuardedCoefficientRefinementResult {
    GuardedCoefficientRefinementReason reason = GuardedCoefficientRefinementReason::unsupported;
    GuardedCoefficientRefinementWork work;
    // Only the accepted expression is retained. Null means keep the caller's incumbent.
    std::optional<Expression> replacement;
    const Expression* replacementExpression() const& noexcept {
        return reason == GuardedCoefficientRefinementReason::refined && replacement ? &*replacement
                                                                                    : nullptr;
    }
    const Expression* replacementExpression() const&& = delete;
    bool refined() const noexcept {
        return replacementExpression() != nullptr;
    }
};

namespace genetik_guarded_coefficient_detail {
using Row = std::array<double, 4>;
using Rows = std::array<Row, 128>;
using Params = std::array<double, 6>;
using Weights = std::array<Wide, 6>;
using K = ExpressionKind;
using Status = GuardedCoefficientRefinementReason;
using Config = GuardedCoefficientRefinementConfig;
using Mode = GuardedCoefficientScanWork;
using Work = GuardedCoefficientRefinementWork;
struct Limits {
    const Config& cfg;
    Work& work;
};
struct Halt {
    Status why;
};
inline void ensure(bool ok, Status reason = Status::unsupported) {
    if (!ok)
        throw Halt{reason};
}
inline void poll(const Limits& lim) {
    ensure(!lim.cfg.cancellation || !lim.cfg.cancellation->stopRequested(), Status::cancelled);
}
inline void charge(const Limits& lim, std::size_t& stage) {
    poll(lim);
    ensure(lim.work.evaluations() < lim.cfg.maxRowEvaluations, Status::budget);
    ++stage;
}
inline bool equal(double a, double b) {
    return std::bit_cast<std::uint64_t>(a) == std::bit_cast<std::uint64_t>(b);
}

// Distinct layouts can yield the same literal vector. Keep the first such layout
// and refuse any disagreement on literal values, including across fitting modes.
struct Matches {
    std::optional<Params> first;
    unsigned order{};
    bool ambiguous{};
    void observe(unsigned layout, const Params& p) {
        if (!first) {
            first = p;
            order = layout;
        } else if (p != *first)
            ambiguous = true;
    }
};

struct Token {
    K k;
    unsigned arg = 0;
    bool operator==(const Token&) const = default;
};
using Code = std::vector<Token>;
using Layouts = std::vector<Code>;
inline bool unary(K k) {
    return k == K::Sin || k == K::Cos || k == K::Exp;
}
inline bool binary(K k) {
    return k == K::Add || k == K::Subtract || k == K::Multiply;
}
inline Code join(Code a, const Code& b, K k) {
    a.insert(a.end(), b.begin(), b.end());
    a.push_back({k});
    return a;
}
inline Code translate(const Expression& e, Params& params, unsigned& count) {
    ensure(e.variableCount() == 3 && e.nodeCount() <= 31 && e.depth() <= 8);
    Code tree;
    for (auto& n : e.nodes()) {
        K k = n.kind();
        if (k == K::Constant) {
            ensure(count < 6 && std::abs(n.constantValue()) <= 2);
            params[count] = n.constantValue();
            tree.push_back({k, count++});
        } else if (k == K::Variable) {
            tree.push_back({k, static_cast<unsigned>(n.variableIndex())});
        } else {
            ensure(unary(k) || binary(k));
            tree.push_back({k});
        }
    }
    ensure(count > 0);
    return tree;
}
// Build a proposal with tiny offsets removed. This is a heuristic simplification,
// so success still requires a complete native replay against training targets.
inline Code reduce(const Code& tree, Params& p, unsigned& n) {
    std::vector<Code> stack;
    for (auto t : tree) {
        if (t.k == K::Constant && std::abs(p[t.arg]) < 1e-8)
            stack.emplace_back();
        else if (unary(t.k)) {
            ensure(!stack.back().empty());
            stack.back().push_back(t);
        } else if (binary(t.k)) {
            auto b = std::move(stack.back());
            stack.pop_back();
            auto& a = stack.back();
            if (a.empty() || b.empty()) {
                ensure(t.k == K::Add || t.k == K::Multiply);
                if (t.k == K::Multiply)
                    a.clear();
                else if (a.empty())
                    a = std::move(b);
            } else
                a = join(std::move(a), b, t.k);
        } else
            stack.push_back({t});
    }
    Code root = std::move(stack.back());
    n = 0;
    for (auto& t : root)
        if (t.k == K::Constant) {
            p[n] = p[t.arg];
            t.arg = n++;
        }
    ensure(n > 0);
    return root;
}
inline std::size_t startOf(const Code& tree, std::size_t end) {
    int needed = 1;
    while (needed > 0) {
        ensure(end > 0);
        auto k = tree[--end].k;
        if (binary(k))
            ++needed;
        else if (!unary(k))
            --needed;
    }
    return end;
}
// For each product of three factors, try the three choices of inner pair.
// Tree rewrites retain the original indices of all parameter occurrences.
inline Layouts layouts(const Code& tree) {
    auto k = tree.back().k;
    if (!binary(k) && !unary(k))
        return {tree};
    auto end = tree.end() - 1;
    if (unary(k)) {
        auto left = layouts(Code(tree.begin(), end));
        for (auto& t : left)
            t.push_back({k});
        return left;
    }
    auto mid = tree.begin() + startOf(tree, tree.size() - 1);
    auto lhs = layouts(Code(tree.begin(), mid)), rhs = layouts(Code(mid, end));
    Layouts out{tree};
    auto add = [&](Code item) {
        if (std::find(out.begin(), out.end(), item) == out.end()) {
            ensure(out.size() < 27, Status::budget);
            out.push_back(std::move(item));
        }
    };
    for (const auto& l : lhs)
        for (const auto& r : rhs) {
            add(join(l, r, k));
            if (k != K::Multiply || (l.back().k != k && r.back().k != k))
                continue;
            ensure((l.back().k == k) != (r.back().k == k));
            auto& branch = l.back().k == k ? l : r;
            auto& other = l.back().k == k ? r : l;
            auto m = branch.begin() + startOf(branch, branch.size() - 1);
            Code a(branch.begin(), m), b(m, branch.end() - 1);
            ensure(a.back().k != k && b.back().k != k);
            add(join(join(a, other, k), b, k));
            add(join(join(b, other, k), a, k));
        }
    return out;
}
inline Expression materialize(const Code& tree, const Params& p, ExpressionLimits bounds) {
    bounds.maxDepth = std::min<std::size_t>(bounds.maxDepth, 8);
    std::vector<ExpressionNode> result;
    for (auto [k, j] : tree) {
        if (k == K::Constant)
            result.push_back(ExpressionNode::constant(p[j]));
        else if (k == K::Variable)
            result.push_back(ExpressionNode::variable(j));
        else if (unary(k))
            result.push_back(ExpressionNode::unary(k));
        else
            result.push_back(ExpressionNode::binary(k));
    }
    try {
        return Expression(result, 3, bounds);
    } catch (const std::invalid_argument&) {
        throw Halt{Status::unsupported};
    } catch (const std::length_error&) {
        throw Halt{Status::unsupported};
    }
}
inline double eval(const Code& tree, const Params& p, const Row& row) {
    std::array<double, 31> s;
    unsigned n = 0;
    for (auto [k, j] : tree) {
        switch (k) {
        case K::Constant:
            s[n++] = p[j];
            break;
        case K::Variable:
            s[n++] = row[j];
            break;
        case K::Sin:
            s[n - 1] = std::sin(s[n - 1]);
            break;
        case K::Cos:
            s[n - 1] = std::cos(s[n - 1]);
            break;
        case K::Exp:
            s[n - 1] = std::exp(s[n - 1]);
            break;
        case K::Multiply:
            --n;
            s[n - 1] *= s[n];
            break;
        case K::Add:
            --n;
            s[n - 1] += s[n];
            break;
        case K::Subtract:
            --n;
            s[n - 1] -= s[n];
            break;
        default:
            throw Halt{Status::unsupported};
        }
        ensure(std::isfinite(s[n - 1]), Status::numericalFailure);
    }
    return s[0];
}
// The second scan ties nearby magnitudes, preserving individual signs.
struct Groups {
    std::array<unsigned, 6> at{};
    unsigned size = 0;
    Weights q{};
    Groups(const Params& p, unsigned n, bool tie) {
        std::array<unsigned, 6> first{}, count{};
        for (unsigned i = 0; i < n; ++i) {
            unsigned j = 0;
            while (j < size && (!tie || std::abs(std::abs(p[first[j]]) - std::abs(p[i])) > 1e-7))
                ++j;
            if (j == size)
                first[size++] = i;
            at[i] = j;
            ++count[j];
            q[j] = q[j] + std::abs(p[i]);
        }
        for (unsigned j = 0; j < size; ++j)
            q[j] = q[j] / double(count[j]);
    }
};
struct Derivative {
    Wide value;
    Weights gradient{};
};
inline Derivative differentiate(const Code& tree, const Params& p, const Groups& groups,
                                const Row& row) {
    std::array<Derivative, 31> stack;
    unsigned n = 0;
    for (auto [k, j] : tree) {
        if (k == K::Constant || k == K::Variable) {
            auto& t = stack[n++];
            t = {};
            if (k == K::Variable)
                t.value = row[j];
            else {
                double sign = p[j] < 0 ? -1 : 1;
                t.value = groups.q[groups.at[j]] * sign;
                t.gradient[groups.at[j]] = sign;
            }
        } else if (unary(k)) {
            auto& t = stack[n - 1];
            ensure(std::abs(t.value.hi) <= 4, Status::numericalFailure);
            Wide slope;
            if (k == K::Exp)
                slope = t.value = exponential(t.value);
            else {
                auto [s, c] = sinCos(t.value);
                t.value = k == K::Sin ? s : c;
                slope = k == K::Sin ? c : -s;
            }
            for (unsigned i = 0; i < groups.size; ++i)
                t.gradient[i] = t.gradient[i] * slope;
        } else {
            const auto& b = stack[--n];
            auto& a = stack[n - 1];
            if (k == K::Multiply) {
                for (unsigned i = 0; i < groups.size; ++i)
                    a.gradient[i] = a.gradient[i] * b.value + b.gradient[i] * a.value;
                a.value = a.value * b.value;
            } else {
                double sign = k == K::Add ? 1 : -1;
                for (unsigned i = 0; i < groups.size; ++i)
                    a.gradient[i] = a.gradient[i] + b.gradient[i] * sign;
                a.value = a.value + b.value * sign;
            }
        }
    }
    return stack[0];
}
using Matrix = std::array<std::array<Wide, 7>, 128>;
// Unpivoted Householder QR on the tiny augmented system. Decline small pivots.
inline Weights solve(Matrix& a, unsigned cols) {
    for (unsigned j = 0; j < cols; ++j) {
        Wide norm;
        for (unsigned i = j; i < a.size(); ++i)
            norm = norm + a[i][j] * a[i][j];
        ensure(norm.hi > 1e-36 && std::isfinite(norm.hi), Status::numericalFailure);
        Wide diag = a[j][j].hi < 0 ? root(norm) : -root(norm);
        a[j][j] = a[j][j] - diag;
        Wide denom = -diag * a[j][j];
        for (unsigned k = j + 1; k <= cols; ++k) {
            Wide dot;
            for (unsigned i = j; i < a.size(); ++i)
                dot = dot + a[i][j] * a[i][k];
            Wide coeff = dot / denom;
            for (unsigned i = j; i < a.size(); ++i)
                a[i][k] = a[i][k] - coeff * a[i][j];
        }
        a[j][j] = diag;
    }
    Weights step{};
    for (int j = int(cols) - 1; j >= 0; --j) {
        auto y = a[j][cols];
        for (unsigned k = j + 1; k < cols; ++k)
            y = y - a[j][k] * step[k];
        step[j] = y / a[j][j];
    }
    return step;
}
inline void polish(const Code& t, const Params& p, Groups& g, const Rows& rows, Mode& m,
                   const Limits& limits) {
    Matrix a;
    for (int iter = 0; iter < 3; ++iter) {
        for (unsigned i = 0; i < rows.size(); ++i) {
            charge(limits, m.rows);
            auto d = differentiate(t, p, g, rows[i]);
            for (unsigned j = 0; j < g.size; ++j)
                a[i][j] = d.gradient[j];
            a[i][g.size] = rows[i][3] - d.value;
        }
        auto step = solve(a, g.size);
        ++m.iterations;
        for (unsigned i = 0; i < g.size; ++i) {
            g.q[i] = g.q[i] + step[i];
            ensure(g.q[i].hi > 0 && g.q[i].hi < 2, Status::numericalFailure);
        }
    }
}
inline bool matches(const Code& layout, const Params& q, const Rows& rows, std::size_t& used,
                    std::size_t cap, const Limits& limits) {
    for (auto& row : rows) {

        ensure(used < cap, Status::budget);
        charge(limits, used);
        if (!equal(eval(layout, q, row), row[3]))
            return false;
    }
    return true;
}
inline void scan(const Layouts& orders, const Params& p, unsigned count, Groups g, const Rows& rows,
                 Mode& m, Matches& found, const Limits& limits) {
    polish(orders.front(), p, g, rows, m, limits);
    std::array<std::array<double, 5>, 6> axis{};
    for (unsigned j = 0; j < g.size; ++j) {
        auto x = g.q[j].hi;
        auto& a = axis[j];
        a = {x, std::nextafter(x, -INFINITY), std::nextafter(x, INFINITY), 0, 0};
        a[3] = std::nextafter(a[1], -INFINITY);
        a[4] = std::nextafter(a[2], INFINITY);
    }

    std::array<unsigned, 6> pos{};
    for (;;) {
        Params q{};
        bool ok = true;
        for (unsigned i = 0; i < count; ++i) {
            unsigned j = g.at[i];
            q[i] = std::copysign(axis[j][pos[j]], p[i]);
            ok = ok && std::abs(q[i]) <= 2 && q[i] != 0;
        }
        if (ok)
            for (unsigned order = 0; order < orders.size(); ++order) {
                ++m.candidates;
                if (matches(orders[order], q, rows, m.checks, limits.cfg.maxScanRowsPerMode,
                            limits)) {
                    ++m.hits;
                    found.observe(order, q);
                }
            }
        int j = int(g.size) - 1;
        while (j >= 0 && ++pos[j] == 5)
            pos[j--] = 0;
        if (j < 0)
            break;
    }
}
inline void checkGuard(const Code& layout, Params p, unsigned literals, const Rows& rows,
                       Work& result, const Limits& limits) {
    // Occurrence numbers in the selected order may differ from the original tree.
    std::array<unsigned, 6> occurrences{};
    unsigned size = 0;
    for (auto t : layout)
        if (t.k == K::Constant)
            occurrences[size++] = t.arg;
    ensure(size == literals);
    for (int k = int(size) - 1; k >= 0; --k) {
        auto& x = p[occurrences[k]];
        double old = x;
        for (double direction : {-INFINITY, INFINITY}) {
            x = std::nextafter(old, direction);
            if (std::abs(x) > 2)
                continue;
            ++result.guardTrials;
            if (matches(layout, p, rows, result.guardChecks, limits.cfg.maxGuardRows, limits))
                ++result.collisions;
        }
        x = old;
    }
}
inline void checkInput(const RegressionProblem& problem, const Expression& original,
                       const Config& cfg) {
    ensure(cfg.maxRowEvaluations <= Config::capacity &&
               cfg.maxScanRowsPerMode <= Config::scanCapacity &&
               cfg.maxGuardRows <= Config::guardCapacity,
           Status::invalidConfig);
    const auto& g = cfg.grammar;
    const auto bounds = problem.limits();
    ensure(typeid(problem) == typeid(RegressionProblem) &&
           problem.objective().loss == RegressionLoss::MeanSquaredError &&
           problem.dimensions() == 3 && problem.trainingRows().size() == 128 &&
           original.variableCount() == 3 && original.nodeCount() <= 31 && original.depth() <= 8 &&
           original.nodeCount() <= bounds.maxNodes && original.depth() <= bounds.maxDepth &&
           original.arithmeticCost() <= bounds.maxArithmeticOperations);
    ensure(g.operators.size() <= 32 && g.constants.size() <= 256 && g.exponents.size() <= 16 &&
           g.negativeExponents.size() <= 16 && g.realExponents.size() <= 256 &&
           g.customOperators.empty());
    try {
        genetik_detail::validateExpressionGrammar(3, bounds, g);
    } catch (const std::invalid_argument&) {
        throw Halt{Status::invalidConfig};
    }
    for (const auto& node : original.nodes()) {
        auto k = node.kind();
        if (k == K::Constant)
            ensure(std::abs(node.constantValue()) <= bounds.maxAbsConstant);
        else if (k != K::Variable)
            ensure(std::find(g.operators.begin(), g.operators.end(), k) != g.operators.end());
    }
}

inline void validate(const Expression& e, const Rows& rows, const Limits& limits) {
    std::array<std::array<double, 3>, 3> grid{};
    for (unsigned j = 0; j < 3; ++j)
        grid[j][0] = grid[j][2] = rows.front()[j];
    for (const auto& row : rows) {
        charge(limits, limits.work.validationRows);
        const auto v = e.evaluate(std::array{row[0], row[1], row[2]});
        ensure(v.valid() && equal(v.value(), row[3]), Status::numericalFailure);
        for (unsigned j = 0; j < 3; ++j) {
            grid[j][0] = std::min(grid[j][0], row[j]);
            grid[j][2] = std::max(grid[j][2], row[j]);
        }
    }
    for (auto& axis : grid)
        axis[1] = std::midpoint(axis[0], axis[2]);
    for (double x : grid[0])
        for (double y : grid[1])
            for (double z : grid[2]) {
                charge(limits, limits.work.probes);
                auto v = e.evaluate(std::array{x, y, z});
                ensure(v.valid() && std::isfinite(v.value()), Status::numericalFailure);
            }
}

inline Expression run(const RegressionProblem& problem, const Expression& original,
                      const Limits& limits) {
    poll(limits);
    checkInput(problem, original, limits.cfg);
    auto& w = limits.work;
    Params p{};
    Code tree = translate(original, p, w.literals);
    Rows rows{};
    for (std::size_t i = 0; i < rows.size(); ++i) {
        const auto& row = problem.trainingRows()[i];
        for (double x : row.inputs)
            ensure(std::abs(x) <= 1);
        rows[i] = {row.inputs[0], row.inputs[1], row.inputs[2], row.target};
        charge(limits, w.incumbentRows);
        auto v = original.evaluate(row.inputs);
        ensure(v.valid(), Status::numericalFailure);
        w.exact += equal(v.value(), row.target);
    }
    ensure(w.exact != rows.size(), Status::alreadyMatched);
    unsigned count = 0;
    tree = reduce(tree, p, count);
    w.pruned = w.literals - count;
    auto orders = layouts(tree);
    w.layouts = orders.size();
    Matches found;
    scan(orders, p, count, Groups(p, count, false), rows, w.independent, found, limits);
    Groups tied(p, count, true);
    if (tied.size < count)
        scan(orders, p, count, tied, rows, w.tied, found, limits);
    poll(limits);
    ensure(found.first.has_value(), Status::noMatch);
    ensure(!found.ambiguous, Status::ambiguous);
    const auto& layout = orders[found.order];
    auto candidate = materialize(layout, *found.first, problem.limits());
    validate(candidate, rows, limits);
    checkGuard(layout, *found.first, count, rows, w, limits);
    poll(limits);
    ensure(!w.collisions, Status::neighborCollision);
    return candidate;
}
} // namespace genetik_guarded_coefficient_detail

// Train-only exact binary64 agreement and a local ambiguity check cannot prove
// mathematical identity. See the documented restrictions before using this API.
[[nodiscard]] inline GuardedCoefficientRefinementResult
refineCoefficientsWithGuard(const RegressionProblem& training, const Expression& incumbent,
                            const GuardedCoefficientRefinementConfig& config) {
    GuardedCoefficientRefinementResult out;
    try {
        out.replacement.emplace(
            genetik_guarded_coefficient_detail::run(training, incumbent, {config, out.work}));
        out.reason = GuardedCoefficientRefinementReason::refined;
    } catch (const genetik_guarded_coefficient_detail::Halt& halt) {
        out.reason = halt.why;
    }
    return out;
}
