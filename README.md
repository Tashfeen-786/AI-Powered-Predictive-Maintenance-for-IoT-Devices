# AI-Powered Predictive Maintenance System for IoT Devices

**Developed by Mohammad Tashfeen**

A complete, industry-oriented demonstration of AI-powered predictive maintenance:
a genuine public industrial dataset, real machine-learning models, a virtual IoT
sensor simulator, a Flask REST API, dual-layer alerting, and a professional
monitoring web application — running entirely **without physical hardware**.

---

## 1. Project overview

Predictive maintenance uses sensor data and machine learning to detect the patterns
that precede equipment failure, so maintenance happens exactly when it is needed —
instead of "fix it after it breaks" (reactive) or "service it every month no matter
what" (calendar-based).

This project implements the full pipeline as a working software system:

```
Sensor Data / Public Dataset → Data Collection → Data Validation → Data Cleaning
→ Feature Engineering → Machine Learning Model → Failure Prediction → Risk Assessment
→ Alert Generation → Dashboard Visualization → Maintenance Recommendation
```

Every component above is functional and testable in this repository.

## 2. Problem statement

Traditional maintenance causes:

- unexpected equipment breakdowns and production interruptions,
- expensive emergency repairs and collateral equipment damage,
- inefficient maintenance schedules and reduced productivity.

Predictive maintenance learns from historical sensor readings (temperature, speed,
torque, tool wear, …) which patterns precede failures, and scores new readings in
real time. This project demonstrates that workflow in software using a public
industrial dataset and a virtual IoT simulation — no machines, sensors, or
microcontrollers are required to run it.

## 3. Objectives

- Identify potential machine problems before breakdown
- Reduce unexpected downtime and emergency repairs
- Improve maintenance planning with risk levels
- Monitor equipment condition from live sensor readings
- Reduce unnecessary calendar-based maintenance
- Make data-driven maintenance decisions
- Deliver a professional, portfolio-grade AI application (models + API + website + docs)

## 4. Industry relevance

Predictive maintenance is applied across manufacturing plants, industrial factories,
power plants, automotive manufacturing, aviation maintenance, industrial machinery,
motor & fan monitoring, smart manufacturing, Industrial IoT (IIoT) and connected
equipment monitoring. Large industrial companies and cloud providers offer
commercial predictive-maintenance services; **this student project is not deployed
by, affiliated with, or endorsed by any company named in the project materials.**

## 5. Hardware described in the project brief (optional, not required)

The original brief describes this hardware for a physical build. It is preserved
here as **optional future-integration architecture only**:

| Hardware | Role in a physical build |
|---|---|
| Raspberry Pi / Arduino / NVIDIA Jetson Nano | Main controller collecting sensor data |
| DHT11 / DHT22 | Temperature & humidity sensing |
| SW-420 | Vibration detection |
| ACS712 (+ MCP3008 ADC) | Current measurement |
| ESP8266 / ESP32 | Wi-Fi data transmission |
| L298N + Motor/Fan | Simulated machine operation |

**No physical hardware is used, required, or tested by this project.** The primary
implementation is a software-only virtual simulation (see
`docs/hardware_and_safety.md`). No motor-control code is executed; GPIO libraries
are not imported.

## 6. Software technology stack

| Layer | Technologies |
|---|---|
| Language | Python 3.12/3.13 |
| Data processing | Pandas, NumPy |
| Machine learning | Scikit-learn (Logistic Regression, Random Forest) |
| Visualization | Matplotlib, Seaborn (figures), Chart.js (live UI charts) |
| Backend | Flask, REST API (JSON), session auth |
| Database | SQLite (users, equipment, readings, predictions, alerts) |
| Messaging | MQTT-ready module (paho-mqtt) with an honest local fallback bus |
| Testing | Pytest (78 automated tests), Playwright (browser tests + screenshots) |
| Presentation | python-pptx |

**GPU: not required.** Everything runs on CPU.

### Why no LSTM / deep learning?

The brief asks for LSTM *where the dataset supports it*. The selected dataset
(AI4I 2020) is **cross-sectional**: 10,000 rows, one row per production unit,
**no timestamps and no per-unit time series**. Training an LSTM would require
fabricating sequences that do not exist — which would be dishonest. The
applicability was evaluated and documented; Logistic Regression + Random Forest
were implemented instead (the brief's own "Option A/B" recommendation for this
dataset shape). TensorFlow is therefore intentionally not in `requirements.txt`.
This limitation is stated in the model card, the Model Information page, and here.

