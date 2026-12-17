# Testing Report

**Project:** AI-Powered Predictive Maintenance System for IoT Devices
**Author:** Mohammad Tashfeen
**Report generated:** 2026-12-16 (from an executed test run, not a template)

## 1. Executive summary

| Suite | Result |
|---|---|
| Pytest (unit + integration) | **78 passed, 0 failed** in 7.36 s |
| Browser capture run (Playwright, live app) | **27/27 screenshots** captured |
| Page-render smoke tests (Flask test client) | 22/22 pages return 200 for authenticated/guest session |
| Static server | `python -m backend.app` boots, `/api/health` → `status: ok`, model loaded |

Environment: Linux, Python 3.13.18, pytest 9.0.3, scikit-learn 1.6.1,
Flask (dev server). Tests are hermetic: every test runs against a **temporary
database** (monkeypatched `paths.DB_PATH`) with a reset singleton between tests —
the production demo DB and the trained artifacts are never modified by tests.

## 2. Full pytest output (verbatim)

```
============================= test session starts =============================
platform linux -- Python 3.13.18, pytest-9.0.3, pluggy-1.7.0
rootdir: /home/user/AI-Predictive-Maintenance-IoT
collected 78 items

tests/test_alerts.py — threshold temperature/vibration/humidity/current,
  model-alert gating, create/ack/resolve cycle, filters, recommendation rules,
  prediction+alert recording, stats shape                          (10 passed)
tests/test_api.py — health, model-info, metrics, equipment, predict valid/
  missing/wrong-type/extreme/invalid-JSON/non-JSON, sensor-data required/
  unknown/valid, alerts list+actions+filters, history+readings,
  JSON 404, CSV export, report summary, protected-page redirect,
  simulation endpoints                                             (21 passed)
tests/test_auth.py — signup/login/logout, duplicate signup, weak password,
  wrong password, guest access, guest cannot change settings,
  CSRF required, email verification token, Google honest fallback,
  password hashing unit                                            (10 passed)
tests/test_dataset.py — raw exists, shape/columns, no missing/duplicates,
  class balance matches docs, no negative sensor values, binary labels,
  cleaning pipeline, inspector report, split integrity (stratified,
  disjoint)                                                        (9 passed)
tests/test_features.py — derived features correct, frame order,
  no target leakage, no future-info features, inference row schema,
  out-of-range flag, temperature required                            (7 passed)
tests/test_models.py — artifacts exist, pipeline round-trip, model card
  fields, normal path, failure path, predictions model-driven (not
  constant), validation errors, metrics computation, metrics.json
  consistency                                                       (9 passed)
tests/test_simulation.py — six profiles & ranges, normal reading within
  dataset bounds, payload keys, lifecycle, scenario validation, all
  scenarios step, overheating raises temperature, vibration exceeds
  threshold, failure-risk wears fast, engine controls + history,
  thread start/stop, tick callback                                 (12 passed)

============================== 78 passed in 7.36s =============================
```

## 3. What the tests actually verify

### Data & leakage (`test_dataset.py`, `test_features.py`)
- Dataset exists with **10,000 × 14** columns; 0 missing, 0 duplicates; labels ⊆ {0,1};
  class balance matches documented 339 (3.39 %)
- Stratified split: **8,000 / 2,000, train∩test = ∅**, failure rates ≈ equal
- Derived features (`process_air_delta_k`, `mechanical_power_kw`) match formulas
- **No target leakage**: no failure-mode column or `Machine failure` enters X;
  no aggregate features computed over the full dataset
- Inference row builder produces the exact training schema and flags
  out-of-training-range inputs

### Models (`test_models.py`)
- All artifacts exist and reload (joblib round-trip → same probabilities)
- Model card carries metrics, selection rule, data lineage, risk bands
- **Predictions are model-driven**: a normal row scores well below a failure row
  (asserted not constant / not hardcoded)
- `metrics.json` is consistent with recomputed values from saved confusion matrix

### API (`test_api.py`)
- Health/model/metrics/equipment/history/readings/report endpoints return
  documented shapes
- `/api/predict`: happy path + missing field + wrong type + extreme value +
  invalid JSON + wrong content-type + unknown equipment + model-missing error
- `/api/sensor-data`: requires `equipment_id`, rejects unknown units, records
  reading + prediction + possible alerts
- Alerts list/filters/ack/resolve; CSV exports parse; unknown `/api/*` → JSON 404
- Anonymous access to protected pages redirects to login

### Simulation (`test_simulation.py`)
- Six machine profiles in valid ranges; normal readings inside dataset bounds
- Scenario A–F all step; B raises temperature; C crosses vibration thresholds;
  E wears fast; F preset high risk
- Engine start/pause/resume/stop/reset, history buffers, tick callback,
  background thread lifecycle

### Alerts (`test_alerts.py`)
- Temperature warn/critical, vibration, humidity band, current deviation
- Model alerts only when failure predicted or risk ≥ high
- Status lifecycle new → acknowledged → resolved with history; filters work
- Recommendation rules fire per documented thresholds; stats shape correct

### Auth (`test_auth.py`)
- Full signup → login → logout; duplicates rejected; weak password/invalid
  email rejected; wrong password rejected
- Guest session works but **cannot** change settings
- CSRF token enforced on form POSTs; verification token single-use;
  Google button returns the honest "not configured" fallback
- PBKDF2 hash verification (no plaintext storage)

## 4. Browser-level verification (Playwright)

`python scripts/capture_screenshots.py` drives the **real running application**
(`http://127.0.0.1:5000`) as a guest:

- 27/27 named screenshots written (fresh timestamps 21:44–21:45 UTC, 2026-12-16)
- Scenario shots drive the actual simulation controls (select machine/scenario,
  press ▶ Start, wait for live chart data)
- Prediction shots click *Dataset failure row* → **Run Prediction** and assert the
  result panel shows a **Failure predicted** verdict from the model
- Alert shots wait for a genuine failure prediction and ≥ 3 active alerts before
  capturing
- Guest banner, developer credit, disclaimers and footer verified visually in the
  captured images (e.g. `19_Prediction_Result.png` shows score 0.9832, High risk,
  and the "simulated input" disclaimer)

## 5. Manual smoke checks executed

| Check | Result |
|---|---|
| `python -m backend.app` boots with trained model | PASS (server log: "Trained model loaded successfully") |
| `/api/health` | PASS — `model.loaded: true`, `mqtt.mode: local-fallback` |
| Guest flow: Continue as Guest → dashboard | PASS |
| Scenario F at 4× produces model failure alerts | PASS (score 0.0016 → 0.65 in <10 s, alerts raised) |
| `requirements.txt` install (clean venv) | PASS |
| `START_APPLICATION.bat` flow (venv → deps → data → train → DB → serve) | logic verified; executed step-by-step manually on Linux equivalent |

## 6. Known limitations of the test suite

1. No real SMTP / Google OAuth / MQTT-broker integration tests (those services
   do not exist in this environment) — fallback paths are tested instead.
2. No load/stress testing; SQLite + dev server are single-node demo scope.
3. Playwright suite captures screens rather than asserting per-element
   accessibility trees (manual visual verification documented above).
4. Hardware paths are untested **by design** — no hardware is connected.
5. Mobile layout verified visually at 375 px in the capture run; no cross-browser
   matrix (Chromium only in this environment).

## 7. How to reproduce

```bash
pip install -r requirements.txt
python scripts/prepare_data.py && python -m src.training.train
pytest tests/ -q                 # expect: 78 passed
python -m backend.app &          # then, in another shell:
python scripts/capture_screenshots.py   # expect: 27/27 captured
```
