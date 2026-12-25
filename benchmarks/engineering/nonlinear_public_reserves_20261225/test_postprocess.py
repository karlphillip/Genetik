import json
import math
import unittest

from postprocess import json_safe


class JsonSafeTest(unittest.TestCase):
    def test_nonfinite_diagnostics_remain_explicit_and_json_valid(self):
        value = {"wide": math.inf, "nested": [math.nan, -math.inf, 1.0]}
        converted = json_safe(value)
        self.assertEqual(converted, {
            "wide": "Infinity", "nested": ["NaN", "-Infinity", 1.0]
        })
        self.assertIn('"wide": "Infinity"', json.dumps(converted, allow_nan=False))


if __name__ == "__main__":
    unittest.main()
