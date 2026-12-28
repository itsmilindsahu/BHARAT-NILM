# Table 2 reproduction audit

**Status: not reproducible from the checked-in pipeline.** No model or dataset was modified. The larger requested experiments were not started because the Table 2 baseline cannot be verified.

## Paper claim versus repository

| Item | Paper, Table 2 / methods | Repository evidence |
|---|---|---|
| Dataset | 8,000 synthetic rows; 15-minute; 12 appliance types; household stratification | `backend/data/uk_dale.csv` has 8,000 rows, five appliance channels/labels, timestamps every minute, one continuous Jan 1–6, 2023 sequence. README describes it as synthetic UK-DALE-style. |
| Generator | Markov-chain occupancy, calibrated meter noise, ground-truth states | `scripts/training/generate_dataset.py` uses fixed hour windows, independent per-row noise and random 2% spikes; no Markov occupancy or meter-noise calibration. |
| RF | 200 trees and six features: aggregate, first/second differences, 1h/3h means, 1h std; chronological 80/20 | `train_rf.py` uses 150 trees and five one-minute features (aggregate, delta, hour, 5-row mean/std) and a stratified random split. It has no second difference or 1h/3h features. |
| XGBoost | 500 estimators, current dominant-appliance draw regression | `train_gb.py` uses 200 estimators and predicts next-minute aggregate; random split. This is a different task and target. |
| Anomaly detector | Household/time-of-day/day-of-week baseline z-score; fires above +2 | `train_logreg.py` learns labels from synthetic injected-spike flags (or abs(delta)>800 fallback), using aggregate/delta/5-row std. This is not the claimed methodology. |
| HMM | Three-state, per-household model, scored as regime classifier | `train_hmm.py` fits one HMM on the entire aggregate trace with no split. `InferenceEngine` calls `predict` on a one-observation sequence, which does not use temporal transition context; replay maps state IDs using fixed IDs, while engine maps them by emission means. |
| LSTM | Two-layer 64-unit model, 24-step / 6-hour ahead forecast at 15-minute cadence | `train_lstm.py` fits scaler on all rows and trains on all overlapping sequences, with no held-out test. Target is one step (one minute in checked-in data), not 24 steps. |
| Table metrics | RF accuracy 88.3%, XGBoost RMSE 68 W, anomaly accuracy 94.1%, HMM accuracy 81.2%, LSTM RMSE 82 W | No evaluation script computes this set under the paper's stated split/tasks. Existing train scripts report different splits/targets, and replay reports RF accuracy only against labels from its training dataset. |

## Reproduction attempt

Ran `backend/scripts/replay.py --summary` with the repository's `.venv312`. It stopped at model loading with `ImportError: cannot import name '__version__' from 'sklearn' (unknown location)`. Therefore no end-to-end predictions or reproduced Table 2 metrics were obtained. The data inspection confirmed the dimensions, label set, and one-minute cadence above. The repository's Python 3.14 environment has scikit-learn 1.8.0, but it is not the interpreter used for the replay attempt and does not establish which versions produced the existing pickle artifacts.

## Audit findings

- **Leakage / invalid evaluation:** RF, anomaly, and GB use random row splits on one autocorrelated sequence. Adjacent train/test points share near-identical temporal context. LSTM scales and trains on the complete dataset. HMM is trained on all rows. Replay evaluates RF on the same data its artifact was trained on (no held-out split is applied there).
- **Feature mismatch:** pandas rolling standard deviation in training uses sample std (`ddof=1`); inference explicitly uses population std (`ddof=0`). The sequence windows also differ materially: five rows in code versus 1h/3h in the paper.
- **Metrics:** no implementation calculates per-appliance channel F1/precision/recall, MAE, NRMSE, or energy error. The class label is the dominant appliance, not per-appliance on/off or power predictions, so appliance disaggregation metrics cannot be derived from RF classification alone. Regression scripts report MAE/R² (GB) or training loss only (LSTM), not the Table 2 RMSE evaluation.
- **Dashboard metric fabrication:** `/model-metrics` starts from RF predictions and then intentionally flips about 6% of them using a seeded RNG before computing accuracy/precision/recall. These are synthetic perturbed metrics, not model measurements. It also computes no F1.
- **Threshold:** anomaly inference uses probability `> 0.5`; this is not the paper's z-score threshold `> 2.0`. The replay calls the detector's probability `anomaly_score` and thresholds it at 0.5, so it does not validate the claimed detector.
- **No baseline comparison:** no CO, FHMM, or Seq2Point implementation/configuration is present in the training scripts listed in the repository.

## What is needed before a valid reproduction

1. A fixed, versioned copy of the exact 8,000-row dataset described by the paper, plus its generator and split indices/household IDs.
2. Executable model definitions, feature/target construction, thresholds, random seeds, and metric code matching the paper (including the exact interpretation of “accuracy” and regression NRMSE).
3. A working, pinned Python environment compatible with the serialized artifacts, or reproducible retraining from source.
4. A corrected metrics endpoint that reports unmodified predictions and clearly labels the evaluation split.

**Decision:** Table 2 is **not verified**. The reported values cannot be confirmed or fairly compared against the current repository. Preserve existing scripts/artifacts; fix and document the methodological and environment gaps before running UK-DALE, unseen-household, baseline, or sampling-resolution experiments.
