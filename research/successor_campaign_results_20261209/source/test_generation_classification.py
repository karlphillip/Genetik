#!/usr/bin/env python3
"""Regression for generation-ID publication boundary semantics."""
import importlib.util
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "screen_saved_observations", HERE / "screen_saved_observations.py")
SCREEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCREEN)


class GenerationClassificationTests(unittest.TestCase):
    def test_initial_generation_is_labeled_initial_snapshot(self):
        self.assertEqual(SCREEN.generation_classification(0, 40, 41), "initial_snapshot")

    def test_last_published_generation_includes_counter_value(self):
        self.assertEqual(SCREEN.generation_classification(40, 40, 41), "published")

    def test_immediately_following_attempt_is_unpublished(self):
        self.assertEqual(SCREEN.generation_classification(41, 40, 41),
                         "unpublished_attempt")

    def test_generation_beyond_attempt_counter_is_unknown(self):
        self.assertEqual(SCREEN.generation_classification(42, 40, 41), "unknown")


if __name__ == "__main__":
    unittest.main()
