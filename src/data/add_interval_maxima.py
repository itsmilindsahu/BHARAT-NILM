"""Add within-bin appliance maxima to existing verified mean-power staging tables."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from src.data.ukdale_dat import resample_dat_member


def run(config_path: Path) -> dict:
    config_path = config_path.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    archive_path = root / config["archive_path"]
    source_manifest = json.loads((root / config["source_manifest"]).read_text(encoding="utf-8"))
    output_dir = root / config["output_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    result_houses = []
    with ZipFile(archive_path) as archive:
        for house in source_manifest["houses"]:
            frame = pd.read_csv(root / house["output_csv"], parse_dates=["timestamp"])
            details = []
            for channel in house["appliance_channels"]:
                resampled, source_details = resample_dat_member(
                    archive, channel["member"], value_column=1, expected_columns=2,
                    target_frequency=house["target_frequency"],
                    chunk_rows=int(config["chunk_rows"]),
                    max_reorder_seconds=float(config["max_reorder_seconds"]),
                )
                channel_id = Path(channel["member"]).stem.removeprefix("channel_")
                max_column = f"channel_{channel_id}_max_value"
                frame = frame.merge(resampled[["max_w"]].rename(columns={"max_w": max_column}).reset_index(), on="timestamp", how="outer", validate="one_to_one")
                details.append({"member": channel["member"], "label": channel["label"], "source_rows": source_details["source_rows"], "max_backward_step_seconds": source_details["max_backward_step_seconds"], "duplicate_rows_averaged": source_details["duplicate_rows_averaged"]})
                print(f"house_{house['house']}: added {max_column}", flush=True)
            frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
            output_csv = output_dir / f"house_{house['house']}_15min.csv"
            frame.to_csv(output_csv, index=False)
            result_houses.append({**house, "output_csv": str(output_csv.relative_to(root)), "maxima_source": "full selected channel stream; max after timestamp duplicate averaging", "maxima_channels": details, "output_rows": len(frame)})
    manifest = {**source_manifest, "config": str(config_path.relative_to(root)), "purpose": "15-minute mean power and within-bin maximum staging for event evaluation", "houses": result_houses}
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"manifest": str(manifest_path.relative_to(root)), "houses": len(result_houses)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().config), indent=2))


if __name__ == "__main__":
    main()
