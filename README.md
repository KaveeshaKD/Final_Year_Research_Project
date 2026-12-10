# CeylonGo · Company-Level Monthly Tourist Demand Forecasting and Classification

Research component **J26-ISE-312** (H.M.V.L. Herath, IT23275492) of the CeylonGo platform.

The system forecasts how many tourists the company will serve each month, gives a likely range for each month and classifies each month as **High / Medium / Low** demand. It also splits the forecast by source country, explains what drives it, and checks itself against what actually happened. It is a full stack: a Python forecasting engine, a FastAPI service backed by **MongoDB**, and a React dashboard built from the CeylonGo prototype ("Demand Forecast" screen).

---

## 1. What changed from the proposal's methodology

The proposal planned Seasonal Naïve, SARIMA/SARIMAX, Random Forest and XGBoost with a single train/test split. Those models are all kept, so the proposal's research questions can still be answered. They now sit inside a current (2025–2026) forecasting methodology:

| Area | Proposal | Implemented |
|---|---|---|
| Models | Seasonal Naïve, SARIMA(X), RF, XGBoost | All of those **plus** AutoETS, AutoTheta (StatsForecast), **LightGBM direct multi-horizon** models, and **Amazon Chronos-3** (Dec 2026), a pretrained time-series *foundation model* used zero-shot with past and known-future covariates. |
| Training design | one model per horizon / recursive | **Direct, pooled multi-horizon** learning: one tree model learns all horizons 1–12 from (origin, horizon) rows, so errors don't compound. The target is level-normalised (log ratio to the last 12-month mean), so the model learns *shape* rather than absolute level. Recent observations are weighted more (half-life 24 months). |
| Structural breaks | – | COVID-19, the 2022 economic crisis and the 2026 Middle-East conflict are explicit context features. For Chronos-3 (G3), months of *finished* disruption episodes are passed as missing values (**disruption-aware context**): validation MAE 139 → 82. |
| Evaluation | single chronological split | **Rolling-origin (expanding-window) backtest**: every origin is re-fitted only on data up to that month. **Validation (2024)** is used for every choice (model, Optuna tuning, ensemble weights, interval calibration); **test (2025-01 → 2026-10)** is used only for reporting. |
| Tuning | manual | **Optuna TPE** Bayesian optimisation on the validation window only. |
| Uncertainty | none | **Split-conformal prediction intervals** (80% "likely range"), calibrated per horizon on out-of-sample errors. They have a distribution-free coverage guarantee. |
| Classification | thresholds on the point forecast | Thresholds on the point forecast **plus class probabilities** (P(High/Medium/Low)) from the forecast distribution. Thresholds can be changed through the API without retraining. |
| Combination | – | Inverse-validation-MAE **weighted ensemble** of the 3 best models. |
| Significance | – | **Diebold–Mariano** tests with the Harvey–Leybourne–Newbold small-sample correction (vs seasonal naïve, and G2/G3 vs G1). |
| Explainability | – | **SHAP** (TreeExplainer): global feature importance plus per-month drivers, shown in plain language. |
| Country view | – | Top-down **forecast-proportions reconciliation** by source country (AutoETS per country, largest-remainder rounding), so countries always add up to the company total. |
| Leakage control | – | Unit tests prove that forecasts at an origin are unchanged when every value after the origin is scrambled. |

## 2. Results on the real data

From the stored run (82 months, 7,567 bookings, trained in 123 s on a laptop CPU). Validation = 2024, test = 2025-01 → 2026-10; MAE in tourists per month for forecasts 1–6 months ahead; thresholds 500 / 700.

