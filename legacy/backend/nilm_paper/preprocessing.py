"""Shared, causal preprocessing for the paper-method NILM experiment."""
from __future__ import annotations

import numpy as np
import pandas as pd

SAMPLE_PERIOD = "15min"
RF_FEATURES = [
    "aggregate", "delta", "delta2", "roll_mean_1h", "roll_mean_3h", "roll_std_1h"
]
ANOMALY_FEATURES = ["stratum_z"]


def validate_input(df: pd.DataFrame) -> None:
    required = {"timestamp", "aggregate", "label", "is_anomaly"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    ts = pd.to_datetime(df["timestamp"], errors="raise")
    if ts.isna().any() or ts.duplicated().any() or not ts.is_monotonic_increasing:
        raise ValueError("timestamp must be unique and strictly increasing")
    if not np.isfinite(df["aggregate"].to_numpy(dtype=float)).all():
        raise ValueError("aggregate contains non-finite values")


def resample_15min(df: pd.DataFrame) -> pd.DataFrame:
    """Causally aggregate meter/channel power into 15-minute mean intervals."""
    validate_input(df)
    frame = df.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"])
    frame = frame.set_index("timestamp")
    channels = [c for c in frame.columns if c.startswith("ch_")]
    numeric = ["aggregate", *channels]
    deltas = frame.index.to_series().diff().dropna().unique()
    already_15min = len(deltas) == 1 and deltas[0] == pd.Timedelta(minutes=15)
    if already_15min:
        out = frame[numeric].copy()
    else:
        grouped = frame[numeric].resample(SAMPLE_PERIOD, label="right", closed="left")
        out = grouped.mean()
        # Discard incomplete edge bins instead of pretending they are 15-minute means.
        out = out[grouped["aggregate"].count() == 15]
    out = out.dropna(subset=["aggregate"])
    if channels:
        out["label"] = out[channels].idxmax(axis=1).str.removeprefix("ch_")
        out["dominant_power"] = out[channels].max(axis=1)
    else:
        out["label"] = frame["label"].resample(SAMPLE_PERIOD, label="right", closed="left").last().reindex(out.index)
        out["dominant_power"] = np.nan
    if already_15min:
        out["is_anomaly"] = frame["is_anomaly"].reindex(out.index).fillna(0).astype(int)
    else:
        out["is_anomaly"] = frame["is_anomaly"].resample(SAMPLE_PERIOD, label="right", closed="left").max().reindex(out.index).fillna(0).astype(int)
    out = out.reset_index()
    out["household_id"] = "single_household_unavailable"
    out.attrs["source_households"] = int(frame["household_id"].nunique()) if "household_id" in frame else 0
    return out


def add_causal_features(df: pd.DataFrame) -> pd.DataFrame:
    """Features use only current and earlier readings, at 15-minute cadence."""
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    out = out.sort_values("timestamp", kind="stable").reset_index(drop=True)
    out["delta"] = out["aggregate"].diff().fillna(0.0)
    out["delta2"] = out["delta"].diff().fillna(0.0)
    out["roll_mean_1h"] = out["aggregate"].rolling(4, min_periods=1).mean()
    out["roll_mean_3h"] = out["aggregate"].rolling(12, min_periods=1).mean()
    out["roll_std_1h"] = out["aggregate"].rolling(4, min_periods=2).std(ddof=1).fillna(0.0)
    out["hour"] = out["timestamp"].dt.hour
    out["day_of_week"] = out["timestamp"].dt.day_of_week
    return out


def chronological_split(df: pd.DataFrame, fraction: float = 0.8) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    if not 0.5 < fraction < 1:
        raise ValueError("fraction must be between 0.5 and 1")
    cut = int(len(df) * fraction)
    if cut < 2 or cut >= len(df):
        raise ValueError("not enough rows for a chronological holdout")
    train, test = df.iloc[:cut].copy(), df.iloc[cut:].copy()
    assert train.index.max() < test.index.min()
    return train, test, cut


def stratum_zscores(train: pd.DataFrame, test: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Household × hour × weekday statistics are estimated on training only."""
    keys = ["household_id", "hour", "day_of_week"]
    stats = train.groupby(keys, observed=True)["aggregate"].agg(["mean", "std"])
    global_mean = float(train["aggregate"].mean())
    global_std = float(train["aggregate"].std(ddof=1)) or 1.0

    def transform(part: pd.DataFrame, leave_one_out: bool = False) -> np.ndarray:
        ix = pd.MultiIndex.from_frame(part[keys])
        means = stats["mean"].reindex(ix).to_numpy()
        stds = stats["std"].reindex(ix).to_numpy()
        means = np.where(np.isfinite(means), means, global_mean)
        stds = np.where(np.isfinite(stds) & (stds > 0), stds, global_std)
        if leave_one_out and part is train:
            grouped = train.groupby(keys, observed=True)["aggregate"]
            count = grouped.transform("count").to_numpy(dtype=float)
            total = grouped.transform("sum").to_numpy(dtype=float)
            sumsq = grouped.transform(lambda values: float(np.square(values.to_numpy()).sum())).to_numpy(dtype=float)
            values = train["aggregate"].to_numpy(dtype=float)
            rest_n = count - 1.0
            rest_sum = total - values
            loo_mean = rest_sum / np.maximum(rest_n, 1.0)
            loo_var = (sumsq - values ** 2 - rest_sum ** 2 / np.maximum(rest_n, 1.0)) / np.maximum(rest_n - 1.0, 1.0)
            valid = (count >= 3) & np.isfinite(loo_var) & (loo_var > 0)
            means[valid] = loo_mean[valid]
            stds[valid] = np.sqrt(loo_var[valid])
        return (part["aggregate"].to_numpy(dtype=float) - means) / stds

    return transform(train, leave_one_out=True), transform(test)


def sequence_indices(n_rows: int, split_index: int, history: int = 24, horizon: int = 24):
    """Return sequence starts/targets with train targets before and test after cut."""
    train, test = [], []
    for start in range(0, n_rows - history - horizon + 1):
        target = start + history + horizon - 1
        (train if target < split_index else test).append((start, target))
    assert all(target < split_index for _, target in train)
    assert all(target >= split_index for _, target in test)
    return train, test
