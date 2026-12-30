# NILM alert reliability research

This repository is being rebuilt to answer:

> **At 15-minute resolution, when is appliance disaggregation reliable enough to send a household a named-appliance alert?**

## Evidence status

The local CEDA UK-DALE archive is available as `ukdale.zip`; it is ignored by Git because of its size. Archive inventory is saved at [results/data/ukdale_archive_inventory.json](results/data/ukdale_archive_inventory.json). Verified resampling and within-bin target maxima for the selected kettle, microwave, and toaster channels in houses 1, 2 and 5 are under `results/data/ukdale_15min_common_appliances_with_max/`. The first actual 15-minute unseen-house baseline run is saved under `results/experiments/phase4_15min_baselines/`, with full predictions, metrics, a CSV summary, and an SVG figure. It covers always-off, training-mean, Random Forest, and XGBoost; it does not yet cover Seq2Point, other resolutions, conformal prediction, or alert episodes. The former `legacy/backend/data/uk_dale.csv` is synthetic and archived for smoke-test reference only. Legacy proxy metrics do not answer the research question.

## Repository layout

```text
src/
  data/         dataset readers, archive checks, resampling
  features/     causal aggregate-only feature definitions
  models/       model implementations (additional architectures pending)
  evaluation/   metrics, splits, actual 15-minute baseline runner
configs/        experiment configurations
tests/          tests for data, leakage, metrics and alerts
results/        generated outputs; legacy proxy results are explicitly marked
paper/          source manuscript reference and later paper material
legacy/         archived app, dashboard, old models and previous pipeline
```

## Environment

Use Python 3.12 and install the pinned research baseline:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The pinned requirements include the data and model packages used by the active baseline. The old Next.js/FastAPI dashboard is archived under `legacy/`; it is not an experiment runner.

## Run the completed 15-minute baseline

Regenerate all UK-DALE staging, model, metric, table, and figure outputs in
one command. Details are documented in
[`src/evaluation/README.md`](src/evaluation/README.md):

```powershell
.venv-paper\Scripts\python.exe -m src.evaluation.run_phase4_15min
```

The old manuscript remains archived and is not a source of results for this
study. See [INVENTORY.md](INVENTORY.md) for the original code audit.
