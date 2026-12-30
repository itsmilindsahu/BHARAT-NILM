"""Household-aware splits and train-only metadata threshold fitting."""
from __future__ import annotations

from statistics import median
from typing import Iterable

import pandas as pd


def leave_one_house_out(house_ids: Iterable[int]) -> list[dict[str, list[int]]]:
    houses = sorted(set(int(h) for h in house_ids))
    if len(houses) < 2:
        raise ValueError("unseen-house evaluation requires at least two houses")
    return [
        {"train_houses": [h for h in houses if h != held_out], "test_houses": [held_out]}
        for held_out in houses
    ]


def chronological_split(frame: pd.DataFrame, *, timestamp_column: str = "timestamp", train_fraction: float = 0.8):
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between 0 and 1")
    if timestamp_column not in frame:
        raise ValueError(f"missing timestamp column {timestamp_column!r}")
    ordered = frame.sort_values(timestamp_column, kind="stable").reset_index(drop=True)
    if ordered[timestamp_column].duplicated().any():
        raise ValueError("timestamps must be unique before chronological splitting")
    cut = int(len(ordered) * train_fraction)
    if cut < 1 or cut >= len(ordered):
        raise ValueError("not enough observations for chronological split")
    train = ordered.iloc[:cut].copy()
    test = ordered.iloc[cut:].copy()
    if not train[timestamp_column].max() < test[timestamp_column].min():
        raise AssertionError("chronological split overlaps in time")
    return train, test


def fit_metadata_threshold(metadata: dict, appliance: str, train_houses: Iterable[int]) -> float | None:
    """Use only author-specified thresholds belonging to training houses."""
    threshold_map = metadata["on_power_threshold_w"]
    values = [
        float(threshold_map.get(f"house_{int(house)}", {}).get(appliance))
        for house in train_houses
        if threshold_map.get(f"house_{int(house)}", {}).get(appliance) is not None
    ]
    return float(median(values)) if values else None


def assert_household_holdout(train_house_ids: Iterable[int], test_house_ids: Iterable[int]) -> None:
    overlap = set(train_house_ids) & set(test_house_ids)
    if overlap:
        raise ValueError(f"household leakage: train and test overlap at {sorted(overlap)}")
