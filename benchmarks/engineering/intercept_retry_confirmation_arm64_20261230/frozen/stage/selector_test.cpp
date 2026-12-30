#include "rescue.hpp"
#include <iostream>
#include <limits>
#include <string>

using Inputs = std::array<rescue::Start, 8>;
using rescue::choose;
using rescue::Mode;

void check(bool value) {
    if (!value)
        throw std::runtime_error("selector check failed");
}
template <typename F> void rejects(F call) {
    try {
        call();
    } catch (const std::invalid_argument&) {
        return;
    }
    throw std::runtime_error("invalid input accepted");
}

int main(int argc, char** argv) {
    Inputs s{};
    for (unsigned mask = 0; mask < 256; ++mask) {
        std::size_t spent = 0;
        std::size_t count = 0;
        std::optional<std::size_t> expected;
        for (std::size_t i = 0; i < s.size(); ++i) {
            const bool eligible = (mask & (1u << i)) != 0;
            s[i] = {eligible ? 128u : 7u, double(8 - i)};
            spent += s[i].attempts;
            if (eligible) {
                ++count;
                expected = i;
            }
        }
        check(choose(s, spent, false, Mode::ranked, 0) == expected);
        check(!choose(s, spent, true, Mode::ranked, 0));
        check(!choose(s, spent, true, Mode::uniform, 0));
        std::array<unsigned, 8> freq{};
        for (unsigned draw = 0; draw < 840; ++draw) {
            auto result = choose(s, spent, false, Mode::uniform, draw);
            check(bool(result) == bool(count));
            if (result)
                ++freq[*result];
        }
        for (std::size_t i = 0; i < s.size(); ++i)
            check(freq[i] == (s[i].attempts == 128 ? 840 / count : 0));
    }
    s.fill({128, 1.0});
    check(choose(s, 1024, false, Mode::ranked, 839) == 0);
    check(!choose(s, 1025, false, Mode::ranked, 0));
    check(!choose(s, 1152, false, Mode::uniform, 839));
    rejects([&] { choose(s, 1153, false, Mode::uniform, 0); });
    rejects([&] { choose(s, 1023, false, Mode::ranked, 0); });
    rejects([&] { choose(s, 1024, false, Mode::uniform, 840); });
    s[0].relative = std::numeric_limits<double>::quiet_NaN();
    s[1].relative = std::numeric_limits<double>::infinity();
    s[2].relative = -0.1;
    check(choose(s, 1024, false, Mode::ranked, 0) == 3);
    check(choose(s, 1024, false, Mode::uniform, 0) == 3);
    s[0].attempts = 129;
    rejects([&] { choose(s, 1024, false, Mode::ranked, 0); });
    s.fill({1, 1.0});
    rejects([&] { choose(s, 137, false, Mode::ranked, 0); });
    if (argc == 1) {
        std::cout << "selector tests passed\n";
        return 0;
    }
    check(argc == 2 && std::string(argv[1]) == "replay");
    // Audit interface receives no law, case ID or test scores.
    std::size_t spent;
    bool admitted;
    while (std::cin >> spent >> admitted) {
        for (auto& start : s)
            check(bool(std::cin >> start.attempts >> start.relative));
        const auto pick = choose(s, spent, admitted, Mode::ranked, 0);
        std::cout << (pick ? int(*pick) : -1) << '\n';
    }
    check(std::cin.eof());
}
