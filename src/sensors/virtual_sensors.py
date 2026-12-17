"""Virtual sensor profiles for the equipment fleet.

IMPORTANT: values produced from these profiles are SYNTHETIC simulation
readings - clearly labelled 'simulated' everywhere in the UI/API. They are
centred on real statistics from the AI4I 2020 dataset (temperature, speed,
torque, tool wear) so the trained model sees in-distribution inputs, while
vibration/current/humidity are demonstration channels with no counterpart in
the public dataset (documented in README).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, asdict

# Simulation calibration shared with the inference fallback:
# current [A] ~= torque [Nm] / TORQUE_PER_AMP  (documented approximation)
TORQUE_PER_AMP = 2.5


@dataclass
class EquipmentProfile:
    equipment_id: str
    name: str
    kind: str                     # motor / fan / pump / compressor / conveyor
    location: str
    product_type: str = "L"       # AI4I quality type L/M/H
    base_temperature_c: float = 25.5
    base_process_delta_k: float = 10.0
    base_speed_rpm: float = 1500.0
    base_torque_nm: float = 35.0
    base_tool_wear_min: float = 40.0
    base_humidity_pct: float = 48.0
    base_vibration_mm_s: float = 1.2
    wear_rate_per_tick: float = 0.5   # simulated minutes of wear per tick
    description: str = ""

    @property
    def base_current_a(self) -> float:
        return round(self.base_torque_nm / TORQUE_PER_AMP, 2)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["base_current_a"] = self.base_current_a
        return d


# Six demonstration units (virtual - no physical hardware is attached)
EQUIPMENT_PROFILES: list[EquipmentProfile] = [
    EquipmentProfile("MOTOR-001", "Induction Motor A", "motor", "Line 1 / Station 3",
                     "L", 25.4, 9.9, 1495, 34.5, 55, 47, 1.1, 0.5,
                     "Workhorse induction motor on the primary conveyor line."),
    EquipmentProfile("MOTOR-002", "Induction Motor B", "motor", "Line 2 / Station 1",
                     "M", 26.1, 10.2, 1462, 41.0, 80, 50, 1.4, 0.6,
                     "Medium-duty motor driving the secondary feed."),
    EquipmentProfile("FAN-001", "Cooling Fan", "fan", "Utility room",
                     "L", 24.8, 8.8, 1410, 17.5, 30, 45, 0.9, 0.35,
                     "Cooling fan for the enclosure thermal management loop."),
    EquipmentProfile("PUMP-001", "Coolant Pump", "pump", "Line 1 / Station 5",
                     "M", 26.4, 10.6, 1548, 45.5, 95, 55, 1.6, 0.7,
                     "Coolant circulation pump serving the machining cell."),
    EquipmentProfile("COMPRESSOR-001", "Air Compressor", "compressor", "Utility room",
                     "H", 27.0, 10.9, 1502, 52.0, 120, 42, 2.1, 0.8,
                     "High-load compressor feeding pneumatic tools."),
    EquipmentProfile("CONVEYOR-001", "Belt Conveyor Drive", "conveyor", "Line 2 / Station 4",
                     "L", 25.0, 9.4, 1330, 29.0, 65, 49, 1.3, 0.45,
                     "Belt conveyor drive motor transferring finished parts."),
]

PROFILE_INDEX: dict[str, EquipmentProfile] = {p.equipment_id: p for p in EQUIPMENT_PROFILES}


def jitter(value: float, pct: float, rng: random.Random) -> float:
    """Additive percentage jitter around a baseline value."""
    return value * (1.0 + rng.uniform(-pct, pct))


def generate_normal_reading(profile: EquipmentProfile, tick: int,
                            rng: random.Random | None = None) -> dict:
    """One synthetic sensor reading under normal operating conditions."""
    rng = rng or random.Random()
    temp = jitter(profile.base_temperature_c, 0.03, rng)
    delta = jitter(profile.base_process_delta_k, 0.04, rng)
    speed = jitter(profile.base_speed_rpm, 0.04, rng)
    torque = jitter(profile.base_torque_nm, 0.07, rng)
    wear = profile.base_tool_wear_min + tick * profile.wear_rate_per_tick
    vib = max(0.1, jitter(profile.base_vibration_mm_s, 0.15, rng))
    cur = max(0.1, jitter(profile.base_current_a, 0.08, rng))
    hum = jitter(profile.base_humidity_pct, 0.06, rng)
    return {
        "temperature": round(temp, 2),
        "process_temperature": round(temp + delta, 2),
        "rotational_speed": round(speed, 1),
        "torque": round(torque, 2),
        "tool_wear": round(min(wear, 253.0), 1),
        "vibration": round(vib, 3),
        "current": round(cur, 2),
        "humidity": round(hum, 1),
        "type": profile.product_type,
    }
