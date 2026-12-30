"""Unit tests for evaluation math and split leakage guards (synthetic fixtures only)."""
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from src.evaluation.metrics import regression_metrics, state_metrics
from src.evaluation.run_15min_baselines import _best_f1_cutoff
from src.evaluation.splits import (
    assert_household_holdout,
    chronological_split,
    fit_metadata_threshold,
    leave_one_house_out,
)
from src.features.aggregate import FEATURE_COLUMNS, causal_aggregate_features


class EvaluationTests(unittest.TestCase):
    def test_regression_metrics_are_computed_from_predictions(self):
        result = regression_metrics([0.0, 10.0, 20.0], [0.0, 8.0, 24.0])
        self.assertEqual(result["n"], 3)
        self.assertAlmostEqual(result["mae"], 2.0)
        self.assertAlmostEqual(result["rmse"], np.sqrt(20 / 3))
        self.assertAlmostEqual(result["nrmse"], np.sqrt(20 / 3) / 10.0)
        self.assertAlmostEqual(result["energy_error"], 2.0 / 30.0)


    def test_regression_metric_undefined_denominators_are_null(self):
        result = regression_metrics([0.0, 0.0], [0.0, 1.0])
        self.assertIsNone(result["nrmse"])
        self.assertIsNone(result["energy_error"])


    def test_state_metrics_use_strict_threshold_and_report_counts(self):
        result = state_metrics([0.0, 11.0, 12.0, 0.0], [10.0, 10.0, 12.0, 0.0], threshold=10.0)
        self.assertEqual(result["tp"], 1)
        self.assertEqual(result["fp"], 0)
        self.assertEqual(result["fn"], 1)
        self.assertAlmostEqual(result["precision"], 1.0)
        self.assertAlmostEqual(result["recall"], 0.5)
        self.assertAlmostEqual(result["f1"], 2 / 3)


    def test_nonfinite_metrics_are_rejected_instead_of_dropped(self):
        with self.assertRaisesRegex(ValueError, "silently drop"):
            regression_metrics([1.0, np.nan], [1.0, 2.0])


    def test_leave_one_house_out_has_disjoint_households(self):
        folds = leave_one_house_out([1, 2, 5])
        self.assertEqual(len(folds), 3)
        for fold in folds:
            assert_household_holdout(fold["train_houses"], fold["test_houses"])


    def test_chronological_split_has_no_temporal_overlap(self):
        frame = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="15min"),
            "value": range(10),
        })
        train, test = chronological_split(frame, train_fraction=0.7)
        self.assertLess(train.timestamp.max(), test.timestamp.min())
        self.assertEqual((len(train), len(test)), (7, 3))


    def test_metadata_threshold_uses_training_houses_only(self):
        config_path = Path(__file__).resolve().parents[1] / "configs" / "ukdale_appliance_metadata.json"
        metadata = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertEqual(fit_metadata_threshold(metadata, "microwave", [1, 2]), 200.0)
        self.assertEqual(fit_metadata_threshold(metadata, "microwave", [1, 5]), 110.0)
        self.assertIsNone(fit_metadata_threshold(metadata, "toaster", [2, 5]))


    def test_household_overlap_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "household leakage"):
            assert_household_holdout([1, 2], [2])

    def test_aggregate_features_do_not_use_future_readings(self):
        frame = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=3, freq="15min", tz="UTC"),
            "aggregate_active_w": [10.0, 20.0, 9000.0],
            "target_power": [1.0, 2.0, 3.0],
        })
        changed_future = frame.copy()
        changed_future.loc[2, "aggregate_active_w"] = 1.0
        first = causal_aggregate_features(frame)
        second = causal_aggregate_features(changed_future)
        self.assertTrue(first.loc[:1, "aggregate_roll_mean_1h_w"].equals(second.loc[:1, "aggregate_roll_mean_1h_w"]))
        self.assertNotIn("target_power", FEATURE_COLUMNS)

    def test_aggregate_rolls_use_elapsed_time_not_row_count(self):
        frame = pd.DataFrame({
            "timestamp": pd.to_datetime(["2024-01-01T00:00Z", "2024-01-01T00:15Z", "2024-01-01T02:00Z"]),
            "aggregate_active_w": [10.0, 20.0, 900.0],
        })
        features = causal_aggregate_features(frame)
        self.assertAlmostEqual(features.loc[2, "aggregate_roll_mean_1h_w"], 900.0)

    def test_alert_cutoff_is_chosen_from_calibration_scores_and_tie_breaks_high(self):
        cutoff = _best_f1_cutoff(np.array([True, False, False, True]), np.array([0.9, 0.8, 0.7, 0.6]))
        self.assertEqual(cutoff, 0.8)


if __name__ == "__main__":
    unittest.main()
