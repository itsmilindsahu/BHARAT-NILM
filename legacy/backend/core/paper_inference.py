"""Streaming inference for the isolated paper-method model bundle."""
from __future__ import annotations

from collections import deque
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch

from nilm_paper.preprocessing import RF_FEATURES, add_causal_features
from nilm_paper.train import LSTMForecaster


class PaperInferenceEngine:
    """Load only paper_v2 artifacts; never overwrites or silently falls back."""
    def __init__(self, model_dir: str | None = None):
        self.model_dir = Path(model_dir) if model_dir else Path(__file__).parents[1] / "artifacts" / "models" / "paper_v2"
        required = ["rf.joblib", "xgboost.joblib", "logreg_anomaly.joblib", "hmm.joblib",
                    "anomaly_baseline.joblib", "lstm.pt", "lstm_scaler.joblib"]
        absent = [name for name in required if not (self.model_dir / name).exists()]
        if absent:
            raise FileNotFoundError(f"Paper-method bundle incomplete at {self.model_dir}: {absent}. Run python -m nilm_paper.train")
        self.rf = joblib.load(self.model_dir / "rf.joblib")
        self.xgb = joblib.load(self.model_dir / "xgboost.joblib")
        self.lr = joblib.load(self.model_dir / "logreg_anomaly.joblib")
        self.hmm = joblib.load(self.model_dir / "hmm.joblib")
        self.baseline = joblib.load(self.model_dir / "anomaly_baseline.joblib")
        self.scaler = joblib.load(self.model_dir / "lstm_scaler.joblib")
        self.lstm = LSTMForecaster()
        self.lstm.load_state_dict(torch.load(self.model_dir / "lstm.pt", map_location="cpu", weights_only=True))
        self.lstm.eval()
        self.rows = deque(maxlen=128)
        self.hmm_values = deque(maxlen=4096)

    def reset(self):
        self.rows.clear()
        self.hmm_values.clear()

    def _zscore(self, row):
        stats = self.baseline["stats"]
        key = (row["household_id"], row["hour"], row["day_of_week"])
        try:
            vals = stats.loc[key]
            mu, sd = float(vals["mean"]), float(vals["std"])
        except KeyError:
            mu, sd = float(self.baseline["global_mean"]), float(self.baseline["global_std"])
        if not np.isfinite(sd) or sd <= 0:
            sd = float(self.baseline["global_std"])
        return (float(row["aggregate"]) - mu) / sd

    def predict(self, aggregate: float, timestamp: str, household_id: str = "single_household_unavailable"):
        stamp = pd.Timestamp(timestamp)
        if self.rows:
            prior = pd.Timestamp(self.rows[-1]["timestamp"])
            if stamp <= prior:
                raise ValueError("Inference timestamps must be strictly increasing")
            if stamp - prior != pd.Timedelta(minutes=15):
                raise ValueError("Paper-method inference requires exactly 15-minute sampling")
        record = {"timestamp": stamp, "aggregate": float(aggregate),
                  "household_id": household_id}
        self.rows.append(record)
        self.hmm_values.append(float(aggregate))
        features = add_causal_features(pd.DataFrame(list(self.rows))).iloc[-1]
        x = pd.DataFrame([{name: features[name] for name in RF_FEATURES}], columns=RF_FEATURES)
        rf_label = str(self.rf.predict(x)[0])
        probs = self.rf.predict_proba(x)[0]
        z = self._zscore(features)
        lr_prob = float(self.lr.predict_proba(np.array([[z]], dtype=float))[0, 1])
        obs = np.asarray(self.hmm_values, dtype=np.float64).reshape(-1, 1)
        state = int(self.hmm.predict(obs)[-1])
        order = np.argsort(self.hmm.means_.reshape(-1))
        regime = {int(s): label for s, label in zip(order, ("standby", "normal", "peak"))}[state]
        forecast = None
        if len(self.rows) >= 24:
            seq = np.asarray([r["aggregate"] for r in list(self.rows)[-24:]], dtype=float).reshape(-1, 1)
            seq_scaled = self.scaler.transform(pd.DataFrame(seq, columns=["aggregate"]))
            x_lstm = torch.tensor(seq_scaled, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                forecast = float(self.scaler.inverse_transform(
                    pd.DataFrame(self.lstm(x_lstm).numpy(), columns=["aggregate"])
                )[0, 0])
        return {
            "aggregate": float(aggregate), "timestamp": str(timestamp),
            "rf_label": rf_label, "rf_confidence": float(np.max(probs)),
            "rf_all_proba": {str(c): float(p) for c, p in zip(self.rf.classes_, probs)},
            "xgb_dominant_power_w": float(self.xgb.predict(x)[0]),
            "anomaly_score_z": float(z), "anomaly_probability": lr_prob,
            "is_anomaly": bool(z > 2.0), "hmm_state": state, "hmm_regime": regime,
            "lstm_24_step_forecast_w": forecast,
        }
