#include "experiment.hpp"
#include <iostream>
int main() {
 for (size_t seed=42518001; seed<=42518096; ++seed)
    comparison::propose(3,seed,true,{31,8,2},[&](const auto&, auto i,auto j,auto op,auto f){
        if(!i && j==1 && f==ExpressionKind::Sin)
             std::cout << seed << '\t' << (op==ExpressionKind::Multiply?"mul":op==ExpressionKind::Add?"add":"sub") << '\n';
    });
}