| Model | Features | Validation MAE | **Test MAE** | Test MAE, 1 month ahead | 80% range coverage (test) | Class accuracy (test) |
|---|---|---:|---:|---:|---:|---:|
| Random Forest ✅ selected | G3 | 62.0 | **83.6** | 88.4 | 74% | 76% |
| Weighted ensemble | G3 | 64.5 | **86.0** | 86.4 | 74% | 77% |
| LightGBM · + national + seasonal | G3 | 65.0 | **86.9** | 89.5 | 73% | 78% |
| XGBoost | G3 | 78.0 | **89.2** | 81.7 | 79% | 77% |
| Chronos-3 · + national + seasonal & context | G3 | 82.3 | **79.6** | 73.1 | 93% | 78% |
| SARIMA (auto) | G1 | 92.3 | **94.2** | 94.8 | 91% | 66% |
| LightGBM · company only | G1 | 103.4 | **114.2** | 110.1 | 92% | 72% |
| LightGBM · + national | G2 | 106.0 | **101.7** | 95.3 | 91% | 67% |
| SARIMAX + national | G2 | 124.0 | **181.9** | 117.9 | 85% | 56% |
| SARIMAX + national + context | G3 | 125.6 | **149.4** | 113.9 | 85% | 61% |
| Chronos-3 · zero-shot | G1 | 127.5 | **72.3** | 70.1 | 97% | 85% |
| Seasonal Naïve (benchmark) | G1 | 131.8 | **97.8** | 98.0 | 100% | 65% |
| Chronos-3 · + national | G2 | 137.4 | **76.5** | 68.7 | 99% | 78% |
| AutoETS | G1 | 193.0 | **135.6** | 104.5 | 98% | 56% |
| AutoTheta | G1 | 345.5 | **238.7** | 125.8 | 98% | 45% |

**G1 → G2 → G3 (does extra information help?)**, test MAE:

* LightGBM: G1 114.2 → G2 101.7 → G3 86.9
* Chronos-3: G1 72.3 → G2 76.5 → G3 79.6
* ARIMA family: G1 94.2 → G2 181.9 → G3 149.4

**Key findings (for the thesis discussion)**

1. **The validation-selected model beats the benchmark.** Random Forest (G3) was chosen on 2024. On the untouched 2025–26 test window its MAE is 83.6, **14.5% lower than seasonal naïve** (97.8). The weighted ensemble and LightGBM-G3 are close behind.
2. **The foundation model is the strongest on the test window but was not chosen.** Chronos-3 zero-shot has the lowest test MAE (72.3, 1-month-ahead 70.1). In 2024, though, its context was still dominated by the COVID collapse and it did poorly (validation 127.5). Disruption-aware context fixes most of that (G3: validation 82.3, test 79.6). Because choices are made only on validation, the reported result stays honest. The finding is that pretrained models gain the most as clean post-shock history accumulates, so retraining will likely pick them as data grows.
3. **National arrivals and context help learned models, not classical ones.** LightGBM improves G1 → G2 → G3 (114.2 → 101.7 → 86.9, **−24%**). SARIMAX gets *worse* with national arrivals, because the future national values must themselves be projected. Chronos-3 already infers seasonality from the company series alone.
4. **Significance is limited by sample size.** With 22 test months no model is significantly better than seasonal naïve at the 5% level (Diebold–Mariano with HLN correction; the closest is Chronos-3 + national, p = 0.069). Report effect sizes with this caveat.
5. **Classification.** High and Medium months are recognised well (F1 ≈ 0.8). The few "Low" test months sit just under the 500 threshold and are predicted as Medium. The class probabilities shown in the dashboard make that uncertainty visible, and the thresholds can be changed through the `/api/settings` endpoint.
6. **Intervals.** The conformal 80% range covered 74% of test months for the selected model. The slight under-coverage comes from the 2026 conflict shock, which was absent from the calibration year.

Exact numbers change slightly when the models are retrained on new data. `/api/evaluation/latest` always returns the current run.


## 3. Architecture

