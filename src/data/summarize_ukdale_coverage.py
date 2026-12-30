"""Summarize observed 15-minute sample counts without imposing a cutoff."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def summarize_counts(series: pd.Series, expected: int) -> dict[str, float | int]:
    counts = pd.to_numeric(series, errors="coerce").fillna(0)
    coverage = counts / expected
    return {
        "nominal_expected_samples_per_bin": expected,
        "bins_in_union_table": int(len(counts)),
        "bins_with_no_observations": int(counts.eq(0).sum()),
        "bins_with_any_observations": int(counts.gt(0).sum()),
        "bins_at_or_above_nominal_count": int(counts.ge(expected).sum()),
        "mean_observed_count": float(counts.mean()),
        "median_observed_count": float(counts.median()),
        "mean_nominal_coverage_ratio": float(coverage.mean()),
        "median_nominal_coverage_ratio": float(coverage.median()),
        "maximum_nominal_coverage_ratio": float(coverage.max()),
    }


def run(config_path: Path) -> dict:
    config_path = config_path.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    manifest_path = (root / config["input_manifest"]).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    houses = []
    for house in manifest["houses"]:
        csv_path = (root / house["output_csv"]).resolve()
        table = pd.read_csv(csv_path)
        channels = {
            "aggregate_active_w": summarize_counts(table["aggregate_unique_samples"], 900),
        }
        for channel in house["appliance_channels"]:
            column = f"channel_{channel['member'].rsplit('channel_', 1)[1].split('.', 1)[0]}_unique_samples"
            channels[channel["label"]] = summarize_counts(table[column], 150)
        houses.append({
            "house": house["house"],
            "csv": house["output_csv"],
            "union_table_rows": int(len(table)),
            "channels": channels,
        })
    result = {
        "input_manifest": str(manifest_path.relative_to(root)),
        "output_path": config["output_path"],
        "summary_method": "raw and unique timestamp counts divided by nominal 900 (1-second mains) or 150 (6-second channels); no threshold",
        "houses": houses,
    }
    output_path = (root / config["output_path"]).resolve()
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.config), indent=2))


if __name__ == "__main__":
    main()
