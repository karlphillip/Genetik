// Verify the compiled scorer dispatch without generating rows or running fits.
#define GENETIK_RENAME_MAIN
#include "base.cpp"
#undef GENETIK_RENAME_MAIN

int main() {
    for (std::uint64_t i = 0; i < 36; ++i) {
        if (familyFor(31417001 + i) != "log_radical" ||
            familyFor(31418001 + i) != "exp_product3") {
            return 1;
        }
    }
    for (auto seed : {31417000, 31417037, 31418000, 31418037, 2026129401, 2026129527}) {
        try {
            (void)familyFor(seed);
            return 2;
        } catch (const std::invalid_argument&) {
        }
    }
    std::cout << "verified 72 scheduled IDs and six exclusion controls\n";
}
