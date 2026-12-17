# Deployment Guide

**Author:** Mohammad Tashfeen

## 1. Local development (default, what this project uses)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_dataset.py                    # if data/raw is missing
python scripts/prepare_data.py
python -m src.training.train                          # writes models/ + outputs/
python scripts/init_db.py                             # creates data/app_database.db
python -m backend.app                                 # http://localhost:5000
```

Windows users can run `START_APPLICATION.bat`, which performs all of the above
automatically (venv → dependencies → dataset → training → DB → browser → server).
`STOP_APPLICATION.bat` stops the server.

## 2. Environment variables (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `FLASK_SECRET_KEY` | random dev key in `data/.secret_key` | session signing — **set this in production** |
| `APP_ENV` | `development` | `production` enables strict error handling |
| `PORT` | `5000` | HTTP port |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` | unset | enables real verification emails (else dev fallback) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | unset | enables Google sign-in |
| `MQTT_BROKER_HOST` / `MQTT_BROKER_PORT` | unset | real MQTT transport (else local fallback) |
| `MACHINE_INTERVAL_SEC` | `1.0` | simulation tick length |

No secret is committed; `.env` is git-ignored and `.env.example` documents every key.

## 3. Production configuration (gunicorn + nginx)

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:8000 "backend.app:create_app()"
```

Nginx reverse proxy (terminates TLS):

```nginx
server {
    listen 443 ssl;
    server_name maintenance.example.com;
    ssl_certificate     /etc/letsencrypt/live/maintenance.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/maintenance.example.com/privkey.pem;

    client_max_body_size 64k;                 # matches the app's request cap
    location /static/ { alias /srv/predictive/static/; expires 7d; }
    location / { proxy_pass http://127.0.0.1:8000;
                 proxy_set_header Host $host;
                 proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
                 proxy_set_header X-Forwarded-Proto $scheme; }
}
```

Checklist: set `FLASK_SECRET_KEY`, `APP_ENV=production`, HTTPS via proxy,
`gunicorn` instead of the Werkzeug dev server, daily SQLite backups, log rotation.

## 4. Database

- SQLite file: `data/app_database.db` (users, equipment, sensor_readings,
  predictions, alerts, simulation_runs). Zero external services.
- Backup: copy the file while the app is stopped, or use `sqlite3 ... ".backup"`.
- Reset runtime demo data only: `python scripts/reset_demo.py`
  (never touches `data/raw/`, `data/processed/`, or `models/`).

## 5. Training vs serving

| Concern | Command |
|---|---|
| Download data | `python scripts/download_dataset.py` |
| Prepare/clean/features | `python scripts/prepare_data.py` |
| Train + evaluate + figures | `python -m src.training.train` |
| Retrain is idempotent | re-running overwrites artifacts with seed-42 results |

Serving never triggers training; the API fails honestly with `no_model` if
`models/failure_prediction_pipeline.joblib` is missing.

## 6. Verification after deploy

```bash
curl -s http://localhost:5000/api/health          # status ok, model loaded
pytest tests/ -q                                   # 78 tests
python scripts/capture_screenshots.py             # 27/27 against the live URL
```

## 7. Optional MQTT broker

```bash
sudo apt install mosquitto          # not available/used in this demo environment
pip install paho-mqtt
echo "MQTT_BROKER_HOST=localhost" >> .env
```

`/api/health` then reports `"real_mqtt": true`. Without a broker the app keeps
running on the documented local fallback — it never claims a live connection.
