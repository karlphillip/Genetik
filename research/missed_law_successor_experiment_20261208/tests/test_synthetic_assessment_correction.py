import importlib.util
from pathlib import Path
import tempfile
import unittest

STUDY = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("prepare_corrected_assessment", STUDY / "source/prepare_corrected_assessment.py")
wrapper = load("check_runner_export", STUDY / "source/check_runner_export.py")


class AssessmentFixtureTests(unittest.TestCase):
    def test_old_fixture_exposes_247_overlaps_and_new_fixture_is_disjoint(self):
        train = STUDY / "inputs/synthetic-train.csv"
        old = STUDY / "inputs/synthetic-assessment.csv"
        with tempfile.TemporaryDirectory() as temp:
            corrected = Path(temp) / "corrected.csv"
            fixture.write(corrected)
            result = fixture.validate(train, old, corrected)
        self.assertEqual(result["historical_train_assessment_overlap"], 247)
        self.assertEqual(result["corrected_assessment_rows"], 256)
        self.assertEqual(result["corrected_assessment_unique_tuples"], 256)
        self.assertEqual(result["corrected_train_assessment_overlap"], 0)

    def test_campaign_export_completion_comes_from_bounded_receipt(self):
        case = STUDY / "outputs/synthetic-case-01"
        result = wrapper.check(case / "candidate-outputs.json", case / "bounded-result-runner.json",
                               expected_run_id="synthetic-successor-representative-20261208")
        self.assertEqual(result["receipt_status"], "completed")
        self.assertEqual(result["search_stop"], "cancelled")


if __name__ == "__main__":
    unittest.main()