## 7. Dataset

| Field | Value |
|---|---|
| Name | **AI4I 2020 Predictive Maintenance Dataset** |
| Source | UCI Machine Learning Repository |
| Official URL | https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset |
| Download URL | https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip |
| License | **CC BY 4.0** (attribution kept in `docs/dataset_card.md`) |
| Records | 10,000 rows × 14 columns |
| Target | `Machine failure` (0/1) — 339 failures (**3.39 %**, imbalance ≈ 28.5 : 1) |
| Failure modes | TWF (46), HDF (115), PWF (95), OSF (98), RNF (19) |
| Measurements | Air temperature [K], Process temperature [K], Rotational speed [rpm], Torque [Nm], Tool wear [min], Product type (L/M/H) |
| Quality | 0 missing values, 0 duplicates, all labels binary (verified by tests) |
| Limitations | Synthetic data; cross-sectional (no timestamps); **no vibration/current/humidity columns** — those channels exist only in the virtual simulator layer |

Re-download any time: `python scripts/download_dataset.py`

## 8. Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (Jinja + Chart.js)                     │
│  Homepage · Auth · Dashboard · Equipment · Sensors · Simulation ·        │
│  Prediction · Alerts · Maintenance · Reports · Profile/Settings · Help   │
└───────────────▲──────────────────────────────▲───────────────────────────┘
                │ HTML (session auth, CSRF)    │ JSON fetch
