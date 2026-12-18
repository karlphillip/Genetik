#include <ConstructiveInitializer.hpp>

bool constructive_initializer_provider_present() {
    ExpressionGrammar grammar;
    ConstructiveInitializerConfig config;
    return static_cast<bool>(constructiveInitialExpressionProvider(grammar, config));
}
