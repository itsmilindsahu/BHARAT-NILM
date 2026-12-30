# BHARAT-NILM Phase 1 inventory

**Scope:** inventory of the current project folder only. No dataset, model, source file, result, or dashboard was changed for Phase 1. The requested branch is `codex/nilm-research-inventory`.

## Status key

- **WORKING (smoke/proxy only):** a local command or test has run, but this does not establish scientific validity.
- **UNVERIFIED:** file or claim exists, but its provenance, full evaluation, or supporting evidence is absent here.
- **FAKE / DEMO:** synthetic or generated value presented by the app; not empirical NILM evidence.
- **BROKEN:** cannot be used as represented, or is empty/known to fail.
- **MISSING:** not present in this folder.

## Repository state

- Current branch: `codex/nilm-research-inventory` (created for the requested rebuild).
- The local checkout had extensive staged moves/deletions and unstaged modifications before this inventory. It is also based on the local `main` commit, which was behind the fetched GitHub `origin/main` at inventory time. Those existing changes were carried onto the new branch and were not reconciled in this phase.
- Existing `backend/legacy_phase1/` and `paper-reproduction/` directories are present in the working folder. The latter includes the prior user-provided manuscript copy. `legacy_phase1/` is a partial Phase 1 snapshot, not a complete relocation of the app or all old artifacts.
- Research code is currently under `backend/nilm_paper/`, tests under `backend/tests/`, and some outputs under `backend/reports/` and `backend/artifacts/models/paper_v2/`. Root-level `src/`, `configs/`, `results/`, `paper/`, and `legacy/` do not exist.
- Only this `INVENTORY.md` is added by Phase 1. The new branch itself changes Git metadata, not project files.

## Datasets

| Item | Status | Inventory |
|---|---|---|
| `backend/data/uk_dale.csv` | **FAKE / SYNTHETIC** | Not real UK-DALE. Inspection: 8,000 rows at one-minute intervals from 2023-01-01 00:00 through 2023-01-06 13:19; columns are timestamp, aggregate, dominant label, synthetic anomaly flag, and five channel columns. Labels: AC 3,080; fridge 2,142; geyser 1,439; washing machine 1,081; TV 258. It is produced by the local generator below. SHA-256: `F77CD239655142AF19DC9A613B9C3862B5A46CA2483F9FF652C3C4DE5BB2E364`.
| Real UK-DALE | **MISSING** | No HDF5/CSV data or local path is present. README references the name, but it is not the benchmark data.
| REFIT | **MISSING** | No REFIT data or local path.
| iAWE | **MISSING** | No iAWE data or local path.
| Other NILM datasets (REDD, ECO, Pecan Street) | **MISSING** | No files found.

The synthetic CSV is suitable only for smoke testing. It has one short trace, no household identifier, no real-world missingness, no independent household split, and no genuine appliance on/off target construction. Its `label` is the largest channel at a timestamp, not per-appliance disaggregation truth.

## Scripts and tests

### Research and data scripts

