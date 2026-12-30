"""Streaming readers for UK-DALE plain-text channel files inside a ZIP."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd


def read_labels(archive: ZipFile, house: int) -> dict[int, str]:
    member = f"house_{house}/labels.dat"
    labels: dict[int, str] = {}
    with archive.open(member) as stream:
        for line_number, raw in enumerate(stream, start=1):
            parts = raw.decode("utf-8").strip().split(maxsplit=1)
            if not parts:
                continue
            if len(parts) != 2 or not parts[0].isdigit():
                raise ValueError(f"invalid label row {member}:{line_number}")
            channel = int(parts[0])
            if channel in labels:
                raise ValueError(f"duplicate channel {channel} in {member}")
            labels[channel] = parts[1]
    return labels


def resample_dat_member(
    archive: ZipFile,
    member: str,
    *,
    value_column: int,
    expected_columns: int,
    target_frequency: str = "15min",
    chunk_rows: int = 250_000,
    max_reorder_seconds: float = 172_800,
) -> tuple[pd.DataFrame, dict[str, object]]:
    """Sort and deduplicate one timestamp/power `.dat` stream while binning.

    Exact duplicate timestamps are averaged first, then unique timestamps are
    mean-binned. A bounded reorder buffer makes this work without extracting or
    holding a full high-resolution file in memory. If disorder exceeds the
    configured bound, the function stops rather than emitting incomplete bins.
    """
    if chunk_rows <= 0 or value_column < 1 or value_column >= expected_columns or max_reorder_seconds <= 0:
        raise ValueError("invalid chunk_rows, power column index, or reorder bound")
    interval = pd.Timedelta(target_frequency)
    bucket_rows: list[tuple[pd.Timestamp, float, float, int, int]] = []
    pending = pd.DataFrame(columns=["timestamp", "weighted_power", "raw_count"])
    max_seen: float | None = None
    max_backward_step = 0.0
    source_rows = 0
    first_timestamp: float | None = None
    last_timestamp: float | None = None
    with archive.open(member) as stream:
        chunks = pd.read_csv(
            stream,
            sep=r"\s+",
            header=None,
            usecols=[0, value_column],
            chunksize=chunk_rows,
            dtype="float64",
            on_bad_lines="error",
        )
        for chunk in chunks:
            timestamps = chunk.iloc[:, 0].to_numpy(dtype="float64")
            values = chunk.iloc[:, 1].to_numpy(dtype="float64")
            if not np.isfinite(timestamps).all() or not np.isfinite(values).all():
                raise ValueError(f"non-finite timestamp/power in {member}")
            if (values < 0).any():
                raise ValueError(f"negative power in {member}")
            if first_timestamp is None:
                first_timestamp = float(timestamps[0])
            last_timestamp = float(timestamps[-1])
            source_rows += len(chunk)
            prior_max = np.maximum.accumulate(np.concatenate(([max_seen if max_seen is not None else timestamps[0]], timestamps)))[:-1]
            backwards = prior_max - timestamps
            chunk_backward = float(max(0.0, backwards.max(initial=0.0)))
            max_backward_step = max(max_backward_step, chunk_backward)
            if chunk_backward > max_reorder_seconds:
                raise ValueError(
                    f"timestamp reorder {chunk_backward:.3f}s exceeds configured "
                    f"{max_reorder_seconds:.3f}s in {member}"
                )
            max_seen = float(max(timestamps.max(), max_seen if max_seen is not None else timestamps.max()))

            fresh = pd.DataFrame({"timestamp": timestamps, "weighted_power": values, "raw_count": 1})
            has_internal_disorder = len(timestamps) > 1 and bool((np.diff(timestamps) <= 0).any())
            crosses_pending = not pending.empty and float(timestamps[0]) <= float(pending["timestamp"].iloc[-1])
            if has_internal_disorder or crosses_pending:
                combined = pd.concat([pending, fresh], ignore_index=True)
                unique = combined.groupby("timestamp", as_index=False, sort=True).agg(
                    weighted_power=("weighted_power", "sum"), raw_count=("raw_count", "sum")
                )
            elif pending.empty:
                unique = fresh
            else:
                unique = pd.concat([pending, fresh], ignore_index=True)
            unique["mean_w"] = unique["weighted_power"] / unique["raw_count"]
            unique["bin"] = pd.to_datetime(unique["timestamp"], unit="s", utc=True).dt.floor(target_frequency) + interval
            cutoff = max_seen - max_reorder_seconds
            cutoff_utc = pd.to_datetime(cutoff, unit="s", utc=True)
            ready_mask = unique["bin"] <= cutoff_utc
            ready = unique.loc[ready_mask]
            if not ready.empty:
                grouped = ready.groupby("bin", sort=True).agg(
                    mean_w=("mean_w", "mean"),
                    max_w=("mean_w", "max"),
                    unique_sample_count=("timestamp", "size"),
                    raw_sample_count=("raw_count", "sum"),
                )
                for timestamp, row in grouped.iterrows():
                    bucket_rows.append((
                        timestamp,
                        float(row["mean_w"]),
                        float(row["max_w"]),
                        int(row["unique_sample_count"]),
                        int(row["raw_sample_count"]),
                    ))
            pending = unique.loc[~ready_mask, ["timestamp", "weighted_power", "raw_count"]].copy()

    if not pending.empty:
        pending["mean_w"] = pending["weighted_power"] / pending["raw_count"]
        pending["bin"] = pd.to_datetime(pending["timestamp"], unit="s", utc=True).dt.floor(target_frequency) + interval
        grouped = pending.groupby("bin", sort=True).agg(
            mean_w=("mean_w", "mean"),
            max_w=("mean_w", "max"),
            unique_sample_count=("timestamp", "size"),
            raw_sample_count=("raw_count", "sum"),
        )
        for timestamp, row in grouped.iterrows():
            bucket_rows.append((
                timestamp,
                float(row["mean_w"]),
                float(row["max_w"]),
                int(row["unique_sample_count"]),
                int(row["raw_sample_count"]),
            ))
    result = pd.DataFrame(bucket_rows, columns=["timestamp", "mean_w", "max_w", "unique_sample_count", "raw_sample_count"])
    if result.empty:
        result = result.astype({"mean_w": "float64", "max_w": "float64", "unique_sample_count": "int64", "raw_sample_count": "int64"})
    result["duplicate_rows_averaged"] = result["raw_sample_count"] - result["unique_sample_count"]
    result = result.set_index("timestamp")
    details: dict[str, object] = {
        "member": member,
        "source_rows": source_rows,
        "observed_15min_bins": len(result),
        "first_timestamp_utc": pd.to_datetime(first_timestamp, unit="s", utc=True).isoformat() if first_timestamp is not None else None,
        "last_timestamp_utc": pd.to_datetime(last_timestamp, unit="s", utc=True).isoformat() if last_timestamp is not None else None,
        "nominal_expected_samples_per_bin": int(interval / pd.Timedelta(seconds=1 if expected_columns == 4 else 6)),
        "max_backward_step_seconds": max_backward_step,
        "reorder_bound_seconds": max_reorder_seconds,
        "duplicate_rows_averaged": int(result["duplicate_rows_averaged"].sum()) if len(result) else 0,
    }
    return result, details


def resample_house(
    archive_path: str | Path,
    house: int,
    *,
    target_frequency: str = "15min",
    chunk_rows: int = 250_000,
    max_reorder_seconds: float = 172_800,
    appliance_labels: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, object]]:
    """Build one house's matched active-mains/appliance table from the ZIP."""
    if house not in {1, 2, 5}:
        raise ValueError("active-power mains.dat is available only for houses 1, 2, and 5")
    with ZipFile(archive_path) as archive:
        labels = read_labels(archive, house)
        mains_member = f"house_{house}/mains.dat"
        mains, mains_details = resample_dat_member(
            archive,
            mains_member,
            value_column=1,
            expected_columns=4,
            target_frequency=target_frequency,
            chunk_rows=chunk_rows,
            max_reorder_seconds=max_reorder_seconds,
        )
        print(f"house_{house}: mains.dat resampled ({mains_details['source_rows']} source rows)", flush=True)
        table = mains.rename(columns={
            "mean_w": "aggregate_active_w",
            "unique_sample_count": "aggregate_unique_samples",
            "raw_sample_count": "aggregate_raw_samples",
            "duplicate_rows_averaged": "aggregate_duplicates_averaged",
        })
        channel_details: list[dict[str, object]] = []
        members = set(archive.namelist())
        selected_labels = set(appliance_labels) if appliance_labels is not None else None
        found_labels: set[str] = set()
        for channel, label in labels.items():
            if label == "aggregate":
                # The 6-second aggregate channel is apparent power; do not mix it
                # with active-power appliance channels or 1-second active mains.
                continue
            if selected_labels is not None and label not in selected_labels:
                continue
            member = f"house_{house}/channel_{channel}.dat"
            if member not in members:
                raise FileNotFoundError(f"labelled channel is missing: {member}")
            resampled, details = resample_dat_member(
                archive,
                member,
                value_column=1,
                expected_columns=2,
                target_frequency=target_frequency,
                chunk_rows=chunk_rows,
                max_reorder_seconds=max_reorder_seconds,
            )
            print(f"house_{house}: channel_{channel} ({label}) resampled ({details['source_rows']} source rows)", flush=True)
            prefix = f"channel_{channel}"
            resampled = resampled.rename(columns={
                "mean_w": f"{prefix}_value",
                "max_w": f"{prefix}_max_value",
                "unique_sample_count": f"{prefix}_unique_samples",
                "raw_sample_count": f"{prefix}_raw_samples",
                "duplicate_rows_averaged": f"{prefix}_duplicates_averaged",
            })
            table = table.join(resampled, how="outer")
            details["label"] = label
            channel_details.append(details)
            found_labels.add(label)
        if selected_labels is not None:
            missing_labels = sorted(selected_labels - found_labels)
            if missing_labels:
                raise ValueError(f"requested appliance labels missing in house_{house}: {missing_labels}")
        table = table.sort_index().reset_index()
        return table, {
            "house": house,
            "target_frequency": target_frequency,
            "aggregation": "arithmetic mean of observed values per left-closed, right-labelled interval",
            "timezone": "UTC",
            "timestamp_policy": "sort with a 48-hour reorder buffer; average exact duplicate timestamps",
            "channel_unit_policy": "preserve per-channel values without assigning W or VA; use metadata to select active-power channels",
            "missing_data_policy": "retain missing values and raw/unique per-channel sample counts; no imputation or coverage cutoff",
            "on_off_thresholds_applied": False,
            "mains": mains_details,
            "appliance_channels": channel_details,
            "selected_appliance_labels": sorted(selected_labels) if selected_labels is not None else sorted(found_labels),
            "output_rows": len(table),
        }
