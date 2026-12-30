"""Causal aggregate-only features for appliance disaggregation."""
from __future__ import annotations

import pandas as pd


FEATURE_COLUMNS = [
    "aggregate_active_w",
    "aggregate_delta_w",
    "aggregate_delta2_w",
    "aggregate_roll_mean_1h_w",
    "aggregate_roll_mean_3h_w",
    "aggregate_roll_std_1h_w",
    "hour_utc",
    "day_of_week_utc",
]


def causal_aggregate_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Build features using current and prior aggregate samples only."""
    if "timestamp" not in frame or "aggregate_active_w" not in frame:
        raise ValueError("frame requires timestamp and aggregate_active_w")
    out = frame.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True)
    out = out.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if out["timestamp"].duplicated().any():
        raise ValueError("aggregate feature timestamps must be unique")
    aggregate = pd.to_numeric(out["aggregate_active_w"], errors="coerce")
    out["aggregate_delta_w"] = aggregate.diff().fillna(0.0)
    out["aggregate_delta2_w"] = out["aggregate_delta_w"].diff().fillna(0.0)
    timed = pd.Series(aggregate.to_numpy(), index=pd.DatetimeIndex(out["timestamp"]))
    out["aggregate_roll_mean_1h_w"] = timed.rolling("1h", min_periods=1, closed="right").mean().to_numpy()
    out["aggregate_roll_mean_3h_w"] = timed.rolling("3h", min_periods=1, closed="right").mean().to_numpy()
    out["aggregate_roll_std_1h_w"] = timed.rolling("1h", min_periods=2, closed="right").std(ddof=1).fillna(0.0).to_numpy()
    out["hour_utc"] = out["timestamp"].dt.hour.astype(float)
    out["day_of_week_utc"] = out["timestamp"].dt.day_of_week.astype(float)
    return out
