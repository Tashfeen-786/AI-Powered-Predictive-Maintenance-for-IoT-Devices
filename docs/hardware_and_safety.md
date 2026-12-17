# Hardware Integration & Safety

**Author:** Mohammad Tashfeen
**Status of this project: software-only demonstration — no hardware is connected,
tested, or claimed to be connected.**

## 1. What this project actually runs

- Primary architecture: **virtual IoT simulation** (6 units, 6 scenarios) feeding
  the same ingestion pipeline an external sensor source would use (`POST
  /api/sensor-data` / MQTT subscriber).
- No GPIO libraries (`gpiozero`, `RPi.GPIO`, `Adafruit-*`) are imported anywhere.
- No motor-control, relay, or safety-interlock code exists in the repository.
- Every simulated reading is labelled **SIMULATED** in the UI, API responses and
  exports.

## 2. Hardware described in the brief (optional future architecture)

Preserved for completeness; wiring tables below come from the project brief and
are **not implemented** in this repository.

### Suggested component table

| Hardware | Purpose | Suggested connections / notes |
|---|---|---|
| Raspberry Pi / Arduino / Jetson Nano | main controller | Python runs on Pi/Jetson; Arduino feeds via serial/USB |
| DHT11 / DHT22 | temperature + humidity | 10 kΩ pull-up on data; one-wire digital input |
| SW-420 | vibration (digital) | mounted rigidly on machine housing; digital input |
| ACS712 | current (analog) | main line through the sensor terminal; output to ADC |
| MCP3008 | 8-channel ADC | SPI: CLK/MOSI/MISO/CS to controller; CH for analog sensors |
| ESP8266 / ESP32 | Wi-Fi telemetry | publishes readings to MQTT broker |
| L298N + Motor/Fan | demo machine load | motor supply separate from logic supply, common ground |

### Suggested physical flow

```
[DHT11/22] [SW-420] [ACS712→MCP3008] ──▶ controller (Pi/Jetson/Arduino)
                                              │
                                     ESP8266/32│Wi-Fi
                                              ▼
                                    MQTT broker (mosquitto)
                                              │
                                              ▼
                        this app: src/mqtt/bus.py subscriber
                        (same code path the simulator uses today)
```

## 3. Safety principles for any future hardware build

1. **Non-critical monitoring first** — integrate only where an unexpected stop is
   tolerable; never as a person-guard or over-temperature interlock.
2. **Hardware limits before software limits** — fuses, thermal cut-offs, and
   mechanical guards must exist independently of any code.
3. **No automatic motor shutdown in this project** — decisions stay with a human
   operator; the software only displays suggestions.
4. **Galvanization/isolation** — mains-side sensing (ACS712) requires proper
   insulation; low-voltage sensors must not share unprotected mains wiring.
5. **Fail-safe defaults** — if telemetry stops, treat as "unknown", not "normal".
6. **Certification** — this student demonstration is not a certified industrial
   control system (no CE/UL/SIL claims).

## 4. What a hardware extension would change

| Area | Change |
|---|---|
| `src/sensors/virtual_sensors.py` | add `HardwareSensor` implementations with the same `read()` interface |
| `src/mqtt/bu s.py` | set `MQTT_BROKER_HOST`; subscriber already consumes the payload shape |
| `backend/api.py` | unchanged — external ingestion already supported |
| Calibration | equipment baselines/calibration already per-unit in the DB |
| Safety | still human-in-the-loop; interlocks stay in hardware |

Nothing in the default runtime needs to change for software-only users.
