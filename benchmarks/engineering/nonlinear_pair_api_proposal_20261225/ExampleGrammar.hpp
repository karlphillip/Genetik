#pragma once
#include "NonlinearPairRegression.hpp"

// This example permits every operator in the fixed dictionary.
inline ExpressionGrammar exampleGrammar() {
    using K = ExpressionKind;
    ExpressionGrammar grammar;
    grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Sin, K::Cos, K::Log, K::Sqrt, K::Exp};
    return grammar;
}
