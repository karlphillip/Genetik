// Standalone strict-FP diagnostic for constructor allocations and ownership.
#define main equation_discovery_driver_main
#include "driver.cpp"
#undef main

#include <atomic>
#include <cstdlib>
#include <new>
#include <sys/resource.h>

namespace allocation_tracking {
struct alignas(std::max_align_t) Header { std::size_t requested; };
std::atomic<std::size_t> live{0};
std::atomic<std::size_t> peak{0};
void record(std::size_t value) {
    auto old = peak.load(std::memory_order_relaxed);
    while (old < value && !peak.compare_exchange_weak(old, value, std::memory_order_relaxed)) {}
}
void* allocate(std::size_t requested) {
    const auto size = requested == 0 ? 1 : requested;
    if (size > std::numeric_limits<std::size_t>::max() - sizeof(Header)) throw std::bad_alloc();
    auto* header = static_cast<Header*>(std::malloc(sizeof(Header) + size));
    if (!header) throw std::bad_alloc();
    header->requested = size;
    const auto current = live.fetch_add(size, std::memory_order_relaxed) + size;
    record(current);
    return header + 1;
}
void release(void* pointer) noexcept {
    if (!pointer) return;
    auto* header = static_cast<Header*>(pointer) - 1;
    live.fetch_sub(header->requested, std::memory_order_relaxed);
    std::free(header);
}
} // namespace allocation_tracking

void* operator new(std::size_t size) { return allocation_tracking::allocate(size); }
void* operator new[](std::size_t size) { return allocation_tracking::allocate(size); }
void operator delete(void* pointer) noexcept { allocation_tracking::release(pointer); }
void operator delete[](void* pointer) noexcept { allocation_tracking::release(pointer); }
void operator delete(void* pointer, std::size_t) noexcept { allocation_tracking::release(pointer); }
void operator delete[](void* pointer, std::size_t) noexcept { allocation_tracking::release(pointer); }

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: initializer_lifetime_diagnostic WORKLOAD[0..7] DATASET_SEED\n";
        return 2;
    }
    const auto workload = static_cast<std::size_t>(std::stoull(argv[1]));
    const auto seed = std::stoull(argv[2]);
    if (workload >= std::size(specs)) return 2;
    const auto law = makeLaw(workload, seed);
    const auto count = workload == 7 ? std::size_t{256} : std::size_t{128};
    const auto train = rows(workload, law, count, seed + 0x10000, false);
    const auto problem = RegressionProblem::create(train, {31, 8, 2});
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Divide, ExpressionKind::Sin, ExpressionKind::Cos,
                         ExpressionKind::Exp, ExpressionKind::Log, ExpressionKind::Sqrt};
    grammar.initialMaxDepth = 5;
    ConstructiveInitializerConfig config;
    config.seed = seed ^ 0x719f4c27ULL;

    const auto baseline = allocation_tracking::live.load(std::memory_order_relaxed);
    allocation_tracking::peak.store(baseline, std::memory_order_relaxed);
    const auto cpuStart = std::clock();
    const auto wallStart = std::chrono::steady_clock::now();
    auto built = genetik_constructive_detail::buildJointCandidates(*problem, grammar, config.seed, 2, config);
    const double cpu = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
    const double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - wallStart).count();
    const auto livePeak = allocation_tracking::peak.load(std::memory_order_relaxed);
    rusage usage{};
    getrusage(RUSAGE_SELF, &usage);
    std::cout << std::setprecision(17) << "workload=" << specs[workload].name
              << " seed=" << seed << " dimensions=" << problem->dimensions()
              << " rows=" << problem->sampleCount() << " status=" << built.batch.status
              << " work=" << built.batch.workUnits << " work_estimate=" << built.stats.estimatedWork
              << " features=" << built.stats.valid << " feature_rows=" << built.stats.featureRows
              << " pair_count=" << built.stats.estimatedPairCount
              << " pair_samples=" << built.stats.compositionAttempts
              << " expressions=" << built.batch.expressions.size()
              << " workspace_estimate=" << built.stats.estimatedWorkspaceBytes
              << " feature_peak_estimate=" << built.stats.peakFeatureBytes
              << " cpu_seconds=" << cpu << " elapsed_seconds=" << elapsed
              << " tracked_live_baseline_bytes=" << baseline
              << " tracked_peak_live_bytes=" << livePeak
              << " tracked_peak_delta_bytes=" << (livePeak >= baseline ? livePeak - baseline : 0)
              << " process_max_rss_kib=" << usage.ru_maxrss;
    for (std::size_t i = 0; i < built.batch.expressions.size(); ++i)
        std::cout << " expression" << i << "=" << built.batch.expressions[i].toString();
    std::cout << '\n';
}
