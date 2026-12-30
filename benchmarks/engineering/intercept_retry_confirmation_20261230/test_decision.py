"""Isolated decision tests. No training records or worker required."""

import unittest

from decision import DIGEST, check_records, check_summary, gates, paired_p


def comparison(wins, size=768):
    return {
        "wins": wins,
        "ties": size - wins,
        "losses": 0,
        "net": wins,
        "exact_two_sided_mcnemar_p": paired_p(wins, 0),
    }


def fixture():
    common = {"disposable": False, "incomplete": False}
    summary = {
        "panel": {**common, "cases": 768},
        "training_measurement": {
            **common,
            "training_cases": 768,
            "scheduled_calls": 2304,
            "actual_calls": 2304,
            "schedule_sha256": DIGEST,
            "outer_cpu_limit_seconds": 900,
            "outer_elapsed_limit_seconds": 1350,
            "child_cpu_limit_seconds": 3,
            "child_elapsed_limit_seconds": 10,
            "address_space_limit_bytes": 512 * 1024**2,
            "process_tree_cpu_seconds": 600,
            "elapsed_seconds": 608,
        },
        "scoring_measurement": {
            **common,
            "cases": 768,
            "policy_rows": 3072,
            "threshold": 1e-24,
        },
        "preservation": {
            p: {
                "all_prefixes_intact": True,
                "lost_N_proofs": 0,
                "lost_N_strict": 0,
                "new_invalid_rows": 0,
            }
            for p in "SU"
        },
        "counts": {p: {"invalid_rows": 0} for p in "NSU"},
        "paired": {"S_vs_N_proof": comparison(12), "S_vs_U_proof": comparison(9)},
        "genuine_nonzero_root_offset": {"S_vs_N": comparison(12, 384)},
        "cpu": {"ratios": {"S_over_N": 1.15}},
        "holm_proof_p_values_S_comparisons": {"S_vs_N": 2**-10, "S_vs_U": 2**-8},
    }
    audit = {
        "schedule_sha256": DIGEST,
        "cases": 768,
        "run_calls": 2304,
        "score_rows": 3072,
        "attempt_cap_violations": 0,
        "retry_counts": {"S": 195, "U": 195},
        "all_prefixes_preserved": True,
        "all_training_and_score_bindings_valid": True,
        "paired": {"S_vs_N_proof": comparison(12), "S_vs_U_proof": comparison(9)},
        "genuine_nonzero_root_offset": {"S_vs_N_strict": comparison(12, 384)},
        "S_over_N_cpu": 1.15,
    }
    return summary, audit


class Confirmation(unittest.TestCase):
    def test_inclusive_boundaries(self):
        self.assertEqual(check_summary(*fixture())["status"], "pass")

    def test_historical_probabilities(self):
        self.assertEqual(
            gates((8, 0), (6, 0), 14, 1.026)["holm"],
            {"S_vs_N": 0.015625, "S_vs_U": 0.03125},
        )
        self.assertEqual(paired_p(6, 1), 0.125)
        self.assertEqual(paired_p(0, 0), 1.0)

    def test_both_effect_sizes_required(self):
        for n, u in [(11, 9), (12, 8)]:
            self.assertEqual(gates((n, 0), (u, 0), 12, 1.0)["status"], "fail")

    def test_random_control_significance_required(self):
        self.assertEqual(gates((25, 0), (25, 16), 30, 1)["status"], "fail")

    def test_guardrails(self):
        for hits, cpu in [(11, 1.0), (12, 1.151)]:
            self.assertEqual(gates((12, 0), (9, 0), hits, cpu)["status"], "fail")

    def test_incomplete_or_disposable_or_wrong_panel(self):
        for field, value in (
            ("schedule_sha256", "wrong"),
            ("incomplete", True),
            ("disposable", True),
            ("actual_calls", 2303),
            ("process_tree_cpu_seconds", 901),
        ):
            s, a = fixture()
            s["training_measurement"][field] = value
            with self.assertRaises(ValueError):
                check_summary(s, a)

    def test_invalid_or_displaced_output(self):
        for p in "SU":
            for k in ("new_invalid_rows", "lost_N_proofs", "lost_N_strict"):
                s, a = fixture()
                s["preservation"][p][k] = 1
                with self.assertRaises(ValueError):
                    check_summary(s, a)

    def test_mismatched_independent_recount(self):
        s, a = fixture()
        a["paired"]["S_vs_U_proof"] = comparison(11)
        with self.assertRaises(ValueError):
            check_summary(s, a)

    def test_invalid_boundary(self):
        mse = {"train": 0.0, "interpolation": 0.0, "outside": 0.0, "boundary": None}
        with self.assertRaisesRegex(ValueError, "non-finite"):
            check_records([], [{"status": "scored", "mse": mse}], [], set())

    def test_prior_input_or_wrong_order(self):
        plan = [{"case": 1, "order": "USN"}]
        rows = [
            {
                "type": "run",
                "case": 1,
                "policy": p,
                "train_sha256": "training",
                "process_cpu_seconds": 1,
                "elapsed_seconds": 1,
            }
            for p in "USN"
        ]
        for records, prior in [(rows, {"training"}), (rows[::-1], set())]:
            with self.assertRaises(ValueError):
                check_records(records, [], plan, prior)


if __name__ == "__main__":
    unittest.main()