| File | Status | What it does / issue |
|---|---|---|
| `backend/scripts/training/generate_dataset.py` | **FAKE / DESTRUCTIVE TO INPUT** | Generates five synthetic appliances using fixed hour windows, independent Gaussian noise and injected spikes. Writes directly to `backend/data/uk_dale.csv`, so running it overwrites the current CSV. It is not a UK-DALE loader.
| `backend/scripts/training/train_rf.py` | **WORKING ENTRY POINT; PROXY ONLY** | Compatibility wrapper to the unified paper proxy trainer. Despite its name, it trains all paper_v2 components.
| `backend/scripts/training/train_gb.py` | **WORKING ENTRY POINT; PROXY ONLY** | Same unified trainer; not an isolated GB-only run.
| `backend/scripts/training/train_logreg.py` | **WORKING ENTRY POINT; PROXY ONLY** | Same unified trainer; not an isolated LR-only run.
| `backend/scripts/training/train_hmm.py` | **WORKING ENTRY POINT; PROXY ONLY** | Same unified trainer; not an isolated HMM-only run.
| `backend/scripts/training/train_lstm.py` | **WORKING ENTRY POINT; PROXY ONLY** | Same unified trainer; not an isolated LSTM-only run.
| `backend/nilm_paper/preprocessing.py` | **WORKING (unit-tested), LIMITED** | Validates input, resamples full 1-minute bins to 15-minute means, builds causal aggregate features, creates chronological holdout and sequence indices, and computes train-only household/hour/weekday z-scores. It currently requires the synthetic file's dominant label/anomaly/channel structure; it is not a general real-dataset loader.
| `backend/nilm_paper/train.py` | **WORKING (synthetic proxy run), NOT REAL-DATA VALIDATED** | Trains RF, XGBoost, logistic anomaly, 3-state HMM, and LSTM; saves a chronological holdout metrics JSON and paper_v2 artifacts. Uses one seed and one synthetic trace. It does not implement per-appliance on/off/power evaluation, unseen-home evaluation, alert false-rate/month, conformal prediction, or resolution sweep.
| `backend/core/paper_inference.py` | **WORKING (25-row smoke check), PROXY ONLY** | Loads paper_v2 artifacts and processes 15-minute input. It returns dominant appliance, watt regression, anomaly probability/z rule, HMM state, and LSTM forecast. No calibrated alert or conformal abstention.
| `backend/core/inference_engine.py` | **WORKING WITH PAPER_V2 PRESENT; LEGACY FALLBACK UNVERIFIED** | Selects paper_v2 when its files exist; otherwise falls back to old artifacts. Thus legacy behavior remains reachable when paper_v2 is absent.
| `backend/scripts/check_ml_environment.py` | **WORKING** | Import/version check for pinned ML packages.
| `backend/scripts/replay.py` | **UNVERIFIED / STALE CLAIMS** | Replays model predictions and writes a log. Its docstring contains example-looking accuracy/rate values that are not tied to a checked-in output file. It reports dominant-label accuracy, not per-appliance disaggregation metrics. It was previously run with broken `.venv312` and failed loading sklearn artifacts; not rerun in this inventory phase.

### Tests

| File | Status | Coverage / gap |
|---|---|---|
| `backend/tests/test_nilm_paper_preprocessing.py` | **WORKING** | Six passing tests: resampling, causal features, chronological split/forecast target boundaries, train-only stratum behavior, duplicate timestamps, and known-value regression metric formulas. No real-data loader, model performance, unseen-house, conformal, alert-rate, multi-seed or robustness tests.

### App scripts

| File / command | Status | Scope |
|---|---|---|
| `backend/app.py` | **DEMO APP; NOT A RESEARCH HARNESS** | FastAPI endpoints mix model calls with random/simulated household, industrial and grid values. Details are listed under hard-coded claims below.
| `backend/api/devices.py` | **DEMO / SIMULATED** | In-memory device CRUD/scheduling and simulated per-tick energy behavior; not NILM evaluation.
| `frontend/package.json` commands (`dev`, `build`, `start`, `lint`) | **APP ONLY** | Next.js dashboard commands; no experiment runner.
| `frontend/app/**` | **APP / DISPLAY LAYER** | Consumer, professor, grid, industrial and meter dashboards. Several labels describe the demo or old model configuration; not experiment outputs.

### Dependency manifests / environments

| Item | Status |
|---|---|
| `backend/requirements.txt` | **PINNED** Python 3.12 dependencies for the earlier proxy pipeline. It is not yet a complete clean research-repo lock for new dataset/model experiments.
| `backend/requirments.txt` | **COMPATIBILITY SHIM** (historically misspelled); contains `-r requirements.txt`.
| `frontend/package.json` / `frontend/package-lock.json` | **APP DEPENDENCIES**, unrelated to scientific evaluation.
| `.venv-paper` | **WORKING LOCAL ENVIRONMENT**, ignored by Git; used in the earlier proxy tests.
| `.venv312` | **BROKEN LOCAL ENVIRONMENT** from earlier checks: incomplete sklearn package and XGBoost missing `scipy._lib`.

## Models and artifacts

### Existing legacy model artifacts (`backend/artifacts/models/`)

| Artifact | Status |
|---|---|
| `rf_model.pkl` | **UNVERIFIED** — present; training provenance/version/split is not serialized in a checked-in manifest.
| `gb_model.pkl` | **UNVERIFIED** — same; old code trained next-step aggregate regression with a random row split.
| `logreg_model.pkl` | **UNVERIFIED** — old synthetic anomaly model; not a conformal or real-label alert model.
| `hmm_model.pkl` | **UNVERIFIED** — old HMM was fit on the whole synthetic trace; not a valid held-out score.
| `lstm_model.pt` and `lstm_scaler.pkl` | **UNVERIFIED LEGACY** — present; old trainer used full-data scaler/training and one-step target.
| `lstm_model.pkl` | **BROKEN** — zero-byte file.

The old artifacts have no recorded seed, exact dataset hash, train/test membership, environment lock, or reproducible evaluation output. Do not treat them as validated scientific models.

