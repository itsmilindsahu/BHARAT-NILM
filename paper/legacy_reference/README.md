# Paper research record and NILM reproduction

This folder collects the supplied paper, its reported methods and results, and the reproducibility audit and proxy evaluation for this repository. It is the paper-focused entry point for the Bharat NILM work.

> **Reproduction status:** Table 2 is not exactly reproducible from the code and data supplied with the project. The results below keep the paper's reported values separate from the actual proxy measurements. Nothing was tuned to match the paper.

## Paper

**From opt-in to infrastructure: Non-intrusive load monitoring, sustained household energy conservation, and the Civic Energy Disaggregation Mandate**  
Milind Sahu and Darun A, BS-MS Programme / BS-ESS, Indian Institute of Science Education and Research Tirupati. NSRI Research Archive, record **NSRI-RA-2026-0099**, 2026.

The full user-provided manuscript is included at [`source/NSRI-RA-2026-0099.pdf`](source/NSRI-RA-2026-0099.pdf).

## What the paper argues

The paper argues that continuous, named-appliance feedback can sustain household electricity savings better than aggregate or opt-in feedback. It proposes the Civic Energy Disaggregation Mandate (CEDM), in which utilities run NILM server-side and surface appliance identity, time-of-use projections, and anomaly alerts through existing billing portals and SMS.

The manuscript reports the following evidence claims. They are claims made by the paper and are not independently reproduced by this repository:

| Reported claim | Value in paper |
|---|---:|
| Appliance-level feedback reduction at 12 months | 11.5% |
| Aggregate smart-meter feedback reduction | 5.7% |
| Enhanced-billing reduction | 3.8% |
| Households acting after named-appliance alert within 48 hours | 63% |
| Behaviour retained at 18 months: passive portal / opt-in app | 71% / 38% |
| Four-year city-wide intensity reduction: mandatory NILM | 8.3% |
| Claimed operating cost per million customers | $30,000/year |

The policy and literature claims above are separate from the code-level Table 2 model evaluation.

## Table 2 as reported by the paper

The manuscript describes an 8,000-row synthetic UKDALE-style evaluation, 15-minute samples, 12 appliance classes, and a chronological 80/20 split. It reports:

| Component | Reported task | Reported result |
|---|---|---:|
| Random Forest | Dominant-appliance classification | 88.3% accuracy |
| XGBoost | Load regression | RMSE 68 W |
| Logistic Regression | Anomaly classification | 94.1% accuracy |
| HMM | Regime classification | 81.2% accuracy |
| LSTM | Sequence forecasting | RMSE 82 W |

These numbers are transcribed from Table 2. They are not results from the checked-in project run.

## What the project actually contains

The checked-in `backend/data/uk_dale.csv` is synthetic, not the real UK-DALE benchmark. It has 8,000 one-minute rows, five appliance channels/labels, one short continuous household-like trace, and no HMM regime labels or household IDs. Its generator uses fixed hour windows and independent noise; it does not implement the paper's stated 12-class Markov occupancy generator.

The original code used random row splits for several models, fitted the LSTM scaler and HMM on all rows, and included fabricated dashboard metrics. The paper-specific pipeline now uses shared train/inference preprocessing, full 15-minute bins, a chronological holdout, train-only HMM/LSTM fitting, explicit 24-step-ahead LSTM targets, and measured dashboard results. The Phase 1 implementation is preserved under `backend/legacy_phase1/`.

## Actual Phase 2 proxy evaluation

The proxy pipeline resampled the available synthetic file into **533 complete 15-minute intervals**: 426 training and 107 held-out test intervals. It used five classes, not the paper's 12.

| Component | Measured proxy result | Interpretation |
|---|---:|---|
| RF dominant-appliance classifier | Accuracy 1.000; weighted precision, recall and F1 1.000 | Exact on this small synthetic holdout. This likely reflects the synthetic label-generation structure; it is not household generalisation evidence. |
| XGBoost dominant-channel power | RMSE 31.43 W; MAE 13.93 W; NRMSE 0.0349; energy error 0.00082 | Current dominant-channel power target. This is not necessarily the paper's regression target. |
| Logistic anomaly classifier | Accuracy 0.776; positive-class precision, recall and F1 0 | It predicted no positive anomalies on the holdout; the `z > 2` alert rule fired zero times. Accuracy is dominated by 83 normal intervals. |
| Three-state HMM | Accuracy unavailable | State counts were measured, but ground-truth Standby/Normal/Peak labels are absent. |
| 24-step LSTM | RMSE 295.31 W; MAE 218.57 W; NRMSE 0.2697; energy error 0.0292 | Aggregate forecast 24 × 15-minute steps ahead. |

These proxy values should not be compared as equivalent replications of Table 2: the dataset, class count, regression definitions, and HMM labels differ. The RF's perfect result and the anomaly model's zero positive recall are retained as measured outcomes, not adjusted.

![Proxy holdout measurements](proxy_metrics.svg)

Machine-readable per-class and aggregate metrics are in [`proxy_results.json`](proxy_results.json). The experiment settings are in [`experiment_config.json`](experiment_config.json).

## Reproducing the proxy run

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv-paper
.\.venv-paper\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv-paper\Scripts\python.exe backend\scripts\check_ml_environment.py
Push-Location backend
try { ..\.venv-paper\Scripts\python.exe -m nilm_paper.train }
finally { Pop-Location }
```

Run the automated checks with:

```powershell
.\.venv-paper\Scripts\python.exe -m unittest discover -s backend\tests -v
```

The trainer writes model artifacts and `evaluation_metrics.json` under `backend/artifacts/models/paper_v2/`. This folder is isolated from the original model files. The dashboard's `/model-metrics` route reads the held-out results file and reports unavailable if it is missing.

## Reproduction limits and next data requirements

The exact Table 2 values remain unverified. The supplied paper does not provide a complete generator, the 12 appliance definitions and their parameters, household IDs/split membership, regime ground truth, or a complete regression metric protocol. The anomaly section also describes both a logistic classifier and a deterministic two-standard-deviation alert rule; the implementation reports the LR classifier and the `z > 2` rule separately.

To reproduce Table 2 exactly, obtain the described 8,000-row, 15-minute dataset (or its exact generator and parameters), household labels/split, regime truth labels, and the exact regression target definitions. No real UK-DALE validation, unseen-household generalisation, CO/FHMM/Seq2Point comparison, or alternate sampling-resolution study is included in this phase.

## Audit files

- [`table2_audit.md`](table2_audit.md): paper/code discrepancies and original reproduction failure.
- [`phase2_audit.md`](phase2_audit.md): before/after implementation details, checks, and actual proxy metrics.

