# System Architecture

**Project:** AI-Powered Predictive Maintenance System for IoT Devices
**Author:** Mohammad Tashfeen

## 1. High-level component diagram

```
                         ┌───────────────────────────────────────────┐
                         │           BROWSER (frontend)             │
                         │  Jinja2 HTML + Chart.js 4.4.1 (vendored)  │
                         │  fetch() JSON  ·  session cookie + CSRF   │
                         └────────────▲───────────────▲──────────────┘
                    HTML pages        │               │   JSON API
                 ┌────────────────────┴───────────────┴──────────────┐
                 │                FLASK BACKEND (backend/)           │
                 │  app.py ── blueprints: pages · auth · api         │
                 │  context_processor: user, csrf, alert stats       │
                 │  middleware: 64 KB body cap, structured errors    │
                 └───▲──────────▲──────────▲──────────▲─────────────┘
                     │          │          │          │
        ┌────────────┴───┐ ┌────┴──────┐ ┌─┴──────────┴──────┐ ┌─────┴──────┐
        │ Prediction     │ │ Alert     │ │ Simulation engine │ │ SQLite DB  │
        │ engine         │ │ engine    │ │ 6 units · 6       │ │ users      │
        │ joblib pipeline│ │ model +   │ │ scenarios · bg    │ │ equipment  │
        │ + calibration  │ │ threshold │ │ thread · speed    │ │ readings   │
        │ + risk bands   │ │ layers    │ │ 0.5×–4×           │ │ predictions│
        └───────▲────────┘ └────▲──────┘ └─────▲─────────────┘ │ alerts     │
                │               │              │               └────────────┘
        ┌───────┴───────────────┴──────────────┴─────────────────────────────┐
        │                    DATA PIPELINE (src/)                            │
        │  data/loader · data/inspector → preprocessing/cleaner             │
        │  → feature_engineering/features → training/train                  │
        │  → evaluation/metrics · visualization/plots                       │
        │  → models/*.joblib + model_card.json + metrics.json + outputs/*   │
        │                                                                    │
        │  mqtt/bus.py:  publisher (simulator) ──iot/<id>/telemetry──▶      │
        │                subscriber (backend.api) → ingest_reading() →      │
        │                validate → predict → persist → alerts              │
        │                transport = paho-mqtt if MQTT_BROKER_HOST set,     │
        │                else in-process LocalFallbackBus (current mode)     │
        └────────────────────────────────────────────────────────────────────┘
```

## 2. Request paths

### Page rendering
`GET /dashboard` → `require_login` (session lookup) → `_base_ctx()` (user,
alerts, dataset summary, thresholds) → Jinja template → HTML with inline JSON
payloads (`window.__PRED__`, `window.__SIM__`, …) → browser boots page JS.

### Prediction
`POST /api/predict` → JSON size/shape validation →
`PredictionEngine.predict()` → canonical feature build (training medians and
temperature calibration from `training_context.json`) → sklearn `Pipeline`
(StandardScaler + OneHotEncoder + RandomForest) → score → risk band from
`model_card.risk_band_derivation` → `record_prediction()` → response with
warnings + disclaimer.

### Sensor ingestion
`POST /api/sensor-data` → field validation (numeric, finite, in hard ranges)
→ `ingest_reading()` → model prediction → `record_reading()` →
`evaluate_thresholds()` → `raise_alerts()` (dedup by active-alert fingerprint)
→ JSON response listing every action taken (including `alert_ids`).

### Simulation tick
`SimulationEngine` background thread → `MachineSim.step()` (scenario dynamics,
wear, risk evolution) → `VirtualSensor.read()` (labelled SIMULATED) →
`get_bus().publish("iot/<id>/telemetry", payload)` → subscriber callback in
`backend/api.py` → `ingest_reading()` (same path as external hardware would use)
→ in-memory ring buffer (`MachineSim.history`) + DB + alerts → UI polling
(`GET /api/simulation/status?points=N`) shows live charts.

The simulator and the API share the same `SimulationEngine` singleton via
`backend/config.py`, so page loads, API calls and the background thread always
see one consistent state.

## 3. Persistence model (SQLite, `data/app_database.db`)

| Table | Contents |
|---|---|
| `users` | id, email, password_hash, display_name, is_verified, verify_token (single-use dev-flow token), prefs_json |
| `equipment` | 6 seeded demo units: baselines, calibration, kind, profile_json |
| `sensor_readings` | every ingested sensor payload (sim or API) with scenario/source |
| `predictions` | score, risk, model, source, verdict, input snapshot |
| `alerts` | alert_id, type (model/threshold), severity, sensor, status, history |
| `simulation_runs` | simulation lifecycle: start/stop, scenario, machine, ticks, status |

Migrations: `scripts/init_db.py` creates schema idempotently; `reset_demo.py`
wipes runtime data only (never the raw dataset or trained models).

## 4. Model artifacts

| File | Role |
|---|---|
| `models/failure_prediction_pipeline.joblib` | selected model: full sklearn Pipeline (preprocessing + RandomForest) |
| `models/logistic_regression_baseline.joblib` | baseline for comparison |
| `models/model_card.json` | metrics, selection rule, data lineage, risk bands, limitations |
| `models/metrics.json` | test-set metric dict |
| `models/model_comparison.json` | LR vs RF table |
| `models/feature_importance.json` | RF importances |
| `models/training_context.json` | medians, temperature calibration, training ranges (used by inference) |

Reproducibility: `random_state=42` everywhere; the training log
(`outputs/training_log.txt`) records split sizes, CV results, confusion matrices,
inference latency and file sizes.

## 5. Threading & state

- Flask development server (single process) + one background simulation thread.
- The bus subscriber performs DB writes synchronously inside the tick callback;
  ticks are serialised by the engine lock, so alerts/predictions are consistent.
- Charts poll JSON endpoints (2–4 s cadence) — no SSE/websockets needed for a demo.
- On startup: model load → bus mode selection → DB schema check → simulation
  defaults (idle, speed 1.0).

## 6. Design decisions

1. **One prediction engine everywhere** — manual page, API and simulator all call
   the same `PredictionEngine`; no path can return a hardcoded verdict.
2. **Thresholds separate from the model** — documented sensor limits alert even
   when the classifier says "normal", and vice versa; both layers are visible.
3. **Honest degradation** — missing SMTP/OAuth/MQTT broker → clearly labelled
   fallback modes surfaced in `/api/health` and the Settings page.
4. **Vendored Chart.js** — the app renders offline without CDNs.
5. **Templates over SPA** — 22 server-rendered pages match the brief's page list
   directly and keep the JS surface small and testable.
