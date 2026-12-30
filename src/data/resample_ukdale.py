"""Create deterministic 15-minute tables from local UK-DALE `.dat` ZIP data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.data.ukdale_dat import resample_house


def run(config_path: Path) -> dict:
    config_path = config_path.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    archive_path = (root / config["archive_path"]).resolve()
    output_dir = (root / config["output_dir"]).resolve()
    if not archive_path.is_file():
        raise FileNotFoundError(archive_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    house_summaries = []
    for house in config["houses"]:
        print(f"Resampling UK-DALE house_{house} from ZIP streams...", flush=True)
        frame, details = resample_house(
            archive_path,
            int(house),
            target_frequency=config["target_frequency"],
            chunk_rows=int(config["chunk_rows"]),
            max_reorder_seconds=float(config["max_reorder_seconds"]),
            appliance_labels=config.get("appliance_labels"),
        )
        output_csv = output_dir / f"house_{house}_15min.csv"
        frame.to_csv(output_csv, index=False)
        details["output_csv"] = str(output_csv.relative_to(root))
        house_summaries.append(details)
        print(f"Saved {output_csv.name}: {len(frame)} rows", flush=True)
    manifest = {
        "dataset": config["dataset"],
        "dataset_doi": config["dataset_doi"],
        "license": config["license"],
        "purpose": config.get("purpose", "data preparation only; not model evaluation"),
        "archive_path": str(archive_path.relative_to(root)),
        "archive_bytes": archive_path.stat().st_size,
        "config": str(config_path.relative_to(root)),
        "seed": config.get("seed"),
        "research_metrics": False,
        "on_off_thresholds_applied": False,
        "houses": house_summaries,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.config), indent=2))


if __name__ == "__main__":
    main()
