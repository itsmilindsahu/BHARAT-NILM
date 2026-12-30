"""Audit timestamp ordering in active-power UK-DALE mains streams."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd


def audit_member(archive: ZipFile, member: str, chunk_rows: int) -> dict:
    previous: float | None = None
    total_rows = 0
    equal_count = 0
    backward_count = 0
    minimum_delta: float | None = None
    max_backward: dict | None = None
    first: float | None = None
    last: float | None = None
    with archive.open(member) as stream:
        for chunk in pd.read_csv(
            stream, sep=r"\s+", header=None, usecols=[0], dtype="float64", chunksize=chunk_rows
        ):
            timestamps = chunk.iloc[:, 0].to_numpy(dtype="float64")
            if not np.isfinite(timestamps).all():
                raise ValueError(f"non-finite timestamp in {member}")
            if first is None and len(timestamps):
                first = float(timestamps[0])
            deltas = np.diff(timestamps)
            pairs = [(float(d), int(i)) for i, d in enumerate(deltas) if d <= 0]
            if previous is not None and len(timestamps):
                boundary = float(timestamps[0] - previous)
                if boundary <= 0:
                    pairs.insert(0, (boundary, -1))
            for delta, local_index in pairs:
                if delta == 0:
                    equal_count += 1
                else:
                    backward_count += 1
                if minimum_delta is None or delta < minimum_delta:
                    minimum_delta = delta
                if delta < 0 and (max_backward is None or delta < max_backward["delta_seconds"]):
                    previous_value = previous if local_index == -1 else float(timestamps[local_index])
                    current_value = float(timestamps[0]) if local_index == -1 else float(timestamps[local_index + 1])
                    max_backward = {
                        "row_before_zero_based": total_rows - 1 if local_index == -1 else total_rows + local_index,
                        "previous_unix_seconds": previous_value,
                        "current_unix_seconds": current_value,
                        "delta_seconds": delta,
                    }
            total_rows += len(timestamps)
            if len(timestamps):
                previous = float(timestamps[-1])
                last = previous
    return {
        "member": member,
        "rows": total_rows,
        "equal_timestamp_pairs": equal_count,
        "backward_timestamp_pairs": backward_count,
        "minimum_nonpositive_delta_seconds": minimum_delta,
        "largest_backward_step": max_backward,
        "first_unix_seconds": first,
        "last_unix_seconds": last,
        "strictly_increasing": equal_count == 0 and backward_count == 0,
    }


def run(config_path: Path) -> dict:
    config_path = config_path.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    archive_path = (root / config["archive_path"]).resolve()
    output_path = (root / config["output_path"]).resolve()
    with ZipFile(archive_path) as archive:
        members = [f"house_{int(house)}/mains.dat" for house in config["houses"]]
        audit = [audit_member(archive, member, int(config["chunk_rows"])) for member in members]
    result = {
        "archive_path": str(archive_path.relative_to(root)),
        "config": str(config_path.relative_to(root)),
        "output_path": str(output_path.relative_to(root)),
        "audit_scope": "1-second mains timestamps for houses configured with mains.dat",
        "data_values_read": False,
        "cleaning_applied": False,
        "streams": audit,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.config), indent=2))


if __name__ == "__main__":
    main()
