import unittest
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nilm_paper.preprocessing import (
    RF_FEATURES, add_causal_features, chronological_split, resample_15min,
    sequence_indices, stratum_zscores,
)
from nilm_paper.train import _regression_metrics


def sample_frame(n=800):
    ts = pd.date_range("2024-01-01", periods=n, freq="min")
    a = 100 + np.sin(np.arange(n) / 7) * 8
    b = 20 + (np.arange(n) % 31 == 0) * 25
    return pd.DataFrame({
        "timestamp": ts, "aggregate": a + b,
        "label": np.where(a > b, "a", "b"), "is_anomaly": (b > 30).astype(int),
        "ch_a": a, "ch_b": b,
    })


class PaperPreprocessingTests(unittest.TestCase):
    def test_resamples_to_fifteen_minutes_and_keeps_channels(self):
        out = resample_15min(sample_frame())
        delta = pd.to_datetime(out.timestamp).diff().dropna()
        self.assertTrue((delta == pd.Timedelta(minutes=15)).all())
        self.assertIn("dominant_power", out)
        self.assertEqual(out.iloc[0].label, "a")

    def test_feature_definitions_are_causal(self):
        raw = sample_frame(100)
        feat = add_causal_features(raw)
        changed = raw.copy()
        changed.loc[80:, "aggregate"] += 1000
        later = add_causal_features(changed)
        np.testing.assert_allclose(feat.loc[:79, RF_FEATURES], later.loc[:79, RF_FEATURES])

    def test_chronological_holdout_and_forecast_targets_do_not_cross(self):
        frame = add_causal_features(resample_15min(sample_frame()))
        train, test, cut = chronological_split(frame)
        self.assertLess(train.index.max(), test.index.min())
        tr, te = sequence_indices(len(frame), cut, history=24, horizon=24)
        self.assertTrue(all(target < cut for _, target in tr))
        self.assertTrue(all(target >= cut for _, target in te))

    def test_anomaly_stratum_statistics_are_train_only(self):
        frame = add_causal_features(resample_15min(sample_frame(8000)))
        train, test, _ = chronological_split(frame)
        _, z1 = stratum_zscores(train, test)
        altered = test.copy()
        altered["aggregate"] += 5000
        _, z2 = stratum_zscores(train, altered)
        self.assertTrue(np.all(z2 > z1))
        self.assertTrue(np.isfinite(z1).all())

    def test_duplicate_timestamps_are_rejected(self):
        frame = sample_frame(10)
        frame.loc[5, "timestamp"] = frame.loc[4, "timestamp"]
        with self.assertRaises(ValueError):
            resample_15min(frame)

    def test_regression_metrics_use_rmse_mae_mean_normalisation_and_net_energy(self):
        metrics = _regression_metrics(np.array([1.0, 3.0]), np.array([2.0, 2.0]))
        self.assertEqual(metrics["rmse_w"], 1.0)
        self.assertEqual(metrics["mae_w"], 1.0)
        self.assertEqual(metrics["nrmse_by_mean"], 0.5)
        self.assertEqual(metrics["energy_error_fraction"], 0.0)


if __name__ == "__main__":
    unittest.main()