┌───────────────┴──────────────────────────────┴───────────────────────────┐
│                     FLASK BACKEND (backend/)                             │
│   pages.py · auth.py · api.py  (/api/health /api/predict /api/sensor-data│
│   /api/alerts /api/simulation/* /api/history /api/export/*.csv ...)      │
└───────▲───────────────▲──────────────────▲─────────────────▲────────────┘
        │               │                  │                 │
┌───────┴──────┐ ┌──────┴───────┐ ┌────────┴────────┐ ┌──────┴─────────┐
│ Prediction   │ │ Alert engine │ │ Simulation      │ │ SQLite (db.py) │
│ engine       │ │ (model +     │ │ engine (6 units │ │ users, equip., │
│ (joblib      │ │  threshold   │ │  6 scenarios,   │ │ readings,      │
│  pipeline)   │ │  layers)     │ │  background     │ │ predictions,   │
└───────▲──────┘ └──────▲───────┘ │  thread)        │ │ alerts         │
        │               │         └────────▲────────┘ └────────────────┘
┌───────┴───────────────┴──────────────────┴──────────────────────────────┐
│  DATA LAYER (src/)                                                       │
│  data/loader+inspector → preprocessing/cleaner → feature_engineering     │
│  → training/train.py → models/*.joblib + model_card.json + metrics.json  │
│  visualization/plots.py → outputs/*.png                                  │
│  mqtt/bus.py : Virtual Sensor → publish(iot/<id>/telemetry) → subscriber │
│                → ingest_reading() → model → DB + alerts                  │
│                (real broker if MQTT_BROKER_HOST set, else local fallback) │
└──────────────────────────────────────────────────────────────────────────┘
```

**Data flow:** simulator/external input → JSON payload → validation → feature
building (training medians/calibration from `training_context.json`) →
`RandomForest.predict_proba` → risk band → both alert layers → SQLite → UI/API.

## 9. Data cleaning & feature engineering

Cleaning (`src/preprocessing/cleaner.py`, report in `outputs/cleaning_report.json`):

1. dtype normalisation (numeric coercion with median fallback)
2. missing-value handling (median imputation — none present in this dataset)
3. duplicate detection/removal (none present)
4. invalid-value detection against hard physical ranges
5. IQR outlier **inspection only** — unusual readings are never auto-deleted
   (they may be genuine early signs of machine problems)
6. label integrity + class-imbalance reporting

Features (`src/feature_engineering/features.py`):

| Feature | Definition |
|---|---|
| `air_temperature_k` | process air temperature [K] |
| `process_temperature_k` | process temperature [K] |
| `process_air_delta_k` | process − air temperature |
| `rotational_speed_rpm` | spindle speed |
| `torque_nm` | torque |
| `tool_wear_min` | accumulated tool wear |
| `mechanical_power_kw` | torque × rpm / 9549 |
| `type` | L/M/H — one-hot encoded inside the pipeline |

**Leakage controls:** scaler/encoder fit inside the sklearn `Pipeline` on training
folds only; no aggregate or target-derived features; test partition touched exactly
once after model selection. Rolling/lag features are **not applicable**
(cross-sectional data) — documented rather than faked.

**Split strategy:** stratified 80/20 shuffle split (`random_state=42`,
8,000 train / 2,000 test, failure rate 3.39 % vs 3.40 %) + 5-fold stratified CV
on the training partition for model selection. A chronological split is impossible
(no timestamps) and would be meaningless — this is documented in the model card.

## 10. Machine-learning models & actual results

Two models implemented and compared (5-fold stratified CV on train; final numbers
on the untouched 2,000-sample test set):

| Metric | Logistic Regression (baseline) | **Random Forest (selected)** |
|---|---|---|
| CV ROC-AUC (mean±std) | 0.9196 ± 0.0121 | **0.9797 ± 0.0116** |
| CV F1 (failure) | 0.2744 | **0.8134** |
| CV recall (failure) | 0.8231 | 0.7162 |
| Test accuracy | 0.8585 | **0.9905** |
| Test precision (failure) | 0.1772 | **0.9298** |
| Test recall (failure) | **0.8676** | 0.7794 |
| Test F1 (failure) | 0.2943 | **0.8480** |
| Test ROC-AUC | 0.9340 | **0.9743** |
| Test PR-AUC | 0.4659 | **0.8613** |
| Confusion matrix | TN 1658, FP **274**, FN **9**, TP 59 | TN 1928, FP **4**, FN 15, TP 53 |
| Single-row inference | ~0.05 ms | 57.3 ms mean / 59.9 ms p95 |
| Model size | 0.004 MB | 5.47 MB |

**Selection rule:** highest mean CV ROC-AUC, tie-break failure-class recall — never
accuracy alone. **Trade-off:** Logistic Regression misses fewer failures but raises
~68× more false alarms (274 vs 4) — a maintenance-team nuisance; Random Forest
balances strong recall with high precision. All figures are genuine outputs of
`python -m src.training.train` (see `outputs/training_log.txt`).

Artifacts: `models/failure_prediction_pipeline.joblib` (full preprocess+model),
`logistic_regression_baseline.joblib`, `model_card.json`, `metrics.json`,
`model_comparison.json`, `feature_importance.json`, `training_context.json`.

**Risk display bands** (from held-out score distributions, stored in the model
card): Normal < 0.35 ≤ Warning < 0.752 ≤ High risk. These are UI bands —
**not calibrated real-world failure probabilities** (stated in the UI and API).

## 11. Failure prediction

- `POST /api/predict` — manual/what-if predictions from sensor JSON
- `POST /api/sensor-data` — external sensor ingestion with `equipment_id`
- Prediction page — load real dataset sample rows and score them live
- Simulator — every tick is scored by the same model

Response includes: prediction label, model score, risk level, model name/version,
timestamp, feature values used, extrapolation warnings (inputs outside training
ranges), source, and an honesty disclaimer. Input validation covers missing fields,
wrong types, impossible ranges, invalid JSON, oversized bodies and model absence.

## 12. Alert generation

Two clearly separated layers:

1. **Model alerts** — raised when the classifier predicts failure / high risk
2. **Threshold alerts** — static documented limits, independent of the model:

| Channel | Warning | Critical |
|---|---|---|
| Temperature | ≥ 28.5 °C | ≥ 30.0 °C |
| Vibration | ≥ 4.5 mm/s | ≥ 7.0 mm/s |
| Current | ±30 % vs equipment baseline | ±50 % |
| Humidity | outside 30–70 % | — |
| Tool wear | ≥ 200 min (replacement advice) | — |

Workflow: **new → acknowledged → resolved** with full history, severity filters,
equipment filters, and CSV export. Each alert carries an ID, equipment, readings,
model verdict, timestamp, status, and a **software-generated inspection suggestion**
(clearly not a guaranteed repair instruction — the software never controls a
machine). Details: `docs/alerts_and_risk.md`.

## 13. Virtual IoT simulation

Six demonstration machines (MOTOR-001/002, FAN-001, PUMP-001, COMPRESSOR-001,
CONVEYOR-001) with documented baselines centred on real dataset statistics, and
six scenarios:

| Scenario | Behaviour |
|---|---|
| A — Normal | baseline + measurement noise |
| B — Overheating | temperature and process delta rise gradually |
| C — Abnormal vibration | vibration ramps past 4.5 → 7 mm/s with speed wobble |
| D — Current fluctuation | sinusoidal load swings → unstable current/torque |
| E — Combined degradation | multi-sensor decay + accelerated tool wear |
| F — Failure-risk | aggressive decay from a pre-worn state — the **model** raises failure predictions (observed in runs: score climbs past 0.5 → "Failure predicted") |

Controls: start / pause / resume / stop / reset, machine selection, live scenario
switching, speed 0.5×–4×. All readings are labelled **SIMULATED** in the UI and API.
Readings publish to the MQTT-style bus (`iot/<id>/telemetry`), are validated by the
subscriber, scored by the model, stored, and turned into alerts — the full IoT path.

## 14. Flask API (summary)

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | service, model, DB, bus, auth status |
| `GET /api/model-info` | model card + metrics |
| `GET /api/metrics` | evaluation metrics |
| `GET /api/equipment` | registry + latest readings |
| `POST /api/predict` | JSON sensor readings → prediction |
| `POST /api/sensor-data` | external ingestion with `equipment_id` |
| `GET /api/alerts` | filter by status/severity/equipment |
| `POST /api/alerts/<id>/ack` · `/resolve` | alert workflow |
| `GET /api/history` · `GET /api/readings` | recorded predictions/readings |
| `GET/POST /api/simulation/...` | status + start/pause/resume/stop/reset/scenario/speed |
| `GET /api/reports/summary` | report statistics |
| `GET /api/export/<kind>.csv` | predictions/alerts/readings export |

Full details, examples and error shapes: `docs/api_reference.md`.
Security: 64 KB request cap, structured errors, CSRF on HTML forms, HttpOnly
SameSite cookies, PBKDF2 password hashing, no hardcoded secrets (`.env.example`),
CORS intentionally not opened (same-origin app). The Flask dev server is for local
demo only — production instructions use gunicorn (see `docs/deployment.md`).

## 15. Website (22 functional pages)

Homepage (hero, overview, problem, 10 industrial applications, objectives, sensor
explanation, workflow, features, tech, dashboard preview, CTA, footer) · Login ·
Signup · **Continue as Guest** (display name **Mohammad Tashfeen**, no signup
required, full core access) · Main Dashboard · Equipment Monitoring · Sensor
Readings · Live Simulation · Historical Data · Dataset Overview · Data
Preprocessing · Model Information · Model Evaluation · Failure Prediction ·
Prediction Results · Alert Management · Maintenance Recommendations · Equipment
History · Reports · User Profile · Account Settings · Help & Documentation —
plus 404/500 pages. Responsive (desktop/tablet/mobile), consistent industrial
design, working loading/empty/error states.

**Developer credit:** "Developed by Mohammad Tashfeen" appears in the homepage
hero badge and in every footer (site and app), exactly as specified.

### Authentication status (honest)

| Service | Status |
|---|---|
| Email/password signup, login, logout | **Operational** (SQLite, PBKDF2) |
| Email verification | **Development fallback** — no SMTP configured, so the token is displayed in-app and clearly labelled; set `SMTP_*` in `.env` for real emails |
| Google sign-in | **Not configured** — no OAuth credentials exist; the button explains exactly what to set in `.env` instead of faking a login |
| Guest access | **Operational** — no account needed for any core feature |

## 16. Folder structure

```
AI-Predictive-Maintenance-IoT/
├── backend/            # Flask app: app.py, pages.py, auth.py, api.py, helpers, config
├── frontend/
│   ├── templates/      # 22 page templates + 404/500
│   └── static/         # css/js + vendored Chart.js (fully offline-capable)
├── data/
│   ├── raw/ai4i2020.csv        # CC BY 4.0 dataset (re-downloadable)
│   ├── processed/ai4i2020_clean.csv
│   └── sample/                 # generated sample payloads
├── src/
│   ├── data/  preprocessing/  feature_engineering/  training/  evaluation/
│   ├── prediction/  simulation/  sensors/  mqtt/  alerts/  visualization/
│   ├── api/  utils/
├── models/             # trained .joblib pipelines + model card + metrics
├── outputs/            # EDA/evaluation figures, inspection reports, training log
├── reports/            # testing report
├── screenshots/        # 27 genuine screenshots (Playwright)
├── presentation/       # PowerPoint (.pptx)
├── docs/               # architecture, dataset card, API, alerts, testing,
│                       # deployment, hardware & safety, GitHub preparation
├── tests/              # 78 pytest tests
├── scripts/            # download_dataset, prepare_data, init_db, capture_screenshots,
│                       # build_presentation
├── config/             # (reserved)
├── README.md  requirements.txt  .env.example  .gitignore
├── START_APPLICATION.bat   STOP_APPLICATION.bat
```

## 17. Installation

```bash
# 1. Python 3.12+ (64-bit)
python --version

# 2. Isolated environment (recommended)
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate

# 3. Dependencies
pip install -r requirements.txt

# 4. Dataset (already included; re-download if missing)
python scripts/download_dataset.py

# 5. Prepare data + train models (first run only)
python scripts/prepare_data.py
python -m src.training.train

# 6. Database
python scripts/init_db.py
```

## 18. Running the application

**Windows (easiest):** double-click `START_APPLICATION.bat` — it checks Python,
creates `.venv`, installs dependencies, downloads the dataset, trains the model if
missing, initialises the DB, opens the browser at `http://localhost:5000/`, and
starts the server. `STOP_APPLICATION.bat` stops it.

**Any platform:**

```bash
python -m backend.app
# Website: http://localhost:5000/   API: http://localhost:5000/api/health
```

Then click **Continue as Guest** (guest name: *Mohammad Tashfeen*) or create an
account. No Google login, SMTP, MQTT broker, or hardware is required.

### Simulation quick-start

1. Open **Live Simulation**
2. Pick a machine (e.g. `MOTOR-001`) and scenario `F — Failure-risk demonstration`
3. Press **▶ Start** (try speed 4×)
4. Watch temperature/vibration/current charts, the model-score chart, the latest
   verdict, and alerts appear — all produced by the trained model

### Manual prediction quick-start

Open **Failure Prediction** → click *Dataset failure row* → **▶ Run Prediction** →
read the score, risk band, warnings and disclaimer.

## 19. Testing

```bash
pytest tests/ -q          # 78 tests, all passing
```

Coverage: dataset integrity & split disjointness · feature correctness & leakage
checks · model persistence & card consistency · API endpoints, validation and error
paths · simulation controls, all six scenarios, threading · alert thresholds,
lifecycle, recommendations · auth flows, CSRF, guest mode, verification tokens.

Browser-level verification: `scripts/capture_screenshots.py` drives the **real**
running application with Playwright (guest session, all 27 screens, live simulation
scenarios, a real model prediction, real alerts). Full results and known
limitations: `docs/testing_report.md`.

## 20. Screenshots

All 27 screenshots in `screenshots/` are genuine captures of the running
application (nothing mocked):

`01_Homepage` · `02_Login` · `03_Signup` · `04_Guest_Access` · `05_Dashboard` ·
`06_Equipment_Monitoring` · `07_Sensor_Monitoring` · `08_Dataset_Overview` ·
`09_Data_Preprocessing` · `10_Model_Training` · `11_Model_Comparison` ·
`12_Model_Evaluation` · `13_Virtual_Simulation` · `14_Normal_Scenario` ·
`15_Overheating_Scenario` · `16_Vibration_Scenario` · `17_Current_Fluctuation` ·
`18_Failure_Prediction` · `19_Prediction_Result` · `20_Alert_Management` ·
`21_Maintenance_Recommendation` · `22_Sensor_Trends` · `23_Confusion_Matrix` ·
`24_Feature_Importance` · `25_Reports` · `26_Profile` · `27_Settings`

## 21. MQTT / cloud status (honest)

- **MQTT:** `src/mqtt/bus.py` implements a real paho-mqtt transport *and* a local
  in-process fallback. This environment has no broker, so the app runs the
  **local fallback**, which `/api/health` reports explicitly as
  `"mode": "local-fallback", "real_mqtt": false`. To use real MQTT: install
  mosquitto, `pip install paho-mqtt`, set `MQTT_BROKER_HOST` in `.env`. No claim
  of a live broker connection is ever made.
- **Firebase/cloud:** not used — no credentials exist, nothing is uploaded.
  `.env.example` reserves placeholders; no paid service is required.
- **Google OAuth / SMTP:** documented above; disabled until real credentials are
  configured.

## 22. Security considerations

- PBKDF2-HMAC-SHA256 password hashing (200k iterations, per-user salt)
- Signed HttpOnly, SameSite=Lax session cookies; secret from env/`.env` (a random
  dev key is generated into `data/.secret_key` if none provided)
- CSRF tokens on all HTML form POSTs; JSON API validated per-field
- 64 KB request size cap; structured JSON errors without stack traces
- No hardcoded credentials anywhere; `.env` is git-ignored
- SQL built only from parameterised queries
- The app never sends commands to hardware (no GPIO/motor code in the runtime path)

## 23. Hardware limitations & safety

- No physical sensors, controllers, motors or industrial machines are connected
  or claimed to be connected.
- All "readings" from the simulator are synthetic and labelled as such.
- Maintenance advice is a software suggestion; **no automatic motor shutdown or
  safety interlock is implemented or implied** — this is a student demonstration,
  not a certified industrial control system.
- Optional hardware integration would require explicit configuration and is kept
  out of the default runtime (see `docs/hardware_and_safety.md`).

## 24. Known limitations

1. AI4I 2020 is synthetic data from a simulation model, not a real factory.
2. Cross-sectional dataset → no time-series modelling (LSTM intentionally unused).
3. The dataset has no vibration/current/humidity columns; those channels drive the
   threshold-alert layer and the simulator, not the classifier.
4. Model scores are not calibrated failure probabilities; risk bands are display aids.
5. Recall(failure) 0.779 means ~22 % of real failures would be missed on the test
   set — an honest cost of the precision/recall trade-off at threshold 0.5.
6. Single-node SQLite storage; no multi-user concurrency guarantees.
7. Google OAuth and real email delivery require credentials that do not exist here.
8. MQTT runs in documented local-fallback mode (no broker in this environment).

## 25. Future improvements

- LSTM/transformer sequence models on a genuine time-series dataset (e.g. run-to-
  failure bearing data) with chronological splits
- Probability calibration (Platt/Isotonic) and cost-sensitive threshold tuning
- Real MQTT broker + ESP32/Raspberry Pi bridge (code path already isolated)
- Federated/cloud deployment, HTTPS termination, OAuth providers
- Alert notification channels (email/Slack) and per-user alert routing
- Concept-drift monitoring and periodic retraining pipeline

## 26. GitHub & portfolio materials

See `docs/github_preparation.md` for: repository description, topics, commit plan,
seven-day proof-building plan, LinkedIn description, resume bullets and a short
project summary — all aligned with what this repository actually contains.
No GitHub upload has been performed (no authorization/credentials); the local
repository is prepared with `.gitignore`, structure and documentation.

## 27. Documentation map

| Document | Contents |
|---|---|
| `README.md` | this file |
| `docs/architecture.md` | system architecture & data flow |
| `docs/dataset_card.md` | dataset provenance, license, schema, limitations |
| `docs/api_reference.md` | full API reference with examples |
| `docs/alerts_and_risk.md` | thresholds, risk bands, alert lifecycle |
| `docs/testing_report.md` | executed test results (pytest + browser) |
| `docs/deployment.md` | production configuration & environment variables |
| `docs/hardware_and_safety.md` | optional hardware architecture & safety rules |
| `docs/github_preparation.md` | repo/portfolio materials + 7-day plan |
| `presentation/*.pptx` | 16-slide professional presentation |

---

**Developed by Mohammad Tashfeen**

*Student demonstration project · Public dataset AI4I 2020 (CC BY 4.0) ·
No physical hardware is connected · Simulated readings are labelled throughout.*
