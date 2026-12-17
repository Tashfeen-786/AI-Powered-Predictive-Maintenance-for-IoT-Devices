"""Virtual machine: stateful sensor simulation for one equipment unit."""
from __future__ import annotations

import math
import random
import threading
from datetime import datetime, timezone

from src.sensors.virtual_sensors import (
    EquipmentProfile,
    TORQUE_PER_AMP,
    generate_normal_reading,
)
from src.simulation.scenarios import DEFAULT_SCENARIO, Scenario, SCENARIOS


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class VirtualMachine:
    """One simulated machine. All readings are SYNTHETIC."""

    def __init__(self, profile: EquipmentProfile, seed: int | None = None):
        self.profile = profile
        self.rng = random.Random(seed if seed is not None else
                                 hash(profile.equipment_id) & 0xFFFF)
        self.lock = threading.Lock()
        self.status = "stopped"          # stopped | running | paused
        self.scenario_key = DEFAULT_SCENARIO
        self.tick = 0
        self.total_ticks = 0
        # accumulated scenario drift
        self.drift = {"temp": 0.0, "delta": 0.0, "torque": 0.0,
                      "speed": 0.0, "vib": 0.0}
        self.last_reading: dict | None = None
        self.last_ts: str | None = None
        self.wear = profile.base_tool_wear_min   # persistent wear state [min]

    # -------------------------------------------------------------- controls
    def start(self, scenario_key: str | None = None) -> dict:
        with self.lock:
            if scenario_key:
                self._apply_scenario(scenario_key, on_start=True)
            self.status = "running"
            return self.state()

    def pause(self) -> dict:
        with self.lock:
            if self.status == "running":
                self.status = "paused"
            return self.state()

    def resume(self) -> dict:
        with self.lock:
            if self.status == "paused":
                self.status = "running"
            return self.state()

    def stop(self) -> dict:
        with self.lock:
            self.status = "stopped"
            return self.state()

    def reset(self) -> dict:
        with self.lock:
            self.status = "stopped"
            self.tick = 0
            self.scenario_key = DEFAULT_SCENARIO
            self.drift = {"temp": 0.0, "delta": 0.0, "torque": 0.0,
                          "speed": 0.0, "vib": 0.0}
            self.last_reading = None
            self.last_ts = None
            self.wear = self.profile.base_tool_wear_min
            return self.state()

    def set_scenario(self, scenario_key: str) -> dict:
        with self.lock:
            self._apply_scenario(scenario_key, on_start=True)
            return self.state()

    def _apply_scenario(self, scenario_key: str, on_start: bool) -> None:
        if scenario_key not in SCENARIOS:
            raise ValueError(f"Unknown scenario '{scenario_key}'. "
                             f"Available: {sorted(SCENARIOS)}")
        if on_start and scenario_key != self.scenario_key:
            # reset drift when switching scenarios for a clean demonstration
            self.drift = {"temp": 0.0, "delta": 0.0, "torque": 0.0,
                          "speed": 0.0, "vib": 0.0}
        self.scenario_key = scenario_key
        sc = SCENARIOS[scenario_key]
        if on_start and sc.preset_tool_wear is not None:
            # jump to a pre-worn condition so a failure demo converges quickly
            self._preset_wear = sc.preset_tool_wear

    # ----------------------------------------------------------------- step
    def step(self) -> dict | None:
        """Advance one simulation tick. Returns the reading or None if idle."""
        with self.lock:
            if self.status != "running":
                return None
            sc = SCENARIOS[self.scenario_key]
            self.tick += 1
            self.total_ticks += 1
            p = self.profile

            base = generate_normal_reading(p, self.tick, self.rng)
            temp = base["temperature"]
            delta = base["process_temperature"] - temp
            speed = base["rotational_speed"]
            torque = base["torque"]
            vib = base["vibration"]

            # --- accumulate documented scenario drift -----------------------
            self.drift["temp"] = min(self.drift["temp"] + sc.temperature_drift_per_tick,
                                     sc.temperature_cap)
            self.drift["delta"] = min(self.drift["delta"] + sc.delta_drift_per_tick,
                                      sc.delta_cap)
            self.drift["torque"] = min(self.drift["torque"] + sc.torque_drift_per_tick,
                                       sc.torque_cap)
            self.drift["speed"] = min(self.drift["speed"] + sc.speed_drift_per_tick,
                                      sc.speed_cap)
            self.drift["vib"] = min(self.drift["vib"] + sc.vibration_drift_per_tick,
                                    sc.vibration_cap)

            temp += self.drift["temp"]
            delta += self.drift["delta"]
            torque += self.drift["torque"]
            speed -= self.drift["speed"]
            vib += self.drift["vib"]

            if sc.oscillating_torque_pct:
                swing = 1.0 + sc.oscillating_torque_pct * math.sin(self.tick / 2.6)
                torque *= swing
            if sc.oscillating_speed_pct:
                speed *= 1.0 + sc.oscillating_speed_pct * math.sin(self.tick / 2.1)

            # --- wear (simulated operating minutes, persistent state) -------
            self.wear += p.wear_rate_per_tick * sc.wear_rate_multiplier
            if hasattr(self, "_preset_wear"):
                self.wear = max(self.wear, self._preset_wear)
                del self._preset_wear
            wear = _clamp(self.wear, 0.0, 253.0)
            self.wear = wear

            # --- physical clamps -------------------------------------------
            temp = _clamp(temp, 15.0, 45.0)
            delta = _clamp(delta, 4.0, 22.0)
            speed = _clamp(speed, 900.0, 3000.0)
            torque = _clamp(torque, 2.0, 90.0)
            vib = _clamp(vib, 0.05, 30.0)

            current = max(0.5, torque / TORQUE_PER_AMP *
                          (1.0 + self.rng.uniform(-0.04, 0.04)))
            if sc.oscillating_torque_pct:
                current = max(0.5, torque / TORQUE_PER_AMP *
                              (1.0 + self.rng.uniform(-0.06, 0.06)))

            reading = {
                "temperature": round(temp, 2),
                "process_temperature": round(temp + delta, 2),
                "rotational_speed": round(speed, 1),
                "torque": round(torque, 2),
                "tool_wear": round(wear, 1),
                "vibration": round(vib, 3),
                "current": round(current, 2),
                "humidity": base["humidity"],
                "type": p.product_type,
            }
            self.last_reading = reading
            self.last_ts = datetime.now(timezone.utc).isoformat()
            return dict(reading)

    # --------------------------------------------------------------- state
    def state(self) -> dict:
        return {
            "equipment_id": self.profile.equipment_id,
            "name": self.profile.name,
            "kind": self.profile.kind,
            "status": self.status,
            "scenario": self.scenario_key,
            "scenario_name": SCENARIOS[self.scenario_key].name,
            "tick": self.tick,
            "total_ticks": self.total_ticks,
            "last_reading": self.last_reading,
            "last_ts": self.last_ts,
            "baseline": {
                "temperature": self.profile.base_temperature_c,
                "vibration": self.profile.base_vibration_mm_s,
                "current": self.profile.base_current_a,
            },
            "simulated": True,
        }
