"""Validate, tabulate, and plot the saved 15-minute baseline result JSON."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def run(metrics_path: Path) -> dict:
    metrics_path = metrics_path.resolve()
    root = metrics_path.parents[3]
    output_dir = metrics_path.parent
    result = json.loads(metrics_path.read_text(encoding="utf-8"))
    summaries = result["household_cluster_bootstrap"]
    indexed = {(row["appliance"], row["model"], row["metric"]): row for row in summaries}
    rows = []
    for appliance in sorted({row["appliance"] for row in summaries}):
        for model in result["models"]:
            entry = {"appliance": appliance, "model": model}
            for metric in ("mae", "nrmse", "energy_error", "precision", "recall", "f1"):
                summary = indexed[(appliance, model, metric)]
                entry[f"{metric}_mean"] = summary["mean"]
                entry[f"{metric}_ci95_low"] = summary["ci95_low"]
                entry[f"{metric}_ci95_high"] = summary["ci95_high"]
                if metric == "f1":
                    entry["f1_household_count"] = summary["household_count"]
            rows.append(entry)
    table_path = output_dir / "table_15min_summary.csv"
    fields = list(rows[0])
    with table_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    # Compact dependency-free SVG: each cell is one script-derived mean, with
    # bootstrap interval whiskers where the metric is defined.
    width, height = 1040, 720
    left, top, cell_w, row_h = 220, 105, 190, 45
    models = result["models"]
    appliances = sorted({r["appliance"] for r in rows})
    palette = {"always_off": "#778899", "training_mean_power": "#8a6fb0", "random_forest": "#2878b5", "xgboost": "#d47727"}
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="24" y="34" font-family="sans-serif" font-size="21" font-weight="bold">15-minute unseen-house baseline results</text>',
           '<text x="24" y="59" font-family="sans-serif" font-size="12" fill="#444">Bars: household-macro means. Whiskers: 95% bootstrap intervals over three held-out homes.</text>']
    # Panels use one row per appliance/model and per-metric panels.
    panel_names = [("mae", "MAE (W)", 0.0, max((r["mae_ci95_high"] or 0 for r in rows), default=1) * 1.08),
                   ("f1", "Event F1", 0.0, 1.0)]
    for panel, (metric, title, low, high) in enumerate(panel_names):
        x0 = left + panel * 400
        svg.append(f'<text x="{x0}" y="84" font-family="sans-serif" font-size="15" font-weight="bold">{title}</text>')
        for tick in range(5):
            x = x0 + tick * cell_w / 4
            svg.append(f'<line x1="{x:.1f}" y1="95" x2="{x:.1f}" y2="{top + len(appliances)*len(models)*row_h}" stroke="#e2e2e2"/>')
            svg.append(f'<text x="{x:.1f}" y="{top + len(appliances)*len(models)*row_h + 17}" text-anchor="middle" font-family="sans-serif" font-size="10">{low + (high-low)*tick/4:.2f}</text>')
        row_index = 0
        for appliance in appliances:
            for model in models:
                row = next(x for x in rows if x["appliance"] == appliance and x["model"] == model)
                value = row[f"{metric}_mean"]
                y = top + row_index * row_h + row_h / 2
                if panel == 0:
                    svg.append(f'<text x="205" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="10">{appliance} / {model}</text>')
                if value is not None:
                    scaled = min(1.0, max(0.0, (value-low)/(high-low or 1))) * cell_w
                    svg.append(f'<rect x="{x0}" y="{y-9:.1f}" width="{scaled:.1f}" height="18" fill="{palette[model]}"/>')
                    ci_low, ci_high = row[f"{metric}_ci95_low"], row[f"{metric}_ci95_high"]
                    if ci_low is not None and ci_high is not None:
                        xl = x0 + min(1.0, max(0.0, (ci_low-low)/(high-low or 1))) * cell_w
                        xh = x0 + min(1.0, max(0.0, (ci_high-low)/(high-low or 1))) * cell_w
                        svg.append(f'<line x1="{xl:.1f}" y1="{y:.1f}" x2="{xh:.1f}" y2="{y:.1f}" stroke="#111" stroke-width="2"/>')
                else:
                    svg.append(f'<text x="{x0+8}" y="{y+4:.1f}" font-family="sans-serif" font-size="10" fill="#555">unavailable</text>')
                row_index += 1
    svg.append('</svg>')
    figure_path = output_dir / "figure_15min_baseline_metrics.svg"
    figure_path.write_text("\n".join(svg) + "\n", encoding="utf-8")
    return {"table": str(table_path.relative_to(root)), "figure": str(figure_path.relative_to(root)), "rows": len(rows)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().metrics), indent=2))


if __name__ == "__main__":
    main()