### Current paper_v2 proxy bundle (`backend/artifacts/models/paper_v2/`)

| Artifact | Status |
|---|---|
| `rf.joblib`, `xgboost.joblib`, `logreg_anomaly.joblib`, `hmm.joblib`, `lstm.pt` | **WORKING ON THE SYNTHETIC PROXY** — trained during the earlier Phase 2 run, loaded by a 25-reading inference smoke check. Not real-data models.
| `anomaly_baseline.joblib`, `lstm_scaler.joblib` | **WORKING ON THE SYNTHETIC PROXY** — derived from the training segment.
| `evaluation_metrics.json` | **MEASURED PROXY RESULT** — output from 426 train / 107 chronological test intervals, seed 42. It is not Table 2 reproduction.

Models missing for the requested research: always-off / mean / persistence baselines, combinatorial optimization, factorial HMM, per-appliance RF/XGBoost regressors, seq2point, transformer, calibration/conformal predictor, and any alert abstention model.

## Saved results and reports

| File | Status |
|---|---|
| `backend/artifacts/models/paper_v2/evaluation_metrics.json` | **ACTUAL SYNTHETIC PROXY OUTPUT**. RF accuracy 1.0 (five dominant labels); XGBoost RMSE 31.428 W / MAE 13.935 W; LR anomaly accuracy 0.776 with positive precision/recall/F1 all 0; HMM accuracy null because no regime truth; LSTM six-hour-ahead RMSE 295.312 W / MAE 218.575 W. 107 test rows. It has one seed and no household-level intervals.
| `backend/reports/phase2_experiment_config.json` | **CONFIG**, with sampling/model/split definitions. It describes the proxy run, not an exact paper reproduction.
| `backend/reports/phase2_run_status.json` | **STATUS RECORD** for proxy environment/run.
| `backend/reports/phase2_proxy_metrics.svg` | **PLOT FROM SAVED PROXY JSON**.
| `backend/reports/phase2_before_after.md` | **AUDIT REPORT**, with measured proxy results and limitations.
| `backend/reports/table2_audit.md` | **AUDIT REPORT**, lists Table 2/code mismatches.
| `paper-reproduction/proxy_results.json` | **DUPLICATE COPY** of paper_v2 metrics, not an independent run.
| `paper-reproduction/experiment_config.json` | **DUPLICATE CONFIG** for the proxy.
| `paper-reproduction/proxy_metrics.svg` | **DUPLICATE PLOT** for the proxy.
| `backend/reports/energy_report.pdf` | **UNVERIFIED** — present, but no source script, config, or result JSON tying it to measured experiment outputs.
| `backend/replay_log.json` | **MISSING** — no replay result file found.
| Root `results/` directory | **MISSING**.

## Manuscript and project claims

### Supplied manuscript (`paper-reproduction/source/NSRI-RA-2026-0099.pdf`)

**Status: manuscript source exists; claims below are paper-reported, not supported by this project’s data/code.** The source paper, its references, and the earlier paper-focused README/audits are present. No underlying household data, field-trial files, meta-analysis extraction sheet, city rollout data, or cost model scripts are present.

| Claim in manuscript | Status in this folder |
|---|---|
| Table 2: RF 88.3% accuracy; XGBoost RMSE 68 W; logistic anomaly 94.1% accuracy; HMM 81.2% accuracy; LSTM RMSE 82 W | **UNVERIFIED / NOT REPRODUCIBLE**. No matching dataset, generator, split indices, metric code or result output. Paper's stated 12-class/15-minute Markov data differs from the checked-in five-label/one-minute non-Markov synthetic CSV.
| Appliance feedback 11.5% reduction at 12 months, aggregate feedback 5.7%, enhanced billing 3.8% | **UNVERIFIED LITERATURE CLAIM**. No source-data extraction or local analysis.
| Named-appliance alerts prompt action in 63% of households in 48 hours | **UNVERIFIED FIELD-TRIAL CLAIM**. No trial data or script.
| Retention at 18 months: passive portal 71%, opt-in app 38% | **UNVERIFIED LITERATURE CLAIM**. No cohort data or analysis.
| Four-year citywide electricity intensity: mandatory NILM 8.3%; voluntary scenarios 1.1–2.4%; figure categories also show 0.8% and 1.8% | **UNVERIFIED POLICY/COMPARATIVE CLAIM**. No city dataset or causal design in this project.
| Server-side cost $30k/year per million customers; <0.003% billing revenue | **UNVERIFIED COST ESTIMATE**. No cloud bill or costing script.
| Table 3: $470k total CEDM cost; $800 annual bill; 8% savings/$64 per home; $256M 4-year aggregate, $25M loss avoidance, $281M benefit, 598:1 ratio; >100:1 at 2% savings | **UNVERIFIED / MODELLED CLAIM**. No underlying spreadsheet or data. The project's research question does not test energy savings.
| Abstract/introduction background claims (e.g. residential shares, 10–15% potential behavior savings, campaign 5–8% first-month reductions/decay, 300M Indian connections) | **UNVERIFIED HERE**. References are printed in the manuscript, but source texts and evidence extractions are not in this folder.

