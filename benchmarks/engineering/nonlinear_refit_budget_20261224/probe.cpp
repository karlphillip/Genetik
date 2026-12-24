// Offline diagnostic only. Use the pinned driver's inputs, row generator,
// limits, scoring and ordering. Never run its benchmark main.
#define main archived_driver_main
#include "assembly_refine.cpp"
#undef main

namespace {
using Problem = std::shared_ptr<const RegressionProblem>;
using Signature = std::array<ExpressionKind, 2>;
struct Entry {
    std::size_t generation, rank;
    Scored initial;
    Signature signature;
    std::size_t leftSize, rightSize;
};
struct Result {
    Scored best;
    std::size_t generation, rank;
    unsigned fits{}, inserted{}, skipped{};
    std::size_t calls{}, jacobians{}, solves{};
    std::string stops;
    double cpu{}, wall{};
};
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

// Verify the exact affine shell and its two complete unary subtrees.
// Refuse drift in the archive layout rather than guessing node positions.
Entry decode(const std::vector<std::string>& f, const Problem& problem, std::size_t dims) {
    auto left = parseExpression(f[3], dims, {}, limits);
    auto right = parseExpression(f[4], dims, {}, limits);
    auto expr = parseExpression(f[7], dims, {}, limits);
    auto n = expr.nodes();
    const auto a = left.nodeCount(), b = right.nodeCount();
    require(n.size() == a + b + 7, "unexpected size");
    const auto rebuilt = materialize(left, right, {n[0].constantValue(), n[1].constantValue(),
                                                 n[a + 4].constantValue()}, dims);
    require(expr.sameRepresentation(rebuilt), "affine shell differs");
    Signature s{left.nodes().back().kind(), right.nodes().back().kind()};
    for (auto k : s) require(expressionArity(k) == 1, "expected unary roots");
    std::sort(s.begin(), s.end());
    auto loss = problem->measure(problem->checkedExpression(expr)).loss;
    require(loss.state() == FitnessState::Valid && std::isfinite(loss.score()) &&
            std::abs(loss.score() - std::stod(f[6])) <= 2e-12, "invalid initial loss");
    return {std::stoul(f[1]), std::stoul(f[2]), {expr, loss.score(), expr.toString()}, s, a, b};
}

Expression withScales(const Entry& e, Result& work, std::size_t& leftSize) {
    const auto& original = e.initial.expression;
    auto n = original.nodes();
    // Insert right to left to preserve the original offsets.
    unsigned count = 0;
    bool leftChanged = false;
    for (auto [start, size] : {std::pair{e.leftSize + 5, e.rightSize},
                               std::pair{std::size_t{2}, e.leftSize}}) {
        const auto root = n.begin() + start + size - 1;
        if (std::any_of(n.begin() + start, root, [](const auto& node) {
                return node.kind() == ExpressionKind::Constant;
            })) continue;
        n.insert(root, {ExpressionNode::constant(1.0), ExpressionNode::binary(ExpressionKind::Multiply)});
        if (start == 2) leftChanged = true;
        ++count;
    }
    try {
        Expression scaled(n, original.variableCount(), limits);
        work.inserted += count;
        if (leftChanged) leftSize += 2;
        return scaled;
    } catch (const std::length_error&) {
        ++work.skipped;
        return original;
    }
}

struct Policy {
    std::string name;
    bool lm, expand, diverse;
    unsigned k;
    bool restrictInner = false;
};
const std::vector<Policy> policies{
    {"C20", false, false, false, 20}, {"LM20", true, false, false, 20},
    {"LM1", true, false, false, 1}, {"LM2", true, false, false, 2},
    {"LM2scale", true, true, false, 2}, {"LMdiv", true, false, true, 2},
    {"LMdivScale", true, true, true, 2}, {"CdivScale", false, true, true, 2},
    {"S1", true, false, false, 1, true}, {"S2", true, false, false, 2, true},
    {"S2scale", true, true, false, 2, true}, {"Sdiv", true, false, true, 2, true},
    {"SdivScale", true, true, true, 2, true}
};

Result run(const Policy& p, const std::vector<Entry>& pool, const Problem& problem) {
    const auto t = std::clock();
    const auto wall = Clock::now();
    const auto& first = pool.front();
    Result out{first.initial, first.generation, first.rank};
    for (const auto& e : pool) {
        if (out.fits >= p.k) break;
        if (p.diverse && out.fits && e.signature == first.signature) continue;
        auto leftSize = e.leftSize;
        const auto x = p.expand ? withScales(e, out, leftSize) : e.initial.expression;
        ConstantFitConfig cfg;
        cfg.lower = -2; cfg.upper = 2;
        cfg.initialStep = 0.5; cfg.minimumStep = 1e-8;
        cfg.maxSweeps = 1024; cfg.maxProposals = 2048; cfg.maxLossAttempts = 128;
        if (p.lm) cfg.method = ConstantFitMethod::LevenbergMarquardt;
        TrainingObjective objective(problem, cfg.maxLossAttempts);
        // Fit the affine coefficients and at most one literal per term.
        // This is a fixed mask, never an optimizer retry or a rank test.
        std::vector<std::size_t> selected;
        if (p.restrictInner) {
            const auto nodes = x.nodes();
            selected = {0, 1};
            auto first = [&](std::size_t start, std::size_t end) {
                for (auto i = start; i < end; ++i) {
                    if (nodes[i].kind() == ExpressionKind::Constant) {
                        selected.push_back(i);
                        break;
                    }
                }
            };
            first(2, 2 + leftSize);
            selected.push_back(4 + leftSize);
            first(5 + leftSize, nodes.size() - 2);
        }
        auto fit = p.restrictInner ? fitSelectedConstants(x, objective, selected, cfg)
                                   : fitConstants(x, objective, cfg);
        require(fit.startingLoss.state() == FitnessState::Valid &&
                fit.startingLoss.score() == e.initial.loss, "changed starting loss");
        require(fit.lossAttempts <= cfg.maxLossAttempts && fit.loss.state() == FitnessState::Valid,
                "invalid fit");
        const auto checked = problem->checkedExpression(fit.expression);
        auto loss = problem->measure(checked).loss;
        require(loss.state() == FitnessState::Valid && std::isfinite(loss.score()) &&
                loss.score() == fit.loss.score(), "rescore mismatch");
        ++out.fits;
        out.calls += fit.lossAttempts;
        out.jacobians += fit.optimizerWork.jacobianEvaluations;
        out.solves += fit.optimizerWork.linearSolves;
        out.stops += std::to_string(e.generation) + "/" + std::to_string(e.rank) + "=" +
            (fit.optimizerStop ? genetik_rational_detail::lmStopName(*fit.optimizerStop)
                               : constantFitStopName(fit.stop)) + ",";
        Scored current{checked, loss.score(), checked.toString()};
        if (better(current, out.best)) {
            out.best = std::move(current);
            out.generation = e.generation;
            out.rank = e.rank;
        }
    }
    out.cpu = double(std::clock() - t) / CLOCKS_PER_SEC;
    out.wall = std::chrono::duration<double>(Clock::now() - wall).count();
    return out;
}

bool earlier(const Entry& a, const Entry& b) {
    if (better(a.initial, b.initial)) return true;
    if (better(b.initial, a.initial)) return false;
    return std::tie(a.generation, a.rank) < std::tie(b.generation, b.rank);
}
} // namespace

