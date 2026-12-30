"""Reproducible synthetic-only CSV resampling smoke command."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.data.power_csv import load_power_csv, resample_power


def run(config_path: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if config.get("dataset_kind") != "synthetic_smoke_only":
        raise ValueError("this command accepts only dataset_kind=synthetic_smoke_only")
    root = config_path.resolve().parents[1]
    source = (root / config["input_csv"]).resolve()
    output_dir = (root / config["output_dir"]).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    output_dir.mkdir(parents=True, exist_ok=True)
    frame, appliances = load_power_csv(source)
    resampled, metadata = resample_power(
        frame,
        appliances,
        target_frequency=config["target_frequency"],
        source_frequency=config["source_frequency"],
    )
    output_csv = output_dir / "aggregate_15min.csv"
    resampled.to_csv(output_csv, index=False)
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest = {
        "dataset_kind": "synthetic_smoke_only",
        "research_evidence": False,
        "input_csv": str(source.relative_to(root)),
        "input_sha256": sha,
        "output_csv": str(output_csv.relative_to(root)),
        "appliance_power_columns": appliances,
        "legacy_label_and_anomaly_columns_used": False,
        "config": str(config_path.resolve().relative_to(root)),
        "seed": config.get("seed"),
        **metadata,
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
