"""Demonstration scenarios A-F for the virtual machine simulator.

Each scenario is a documented parameter set that modulates the synthetic
sensor generation over time. Nothing here fabricates *dataset* values - these
are clearly-labelled SIMULATED readings for the virtual IoT demo.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Scenario:
    key: str
    name: str
    description: str
    temperature_drift_per_tick: float = 0.0     # °C added per tick
    temperature_cap: float = 0.0                # max accumulated drift
    delta_drift_per_tick: float = 0.0           # K added to process-air delta
    delta_cap: float = 0.0
    torque_drift_per_tick: float = 0.0          # Nm added per tick
    torque_cap: float = 0.0
    speed_drift_per_tick: float = 0.0           # rpm removed per tick
    speed_cap: float = 0.0
    vibration_drift_per_tick: float = 0.0       # mm/s added per tick
    vibration_cap: float = 0.0
    wear_rate_multiplier: float = 1.0
    oscillating_torque_pct: float = 0.0         # sinusoidal load swing amplitude
    oscillating_speed_pct: float = 0.0          # sinusoidal speed swing amplitude
    preset_tool_wear: float | None = None       # jump wear to this on start
    tags: list[str] = field(default_factory=list)


SCENARIOS: dict[str, Scenario] = {
    "normal": Scenario(
        key="normal",
        name="A - Normal operation",
        description=("Machine operates inside its normal operating envelope; "
                     "small measurement noise only."),
        tags=["baseline"]),
    "overheating": Scenario(
        key="overheating",
        name="B - Overheating",
        description=("Air temperature and process-air delta rise gradually over "
                     "time, representing degraded cooling."),
        temperature_drift_per_tick=0.12, temperature_cap=6.5,
        delta_drift_per_tick=0.08, delta_cap=5.0,
        vibration_drift_per_tick=0.02, vibration_cap=1.2,
        tags=["temperature", "thermal"]),
    "vibration": Scenario(
        key="vibration",
        name="C - Abnormal vibration",
        description=("Vibration amplitude ramps up with a speed wobble, "
                     "representing mechanical imbalance or bearing wear."),
        vibration_drift_per_tick=0.35, vibration_cap=11.0,
        oscillating_speed_pct=0.035,
        tags=["vibration", "mechanical"]),
    "current_fluctuation": Scenario(
        key="current_fluctuation",
        name="D - Current fluctuation",
        description=("Motor load swings sinusoidally, so current and torque "
                     "become unstable - an electrical/load anomaly pattern."),
        oscillating_torque_pct=0.45,
        tags=["current", "electrical"]),
    "combined": Scenario(
        key="combined",
        name="E - Combined degradation",
        description=("Multiple sensors degrade together: rising temperature, "
                     "rising torque, falling speed, faster tool wear and "
                     "increasing vibration."),
        temperature_drift_per_tick=0.08, temperature_cap=5.0,
        delta_drift_per_tick=0.05, delta_cap=4.0,
        torque_drift_per_tick=0.25, torque_cap=22.0,
        speed_drift_per_tick=1.2, speed_cap=300.0,
        vibration_drift_per_tick=0.06, vibration_cap=5.5,
        wear_rate_multiplier=4.0,
        tags=["degradation", "multi-sensor"]),
    "failure_risk": Scenario(
        key="failure_risk",
        name="F - Failure-risk demonstration",
        description=("Aggressive degradation from a pre-worn starting point: "
                     "the ML model processes each reading and is expected to "
                     "raise failure predictions and alerts during this run."),
        temperature_drift_per_tick=0.10, temperature_cap=6.0,
        delta_drift_per_tick=0.10, delta_cap=7.0,
        torque_drift_per_tick=0.45, torque_cap=28.0,
        speed_drift_per_tick=2.2, speed_cap=420.0,
        vibration_drift_per_tick=0.12, vibration_cap=9.0,
        wear_rate_multiplier=6.0,
        preset_tool_wear=175.0,
        tags=["failure", "critical"]),
}

DEFAULT_SCENARIO = "normal"
