# Deployment Guide

**Author:** Mohammad Tashfeen

## 1. Local development

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m backend.app
```

Open `http://localhost:5000`. The app initializes its database and loads the
saved model during startup. Dataset preparation and model training are separate
tasks; serving does not retrain the model.

## 2. Render deployment

This repository is configured for a Render Web Service.

- **Root directory:** leave blank (repository root).
- **Runtime:** Python `3.13.18` (from `.python-version`).
- **Build command:** `pip install -r requirements.txt`
- **Start command:**

  ```bash
  gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT 'backend.app:create_app()'
  ```

- **Health check path:** `/api/health`

Set these environment variables in Render:

| Key | Value |
|---|---|
| `SECRET_KEY` | A long, random secret value |
| `SESSION_COOKIE_SECURE` | `1` |
| `SIM_INTERVAL_S` | `1.0` (optional) |

Keep Gunicorn at **one worker**. The simulator and local fallback message bus
are in-process components; multiple Gunicorn workers would each create an
independent simulator and independent in-memory bus.

## 3. Runtime storage

The demo uses SQLite at `data/app_database.db`. On a free Render instance,
local filesystem data is not durable across restarts or redeploys. Treat the
database as demo/runtime data, not permanent storage. A persistent disk or an
external database is needed if user accounts, readings, and alerts must survive
restarts.

The generated `data/.secret_key` is only a development fallback. Set
`SECRET_KEY` in Render so session signing does not depend on an ephemeral file.

## 4. Simulation verification

After deployment:

1. Open `/api/health` and confirm the response reports `status: ok` and a
   loaded model.
2. Open `/api/simulation/status?points=5` and confirm the API returns six
   equipment units.
3. Start one equipment unit from the dashboard using the `normal` scenario.
4. Poll `/api/simulation/status?points=5` again. Confirm `thread_alive` is true,
   the running unit's `tick` increases, and its `history` receives readings.
5. Check that the dashboard charts and recent readings update.

The simulation creates **synthetic readings**. It is a software demonstration,
not a connection to physical IoT equipment.

## 5. Local tests

```bash
python -m pytest -q tests/test_simulation.py
python -m pytest -q
```
