# Phase 2: before/after audit

## Outcome

The paper-method implementation and leakage checks are in place. A successful proxy training/evaluation run completed in the new isolated `.venv-paper`. **This is not an exact Table 2 reproduction** because the available dataset is not the dataset described in the paper. No numbers were substituted or tuned to match Table 2.

## Before versus after

| Area | Before | Phase 2 implementation |
|---|---|---|
| Original code and artifacts | Legacy scripts and artifacts in active paths | Exact pre-change app, inference engine, and training scripts copied to `backend/legacy_phase1/`. New model files are isolated under `artifacts/models/paper_v2/`; no old artifact was overwritten. |
| Sampling | Five synthetic labels, 1-minute readings | Shared preprocessing resamples complete 1-minute bins to 15-minute means and drops partial edge bins. Existing data yields 533 intervals, not the paper's 8,000. |
| RF | 150 trees, random split, five short-window features | 200 trees, chronological 80/20 holdout, causal aggregate, first/second differences, 1-hour/3-hour mean and 1-hour std. |
| XGBoost | 200 trees predicting next-minute aggregate | 500 trees, depth 6, learning rate 0.05, predicts current dominant-channel watts. Holdout score uses RMSE, MAE, NRMSE (RMSE / test mean), and relative aggregate energy error. |
| Anomaly detector | Synthetic flags with aggregate/delta/5-row std | Train-only household/hour/weekday baselines produce stratum z-scores. Logistic regression is fit to the available anomaly labels. The explicit paper alert rule `z > 2` is used for the alert flag; LR probability remains a diagnostic. |
| HMM | Fit all data, one-observation prediction | Three-state HMM fits only the chronological training segment and streams sequence context at inference. Accuracy is returned as unavailable because no regime truth labels exist. |
| LSTM | Full-data scaler and training, one-step target | Train-only scaler; two-layer 64-unit LSTM, dropout 0.2, 24-step history and 24-step (six-hour) target at 15-minute cadence. Evaluation is on held-out targets only. |
| Inference | 5-row feature calculation; population std differs from training | `PaperInferenceEngine` uses shared feature code, sample std, 15-minute cadence enforcement, the saved train baseline and scaler. Existing engine selects the isolated bundle when complete and reports `paper_v2`; otherwise it explicitly identifies its mode as `legacy-unvalidated`. |
| Dashboard metrics | `/model-metrics` intentionally corrupted RF predictions; grid F1 drift was simulated | `/model-metrics` reads saved held-out results only and reports unavailable when none exist. Synthetic per-feeder F1 history was removed; UI now says measured history is unavailable. |
| Leakage protection | Random row splits; full-data LSTM/HMM fit | Chronological split and forecast target partition checks, causal-feature test, test-only anomaly perturbation check, duplicate timestamp rejection. |

## Actual checks and run status

- **6 automated tests passed** using `.venv-paper` (`python -m unittest discover -s backend\tests -v`). They check 15-minute cadence, causal features, chronological holdout, no forecast targets crossing the split, train-only anomaly baselines, duplicate timestamp rejection, and known-value RMSE/MAE/NRMSE/energy-error calculations.
- Data preprocessing against the checked-in file produced **533 complete 15-minute intervals**: **426 train / 107 test** under the 80/20 chronological split. Five class counts: AC 205, fridge 140, geyser 96, washing machine 72, TV 20. These are dataset counts, not model scores.
- The original `.venv312` remains broken (`sklearn` is a namespace package; XGBoost lacks `scipy._lib`). A new isolated `.venv-paper` was installed from `backend/requirements.txt`; the environment check then passed with Python 3.12.10, scikit-learn 1.6.1, XGBoost 2.1.4, hmmlearn 0.3.3, PyTorch 2.6.0 CPU, and python-multipart 0.0.20.
- The model trainer completed and saved real holdout metrics and artifacts in `backend/artifacts/models/paper_v2/`. A smoke run through the shared inference engine processed 25 chronological 15-minute readings, returned all expected outputs, and identified `paper_v2` mode.
- The FastAPI `/model-metrics` function returned measured RF holdout accuracy, weighted precision/recall, and the HMM unavailability reason from the saved result JSON. It no longer adds random prediction errors.
- Reproduction inputs and settings are saved in `phase2_experiment_config.json`; an actual-results plot is saved in `phase2_proxy_metrics.svg`.

### Actual proxy holdout metrics

| Component | Held-out result | Notes |
|---|---:|---|
| RF dominant-appliance classifier | Accuracy 1.000; weighted precision/recall/F1 1.000 | 107 rows, five available synthetic labels. This unusually perfect score is retained as measured and should be treated as evidence of the synthetic label-generation rule, not household generalisation. |
| XGBoost dominant-channel power | RMSE 31.43 W; MAE 13.93 W; NRMSE 0.0349; energy error 0.00082 | Current dominant-channel target, 107 rows. Different target from the paper's underspecified regression protocol. |
| Logistic anomaly classifier | Accuracy 0.776; positive-class precision/recall/F1 0/0/0 | Predicts no positive anomalies on the 107-row holdout. Accuracy is dominated by the 83 non-anomaly rows. The explicit `z > 2` alert rule fired zero times. |
| Three-state HMM | Accuracy unavailable | State counts 40/39/28; no ground-truth regime labels exist. |
| 24-step LSTM | RMSE 295.31 W; MAE 218.57 W; NRMSE 0.2697; energy error 0.0292 | 107 held-out 6-hour-ahead targets. |

These values are not directly comparable with Table 2's 88.3% RF, 68 W XGBoost RMSE, 94.1% anomaly accuracy, 81.2% HMM accuracy, or 82 W LSTM RMSE. Data, class count, targets, and (for HMM) labels differ. The JSON file contains per-class precision/recall/F1 and complete metadata.

## Method limitations that still prevent exact Table 2 reproduction

The provided CSV is a synthetic five-appliance, single-household, one-minute dataset. It does not contain the paper's claimed 12-class Markov generator, household IDs, or standby/normal/peak ground truth. The paper also does not fully define regression target aggregation and gives both a logistic anomaly detector and a deterministic two-standard-deviation alert rule. The implementation exposes these limits instead of fabricating data or an HMM score. A valid exact Table 2 reproduction still requires the described dataset/generator and regime labels.

## Modification inventory

- Added `backend/requirements.txt`, `backend/scripts/check_ml_environment.py`, `backend/nilm_paper/`, and `backend/tests/`.
- Converted the five `train_*.py` entry points into compatibility launchers for the unified paper-method trainer. The former contents are preserved in `backend/legacy_phase1/training/`.
- Added `backend/core/paper_inference.py`; updated `backend/core/inference_engine.py` to select the complete paper bundle without replacing the legacy fallback.
- Removed injected RF label noise from `/model-metrics`; metrics now come from `evaluation_metrics.json` created by actual held-out predictions.
- Removed simulated F1 time series from `/grid-dashboard` and show a clear unavailable state in the UI.
- Updated the research and environment instructions in the root README.

