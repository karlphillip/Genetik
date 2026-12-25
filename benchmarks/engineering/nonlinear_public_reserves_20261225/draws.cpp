#include "experiment.hpp"
#include <charconv>
#include <iostream>
int main(int argc, char** argv) {
 const bool allPairs=argc==4 && std::string(argv[1])=="--all";
 std::uint64_t first=42518001, count=96;
 if (allPairs) {
     auto parse=[](const char* text) {
         std::uint64_t value{};
         const std::string s(text);
         auto [end,error]=std::from_chars(s.data(),s.data()+s.size(),value);
         if(error!=std::errc{} || end!=s.data()+s.size()) throw std::invalid_argument("bad draw range");
         return value;
     };
     first=parse(argv[2]); count=parse(argv[3]);
     std::cout << "seed\ti\tj\toperator\n";
 }
 else if(argc!=1) throw std::invalid_argument("usage: draws [--all FIRST COUNT]");
 for (size_t seed=first; seed<first+count; ++seed)
    comparison::propose(3,seed,true,{31,8,2},[&](const auto&, auto i,auto j,auto op,auto f){
        if(allPairs && f==ExpressionKind::Sin)
             std::cout << seed << '\t' << i << '\t' << j << '\t'
                       << (op==ExpressionKind::Multiply?"mul":op==ExpressionKind::Add?"add":"sub") << '\n';
        else if(!i && j==1 && f==ExpressionKind::Sin)
             std::cout << seed << '\t' << (op==ExpressionKind::Multiply?"mul":op==ExpressionKind::Add?"add":"sub") << '\n';
    });
}
