#pragma once
#include "Precision.hpp"
#include <Expression.hpp>
#include <algorithm>
#include <bit>
#include <cstdint>
#include <limits>
#include <optional>
#include <stop_token>
#include <vector>

namespace probe {
using Row = std::array<double, 4>;
using Rows = std::array<Row, 128>;
using Params = std::array<double, 6>;
using Weights = std::array<Wide, 6>;
using K = ExpressionKind;
inline constexpr ExpressionLimits envelope{31, 8, 2};
enum class Status {
    unchanged,
    keep,
    miss,
    ambiguous,
    matched,
    veto,
    limit,
    unsupported,
    numeric,
    cancelled
};
struct Limits {
    std::size_t perModeRows = 5000000;
    std::size_t guardRows = 12 * 128;
    std::stop_token stop{};
};
struct Hit {
    unsigned order;
    Params p;
};
struct Mode {
    std::size_t candidates = 0, checks = 0, iterations = 0, rows = 0;
    Params center{};
    std::vector<Hit> hits;
};
struct Result {
    Status u = Status::unchanged, g = Status::unchanged;
    unsigned exact = 0, literals = 0, pruned = 0, layouts = 0;
    std::array<Mode, 2> modes{};
    std::size_t guardTrials = 0, guardChecks = 0, validationRows = 0;
    std::vector<unsigned> collisions;
    // The unguarded proposal is exposed only for differential diagnostics.
    // Always use selected() to apply the policy.
    std::optional<Expression> proposed;
    const Expression& selected(const Expression& original) const& {
        return g == Status::matched ? proposed.value() : original;
    }
};
namespace detail {
struct Halt {
    Status why;
};
inline void ensure(bool ok, Status reason = Status::unsupported) {
    if (!ok)
        throw Halt{reason};
}
inline void poll(const Limits& lim) {
    ensure(!lim.stop.stop_requested(), Status::cancelled);
}
inline bool equal(double a, double b) {
    return std::bit_cast<std::uint64_t>(a) == std::bit_cast<std::uint64_t>(b);
}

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
            ensure(out.size() < 27, Status::limit);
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
inline Expression materialize(const Code& tree, const Params& p) {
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
    return Expression(result, 3, envelope);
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
    }
    ensure(std::isfinite(s[0]), Status::numeric);
    return s[0];
}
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
            ensure(std::abs(t.value.hi) <= 4, Status::numeric);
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
        ensure(norm.hi > 1e-36 && std::isfinite(norm.hi), Status::numeric);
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
            if (i % 16 == 0)
                poll(limits);
            auto d = differentiate(t, p, g, rows[i]);
            for (unsigned j = 0; j < g.size; ++j)
                a[i][j] = d.gradient[j];
            a[i][g.size] = rows[i][3] - d.value;
            ++m.rows;
        }
        auto step = solve(a, g.size);
        ++m.iterations;
        for (unsigned i = 0; i < g.size; ++i) {
            g.q[i] = g.q[i] + step[i];
            ensure(g.q[i].hi > 0 && g.q[i].hi < 2, Status::numeric);
        }
    }
}
inline bool matches(const Code& layout, const Params& q, const Rows& rows, std::size_t& used,
                    std::size_t cap, const Limits& limits) {
    for (auto& row : rows) {
        if (used % 128 == 0)
            poll(limits);
        ensure(used < cap, Status::limit);
        ++used;
        if (!equal(eval(layout, q, row), row[3]))
            return false;
    }
    return true;
}
inline void scan(const Layouts& orders, const Params& p, unsigned count, Groups g, const Rows& rows,
                 Mode& m, const Limits& limits) {
    polish(orders.front(), p, g, rows, m, limits);
    std::array<std::array<double, 5>, 6> axis{};
    for (unsigned j = 0; j < g.size; ++j) {
        auto x = g.q[j].hi;
        auto& a = axis[j];
        a = {x, std::nextafter(x, -INFINITY), std::nextafter(x, INFINITY), 0, 0};
        a[3] = std::nextafter(a[1], -INFINITY);
        a[4] = std::nextafter(a[2], INFINITY);
    }
    for (unsigned i = 0; i < count; ++i)
        m.center[i] = std::copysign(axis[g.at[i]][0], p[i]);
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
                if (matches(orders[order], q, rows, m.checks, limits.perModeRows, limits)) {
                    ensure(m.hits.size() < 256, Status::limit);
                    m.hits.push_back({order, q});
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
                       Result& result, const Limits& limits) {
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
            if (matches(layout, p, rows, result.guardChecks, limits.guardRows, limits))
                result.collisions.push_back(k);
        }
        x = old;
    }
}
inline void apply(const Expression& original, const Rows& rows, const Limits& limits, Result& r) {
    ensure(limits.perModeRows <= 5000000 && limits.guardRows <= 1536, Status::limit);
    poll(limits);
    Params p{};
    Code tree = translate(original, p, r.literals);
    for (auto& row : rows) {
        poll(limits);
        for (unsigned i = 0; i < 3; ++i)
            ensure(std::abs(row[i]) <= 1);
        ensure(std::isfinite(row[3]));
        r.exact += equal(eval(tree, p, row), row[3]);
    }
    if (r.exact == 128) {
        r.u = r.g = Status::keep;
        return;
    }
    unsigned count = 0;
    tree = reduce(tree, p, count);
    r.pruned = r.literals - count;
    auto orders = layouts(tree);
    r.layouts = orders.size();
    scan(orders, p, count, Groups(p, count, false), rows, r.modes[0], limits);
    Groups tied(p, count, true);
    if (tied.size < count)
        scan(orders, p, count, tied, rows, r.modes[1], limits);
    poll(limits);
    const Hit* choice = nullptr;
    for (auto& m : r.modes)
        for (auto& hit : m.hits) {
            if (!choice)
                choice = &hit;
            else if (hit.p != choice->p) {
                r.u = r.g = Status::ambiguous;
                return;
            }
        }
    if (!choice) {
        r.u = r.g = Status::miss;
        return;
    }
    auto& layout = orders[choice->order];
    auto candidate = materialize(layout, choice->p);
    for (auto& row : rows) {
        poll(limits);
        auto v = candidate.evaluate(std::array{row[0], row[1], row[2]});
        ++r.validationRows;
        ensure(v.valid() && equal(v.value(), row[3]), Status::numeric);
    }
    checkGuard(layout, choice->p, count, rows, r, limits);
    poll(limits);
    r.proposed.emplace(std::move(candidate));
    r.u = Status::matched;
    r.g = r.collisions.empty() ? Status::matched : Status::veto;
}
} // namespace detail
inline Result reconstruct(const Expression& original, const Rows& rows, const Limits& limits = {}) {
    Result r;
    try {
        detail::apply(original, rows, limits, r);
    } catch (const detail::Halt& halt) {
        r.u = r.g = halt.why;
    } catch (const std::length_error&) {
        r.u = r.g = Status::limit;
    }
    return r;
}
} // namespace probe
