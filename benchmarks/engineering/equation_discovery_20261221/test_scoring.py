import math
import unittest
from scoring import THRESHOLDS,joint_recovery,normalized_rmse

class ScoringTests(unittest.TestCase):
    def test_joint_thresholds_are_deterministic(self):
        self.assertEqual(THRESHOLDS,(1e-4,1e-6,1e-8,1e-12))
        self.assertTrue(joint_recovery(1e-9,1e-9,1e-8))
        self.assertFalse(joint_recovery(1e-9,1.0001e-8,1e-8))
        self.assertFalse(joint_recovery(1e-3,1e-9,1e-4))
    def test_normalization_uses_training_scale(self):
        self.assertAlmostEqual(normalized_rmse(0.25,2.0),0.25)
        self.assertTrue(math.isinf(normalized_rmse(1,0)))
    def test_wrong_trig_control_has_nonzero_numerical_difference(self):
        import math
        z=(0.1,0.35,0.7)
        mse=sum((math.sin(x)-x)**2 for x in z)/len(z)
        self.assertGreater(mse,0.0)

if __name__=='__main__':unittest.main()
