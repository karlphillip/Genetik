#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <random>

int main() {
    std::size_t trainingPass = 0, heldOutPass = 0, jointPass = 0;
    double maximumHeldOutMse = 0, totalHeldOutMse = 0;
    for (std::uint64_t dataset = 0; dataset < 40; ++dataset) {
        const auto seed = 142'000'001 + dataset;
        double mse[2]{};
        for (std::size_t split = 0; split < 2; ++split) {
            const std::size_t count = split == 0 ? 128 : 512;
            std::mt19937_64 engine(seed + (split == 0 ? 0 : 100'000));
            std::uniform_real_distribution<double> input(-0.8, 0.8);
            double squared = 0;
            for (std::size_t row = 0; row < count; ++row) {
                const double x = input(engine), y = input(engine);
                const double target = 0.4 * x + std::sin(x * y) - 0.2 * y;
                const double control = 0.4 * x + x * y - 0.2 * y;
                const double residual = target - control;
                squared += residual * residual;
            }
            mse[split] = squared / static_cast<double>(count);
        }
        trainingPass += mse[0] <= 1e-4;
        heldOutPass += mse[1] <= 1e-4;
        jointPass += mse[0] <= 1e-4 && mse[1] <= 1e-4;
        maximumHeldOutMse = std::max(maximumHeldOutMse, mse[1]);
        totalHeldOutMse += mse[1];
    }
    std::cout << "incorrect_control=0.4*x+x*y-0.2*y threshold=1e-4 training=" << trainingPass
              << "/40 heldout=" << heldOutPass << "/40 joint=" << jointPass
              << "/40 max_heldout_mse=" << maximumHeldOutMse
              << " mean_heldout_mse=" << totalHeldOutMse / 40 << '\n';
}