The earlier proxy run does not validate any of these manuscript claims and should not be used to support them.

### Repository and dashboard claims

| Source | Status / claim inventory |
|---|---|
| Root `README.md` | **MIXED / PARTLY STALE.** Accurately labels the CSV synthetic, but its opening says the platform disaggregates per appliance and describes five models as operational. It also retains old model specs (RF 150 trees / five one-minute features, GB 200 trees predicting next aggregate, etc.), “held-out 20%” model-metric description, and grid F1 drift feature. These do not describe the paper_v2 proxy pipeline and are not validated research claims.
| Original Table 2 / policy claims repeated in `paper-reproduction/README.md`, `table2_audit.md`, `phase2_audit.md` | **DOCUMENTATION OF CLAIMS/PROXY, NOT NEW EVIDENCE.** The paper values are explicitly attributed to the old manuscript; the proxy values are backed by `evaluation_metrics.json` and explicitly scoped as synthetic.
| `backend/app.py` dashboard responses | **FAKE / DEMO VALUES.** Routes generate random household usage/cycles, power factor, confidence, occupancy/energy breakdowns, feeder losses/theft suspects, and savings estimates. `/simulate-upgrade` uses fixed simulated wattages. These are not NILM experiments or measured household findings.
| `backend/app.py` `/model-metrics` | **WORKING FOR SAVED PROXY JSON ONLY.** Reads `paper_v2/evaluation_metrics.json`, returns measured RF aggregate fields plus nested saved results for all proxy models when present, otherwise reports unavailable. It does not calculate results itself; the professor UI displays only RF accuracy/precision/recall.
| `backend/app.py` `/grid-dashboard` and `frontend/app/grid/page.tsx` | Active backend now says measured F1 history is unavailable, but the front-end subtitle still advertises “F1 Drift Monitoring”; this label is **STALE**. Legacy app snapshot contains generated random F1 traces and is **FAKE**.
| `frontend/app/professor/page.tsx` | **STALE/HARD-CODED DESCRIPTIONS.** Model cards still describe old RF/LSTM configurations. Some headings call values “EXACT F1” while the displayed metrics are accuracy/precision/recall from the proxy RF endpoint.
| `frontend/app/components/NotificationContext.tsx` | **STALE LOGIC.** Uses an 88% accuracy alarm and references `auc`, which the active `/model-metrics` response does not provide. Not an evaluation.
| Other consumer/industrial/grid dashboard savings, confidence and benchmarks | **FAKE / SIMULATED.** Product UI estimates are generated by app formulas/random values; they are not tested behavior change, audited savings, or prediction reliability.

## Required research assets not found

- Real UK-DALE path and verified data version/license manifest.
- REFIT primary dataset path and iAWE optional path.
- Dataset loaders, meter/channel metadata handling, appliance alignment, on/off thresholds, and label-quality report for the real data.
- Per-appliance on/off and power labels/results, with clear units and missing-data accounting.
- Splits by unseen home, cross-dataset test, per-home chronological splits, and a leakage-tested evaluation harness for real data.
- Results across 1, 5, 15, 30 and 60 minutes; several seeds; home-level confidence intervals.
- Alert definition and conformal/calibration artifacts; coverage, abstention, false/missed alerts per home-month and alert delay.
- Robustness runs for gaps, noise, season changes and unseen appliances.
- Comparisons against the requested baselines and models.
- Auto-generated `results/` directory and one command that regenerates all tables/figures from scripts/config/seeds.
- Verified full-text bibliography notes for claims in the old manuscript. The existing manuscript references are not a checked literature review.

## Phase 1 decision

There is a working experiment scaffold for a small synthetic proxy, but **there is no real dataset or evidence that answers the research question**. The current project is a demo app plus an unvalidated legacy model bundle and a limited proxy pipeline. The apparent Table 2 match question is moot: its values are not reproduced, and the previous proxy numbers are not comparable. Stop here for approval before any restructure, data-path request, or experiment.

