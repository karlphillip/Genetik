// Verify the compiled scorer dispatch without generating rows or running fits.
#define GENETIK_RENAME_MAIN
#include "guard.cpp"
#undef GENETIK_RENAME_MAIN

int main() {
    for (std::uint64_t i = 0; i < 96; ++i) {
        if ((i < 24 && familyFor(42517001 + i) != "log_radical") ||
            familyFor(42518001 + i) != "exp_product3") {
            return 1;
        }
    }
    for (auto seed : {42517000, 42517025, 42518000, 42518097, 31417001, 31418001}) {
        try {
            (void)familyFor(seed);
            return 2;
        } catch (const std::invalid_argument&) {
        }
    }
    std::cout << "verified 120 scheduled IDs and six exclusion controls\n";
}
