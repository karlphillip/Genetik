#include <ConstructiveInitializer.hpp>

int constructive_initializer_translation_unit_b() {
    ExpressionGrammar grammar;
    ConstructiveInitializerConfig config;
    const auto provider = constructiveInitialExpressionProvider(grammar, config);
    return provider ? 1 : 0;
}
