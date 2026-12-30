"""Regenerate UK-DALE staging, baselines, and summary artifacts in one command."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.data.add_interval_maxima import run as add_maxima
from src.data.resample_ukdale import run as resample
from src.evaluation.run_15min_baselines import run as evaluate
from src.evaluation.summarize_15min_results import run as summarize


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    stages = [
        resample(root / "configs/ukdale_15min_common_appliances.json"),
        add_maxima(root / "configs/ukdale_add_interval_maxima.json"),
        evaluate(root / "configs/phase4_15min_baselines.json"),
    ]
    metrics_path = root / "results/experiments/phase4_15min_baselines/metrics.json"
    stages.append(summarize(metrics_path))
    print(json.dumps({"stages": stages}, indent=2))


if __name__ == "__main__":
    main()
