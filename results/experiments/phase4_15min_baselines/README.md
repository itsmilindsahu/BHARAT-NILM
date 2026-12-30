# 15-minute unseen-house baseline output

All values in this directory come from the saved experiment configuration and
actual UK-DALE predictions. `metrics.json` contains the three held-out-house
folds, per-fold/per-seed metrics, and household-cluster bootstrap summaries.
`predictions.csv.gz` contains each paired target and model prediction.
`table_15min_summary.csv` and `figure_15min_baseline_metrics.svg` are generated
from the metrics JSON by `src.evaluation.summarize_15min_results`.

The analysis uses houses 1, 2, and 5 and kettle, microwave, and toaster. Models
are always-off, training mean, Random Forest, and XGBoost. Regression targets
are observed appliance mean power within each 15-minute bin. Event truth is
positive if any observed appliance reading in the bin exceeds the median
author-provided threshold among training houses. A model-specific prediction
cutoff is selected by F1 on chronological training-house calibration tails.
No held-out-house rows participate in model fitting or cutoff selection.

The event cutoff is an F1-tuned decision threshold, not a conformal guarantee
or calibrated probability. Results cover only three UK-DALE homes. Toaster
event scores are unavailable when no training-house threshold is recorded.
False-alert episodes, delay, abstention, other sampling resolutions, Seq2Point,
and cross-dataset evaluation are not included in this run.

The earlier comparison of 15-minute mean power directly against instantaneous
source thresholds is preserved as `*_diagnostic` output. It is not used for
event claims.
