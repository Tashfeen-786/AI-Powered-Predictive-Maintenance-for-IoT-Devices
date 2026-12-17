# Alerts & Risk Assessment

**Author:** Mohammad Tashfeen
Implementation: `src/alerts/manager.py` · UI: **Alert Management** page ·
API: `/api/alerts*` · persistence: `alerts` table.

## 1. Two alert layers (kept clearly separate)

### Layer 1 — Model alerts
Raised automatically when the trained classifier predicts failure:

- score ≥ decision threshold (0.50) → severity **critical**, verdict "Failure predicted"
- score ≥ 0.35 (risk band "Warning") → severity **warning**

`raise_model_alerts(...)` captures the model score, the risk band and the sensor
readings that produced them. Dedup: while an **active** model alert for the same
equipment exists, its timestamp is refreshed instead of flooding the feed.

### Layer 2 — Threshold alerts (static, model-independent)
Sensor limits evaluated on every ingested reading by `evaluate_thresholds()`:

| Channel | Warning | Critical |
|---|---|---|
| Temperature | ≥ 28.5 °C | ≥ 30.0 °C |
| Vibration | ≥ 4.5 mm/s | ≥ 7.0 mm/s |
| Current | deviation ≥ 30 % vs equipment baseline | ≥ 50 % |
| Humidity | outside 30 %–70 % | — |
| Tool wear | ≥ 200 min (replacement advice) | — |

These limits are documented in the UI and independent of the model: a healthy
model score cannot suppress a physically dangerous reading, and a threshold
breach does not pretend to be an AI verdict. Each threshold alert names the
**sensor**, its value, the limit crossed, and a sensor-specific inspection
suggestion (cooling/ventilation, bearings/alignment, electrical supply, …).

## 2. Alert object

```json
{
  "id": "ALT-8BB3C1FE",
  "type": "threshold",
  "severity": "critical",
  "sensor": "temperature",
  "equipment_id": "PUMP-001",
  "message": "Temperature critical (31.5 °C ≥ 30.0 °C) [threshold alert]",
  "recommendation": "Review cooling and ventilation; check for blocked airflow around the machine.",
  "readings": {"temperature": 31.5, "vibration": 6.8, "current": 15.4, "...": "..."},
  "status": "new",
  "created_at": "...", "updated_at": "...",
  "history": [{"status": "new", "at": "..."}]
}
```

## 3. Lifecycle

```
   new ──acknowledge──▶ acknowledged ──resolve──▶ resolved
     ▲                        │                      │
     └── re-raised only if the condition clears and re-fires (fingerprint check)
```

- `POST /api/alerts/<id>/ack` → status `acknowledged` (+ history entry)
- `POST /api/alerts/<id>/resolve` → status `resolved` (+ history entry)
- Dedup fingerprint: `(equipment, type, severity, sensor)` among **active** alerts.
  A still-breathing condition refreshes `updated_at`; a cleared-then-recurring
  condition creates a new alert.
- Sidebar badge shows the number of active (unresolved) alerts.

## 4. Maintenance recommendations

`recommendations_for(readings)` is a pure rule list applied to the latest
readings of an equipment unit (surface at the top of the Maintenance page):

1. Vibration ≥ 4.5 mm/s → inspect bearings, mounting, shaft alignment
2. Temperature ≥ 28.5 °C → review cooling/ventilation, airflow
3. Tool wear ≥ 200 min → plan tool replacement
4. Current deviation ≥ 30 % → check electrical supply, wiring, load
5. Active model failure alerts → schedule inspection of the affected unit
6. Humidity outside 30–70 % → check environmental conditions
7. Otherwise → keep standard preventive plan, continue monitoring

Plus a prominent honesty note: **software inspection suggestion only — this
system does not stop motors or operate safety interlocks**; always inspect
conditions before acting. Suggestions are derived from rule thresholds and model
output only — nothing is randomly generated.

## 5. Risk bands (model output → UI)

| Band | Score range (from held-out distributions) |
|---|---|
| Normal | < 0.35 |
| Warning | 0.35 – 0.752 |
| High risk | ≥ 0.752 |

Bands are stored in `model_card.json` → `risk_band_derivation` and served by
`/api/model-info`. They are **UI categories, not calibrated probabilities** —
this disclaimer is attached to every prediction response and shown on the
Prediction/Model pages.

## 6. Statistics

`alert_stats()` powers the sidebar badge and dashboard KPI cards: active count,
new/acknowledged/resolved split, severity split. The Reports page adds per-type
breakdowns (model vs threshold), affected-equipment ranking and time windows.
