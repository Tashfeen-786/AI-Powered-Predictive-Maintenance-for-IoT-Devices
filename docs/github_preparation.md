# GitHub Preparation & Portfolio Materials

**Author:** Mohammad Tashfeen
**Honest status:** a local git repository is initialised with a complete first
commit. **No upload to GitHub has occurred** — no account authorization or
credentials were provided. Everything below is ready to push the moment a remote
exists.

## 1. Repository metadata

**Suggested name:** `AI-Predictive-Maintenance-IoT`

**Suggested description:**
> AI-powered predictive maintenance demo: UCI AI4I 2020 dataset → scikit-learn
> failure prediction (Logistic Regression vs Random Forest) → Flask REST API +
> virtual IoT simulator with dual-layer alerts → 22-page monitoring web app.
> Developed by Mohammad Tashfeen.

**Topics / tags:**
`predictive-maintenance` `machine-learning` `random-forest` `scikit-learn`
`iot` `flask` `rest-api` `data-science` `anomaly-detection` `sensor-data`
`student-project` `python` `web-application` `ai4i2020`

**README badges to add on push:** tests (pytest), license of dataset (CC BY 4.0),
Python 3.12+.

## 2. What to include in the first push (already prepared)

- Complete source (`backend/`, `frontend/`, `src/`, `tests/`, `scripts/`)
- Dataset (`data/raw/ai4i2020.csv`, CC BY 4.0 attribution in README/dataset card)
- Trained artifacts (`models/*.joblib` ≈ 5.5 MB — enables clone-and-run without
  retraining; alternatively upload via Git LFS)
- EDA/training outputs (`outputs/`)
- **27 genuine screenshots** (`screenshots/`)
- Docs (`README.md`, `docs/*.md`), `presentation/`, `requirements.txt`,
  `START_APPLICATION.bat` / `STOP_APPLICATION.bat`, `.env.example`, `.gitignore`

Excluded by `.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `node_modules`,
`.env`, OS/IDE junk, matplotlib config dirs.

Suggested extras on GitHub: MIT license for the code (dataset keeps CC BY 4.0),
`CONTRIBUTING`-style "run it" section already covered by README §17–18.

## 3. Suggested commit history (7-day plan)

| Day | Commit(s) | Proof point |
|---|---|---|
| 1 | `chore: project scaffold + dataset download (UCI AI4I 2020, CC BY 4.0)` | dataset + inspection report |
| 2 | `feat: data validation, cleaning report, feature engineering` | `outputs/cleaning_report.json` |
| 3 | `feat: train LR + RF, metrics, model card, figures` | `outputs/training_log.txt` |
| 4 | `feat: prediction engine + Flask REST API + validation tests` | `pytest tests/test_api.py` |
| 5 | `feat: virtual IoT simulator, MQTT-style bus, dual-layer alerts` | simulation tests |
| 6 | `feat: 22-page web app, auth + guest mode, dashboards` | screenshots 01–27 |
| 7 | `docs: README, docs/, presentation, screenshots; test suite green` | `78 passed` + PPTX |

## 4. Seven-day activity/proof plan (for submission requirements)

1. **Day 1** — repository created, dataset downloaded with source/license noted,
   inspection notebook-style report committed.
2. **Day 2** — cleaning + feature engineering commit; screenshot of
   `outputs/cleaning_report.json`.
3. **Day 3** — training commit with `training_log.txt`; screenshot of
   `06_Model_Comparison.png`.
4. **Day 4** — API commit; `curl /api/health` + `pytest` output screenshot.
5. **Day 5** — simulator + alerts commit; screenshot of `13_Virtual_Simulation.png`.
6. **Day 6** — web app commit; screenshots `01`–`27`.
7. **Day 7** — docs + presentation commit; final green `pytest tests/ -q`.

All screenshots in this repository already exist and were captured from the live
application on 2026-12-16 by `scripts/capture_screenshots.py` — they can be
referenced directly in a day-by-day submission log without re-shooting.

## 5. LinkedIn project description

> **AI-Powered Predictive Maintenance System for IoT Devices**
>
> Built an end-to-end predictive-maintenance platform on the UCI AI4I 2020
> dataset (10,000 rows, 3.39 % failure rate): data cleaning and feature
> engineering with leakage controls, Logistic Regression vs Random Forest
> (selected by 5-fold CV ROC-AUC — 0.974 test ROC-AUC, 0.861 PR-AUC, failure
> recall 0.78 at 0.93 precision), a Flask REST API, and a virtual IoT simulator
> (6 machines, 6 fault scenarios) feeding a dual-layer alert engine (model +
> sensor thresholds) with acknowledge/resolve workflow.
>
> Delivered a responsive 22-page monitoring web app (guest access, dashboards,
> live Chart.js streams, prediction playground, reports), 78 automated tests and
> 27 genuine screenshots. Software-only: no hardware or cloud credentials
> required. Developed by Mohammad Tashfeen.

## 6. Resume bullets

- Trained and evaluated **Random Forest vs Logistic Regression** on the UCI AI4I
  2020 predictive-maintenance dataset (10k rows, 28.5:1 imbalance); selected the
  model by stratified 5-fold CV ROC-AUC — **0.974 test ROC-AUC, 0.861 PR-AUC**,
  with an explicit precision/recall trade-off analysis (FP 274 → 4 vs FN 9 → 15).
- Engineered a **Flask REST API** (`/api/predict`, `/api/sensor-data`,
  `/api/alerts`, `/api/simulation/*`, CSV exports) with strict input validation,
  structured errors, CSRF-protected sessions and PBKDF2 auth + guest mode.
- Built a **virtual IoT simulator** (6 units × 6 degradation scenarios) wired
  through an MQTT-style publish/subscribe pipeline into the real model, raising
  **dual-layer alerts** (model + documented sensor thresholds) with a full
  acknowledge/resolve audit trail.
- Delivered a **22-page responsive monitoring web app** (Chart.js live dashboards,
  prediction playground, maintenance recommendations, reports), **78 pytest
  tests** and **27 Playwright-captured screenshots** of the running system.

## 7. Short description (30 words)

Predictive-maintenance platform: real UCI dataset, scikit-learn failure models,
Flask API, virtual IoT simulator with dual-layer alerts, and a 22-page monitoring
web app with guest access. Developed by Mohammad Tashfeen.

## 8. What has *not* been done (honesty)

- No GitHub upload (no account/credentials authorized)
- No cloud deployment, no public URL, no CI badges from real runs
- No company endorsements; market/company facts in the original brief are not
  re-published as claims
