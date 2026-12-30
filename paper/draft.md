# When can a 15-minute NILM prediction support a named-appliance alert?

## Working draft based on the completed baseline subset

### Abstract

Household alerts based on non-intrusive load monitoring (NILM) require more
than low average power error: the system must identify an appliance event
without creating excessive false alerts. We evaluate Random Forest and
XGBoost regressors on selected UK-DALE kettle, microwave, and toaster channels
at 15-minute resolution. Evaluation holds out one home at a time, uses a
chronological calibration tail from the remaining homes, and derives event
labels from within-bin appliance readings and source metadata thresholds.
Kettle event detection is materially stronger than microwave and toaster
detection in this small evaluation, while toaster energy error is high.
However, only three homes are available to this experiment, toaster metadata
thresholds are missing for one held-out fold, and the decision cutoff is
F1-tuned rather than a calibrated probability or conformal guarantee. These
results therefore do not establish a household alert criterion. The generated
per-appliance results are in
[`results/experiments/phase4_15min_baselines/table_15min_summary.csv`](../results/experiments/phase4_15min_baselines/table_15min_summary.csv).

### Research question

At 15-minute resolution, under what conditions is appliance disaggregation
reliable enough to send a household an alert naming a specific appliance?

### Data and protocol

The current experiment uses the local UK-DALE 2017 disaggregated data for
houses with active-power mains channels. It includes houses 1, 2, and 5 and
the kettle, microwave, and toaster channels. The selected appliance channels
are mapped to EcoManager plug meters using author-maintained metadata; their
power is treated as active watts. The source data and selected-channel
metadata are documented at the [UK-DALE data DOI](https://doi.org/10.5286/ukerc.edc.000004)
and [author-maintained house metadata](https://github.com/JackKelly/UK-DALE_metadata).

Leave-one-house-out evaluation holds out each home in turn. In each training
home, the first chronological portion is used to fit a model and the remaining
tail is used to select a model-specific predicted-power cutoff by F1. The
held-out home is used only for final scoring. Inputs are aggregate active
power, causal differences, elapsed-time rolling aggregate summaries, and UTC
calendar fields. The House 1 kettle/toaster sensor-swap period is masked.

The power target is the mean observed appliance power in each interval. Event
truth is positive when any observed appliance reading in that interval
strictly exceeds the median author-provided on-power threshold among training
homes. A held-out toaster fold has no training-home threshold, so its event
metrics are unavailable. Models are always-off, training-mean, Random Forest,
and XGBoost; model settings and seeds are in
[`configs/phase4_15min_baselines.json`](../configs/phase4_15min_baselines.json).

### Results

Per-appliance MAE, NRMSE, energy error, precision, recall, and event F1 are
reported in the script-generated
[`summary table`](../results/experiments/phase4_15min_baselines/table_15min_summary.csv).
The household-cluster bootstrap intervals are generated over held-out homes;
seed repeats are averaged within each home. With only a few held-out homes,
these intervals are descriptive and should not be read as population-level
precision. The saved predictions and per-fold metrics are available in
[`predictions.csv.gz`](../results/experiments/phase4_15min_baselines/predictions.csv.gz)
and [`metrics.json`](../results/experiments/phase4_15min_baselines/metrics.json).

Across the evaluated homes, the kettle has the strongest event-detection
results among these appliances. Microwave event F1 is low, and toaster event
F1 is low in the folds where a source threshold is available. The simple
baselines remain useful comparisons: always-off has no event recall, while a
training-mean power estimate can have large relative energy error for sparse
appliances. The results do not support one common alert cutoff across these
appliances.

### Interpretation

This baseline subset does not answer when a named-appliance alert is
reliable enough for household use. The best observed event performance varies
by appliance, and this experiment has no held-out-home probability calibration,
conformal abstention, alert-episode false-alarm rate, or event-delay analysis.
The F1-tuned power cutoff is a decision threshold; it is not a confidence
guarantee. No savings, policy, or user-retention claims are evaluated.

### Limitations and next analyses

The evidence is limited to three UK-DALE homes, three appliances, one
resolution, and Random Forest/XGBoost plus simple baselines. Appliance
threshold metadata is incomplete for toaster. Cross-dataset testing, the
resolution study, Seq2Point, alert episodes per home-month, delay, and
conformal or calibrated abstention have not been run. The benchmark also uses
the observed appliance channel maximum within each bin as event truth; missing
samples inside a bin can hide an event. The archived synthetic CSV and old
paper results are not used.

### Reproducibility

The experiment config records models and seeds, and the runner writes actual
predictions before metrics. A single command regenerates UK-DALE staging,
predictions, metrics, the results table, and figure:

```powershell
.venv-paper\Scripts\python.exe -m src.evaluation.run_phase4_15min
```

The local UK-DALE archive is not included in Git. It is required to regenerate
the raw-data staging outputs.
