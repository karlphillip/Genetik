"""Pure deterministic numerical scoring rules for the engineering benchmark."""
THRESHOLDS=(1e-4,1e-6,1e-8,1e-12)

def joint_recovery(training_mse, interpolation_mse, tolerance):
    return training_mse <= tolerance and interpolation_mse <= tolerance

def normalized_rmse(mse, training_target_rms):
    if training_target_rms <= 0:
        return float('inf')
    return (mse ** 0.5) / training_target_rms