int main(int argc, char** argv) try {
    if (argc == 2 && std::string(argv[1]) == "--score") {
        std::string line;
        std::cout << std::setprecision(17);
        while (std::getline(std::cin, line)) {
            const auto f = splitTab(line);
            require(f.size() == 2, "expected seed and expression");
            const auto seed = std::stoull(f[0]);
            const auto e = parseExpression(f[1], dimensionsFor(familyFor(seed)), {}, limits);
            std::cout << seed << '\t' << score(e, rows(seed, 128, seed + 0x10000, false))
                      << '\t' << score(e, rows(seed, 256, seed + 0x20000, false))
                      << '\t' << score(e, rows(seed, 256, seed + 0x30000, true)) << '\n';
        }
        return 0;
    }
    require(argc == 2 || argc == 3, "usage: probe trials.tsv [rotation]");
    const auto offset = argc == 3 ? std::stoul(argv[2]) % policies.size() : 0;
    const auto start = std::clock();
    std::ifstream input(argv[1]);
    std::string line;
    require(bool(std::getline(input, line)), "bad input");
    std::map<std::uint64_t, std::vector<std::vector<std::string>>> groups;
    while (std::getline(input, line)) {
        auto f = splitTab(line);
        require(f.size() == 8 && f[5] == "ok", "unexpected trial");
        groups[std::stoull(f[0])].push_back(f);
    }
    require(groups.size() == 4, "expected 4 trajectories");
    std::map<std::uint64_t, std::vector<Result>> final;
    for (auto& [seed, entries] : groups) {
        auto train = rows(seed, 128, seed + 0x10000, false);
        auto prob = RegressionProblem::create(train, limits);
        std::vector<Entry> all, winners;
        std::set<std::pair<std::size_t, std::size_t>> seen;
        for (auto& f : entries) {
            const auto& e = all.emplace_back(decode(f, prob, train.front().inputs.size()));
            require(e.generation >= 1 && e.generation <= 20 && e.rank >= 1 && e.rank <= 8 &&
                    seen.emplace(e.generation, e.rank).second, "bad trial index");
        }
        require(seen.size() == 160, "incomplete trials");
        std::sort(all.begin(), all.end(), earlier);
        std::set<std::size_t> generations;
        for (const auto& e : all)
            if (generations.insert(e.generation).second) winners.push_back(e);
        // Keep 20-arm comparisons on exactly one frozen pair per generation.
        // Top-two comparators have access to the same full 160-entry archive.
        for (std::size_t i = 0; i < policies.size(); ++i) {
            const auto& p = policies[(i + offset) % policies.size()];
            final[seed].push_back(run(p, p.k == 2 ? all : winners, prob));
        }
    }
    std::cerr << "through_selection_cpu=" << double(std::clock() - start) / CLOCKS_PER_SEC << '\n';
    std::cout << "seed\tarm\tgeneration\trank\tfits\tscales\tskipped\tloss_attempts\tjacobians\tlinear_solves"
                 "\tcpu_s\twall_s\ttraining_mse\tinterpolation_mse\textrapolation_mse\tnodes\tdepth"
                 "\texpression\tstops\n" << std::setprecision(17);
    for (const auto& [seed, results] : final) {
        auto train = rows(seed, 128, seed + 0x10000, false);
        auto interp = rows(seed, 256, seed + 0x20000, false);
        auto extrap = rows(seed, 256, seed + 0x30000, true);
        for (std::size_t i = 0; i < results.size(); ++i) {
            const auto& r = results[i];
            const auto& e = r.best.expression;
            std::cout << seed << '\t' << policies[(i + offset) % policies.size()].name << '\t' << r.generation << '\t' << r.rank << '\t'
                      << r.fits << '\t' << r.inserted << '\t' << r.skipped << '\t' << r.calls << '\t'
                      << r.jacobians << '\t' << r.solves << '\t' << r.cpu << '\t' << r.wall << '\t'
                      << score(e, train) << '\t' << score(e, interp) << '\t' << score(e, extrap) << '\t'
                      << e.nodeCount() << '\t' << e.depth() << '\t' << r.best.text << '\t' << r.stops << '\n';
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
