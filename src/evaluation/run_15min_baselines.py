"""Run actual 15-minute leave-one-house-out NILM regression baselines."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor

from src.evaluation.metrics import regression_metrics, state_metrics
from src.evaluation.splits import assert_household_holdout, fit_metadata_threshold, leave_one_house_out
from src.features.aggregate import FEATURE_COLUMNS, causal_aggregate_features


def _target_column(house_manifest: dict, appliance: str, suffix: str = "value") -> str:
    found = [item for item in house_manifest["appliance_channels"] if item["label"] == appliance]
    if len(found) != 1:
        raise ValueError(f"expected one {appliance} channel in house_{house_manifest['house']}")
    channel_id = Path(found[0]["member"]).stem.removeprefix("channel_")
    return f"channel_{channel_id}_{suffix}"


def _load_house(root: Path, house_manifest: dict, metadata: dict) -> pd.DataFrame:
    frame = pd.read_csv(root / house_manifest["output_csv"], parse_dates=["timestamp"])
    frame["house_id"] = int(house_manifest["house"])
    for exclusion in metadata.get("known_label_anomaly_periods", []):
        if int(exclusion["house"]) != int(house_manifest["house"]):
            continue
        for appliance in set(exclusion["appliances"]):
            for suffix in ("value", "max_value"):
                target = _target_column(house_manifest, appliance, suffix)
                start = pd.Timestamp(exclusion["start_utc_inclusive"])
                end = pd.Timestamp(exclusion["end_utc_exclusive"])
                mask = frame["timestamp"].ge(start) & frame["timestamp"].lt(end)
                frame.loc[mask, target] = np.nan
    return causal_aggregate_features(frame)


def _fit_predict(model_name: str, params: dict, seed: int | None, x_train, y_train, x_eval):
    if model_name == "always_off":
        return np.zeros(len(x_eval), dtype=float)
    if model_name == "training_mean_power":
        return np.full(len(x_eval), float(np.mean(y_train)), dtype=float)
    if model_name == "random_forest":
        model = RandomForestRegressor(
            n_estimators=int(params["n_estimators"]),
            min_samples_leaf=int(params["min_samples_leaf"]),
            random_state=int(seed),
            n_jobs=int(params.get("n_jobs", -1)),
        )
    elif model_name == "xgboost":
        model = XGBRegressor(
            n_estimators=int(params["n_estimators"]), max_depth=int(params["max_depth"]),
            learning_rate=float(params["learning_rate"]), subsample=float(params["subsample"]),
            colsample_bytree=float(params["colsample_bytree"]), objective="reg:squarederror",
            random_state=int(seed), n_jobs=int(params.get("n_jobs", 1)),
        )
    else:
        raise ValueError(f"unsupported model {model_name}")
    model.fit(x_train, y_train)
    return np.maximum(0.0, model.predict(x_eval))


def _best_f1_cutoff(y_true_on: np.ndarray, y_score: np.ndarray) -> float:
    """Choose a power-prediction cutoff on calibration data; ties choose larger cutoff."""
    candidates = np.unique(np.concatenate(([0.0], y_score)))
    scored = []
    for cutoff in candidates:
        pred = y_score > cutoff
        tp = int(np.count_nonzero(y_true_on & pred))
        fp = int(np.count_nonzero(~y_true_on & pred))
        fn = int(np.count_nonzero(y_true_on & ~pred))
        denom = 2 * tp + fp + fn
        scored.append((2 * tp / denom if denom else 0.0, float(cutoff)))
    return max(scored, key=lambda item: (item[0], item[1]))[1]


def _valid_xy(frame: pd.DataFrame, target_column: str):
    x = frame[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(frame[target_column], errors="coerce")
    valid = x.notna().all(axis=1) & y.notna()
    return x.loc[valid].to_numpy(dtype=float), y.loc[valid].to_numpy(dtype=float), valid


def run(config_path: Path) -> dict:
    config_path = config_path.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    dataset_manifest = json.loads((root / config["dataset_manifest"]).read_text(encoding="utf-8"))
    metadata = json.loads((root / config["threshold_metadata"]).read_text(encoding="utf-8"))
    houses = {int(h["house"]): _load_house(root, h, metadata) for h in dataset_manifest["houses"]}
    house_manifests = {int(h["house"]): h for h in dataset_manifest["houses"]}
    folds = leave_one_house_out(houses)
    fold_metrics: list[dict] = []
    prediction_frames: list[pd.DataFrame] = []
    model_params = config["models"]
    train_fraction = float(config["calibration"]["model_fit_fraction_per_training_house"])

    for fold_index, fold in enumerate(folds, start=1):
        train_house_ids, test_house_ids = fold["train_houses"], fold["test_houses"]
        assert_household_holdout(train_house_ids, test_house_ids)
        test_house = test_house_ids[0]
        for appliance in config["appliances"]:
            source_threshold = fit_metadata_threshold(metadata, appliance, train_house_ids)
            if source_threshold is None:
                event_label_column = None
            else:
                event_label_column = "target_event_on"
            fit_parts, calibration_parts, test_parts = [], [], []
            for house_id in train_house_ids:
                part = houses[house_id].copy().sort_values("timestamp", kind="stable")
                part["target_power"] = pd.to_numeric(part[_target_column(house_manifests[house_id], appliance)], errors="coerce")
                part["target_max_power"] = pd.to_numeric(part[_target_column(house_manifests[house_id], appliance, "max_value")], errors="coerce")
                part["target_event_on"] = part["target_max_power"] > source_threshold if source_threshold is not None else False
                cut = int(len(part) * train_fraction)
                if cut < 1 or cut >= len(part):
                    raise ValueError(f"not enough chronological rows in training house {house_id}")
                fit_parts.append(part.iloc[:cut].copy())
                calibration_parts.append(part.iloc[cut:].copy())
            test = houses[test_house].copy()
            test["target_power"] = pd.to_numeric(test[_target_column(house_manifests[test_house], appliance)], errors="coerce")
            test["target_max_power"] = pd.to_numeric(test[_target_column(house_manifests[test_house], appliance, "max_value")], errors="coerce")
            test["target_event_on"] = test["target_max_power"] > source_threshold if source_threshold is not None else False

            fit_all, calibration_all = pd.concat(fit_parts, ignore_index=True), pd.concat(calibration_parts, ignore_index=True)
            x_fit, y_fit, fit_valid = _valid_xy(fit_all, "target_power")
            x_cal, y_cal, cal_valid = _valid_xy(calibration_all, "target_power")
            x_test, y_test, test_valid = _valid_xy(test, "target_power")
            if min(len(y_fit), len(y_cal), len(y_test)) == 0:
                raise ValueError(f"no paired fit/calibration/test observations for {appliance} fold {fold_index}")
            if source_threshold is not None:
                y_cal_on = calibration_all.loc[cal_valid, "target_event_on"].to_numpy(dtype=bool)
                y_test_on = test.loc[test_valid, "target_event_on"].to_numpy(dtype=bool)

            for model_name, params in model_params.items():
                seeds = config["seed_values"] if model_name in {"random_forest", "xgboost"} else [None]
                for seed in seeds:
                    print(f"fold={fold_index} test_house={test_house} appliance={appliance} model={model_name} seed={seed}", flush=True)
                    all_predictions = _fit_predict(
                        model_name, params, seed, x_fit, y_fit,
                        np.concatenate([x_cal, x_test], axis=0),
                    )
                    y_cal_pred = all_predictions[:len(x_cal)]
                    y_pred = all_predictions[len(x_cal):]
                    pred_threshold = _best_f1_cutoff(y_cal_on, y_cal_pred) if source_threshold is not None else None
                    state = state_metrics(y_test_on.astype(float), (y_pred > pred_threshold).astype(float), threshold=0.5) if source_threshold is not None else None
                    fold_metrics.append({
                        "fold": fold_index, "split": "leave_one_house_out", "train_houses": train_house_ids,
                        "test_house": test_house, "appliance": appliance, "model": model_name, "seed": seed,
                        "source_on_threshold_w_train_metadata_median": source_threshold,
                        "prediction_cutoff_w_fit_on_training_calibration_only": pred_threshold,
                        "event_definition": "any observed 6-second sample in the 15-minute bin strictly exceeds the training-house metadata threshold",
                        "n_model_fit": int(len(y_fit)), "n_calibration": int(len(y_cal)), "n_test": int(len(y_test)),
                        "fit_rows_dropped_missing": int(len(fit_all) - len(y_fit)),
                        "calibration_rows_dropped_missing": int(len(calibration_all) - len(y_cal)),
                        "test_rows_dropped_missing": int(len(test) - len(y_test)),
                        "regression": regression_metrics(y_test, y_pred), "state": state,
                    })
                    prediction_frames.append(pd.DataFrame({
                        "fold": fold_index, "test_house": test_house, "appliance": appliance,
                        "model": model_name, "seed": seed,
                        "timestamp": test.loc[test_valid, "timestamp"].to_numpy(),
                        "y_true_mean_power_w": y_test, "y_true_max_6s_power_w": test.loc[test_valid, "target_max_power"].to_numpy(),
                        "y_true_event_on": test.loc[test_valid, "target_event_on"].to_numpy(),
                        "y_pred_mean_power_w": y_pred,
                        "prediction_cutoff_w": pred_threshold,
                        "y_pred_event_on": (y_pred > pred_threshold) if pred_threshold is not None else None,
                    }))
                    print(f"completed fold={fold_index} appliance={appliance} model={model_name} seed={seed}", flush=True)

    output_dir = root / config["output_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = output_dir / "predictions.csv.gz"
    pd.concat(prediction_frames, ignore_index=True).to_csv(predictions_path, index=False, compression="gzip")
    result = {
        "config": str(config_path.relative_to(root)), "dataset_manifest": config["dataset_manifest"],
        "threshold_metadata": config["threshold_metadata"],
        "research_question_scope": "15-minute unseen-house power regression plus calibrated interval-event detection; event labels use any observed 6-second threshold crossing within bin",
        "models": list(model_params), "fold_metrics": fold_metrics,
        "household_cluster_bootstrap": _cluster_bootstrap_summary(fold_metrics, config["cluster_bootstrap"]),
        "predictions_path": str(predictions_path.relative_to(root)), "model_results_are_actual_predictions": True,
    }
    results_path = output_dir / "metrics.json"
    results_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return {"metrics_path": str(results_path.relative_to(root)), "predictions_path": str(predictions_path.relative_to(root)), "fold_count": len(folds), "metric_rows": len(fold_metrics)}


def _cluster_bootstrap_summary(rows: list[dict], settings: dict) -> list[dict]:
    rng = np.random.default_rng(int(settings["seed"]))
    replicates = int(settings["replicates"])
    metrics = ["mae", "rmse", "nrmse", "energy_error", "precision", "recall", "f1"]
    summary = []
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["appliance"], row["model"]), []).append(row)
    for (appliance, model), group in sorted(groups.items()):
        per_house: dict[int, dict[str, list[float]]] = {}
        for row in group:
            house = int(row["test_house"])
            per_house.setdefault(house, {metric: [] for metric in metrics})
            for metric in metrics:
                state = row["state"]
                value = (state.get(metric) if state is not None else None) if metric in {"precision", "recall", "f1"} else row["regression"][metric]
                if value is not None:
                    per_house[house][metric].append(float(value))
        for metric in metrics:
            values = np.asarray([np.mean(per_house[h][metric]) for h in sorted(per_house) if per_house[h][metric]], dtype=float)
            if not len(values):
                summary.append({"appliance": appliance, "model": model, "metric": metric, "household_count": 0, "mean": None, "ci95_low": None, "ci95_high": None})
            else:
                draws = rng.choice(values, size=(replicates, len(values)), replace=True).mean(axis=1)
                summary.append({"appliance": appliance, "model": model, "metric": metric, "household_count": int(len(values)), "mean": float(values.mean()), "ci95_low": float(np.quantile(draws, .025)), "ci95_high": float(np.quantile(draws, .975))})
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.config), indent=2))


if __name__ == "__main__":
    main()
