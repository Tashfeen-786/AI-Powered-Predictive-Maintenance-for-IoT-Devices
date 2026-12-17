"""MQTT-style messaging layer with an honest local fallback.

Two implementations behind one interface:

1. PahoBrokerBus  - real MQTT over a broker (e.g. mosquitto) when
                    MQTT_BROKER_HOST is configured in .env.
2. LocalFallbackBus - an in-process publish/subscribe bus with the same
                    semantics, used when no broker is available. This is a
                    LOCAL PYTHON FUNCTION, not real MQTT - the application
                    reports which mode is active via /api/health so nothing is
                    ever misrepresented as a live broker connection.

Topic convention:  iot/<equipment_id>/telemetry   (JSON payload)
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Callable

Callback = Callable[[str, dict], None]
TOPIC_PREFIX = "iot"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class MessageBus:
    mode = "abstract"

    def publish(self, topic: str, payload: dict) -> None:
        raise NotImplementedError

    def subscribe(self, topic_prefix: str, callback: Callback) -> None:
        raise NotImplementedError

    def status(self) -> dict:
        raise NotImplementedError


class LocalFallbackBus(MessageBus):
    """In-process pub/sub used when no MQTT broker is reachable."""

    mode = "local-fallback"

    def __init__(self):
        self._subs: list[tuple[str, Callback]] = []
        self._lock = threading.Lock()
        self.published = 0
        self.delivered = 0
        self.last_message: dict | None = None

    def publish(self, topic: str, payload: dict) -> None:
        msg = {"topic": topic, "payload": payload,
               "ts": datetime.now(timezone.utc).isoformat(),
               "transport": "local-fallback (no MQTT broker configured)"}
        with self._lock:
            self.published += 1
            self.last_message = msg
            subs = list(self._subs)
        for prefix, cb in subs:
            if topic.startswith(prefix):
                try:
                    cb(topic, payload)
                    with self._lock:
                        self.delivered += 1
                except Exception:
                    pass

    def subscribe(self, topic_prefix: str, callback: Callback) -> None:
        with self._lock:
            self._subs.append((topic_prefix, callback))

    def status(self) -> dict:
        with self._lock:
            return {
                "mode": self.mode,
                "real_mqtt": False,
                "note": "In-process fallback bus. Set MQTT_BROKER_HOST in .env "
                        "and install mosquitto to use a real MQTT broker.",
                "subscribers": len(self._subs),
                "published": self.published,
                "delivered": self.delivered,
                "last_message": self.last_message,
            }


class PahoBrokerBus(MessageBus):
    """Real MQTT transport using paho-mqtt against a configured broker."""

    mode = "broker"

    def __init__(self, host: str, port: int, client_id: str = "pd-iot-backend"):
        import paho.mqtt.client as mqtt  # imported lazily
        self.host, self.port = host, port
        self._subs: list[tuple[str, Callback]] = []
        self._lock = threading.Lock()
        self.published = 0
        self.connected = False
        self.last_error: str | None = None
        self.last_message: dict | None = None

        try:  # paho-mqtt >= 2.0 requires a callback API version
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1,
                                      client_id=client_id)
        except AttributeError:
            self.client = mqtt.Client(client_id=client_id)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        try:
            self.client.connect(host, port, keepalive=30)
            self.client.loop_start()
            self.connected = True
        except Exception as exc:
            self.last_error = str(exc)
            self.connected = False
            raise

    def _on_connect(self, client, userdata, flags, rc, *args):
        self.connected = rc == 0

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return
        with self._lock:
            subs = list(self._subs)
        for prefix, cb in subs:
            if msg.topic.startswith(prefix):
                try:
                    cb(msg.topic, payload)
                except Exception:
                    pass

    def publish(self, topic: str, payload: dict) -> None:
        self.client.publish(topic, json.dumps(payload), qos=0)
        with self._lock:
            self.published += 1
            self.last_message = {"topic": topic, "payload": payload,
                                 "ts": datetime.now(timezone.utc).isoformat(),
                                 "transport": f"mqtt://{self.host}:{self.port}"}

    def subscribe(self, topic_prefix: str, callback: Callback) -> None:
        with self._lock:
            self._subs.append((topic_prefix, callback))
        self.client.subscribe(topic_prefix + "#", qos=0)

    def status(self) -> dict:
        with self._lock:
            return {
                "mode": self.mode, "real_mqtt": True,
                "broker": f"{self.host}:{self.port}",
                "connected": self.connected, "last_error": self.last_error,
                "subscribers": len(self._subs), "published": self.published,
                "last_message": self.last_message,
            }


_bus: MessageBus | None = None


def get_bus() -> MessageBus:
    """Return the configured bus; falls back to local mode automatically."""
    global _bus
    if _bus is not None:
        return _bus
    host = env("MQTT_BROKER_HOST")
    if host:
        try:
            port = int(env("MQTT_BROKER_PORT", "1883"))
            _bus = PahoBrokerBus(host, port)
            return _bus
        except Exception as exc:  # broker unreachable -> honest fallback
            fallback = LocalFallbackBus()
            fallback.last_message = {"note": f"broker connect failed: {exc}"}
            _bus = fallback
            return _bus
    _bus = LocalFallbackBus()
    return _bus


def reset_bus() -> None:
    global _bus
    _bus = None
