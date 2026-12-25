#include "dual.hpp"
#include <iostream>
#include <limits>
#include <random>
#include <tuple>

namespace {
void require(bool ok) {
    if (!ok) throw std::runtime_error("ranking contract");
}
using Record = std::tuple<double, std::size_t, std::size_t>;
void check(const reserved::Ranking& got, std::vector<Record>& ref) {
    std::sort(ref.begin(),ref.end());
    require(got.size==std::min<std::size_t>(8,ref.size()) && got.finite==ref.size());
    for (std::size_t k=0;k<got.size;++k) {
        const auto& p=got.entries[k];
        require(ref[k]==Record{p.rounded,p.a,p.b});
    }
}
}
int main() {
    std::mt19937_64 rng(9321);
    for (unsigned round=0; round<1000; ++round) {
        const auto n=round%67;
        std::vector<bool> flags(n);
        for (auto&& f:flags) f=(round%4==0 || (round%4!=1 && rng()%2));
        std::vector<Record> primary, all;
        std::size_t calls=0;
        const auto ranks=reserved::rank(flags,[&](std::size_t i,std::size_t j) {
            ++calls;
            const auto v=(static_cast<double>(rng()%61)-30.0)*1e-15;
            if (rng()%7==0) return std::numeric_limits<double>::quiet_NaN();
            Record r{std::round(v*1e14)/1e14,i,j};
            if(flags[i] && flags[j]) primary.push_back(r);
            all.push_back(r);
            return v;
        });
        require(calls==ranks.projections && calls==n*(n-1)/2);
        check(ranks.original,primary);
        check(ranks.augmented,all);
    }
    try {
        reserved::rank(std::vector<bool>(2001,true),[](auto,auto){return 0.;});
    } catch (const std::length_error&) {
        std::cout << "1000 ranking trials and size limit passed\n";
        return 0;
    }
    throw std::runtime_error("pair cap");
}
