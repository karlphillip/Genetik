#define GENETIK_JOINT_FEATURE_SELECTION_NO_MAIN
#include "source/joint_feature_selection.cpp"
#include <ConstructiveInitializer.hpp>

#include <cstdlib>
#include <iostream>

int main() {
    setenv("GENETIK_CONSTRUCTOR_FEATURE_NODES", "6", 1);
    setenv("GENETIK_CONSTRUCTOR_FEATURE_POOL", "320", 1);
    setenv("GENETIK_CONSTRUCTOR_PRODUCT_RETAIN", "96", 1);
    setenv("GENETIK_RANDOM_PAIR_FRACTION", "0.25", 1);
    for (const int workloadId : {4, 5, 8}) {
        const auto workload = makeWorkload(workloadId);
        for (const std::uint64_t seed : {95001, 95002, 95101, 95102}) {
            auto old = buildJointCandidates(*workload.training, workload.grammar, false,
                                            seed, 2, 4, 0.0);
            ConstructiveInitializerConfig config;
            config.seed = seed;
            auto provider = constructiveInitialExpressionProvider(workload.grammar, config);
            const auto candidate = provider(*workload.training, 2, config.maximumWorkUnits);
            if (old.batch.status != candidate.status ||
                old.batch.workUnits != candidate.workUnits ||
                old.batch.expressions.size() != candidate.expressions.size()) {
                std::cerr << "metadata mismatch workload=" << workloadId << " seed=" << seed << '\n';
                return 1;
            }
            for (std::size_t i = 0; i < candidate.expressions.size(); ++i) {
                if (old.batch.expressions[i].toString() != candidate.expressions[i].toString()) {
                    std::cerr << "expression mismatch workload=" << workloadId << " seed=" << seed
                              << " index=" << i << '\n';
                    return 2;
                }
            }
        }
    }
    std::cout << "12 provider batches matched the preserved implementation exactly.\n";
}