```
 Excel/CSV uploads ──► FastAPI (/api) ──► MongoDB  ceylongo_demand
   bookings, SLTDA        │   async PyMongo         ├─ bookings            cleaned booking records (PII removed)
                          │                         ├─ sltda_monthly       national arrivals per month (+ per country)
 React dashboard ◄────────┤                         ├─ uploads             data-quality report of every import
  (Vite, Recharts)        │                         ├─ monthly_dataset     modelling dataset (one row per month)
                          │                         ├─ model_runs          evaluation, SHAP, EDA, split, metadata
 CeylonGo tourist app ◄───┤ /integration/…          ├─ backtest_predictions every out-of-sample prediction
  / ops planner           │                         ├─ forecasts           every issued forecast (history)
                          ▼                         ├─ settings, jobs      thresholds/config, training jobs
                 training worker thread             └─ artifacts (GridFS)  trained LightGBM model (joblib)
                 forecasting/ engine (pure Python, no web dependencies)
```

```
backend/
  forecasting/            forecasting engine (usable without the API)
    ingest.py             reading, cleaning, PII removal, status normalisation  (FR01-FR03, NFR10)
    monthly.py            monthly aggregation, disruption flags, country table   (FR04, NFR07)
    features.py           leakage-safe (origin, horizon) feature builder G1/G2/G3 (FR06, FR07)
    models/               statistical.py · ml.py (LightGBM/XGBoost/RF + Optuna) · foundation.py (Chronos-3)
    backtest.py           rolling-origin evaluation, train/validation/test split
    intervals.py          split-conformal prediction intervals
    classify.py           High/Medium/Low + class probabilities + threshold suggestions (FR10)
    metrics.py            MAE, RMSE, MAPE, sMAPE, MASE, bias, coverage, Winkler, F1, Diebold-Mariano (FR14)
    hierarchy.py          country forecasts + reconciliation
    explain.py            SHAP explanations (NFR09)
    eda.py                seasonality, lag correlation, annual summary, mix analysis (FR05)
    pipeline.py           orchestrates everything into one result document (FR08, FR09)
  app/                    FastAPI service: config, db, routers, services (jobs, imports)
  cli.py                  command-line seed / import / train / status
  tests/                  27 tests: leakage, metrics, ingestion/PII, API
frontend/                 React 19 + TypeScript + Recharts dashboard
scripts/                  setup.ps1, start-all.ps1, start-mongo.ps1, start-backend.ps1, start-frontend.ps1
data/                     bundled datasets (company bookings, SLTDA arrivals)
```

## 4. Running it (Windows)

