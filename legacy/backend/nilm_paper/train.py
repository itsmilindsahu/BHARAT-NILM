"""Train paper-described models on a chronological train split and score holdout."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from hmmlearn.hmm import GaussianHMM
import torch
from torch import nn

from .preprocessing import (
    ANOMALY_FEATURES, RF_FEATURES, add_causal_features, chronological_split,
    resample_15min, sequence_indices, stratum_zscores,
)


class LSTMForecaster(nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm = nn.LSTM(1, 64, num_layers=2, dropout=0.2, batch_first=True)
        self.fc = nn.Linear(64, 1)

    def forward(self, x):
        return self.fc(self.lstm(x)[0][:, -1, :])


def _rmse(y, pred):
    return float(np.sqrt(mean_squared_error(y, pred)))


def _regression_metrics(y, pred):
    y, pred = np.asarray(y, float), np.asarray(pred, float)
    rmse = _rmse(y, pred)
    mean = float(np.mean(y))
    energy_error = float(abs(pred.sum() - y.sum()) / max(abs(y.sum()), 1e-12))
    return {
        "rmse_w": rmse,
        "mae_w": float(mean_absolute_error(y, pred)),
        "nrmse_by_mean": float(rmse / max(abs(mean), 1e-12)),
        "energy_error_fraction": energy_error,
        "n_test": int(len(y)),
    }


def run(dataset_path: str, output_dir: str, epochs: int = 30) -> dict:
    source = pd.read_csv(dataset_path)
    frame = add_causal_features(resample_15min(source))
    train, test, cut = chronological_split(frame, 0.8)
    if train["label"].nunique() < 2:
        raise ValueError("At least two appliance labels are required for RF evaluation")
    if train["is_anomaly"].nunique() < 2:
        raise ValueError("Training split must contain both anomaly classes")
    if "dominant_power" not in frame or frame["dominant_power"].isna().any():
        raise ValueError("Channel-level ground truth is required for XGBoost regression")

    outdir = Path(output_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    metrics = {
        "metadata": {
            "dataset": str(Path(dataset_path).resolve()), "n_rows_15min": len(frame),
            "n_train": len(train), "n_test": len(test), "split_index": cut,
            "split": "chronological 80/20", "sampling": "15-minute mean",
            "source_households": int(frame.attrs.get("source_households", 0)),
            "source_note": "Existing synthetic single-household proxy; not the paper's described 12-class Markov dataset.",
            "rf_features": RF_FEATURES, "anomaly_features": ANOMALY_FEATURES,
            "lstm_history_steps": 24, "lstm_horizon_steps": 24,
            "lstm_scaler_fit_rows": cut, "random_seed": 42,
        },
        "models": {},
        "limitations": [],
    }

    # RF: 200 trees and the six stated causal features.
    rf = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1)
    rf.fit(train[RF_FEATURES], train["label"])
    rf_pred = rf.predict(test[RF_FEATURES])
    metrics["models"]["rf"] = {
        "accuracy": float(accuracy_score(test["label"], rf_pred)),
        "classification_report": classification_report(test["label"], rf_pred, output_dict=True, zero_division=0),
        "classes": [str(c) for c in rf.classes_],
        "confusion_matrix": confusion_matrix(test["label"], rf_pred, labels=rf.classes_).tolist(),
        "n_test": len(test),
        "task": "dominant-appliance classification (five available labels)",
    }
    joblib.dump(rf, outdir / "rf.joblib")

    # XGBoost: current dominant appliance power, as stated in section 3.2.
    xgb = XGBRegressor(n_estimators=500, max_depth=6, learning_rate=0.05,
                       random_state=42, n_jobs=-1, objective="reg:squarederror")
    xgb.fit(train[RF_FEATURES], train["dominant_power"])
    xgb_pred = xgb.predict(test[RF_FEATURES])
    metrics["models"]["xgboost"] = {**_regression_metrics(test["dominant_power"], xgb_pred),
                                     "task": "current dominant-channel power (W)"}
    joblib.dump(xgb, outdir / "xgboost.joblib")

    # LR receives household/time-stratum z-scores. The paper's explicit alert
    # threshold is z > 2; the logistic model is fit to the supplied anomaly labels.
    z_train, z_test = stratum_zscores(train, test)
    lr = Pipeline([("scale", StandardScaler()), ("lr", LogisticRegression(max_iter=1000, random_state=42))])
    lr.fit(z_train.reshape(-1, 1), train["is_anomaly"].astype(int))
    lr_pred = lr.predict(z_test.reshape(-1, 1))
    z_rule_pred = (z_test > 2.0).astype(int)
    metrics["models"]["logreg_anomaly"] = {
        "accuracy": float(accuracy_score(test["is_anomaly"], lr_pred)),
        "classification_report": classification_report(test["is_anomaly"], lr_pred, output_dict=True, zero_division=0),
        "n_test": len(test),
        "alert_rule": "stratum z-score > 2.0 (paper equation); LR probability is also retained as a diagnostic",
        "threshold_rule_fires": int((z_test > 2.0).sum()),
        "z_threshold_classification_report": classification_report(
            test["is_anomaly"], z_rule_pred, output_dict=True, zero_division=0
        ),
    }
    joblib.dump(lr, outdir / "logreg_anomaly.joblib")
    joblib.dump({"keys": ["household_id", "hour", "day_of_week"],
                 "stats": train.groupby(["household_id", "hour", "day_of_week"], observed=True)["aggregate"].agg(["mean", "std"]),
                 "global_mean": float(train["aggregate"].mean()),
                 "global_std": float(train["aggregate"].std(ddof=1) or 1.0)}, outdir / "anomaly_baseline.joblib")

    # Single trace only: no household IDs or regime truth exist in supplied data.
    hmm = GaussianHMM(n_components=3, covariance_type="diag", n_iter=100, random_state=42)
    hmm.fit(train[["aggregate"]].to_numpy(dtype=np.float64), lengths=[len(train)])
    hmm_state = hmm.predict(test[["aggregate"]].to_numpy(dtype=np.float64))
    metrics["models"]["hmm"] = {
        "state_distribution": {str(i): int((hmm_state == i).sum()) for i in range(3)},
        "accuracy": None,
        "accuracy_status": "not calculable: supplied dataset has no ground-truth standby/normal/peak labels",
        "n_test": len(test),
    }
    joblib.dump(hmm, outdir / "hmm.joblib")

    # 24 observed 15-minute points -> target 24 points (six hours) later.
    scaler = StandardScaler()
    scaler.fit(train[["aggregate"]])
    scaled = scaler.transform(frame[["aggregate"]]).astype(np.float32).reshape(-1)
    train_pairs, test_pairs = sequence_indices(len(frame), cut, history=24, horizon=24)
    if not train_pairs or not test_pairs:
        raise ValueError("Not enough 15-minute rows for 24-step history and 24-step forecast")
    def tensors(pairs):
        xs = np.stack([scaled[s:s + 24] for s, _ in pairs])[:, :, None]
        ys = np.array([scaled[t] for _, t in pairs], dtype=np.float32)[:, None]
        return torch.from_numpy(xs), torch.from_numpy(ys)
    xtr, ytr = tensors(train_pairs)
    xte, yte = tensors(test_pairs)
    torch.manual_seed(42)
    lstm = LSTMForecaster()
    opt = torch.optim.Adam(lstm.parameters(), lr=0.001)
    loss_fn = nn.MSELoss()
    lstm.train()
    for _ in range(epochs):
        order = torch.randperm(len(xtr))
        for ix in order.split(64):
            opt.zero_grad()
            loss = loss_fn(lstm(xtr[ix]), ytr[ix])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(lstm.parameters(), 1.0)
            opt.step()
    lstm.eval()
    with torch.no_grad():
        pred_scaled = lstm(xte).numpy().reshape(-1, 1)
    pred = scaler.inverse_transform(pred_scaled).reshape(-1)
    truth = scaler.inverse_transform(yte.numpy()).reshape(-1)
    metrics["models"]["lstm"] = {**_regression_metrics(truth, pred),
                                 "task": "aggregate power 24 × 15-minute steps ahead",
                                 "n_train_sequences": len(train_pairs), "n_test_sequences": len(test_pairs)}
    torch.save(lstm.state_dict(), outdir / "lstm.pt")
    joblib.dump(scaler, outdir / "lstm_scaler.joblib")

    metrics["limitations"].extend([
        "This is a paper-method proxy run, not an exact Table 2 reproduction: the provided data are five-class, one-minute synthetic data and lack the paper's 12-class Markov generator and household IDs.",
        "HMM accuracy cannot be calculated without ground-truth regime labels.",
        "The paper does not specify a complete regression target/metric aggregation protocol; XGBoost is evaluated on dominant-channel power and LSTM on the stated 24-step aggregate forecast.",
    ])
    result_path = outdir / "evaluation_metrics.json"
    result_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(Path(__file__).parents[1] / "data" / "uk_dale.csv"))
    parser.add_argument("--output-dir", default=str(Path(__file__).parents[1] / "artifacts" / "models" / "paper_v2"))
    parser.add_argument("--epochs", type=int, default=30)
    args = parser.parse_args()
    results = run(args.dataset, args.output_dir, args.epochs)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
