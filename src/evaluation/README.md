# Evaluation

`run_15min_baselines.py` evaluates actual UK-DALE 15-minute mean-power
predictions using leave-one-house-out folds. The event truth for a bin is
positive when any observed 6-second target reading exceeds the training-house
median of author-provided on-power thresholds. The prediction power cutoff is
calibrated by F1 on the final chronological 20% of each training home. The
held-out home is not used for model fitting or cutoff calibration. For each
fold, the model is fitted on the first 80% of each training home. Regression
metrics use bin mean power; event metrics use the event label and calibrated
cutoff. The source threshold is missing for some toaster folds, so toaster
event metrics remain unavailable there.

Regenerate staging, model predictions, metrics, the summary table, and figure
from the repository root in one command:

```powershell
.venv-paper\Scripts\python.exe -m src.evaluation.run_phase4_15min
```

The run writes actual predictions and metrics under
`results/experiments/phase4_15min_baselines/`. The earlier mean-power versus
instantaneous-threshold pass is retained with `*_diagnostic` filenames; its
event scores do not represent within-bin appliance-event detection.
The tabular and visual summaries are generated from the saved metrics JSON by
`summarize_15min_results.py`; the SVG uses no additional plotted or edited
values.
