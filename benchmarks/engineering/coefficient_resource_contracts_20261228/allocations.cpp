// Test executable only. No hooks in the implementation. For a synchronous
// native MSE call the first workspace allocation occurs on its first row.
#include "CoefficientReconstruction.hpp"
#include <cstdlib>
#include <iostream>
#include <limits>
#include <new>
#include <stdexcept>

namespace meter {
struct Counts {
    std::size_t calls{}, bytes{}, live{}, peak{}, lastSize{};
};
struct alignas(std::max_align_t) Block {
    std::size_t bytes;
    bool tracked;
};
Counts stat;
bool active;
ExecutionContext* stop;
std::size_t at;
std::size_t fail;

void begin() {
    if (stat.live || active) throw std::logic_error("overlapping measurement");
    stat = {};
    active = true;
}

void* allocate(std::size_t bytes) {
    if (bytes > std::numeric_limits<std::size_t>::max() - sizeof(Block)) throw std::bad_alloc();
    if (active && fail && stat.calls+1 == fail) throw std::bad_alloc();
    auto* p = static_cast<Block*>(std::malloc(sizeof(Block) + bytes));
    if (!p) throw std::bad_alloc();
    p->bytes = bytes;
    p->tracked = active;
    if (active) {
        ++stat.calls;
        stat.lastSize = bytes;
        stat.bytes += bytes;
        stat.live += bytes;
        stat.peak = std::max(stat.peak, stat.live);
        if (stop && at == stat.calls) {
            auto* context = stop;
            stop = nullptr;
            context->requestStop();
        }
    }
    return p + 1;
}

void release(void* ptr) noexcept {
    if (!ptr) return;
    auto* p = static_cast<Block*>(ptr) - 1;
    if (p->tracked) stat.live -= p->bytes;
    std::free(p);
}
} // namespace meter

// Include ordinary C++ new/new[] payloads only. Over-aligned, direct C,
// runtime, stack and allocator-private storage are outside the sample.
void* operator new(std::size_t n) { return meter::allocate(n); }
void* operator new[](std::size_t n) { return meter::allocate(n); }
void operator delete(void* p) noexcept { meter::release(p); }
void operator delete[](void* p) noexcept { meter::release(p); }
void operator delete(void* p, std::size_t) noexcept { meter::release(p); }
void operator delete[](void* p, std::size_t) noexcept { meter::release(p); }

namespace {
using namespace reconstruction;
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

meter::Counts sample(const RegressionProblem& p, const Expression& e, const Config& cfg) {
    meter::begin();
    auto r = reconstructCoefficients(p, e, cfg);
    meter::active = false;
    const auto stats = meter::stat;
    require(r.reason == Reason::improved && r.work.proposals == 8 && r.work.lossCalls == 9,
            "eight-trial sample");
    std::cout << "nodes=" << e.nodeCount() << " rows=" << p.trainingRows().size()
              << " calls=" << stats.calls << " bytes=" << stats.bytes << " peak=" << stats.peak
              << " retained=" << stats.live;
#ifndef PRIOR_VERSION
    std::cout << " estimatedScratch=" << r.work.estimatedScratchBytes
              << " retainedNodes=" << r.work.retainedNodeBytes
              << " units=" << r.work.units.total();
#endif
    std::cout << '\n';
    return stats;
}
} // namespace

int main() try {
    using namespace reconstruction;
    ExpressionGrammar g;
    Config cfg{Policy::combined, g};
    const auto coeffs = parseExpression(
        "(0.500000000000004 + 0.2500000000004) + (0.75000000004 + 1.000000004)", 1);
    const auto limits = ExpressionLimits{31,8,2};
    const auto big = parseExpression(
        "((0.500000000000004 + 0.2500000000004) + (0.75000000004 + 1.000000004)) + "
        "(((x0-x1)+(x1-x2))+((x0-x2)+(x2-x0)) + ((x1-x0)+(x2-x1)))",3,{},limits);
    for (const auto count : {128u, 4096u}) {
        const RegressionProblem wide(std::vector<RegressionRow>(count, {{1.,1.,1.},2.5}), limits);
        require(big.nodeCount()==31, "31-node stress case");
        sample(wide, big, cfg);
    }
    const RegressionProblem p(std::vector<RegressionRow>(128, {{1.}, 2.5}));
    [[maybe_unused]] const auto full = sample(p, coeffs, cfg);
    require(!meter::stat.live, "returned allocations released");
#ifndef PRIOR_VERSION
    // Calibrate the native workspace independently and check the interruption
    // actually landed inside measure, even if a future allocator layout changes.
    meter::begin();
    const auto metrics = p.measure(coeffs);
    meter::active = false;
    require(metrics.loss.state() == FitnessState::Valid && meter::stat.calls == 1 &&
            meter::stat.lastSize == full.lastSize && meter::stat.live == 0,
            "native loss allocation changed");
    ExecutionContext cancel;
    cfg.cancellation = &cancel;
    meter::at = full.calls;
    meter::stop = &cancel;
    {
        meter::begin();
        const auto result = reconstructCoefficients(p, coeffs, cfg);
        meter::active = false;
        require(cancel.stopRequested() && meter::stop == nullptr && result.reason == Reason::cancelled,
                "stop during native loss");
        const auto& w = result.work;
        require(w.lossCalls == 9 && w.lossRows == 9*128 && w.rows == 9*128 && w.proposals == 8 &&
                w.admitted + w.rejected == 7 && !result.trials.back().score,
                "cancelled native pass fully accounted");
        require(!result.replacement && result.source == Source::original &&
                result.selected && result.selected->l2 == result.baseline->l2 &&
                result.baseline->l2 > 0 && result.trials[3].score->l2 == 0,
                "provisional winner escaped on cancellation");
        std::cout << "stop in final loss: " << w.lossRows << " rows, incumbent retained\n";
    }
    require(!meter::stat.live, "cancelled allocations released");
    cfg.cancellation = nullptr;
    meter::fail = full.calls;
    bool propagated = false;
    meter::begin();
    try { (void)reconstructCoefficients(p, coeffs, cfg); }
    catch (const std::bad_alloc&) { propagated = true; }
    meter::active = false;
    require(propagated && !meter::stat.live, "allocation failure must unwind and propagate");
    std::cout << "allocation failure unwound cleanly\n";
#endif
} catch (const std::exception& e) {
    meter::active = false;
    std::cerr << e.what() << '\n';
    return 1;
}
