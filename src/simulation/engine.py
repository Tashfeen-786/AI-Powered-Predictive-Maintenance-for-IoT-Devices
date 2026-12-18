
"""Virtual IoT simulation engine: background loop driving all machines.

Flow (mirrors the real IoT pipeline):
    VirtualMachine.step()  ->  sensor payload  ->  on_tick callback
        -> MQTT-style bus publish  ->  prediction engine  ->  DB + alerts

The engine itself is transport-agnostic: the Flask app wires `on_tick` to the
real prediction pipeline, tests can wire a stub.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable

from src.sensors.virtual_sensors import EQUIPMENT_PROFILES, PROFILE_INDEX
from src.simulation.machine import VirtualMachine
from src.simulation.scenarios import SCENARIOS

logger = logging.getLogger(__name__)

Payload = dict


def reading_to_payload(reading: dict) -> Payload:
    """Map internal reading keys to the public API payload schema."""
    return {
        "temperature": reading["temperature"],
        "process_temperature": reading["process_temperature"],
        "rotational_speed": reading["rotational_speed"],
        "torque": reading["torque"],
        "tool_wear": reading["tool_wear"],
        "current": reading["current"],
        "vibration": reading["vibration"],
        "humidity": reading["humidity"],
        "type": reading["type"],
    }


class SimulationEngine:
    def __init__(
        self,
        interval_s: float = 1.0,
        on_tick: Callable[[str, dict, Payload], dict | None] | None = None,
    ):
        self.machines: dict[str, VirtualMachine] = {
            p.equipment_id: VirtualMachine(p) for p in EQUIPMENT_PROFILES
        }
        self.interval_s = float(interval_s)
        self.speed = 1.0
        self.on_tick = on_tick

        self.history: dict[str, deque] = {
            eid: deque(maxlen=300) for eid in self.machines
        }
        self.prediction_history: dict[str, deque] = {
            eid: deque(maxlen=120) for eid in self.machines
        }

        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._thread_lock = threading.Lock()
        self._thread_starts = 0
        self._last_worker_error: str | None = None
        self._last_tick_at: str | None = None

    # ------------------------------------------------------------- lifecycle

    def start_thread(self) -> bool:
        """Start one worker; safe when called repeatedly or concurrently."""
        with self._thread_lock:
            if self._thread is not None and self._thread.is_alive():
                return False

            self._stop.clear()
            thread = threading.Thread(
                target=self._loop,
                name="sim-engine",
                daemon=True,
            )
            self._thread = thread
            thread.start()
            self._thread_starts += 1
            logger.info(
                "Virtual IoT simulator worker started (starts=%s, ident=%s)",
                self._thread_starts,
                thread.ident,
            )
            return True

    def shutdown(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)
            if thread.is_alive():
                logger.warning("Simulator worker did not stop within 5 seconds")
            else:
                logger.info("Virtual IoT simulator worker stopped")

    def _worker_alive(self) -> bool:
        thread = self._thread
        return bool(thread is not None and thread.is_alive())

    def _record_worker_error(self, message: str) -> None:
        self._last_worker_error = message

    def _ensure_worker(self) -> None:
        """Restart a dead worker whenever at least one machine is running."""
        with self._lock:
            should_run = any(
                machine.status == "running"
                for machine in self.machines.values()
            )
        if should_run and not self._worker_alive():
            logger.warning(
                "Machine is marked running but simulator worker is not alive; "
                "restarting worker"
            )
            self.start_thread()

    # ----------------------------------------------------------- main loop

    def _loop(self) -> None:
        while not self._stop.is_set():
            did_work = False

            try:
                with self._lock:
                    for eid, machine in self.machines.items():
                        if machine.status != "running":
                            continue

                        try:
                            reading = machine.step()

                            if reading is None:
                                continue

                            did_work = True
                            payload = reading_to_payload(reading)
                            summary = {
                                "ts": machine.last_ts,
                                **reading,
                            }

                            try:
                                if self.on_tick:
                                    result = self.on_tick(
                                        eid, reading, payload
                                    )

                                    if result:
                                        summary.update({
                                            "score": result.get("score"),
                                            "risk_level": result.get("risk_level"),
                                            "prediction": result.get("prediction"),
                                            "prediction_class": result.get(
                                                "prediction_class"
                                            ),
                                        })

                                        self.prediction_history[eid].append({
                                            "ts": summary["ts"],
                                            "score": result.get("score"),
                                            "risk": result.get("risk_level"),
                                            "prediction": result.get("prediction"),
                                        })

                            except Exception as exc:
                                self._record_worker_error(
                                    f"prediction callback for {eid}: "
                                    f"{type(exc).__name__}: {exc}"
                                )
                                logger.exception(
                                    "Prediction callback failed for %s", eid
                                )
                                summary["error"] = (
                                    "Prediction callback failed"
                                )

                            self.history[eid].append(summary)
                            self._last_tick_at = datetime.now(
                                timezone.utc
                            ).isoformat()

                        except Exception as exc:
                            self._record_worker_error(
                                f"{eid}: {type(exc).__name__}: {exc}"
                            )
                            logger.exception(
                                "Sensor generation failed for %s; "
                                "continuing simulation",
                                eid,
                            )

            except Exception as exc:
                self._record_worker_error(
                    f"{type(exc).__name__}: {exc}"
                )
                logger.exception("Unexpected simulation loop error")

            try:
                sleep_for = self.interval_s / max(self.speed, 0.1)
            except (TypeError, ValueError, ZeroDivisionError) as exc:
                self._record_worker_error(
                    f"Invalid timing configuration: {type(exc).__name__}: {exc}"
                )
                logger.exception("Invalid simulation timing configuration")
                sleep_for = 1.0

            self._stop.wait(
                sleep_for if did_work else min(sleep_for, 0.5)
            )

    # -------------------------------------------------------------- controls

    def control(
        self,
        machine_id: str,
        action: str,
        scenario: str | None = None,
    ) -> dict:
        if machine_id not in self.machines:
            raise KeyError(
                f"Unknown equipment '{machine_id}'. Available: "
                f"{sorted(self.machines)}"
            )

        if scenario is not None and scenario not in SCENARIOS:
            raise ValueError(
                f"Unknown scenario '{scenario}'. Available: "
                f"{sorted(SCENARIOS)}"
            )

        machine = self.machines[machine_id]

        with self._lock:
            if action == "start":
                machine.start(scenario or machine.scenario_key)

                if scenario:
                    machine.set_scenario(scenario)

                self.history[machine_id].clear()
                self.prediction_history[machine_id].clear()

            elif action == "pause":
                machine.pause()

            elif action == "resume":
                machine.resume()

            elif action == "stop":
                machine.stop()

            elif action == "reset":
                machine.reset()
                self.history[machine_id].clear()
                self.prediction_history[machine_id].clear()

            elif action == "scenario":
                machine.set_scenario(scenario)

            else:
                raise ValueError(f"Unknown action '{action}'")

            state = machine.state()

        if action in ("start", "resume"):
            self.start_thread()
        return state

    def set_speed(self, speed: float) -> None:
        self.speed = float(min(max(speed, 0.25), 8.0))

    def set_interval(self, interval_s: float) -> None:
        self.interval_s = float(min(max(interval_s, 0.2), 10.0))

    # --------------------------------------------------------------- status

    def status_snapshot(self, history_points: int = 120) -> dict[str, Any]:
        try:
            points = max(0, min(int(history_points), 300))
        except (TypeError, ValueError):
            points = 120
        self._ensure_worker()
        with self._lock:
            machines = []

            any_running = any(
                m.status == "running" for m in self.machines.values()
            )
            any_paused = any(
                m.status == "paused" for m in self.machines.values()
            )

            for eid, machine in self.machines.items():
                state = machine.state()

                state["history"] = (
                    list(self.history[eid])[-points:] if points else []
                )

                state["prediction_history"] = (
                    list(self.prediction_history[eid])[-points:] if points else []
                )

                machines.append(state)

            return {
                "status": (
                    "running"
                    if any_running
                    else ("paused" if any_paused else "idle")
                ),
                "interval_s": self.interval_s,
                "speed": self.speed,
                "thread_alive": self._worker_alive(),
                "thread_starts": self._thread_starts,
                "thread_ident": self._thread.ident if self._thread else None,
                "last_tick_at": self._last_tick_at,
                "last_worker_error": self._last_worker_error,
                "machines": machines,
                "scenarios": [
                    {
                        "key": scenario.key,
                        "name": scenario.name,
                        "description": scenario.description,
                        "tags": scenario.tags,
                    }
                    for scenario in SCENARIOS.values()
                ],
                "data_label": (
                    "SIMULATED synthetic readings - not physical measurements"
                ),
                "server_time": datetime.now(timezone.utc).isoformat(),
            }

    def latest_prediction(self, machine_id: str) -> dict | None:
        history = self.prediction_history.get(machine_id)
        return history[-1] if history else None


_engine: SimulationEngine | None = None


def get_simulation_engine(on_tick=None) -> SimulationEngine:
    global _engine

    if _engine is None:
        _engine = SimulationEngine(on_tick=on_tick)
    elif on_tick is not None:
        _engine.on_tick = on_tick

    return _engine


def reset_simulation_engine() -> None:
    global _engine

    if _engine is not None:
        _engine.shutdown()

    _engine = None
