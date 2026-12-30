"""NILM power and state metrics with explicit undefined-case handling."""
from __future__ import annotations

import numpy as np


def _paired_arrays(y_true, y_pred) -> tuple[np.ndarray, np.ndarray]:
    true = np.asarray(y_true, dtype=float).reshape(-1)
    pred = np.asarray(y_pred, dtype=float).reshape(-1)
    if true.shape != pred.shape:
        raise ValueError("y_true and y_pred must have the same shape")
    if true.size == 0:
        raise ValueError("metrics require at least one paired observation")
    if not np.isfinite(true).all() or not np.isfinite(pred).all():
        raise ValueError("metrics do not silently drop missing or non-finite values")
    return true, pred


def regression_metrics(y_true, y_pred) -> dict[str, float | int | None]:
    """Compute MAE, RMSE, NRMSE=RMSE/mean(y), and relative energy error."""
    true, pred = _paired_arrays(y_true, y_pred)
    error = pred - true
    mae = float(np.mean(np.abs(error)))
    rmse = float(np.sqrt(np.mean(np.square(error))))
    mean_true = float(np.mean(true))
    sum_true = float(np.sum(true))
    return {
        "n": int(true.size),
        "mae": mae,
        "rmse": rmse,
        "nrmse": rmse / mean_true if mean_true > 0 else None,
        "energy_error": abs(float(np.sum(pred)) - sum_true) / abs(sum_true) if sum_true != 0 else None,
    }


def state_metrics(y_true_power, y_pred_power, *, threshold: float) -> dict[str, int | float | None]:
    """Threshold continuous powers using a fixed, externally fitted threshold."""
    if not np.isfinite(threshold) or threshold < 0:
        raise ValueError("threshold must be a finite, non-negative training-derived value")
    true, pred = _paired_arrays(y_true_power, y_pred_power)
    truth_on = true > threshold
    pred_on = pred > threshold
    tp = int(np.count_nonzero(truth_on & pred_on))
    fp = int(np.count_nonzero(~truth_on & pred_on))
    fn = int(np.count_nonzero(truth_on & ~pred_on))
    support = int(np.count_nonzero(truth_on))
    predicted = int(np.count_nonzero(pred_on))
    precision = tp / predicted if predicted else None
    recall = tp / support if support else None
    f1_denom = 2 * tp + fp + fn
    f1 = 2 * tp / f1_denom if f1_denom else None
    return {
        "n": int(true.size),
        "threshold": float(threshold),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "positive_support": support,
        "predicted_positive": predicted,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }
