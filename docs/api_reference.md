# API Reference

**Base URL:** `http://localhost:5000` (demo) · **Content type:** `application/json`
**Auth:** session cookie for UI routes; `/api/*` JSON endpoints are open by design
(same-origin app; they never mutate users). HTML form POSTs require a CSRF token.

## Conventions

- Success: resource JSON, HTTP 200 (or 201/204 where noted)
- Errors: `{"status": "error", "error": "message", "code": "MACHINE_CODE"}`
- Request body cap: **64 KB**
- Timestamps: UTC ISO-8601 with `Z`
- Risk bands (display): `normal` < `warning` < `high` — thresholds live in
  `model_card.json` and are surfaced by `/api/model-info`

---

## GET /api/health

```json
{
  "status": "ok",
  "app": "AI-Powered Predictive Maintenance System",
  "model": {"loaded": true, "name": "RandomForestClassifier", "selected": true},
  "database": "connected",
  "mqtt": {"mode": "local-fallback", "real_mqtt": false, "broker": null},
  "simulation": {"running": false, "scenario": "F"},
  "auth": {"session": "guest", "google_configured": false, "smtp_configured": false},
  "time": "2026-12-16T21:00:00Z"
}
```

`mqtt.real_mqtt` is `true` only when a real broker connection succeeded.

## GET /api/model-info

Model card: name, algorithm, version, training time, dataset, features,
selection rule, CV/test metrics, confusion matrix, inference latency, risk-band
derivation, limitations, feature importances, disclaimer.

## GET /api/metrics

```json
{"accuracy": 0.9905, "precision": 0.9298, "recall": 0.7794, "f1": 0.8480,
 "roc_auc": 0.9743, "pr_auc": 0.8613,
 "confusion_matrix": {"tn": 1928, "fp": 4, "fn": 15, "tp": 53}}
```

## GET /api/equipment

Array of units: `equipment_id`, `name`, `location`, `baselines`
(temperature/current), `calibration`, `latest` reading + prediction, `active_alerts`.

## POST /api/predict

```json
{
  "temperature": 28.5,           // required, °C (converted to K)
  "process_temperature": 38.0,   // optional, °C
  "rotational_speed": 2800,      // rpm
  "torque": 4.0,                 // Nm
  "tool_wear": 150,              // min
  "type": "L",                   // optional L/M/H
  "vibration": 3.2,              // mm/s  → threshold layer only
  "current": 12.5,               // A     → threshold layer only
  "humidity": 50,                // %     → threshold layer only
  "equipment_id": "MOTOR-001",   // optional, for thresholds/alerts
  "source": "api"
}
```

Response (abridged):

```json
{
  "status": "ok",
  "prediction": 1,
  "failure_predicted": true,
  "model_score": 0.6221,
  "risk_level": "warning",
  "risk_label": "Warning",
  "model": {"name": "RandomForestClassifier", "version": "...", "selected": true},
  "input_features": {"air_temperature_k": 301.65, "...": "..."},
  "warnings": [],
  "threshold_alerts": [{"severity": "warning", "sensor": "temperature", "...": "..."}],
  "disclaimer": "AI assistance only — inspect conditions before acting.",
  "time": "..."
}
```

**Validation errors** (400): `invalid_json` · `missing_field` (with `field`) ·
`not_a_number` (finite check) · `invalid_value` (hard ranges: −50…200 °C,
0…50 mm/s, 0…100 A, 0…100 %, 0…20000 rpm, 0…5000 min) · `unknown_equipment` ·
`no_model`.

## POST /api/sensor-data

Same body as `/api/predict` **plus required `equipment_id`** (registered unit).
Response adds:

```json
{
  "reading_id": 1842,
  "prediction_id": 902,
  "alerts": [{"id": "ALT-...", "type": "threshold", "severity": "critical", "...": "..."}],
  "actions": ["recorded_reading", "recorded_prediction", "raised_alert:ALT-..."]
}
```

## GET /api/alerts

Query params: `status` (`new|acknowledged|resolved`), `severity`
(`info|warning|critical`), `equipment_id`, `limit` (default 50).

```json
{"alerts": [{"id": "ALT-3F...", "type": "model", "severity": "critical",
  "sensor": "vibration", "equipment_id": "MOTOR-001", "status": "new",
  "message": "...", "recommendation": "...", "readings": {...},
  "created_at": "...", "updated_at": "...", "history": [...]}],
 "total": 14, "active": 10}
```

## POST /api/alerts/<alert_id>/ack · /api/alerts/<alert_id>/resolve

Body: `{}` (empty JSON). Returns the updated alert including `history`
(state + timestamp entries). 404 for unknown ids.

## GET /api/history · GET /api/readings

`?limit=` recorded predictions / raw sensor readings (newest first), joined with
equipment names; includes score, risk, source, model for predictions.

## GET /api/simulation/status?points=N

```json
{
  "running": true, "scenario": "F", "speed": 4.0, "interval": 1.0,
  "tick": 128, "started_at": "...", "elapsed": 128,
  "machines": [{"equipment_id": "MOTOR-001", "name": "...", "state": "failure_risk",
    "scenario": "F", "age": 128, "wear": 0.41, "risk": 0.62,
    "current": {"temperature": 29.1, "vibration": 6.2, "current": 15.1, "...": "..."},
    "prediction": {"score": 0.66, "risk": "warning", "...": "..."},
    "history": [{"time": "...", "temperature": 29.0, "...": "..."}]}],
  "recent_alerts": [...],
  "labels": {"temperature": "Temperature °C", "...": "..."},
  "disclaimer": "All readings are SIMULATED ..."
}
```

`points` caps each machine's history slice (max 300).

## POST /api/simulation/…

All take `{}` or a small JSON body and return the status document above.

| Endpoint | Body |
|---|---|
| `/start` | `{"scenario"?: "A".."F", "machine_id"?: "...", "speed"?: 0.5..4}` |
| `/pause` · `/resume` · `/stop` · `/reset` | `{}` |
| `/scenario` | `{"scenario": "A".."F", "machine_id"?: "..."}` (live switch) |
| `/speed` | `{"speed": 0.5..4}` |
| `/interval` | `{"interval": 0.25..5}` (seconds per tick) |

Invalid scenario/speed → 400 `invalid_value`.

## GET /api/reports/summary

Aggregates for the Reports page: totals (predictions, failures, precision-ish
rates), risk distribution, alert statistics by severity/status/type, top affected
equipment, per-equipment averages, simulation state.

## GET /api/export/<kind>.csv

`kind` ∈ `predictions` | `alerts` | `readings` → CSV attachment (streamed via
`send_file`-style response) for offline analysis.

## GET /api/dataset/inspection

Raw/processed shape, columns, missing/duplicate counts, target distribution,
failure modes, numeric summaries (from `outputs/dataset_inspection.json`).

## Page routes (HTML, session auth unless noted)

| Route | Access |
|---|---|
| `/` `/login` `/signup` `/verify/<token>` `/login/google` | public |
| `/guest` | public (POST) |
| `/dashboard` `/equipment` `/sensors` `/simulation` `/historical` `/dataset` `/preprocessing` `/model` `/evaluation` `/prediction` `/results` `/alerts` `/maintenance` `/equipment-history` `/reports` `/profile` `/settings` `/help` | login or guest |
| `/logout` | POST |
| `/figures/<name>` | login-or-guest, whitelisted PNGs from `outputs/` |
| `/` unknown | 404 page · unknown JSON path → JSON 404 |
