#include "NonlinearPairRegression.hpp"

// Link from an independent translation unit to exercise header-only use.
const char* reasonInSecondUnit(NonlinearPairFitReason reason) {
    return nonlinearPairFitReasonName(reason);
}
