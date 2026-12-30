"""CSV loading and explicit fixed-window resampling for NILM power data."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def load_power_csv(
    path: str | Path,
    *,
    timestamp_column: str = "timestamp",
    aggregate_column: str = "aggregate",
    appliance_prefix: str = "ch_",
) -> tuple[pd.DataFrame, list[str]]:
    """Load aggregate and appliance power columns; exclude legacy labels/flags.

    This function validates shape and values only. It cannot establish dataset
    provenance or turn synthetic data into benchmark evidence.
    """
    path = Path(path)
    frame = pd.read_csv(path)
    required = {timestamp_column, aggregate_column}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    appliance_columns = [c for c in frame.columns if c.startswith(appliance_prefix)]
    power_columns = [aggregate_column, *appliance_columns]
    frame = frame[[timestamp_column, *power_columns]].copy()
    frame[timestamp_column] = pd.to_datetime(frame[timestamp_column], errors="raise")
    if frame[timestamp_column].isna().any() or frame[timestamp_column].duplicated().any():
        raise ValueError("timestamps must be non-null and unique")
    frame = frame.sort_values(timestamp_column, kind="stable").reset_index(drop=True)
    for column in power_columns:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    if not np.isfinite(frame[power_columns].to_numpy(dtype=float)).all():
        raise ValueError("power columns contain non-finite values")
    if (frame[power_columns] < 0).any().any():
        raise ValueError("power columns contain negative values")
    return frame, appliance_columns


def resample_power(
    frame: pd.DataFrame,
    appliance_columns: list[str],
    *,
    target_frequency: str = "15min",
    source_frequency: str = "1min",
) -> tuple[pd.DataFrame, dict[str, int | str]]:
    """Mean-resample power, retaining only fully observed source windows.

    Output timestamps mark the right edge of left-closed intervals. No labels,
    anomaly flags, or synthetic metadata are carried into model features.
    """
    target = pd.Timedelta(target_frequency)
    source = pd.Timedelta(source_frequency)
    if target <= pd.Timedelta(0) or source <= pd.Timedelta(0) or target % source:
        raise ValueError("target_frequency must be a positive multiple of source_frequency")
    expected = int(target / source)
    power_columns = ["aggregate", *appliance_columns]
    indexed = frame.set_index("timestamp")
    # A row counts as observed only when all aggregate and appliance channels exist.
    valid_rows = indexed[power_columns].notna().all(axis=1).astype("int64")
    means = indexed[power_columns].resample(target_frequency, label="right", closed="left").mean()
    counts = valid_rows.resample(target_frequency, label="right", closed="left").sum()
    complete = counts.eq(expected)
    result = means.loc[complete].dropna(subset=power_columns).reset_index()
    metadata: dict[str, int | str] = {
        "source_rows": int(len(frame)),
        "expected_rows_per_window": expected,
        "complete_windows": int(len(result)),
        "dropped_incomplete_windows": int(len(means) - len(result)),
        "source_frequency": source_frequency,
        "target_frequency": target_frequency,
        "aggregation": "mean",
        "window_convention": "left-closed, right-labelled",
    }
    return result, metadata
