"""Virtual IoT simulation tests: controls, scenarios, reading sanity."""
import pytest

from src.sensors.virtual_sensors import EQUIPMENT_PROFILES, generate_normal_reading
from src.simulation.engine import SimulationEngine, reading_to_payload
from src.simulation.machine import VirtualMachine
from src.simulation.scenarios import SCENARIOS


def test_profiles_six_units_and_ranges():
    assert len(EQUIPMENT_PROFILES) == 6
    for p in EQUIPMENT_PROFILES:
        assert 20 <= p.base_temperature_c <= 30
        assert 1168 <= p.base_speed_rpm <= 2886
        assert 3.8 <= p.base_torque_nm <= 76.6


def test_normal_reading_within_dataset_bounds():
    p = EQUIPMENT_PROFILES[0]
    for tick in range(20):
        r = generate_normal_reading(p, tick)
        assert 15 <= r["temperature"] <= 45
        assert r["process_temperature"] > r["temperature"]
        assert 0 <= r["vibration"] < 4.5
        assert r["current"] > 0
        assert 0 <= r["humidity"] <= 100
        assert r["type"] in ("L", "M", "H")


def test_reading_to_payload_keys():
    p = EQUIPMENT_PROFILES[0]
    payload = reading_to_payload(generate_normal_reading(p, 1))
    for key in ["temperature", "process_temperature", "rotational_speed", "torque",
                "tool_wear", "vibration", "current", "humidity", "type"]:
        assert key in payload


def test_machine_lifecycle():
    m = VirtualMachine(EQUIPMENT_PROFILES[0], seed=7)
    assert m.status == "stopped"
    assert m.step() is None
    m.start("normal")
    assert m.status == "running"
    r1 = m.step()
    assert r1 is not None and m.tick == 1
    m.pause(); assert m.status == "paused" and m.step() is None
    m.resume(); assert m.status == "running"
    m.stop(); assert m.status == "stopped"
    m.reset(); assert m.tick == 0 and m.status == "stopped"


def test_scenario_validation():
    m = VirtualMachine(EQUIPMENT_PROFILES[0], seed=7)
    with pytest.raises(ValueError, match="Unknown scenario"):
        m.set_scenario("meteor_strike")


def test_all_scenarios_step():
    for key in SCENARIOS:
        m = VirtualMachine(EQUIPMENT_PROFILES[1], seed=7)
        m.start(key)
        for _ in range(5):
            r = m.step()
            assert r is not None
            assert r["temperature"] > 0 and r["vibration"] > 0


def test_overheating_raises_temperature():
    m = VirtualMachine(EQUIPMENT_PROFILES[0], seed=7)
    m.start("overheating")
    first = m.step()["temperature"]
    for _ in range(30):
        last = m.step()["temperature"]
    assert last > first + 1.0


def test_vibration_scenario_exceeds_threshold():
    m = VirtualMachine(EQUIPMENT_PROFILES[0], seed=7)
    m.start("vibration")
    peak = 0
    for _ in range(30):
        peak = max(peak, m.step()["vibration"])
    assert peak >= 4.5, "vibration scenario must cross the warning threshold"


def test_failure_risk_scenario_wears_fast_and_preset():
    m = VirtualMachine(EQUIPMENT_PROFILES[0], seed=7)
    m.start("failure_risk")
    r = m.step()
    assert r["tool_wear"] >= 175  # preset wear applied
    for _ in range(20):
        r = m.step()
    assert r["tool_wear"] > 175


def test_engine_controls_and_history():
    eng = SimulationEngine(interval_s=0.05)
    eid = "MOTOR-001"
    eng.control(eid, "start", scenario="normal")
    for _ in range(3):
        machine = eng.machines[eid]
        reading = machine.step()
        if reading:
            eng.history[eid].append({"ts": "t", **reading})
    snap = eng.status_snapshot()
    assert snap["status"] == "running"
    assert len(snap["machines"]) == 6
    assert len(snap["machines"][0]["history"]) >= 0
    eng.control(eid, "pause")
    assert eng.machines[eid].status == "paused"
    eng.control(eid, "stop")
    with pytest.raises(KeyError):
        eng.control("NOT-A-MACHINE", "start")
    with pytest.raises(ValueError):
        eng.control(eid, "start", scenario="bogus")
    with pytest.raises(ValueError):
        eng.control(eid, "teleport")
    eng.set_speed(99)
    assert eng.speed == 8.0
    eng.set_speed(0.01)
    assert eng.speed == 0.25


def test_engine_thread_start_stop():
    eng = SimulationEngine(interval_s=0.05)
    eng.start_thread()
    eng.start_thread()  # idempotent
    assert eng._thread.is_alive()
    eng.control("MOTOR-001", "start", scenario="normal")
    eng.shutdown()
    assert not eng._thread.is_alive()


def test_on_tick_callback_fires():
    calls = []
    eng = SimulationEngine(interval_s=0.05,
                           on_tick=lambda eid, rd, pl: calls.append((eid, pl)))
    eng.start_thread()
    eng.control("MOTOR-001", "start", scenario="current_fluctuation")
    import time
    time.sleep(0.6)
    eng.shutdown()
    assert len(calls) >= 1
    eid, payload = calls[0]
    assert eid == "MOTOR-001"
    assert "temperature" in payload



def test_engine_worker_generates_ticks_and_recovers_after_shutdown():
    eng = SimulationEngine(interval_s=0.02)
    eng.control("MOTOR-001", "start", scenario="normal")

    deadline = time.monotonic() + 2.0
    snapshot = eng.status_snapshot(history_points=10)
    while not snapshot["last_tick_at"] and time.monotonic() < deadline:
        time.sleep(0.03)
        snapshot = eng.status_snapshot(history_points=10)

    assert snapshot["thread_alive"] is True
    assert snapshot["thread_starts"] >= 1
    assert snapshot["last_tick_at"] is not None
    motor = next(m for m in snapshot["machines"] if m["equipment_id"] == "MOTOR-001")
    assert len(motor["history"]) >= 1

    # A status poll must restart the worker if a machine is still running.
    eng.shutdown()
    assert eng._worker_alive() is False
    restarted = eng.status_snapshot(history_points=10)
    assert restarted["thread_alive"] is True
    assert restarted["thread_starts"] >= 2
    eng.shutdown()


def test_engine_worker_survives_one_machine_step_failure():
    eng = SimulationEngine(interval_s=0.02)
    machine = eng.machines["MOTOR-001"]
    original_step = machine.step
    attempts = {"count": 0}

    def fail_once():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("intentional one-time sensor failure")
        return original_step()

    machine.step = fail_once
    eng.control("MOTOR-001", "start", scenario="normal")

    deadline = time.monotonic() + 2.0
    snapshot = eng.status_snapshot(history_points=10)
    while not snapshot["last_tick_at"] and time.monotonic() < deadline:
        time.sleep(0.03)
        snapshot = eng.status_snapshot(history_points=10)

    try:
        assert snapshot["thread_alive"] is True
        assert attempts["count"] >= 2
        assert snapshot["last_tick_at"] is not None
        assert "intentional one-time sensor failure" in snapshot["last_worker_error"]
    finally:
        eng.shutdown()