Requirements: Python 3.12 (the setup installs it through `uv` if missing), Node.js 20+, internet for the first setup.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-all.ps1
```

Then open **http://127.0.0.1:8000** (API docs: **http://127.0.0.1:8000/docs**). On the first start with an empty database the bundled datasets are loaded and the models are trained automatically. Training takes about 2 minutes on a laptop CPU, and the top bar shows progress.

Manual start, one terminal each:

```powershell
scripts\start-mongo.ps1
```

```powershell
scripts\start-backend.ps1
```

```powershell
scripts\start-frontend.ps1
```

`start-frontend.ps1` is the hot-reload dev server on http://localhost:5173; it is only needed when you change the UI.

Command line (from `backend`):

```powershell
.venv\Scripts\python.exe cli.py train
```

```powershell
.venv\Scripts\python.exe -m pytest tests -q
```

Configuration lives in `backend/.env` (see `.env.example`): MongoDB URI/database, optional `API_KEY` (protects uploads, settings and training via the `X-API-Key` header), `CHRONOS_MODEL`, `DISABLE_FOUNDATION`.

## 5. Using the dashboard

* **Demand Forecast**: year and month selectors and a source-country filter. KPIs, actual-vs-forecast trend with likely range and thresholds, monthly bars with range whiskers, annual and same-month comparisons, a stacked country chart and a country table. Clicking a month opens it: the chance of each demand level, SHAP drivers, an operational planning estimate (bookings, vehicle-days, vehicle mix) and a country breakdown.

The dashboard shows only the Demand Forecast page (no upload, insights, history, evaluation or settings screens, and no retrain button). New data is loaded and settings are changed through the API (`/docs`) or the CLI (`backend/cli.py`); evaluation results are available from `/api/evaluation/latest`.

## 6. API (all under `/api`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | service and MongoDB status |
| POST | `/data/bookings?mode=replace\|append` | upload booking export (xlsx/csv) → quality report (FR01, FR03) |
| POST | `/data/sltda` | upload SLTDA monthly arrivals (FR02) |
| POST | `/data/seed` | load the bundled datasets |
| GET | `/data/summary`, `/data/monthly`, `/data/eda` | data overview, modelling dataset, exploratory analysis (FR05) |
| POST | `/pipeline/train` | start a training run (background job) (FR08) |
| GET | `/pipeline/status`, `/pipeline/jobs/{id}`, `/runs`, `/runs/{id}/artifacts/{name}` | jobs, runs, model download |
| GET | `/forecast/latest`, `/forecast/{id}` | full forecast with history, countries, intervals, SHAP (FR09, FR11, FR12) |
| GET | `/forecast/predict?period=YYYY-MM` | one month: tourists, range, level, probabilities (FR09, FR10) |
| GET | `/forecast/history` | all issued forecasts with realised actuals (FR13) |
| GET | `/evaluation/latest` | complete evaluation (FR14) |
| GET/PUT | `/settings` | thresholds and training configuration (FR10) |
| GET | `/integration/demand-summary?months=6` | compact feed and a tourist-app message for other CeylonGo components (FR15) |

## 7. Requirement coverage

| Requirement | Where |
|---|---|
| FR01–FR04 import, cleaning, monthly aggregation | `ingest.py`, `monthly.py`, `/api/data/*`, `uploads` collection |
| FR05 historical analysis | `eda.py`, `/api/data/eda` |
| FR06–FR07 features (lags, same month last year, rolling means, national indicators, season/month) | `features.py` groups G1/G2/G3 |
| FR08 model execution | `pipeline.py`, background job, `POST /api/pipeline/train` / CLI |
| FR09 monthly prediction | Demand Forecast page, `/forecast/predict` |
| FR10 classification | `classify.py`, thresholds in `/api/settings`, class probabilities |
| FR11–FR12 visualisation, historical vs predicted | Demand Forecast page (actual + forecast on one timeline) |
| FR13 storage | `forecasts` collection, `/api/forecast/history` |
| FR14 evaluation | `metrics.py`, `backtest.py`, `/api/evaluation/latest` |
| FR15 integration | `/integration/demand-summary`, OpenAPI docs |
| NFR01 performance | full retrain ~2 min on CPU; Chronos-3 forecasts in < 1 s |
| NFR02 accuracy/reliability | rolling-origin chronological testing, conformal intervals, significance tests |
| NFR03 security | optional API key on write endpoints, MongoDB bound to localhost, PII dropped on import |
| NFR04 usability | prototype design language, plain-language labels and tooltips |
| NFR05 scalability | append uploads + retraining via API or CLI; engine independent of dataset length |
| NFR06 maintainability | separate engine / API / UI packages, tests |
| NFR07 data integrity | one target definition (passengers of completed bookings by service month), country totals reconcile exactly |
| NFR08 availability | stateless API, jobs recovered after restart, health endpoint |
| NFR09 explainability | SHAP global and per-month drivers |
| NFR10 privacy | names, e-mails, phones, passport/NIC and addresses removed before storage |

## 8. Data expected

> The company booking file is not in the repository because it contains customer personal data. Put it at `data/company_bookings.xlsx` before running; the server loads it on first start and the tests read it from there.

**Company bookings** (one row per booking): `Service Date`, `Passenger Count` and `Booking Status` are required. Optional columns used when present: booking date, source country, customer type, tour type, tour duration, vehicle type, booking channel, cancellation date/reason, external disruption. Column names are matched flexibly.

**SLTDA arrivals** (one row per month): a month column and total arrivals; optional per-country columns.

**Target**: tourists served = passengers of *completed* bookings, counted in the month of service.
