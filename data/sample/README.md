# Sample API payloads

Ready-to-send JSON bodies for the prediction API (copy into a file and use with
`curl -d @file -H "Content-Type: application/json"`).

```bash
curl -s -X POST http://localhost:5000/api/predict \
  -H "Content-Type: application/json" \
  -d @data/sample/payload_normal.json

curl -s -X POST http://localhost:5000/api/sensor-data \
  -H "Content-Type: application/json" \
  -d @data/sample/payload_failure.json
```

| File | Content |
|---|---|
| `payload_normal.json` | healthy-range reading (low temperature/vibration, light wear) |
| `payload_failure.json` | degraded reading with `equipment_id` (high temp/vibration/wear, out-of-band humidity) — exercises model + threshold alert layers |

Both are synthetic sample inputs — not dataset rows and not hardware data.
