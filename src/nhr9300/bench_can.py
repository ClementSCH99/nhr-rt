"""CAN-PY monitoring worker with a versioned localhost snapshot feed."""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import struct
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from importlib.metadata import version
from pathlib import Path
from typing import Any

from .bench import loopback_request
from .monitor import LocalMonitorServer, MonitorRequestHandler

LIVE_SCHEMA_VERSION = "1.0"


class CANFeed:
    """Receive and decode frames independently of the browser and disk writers."""

    def __init__(self, parser: Any, details: dict):
        self.parser = parser
        self.details = details
        self.lock = threading.Lock()
        self.last_frame: datetime | None = None
        self.last_frame_monotonic: float | None = None
        self.frames = 0
        self.signals: dict[tuple[int, str], dict] = {}
        self.units = {
            (message.frame_id, signal.name): signal.unit
            for message in (parser.db.messages if parser.db else [])
            for signal in message.signals
        }
        self.state = "starting"
        self.error: str | None = None

    def receive(self, bus: Any, stop: threading.Event) -> None:
        with self.lock:
            self.state = "receiving"
        try:
            while not stop.is_set():
                message = bus.recv(timeout=0.25)
                if message is None or message.is_error_frame or message.is_remote_frame:
                    continue
                received_at = datetime.now(timezone.utc)
                received_monotonic = time.monotonic()
                frame = self.parser.parse_frame(message, received_at)
                updates = {}
                for name, value in (frame.parsed_signals or {}).items():
                    key = (frame.can_id, name)
                    if isinstance(value, float) and not math.isfinite(value):
                        continue
                    updates[key] = {
                        "can_id": frame.can_id, "name": name,
                        "value": value if isinstance(value, (float, int, str)) else str(value),
                        "unit": self.units.get(key), "timestamp_utc": received_at.isoformat(),
                    }
                with self.lock:
                    self.frames += 1
                    self.last_frame = received_at
                    self.last_frame_monotonic = received_monotonic
                    self.signals.update(updates)
        except Exception as exc:
            with self.lock:
                self.state = "error"
                self.error = str(exc)

    def snapshot(self) -> dict:
        with self.lock:
            last_frame_age = (None if self.last_frame_monotonic is None
                              else time.monotonic() - self.last_frame_monotonic)
            return {
                "schema_version": LIVE_SCHEMA_VERSION,
                "state": self.state,
                "error": self.error,
                "frame_count": self.frames,
                "last_frame_utc": self.last_frame.isoformat() if self.last_frame else None,
                "last_frame_age_s": last_frame_age,
                "signals": list(self.signals.values()),
            }


class CANFeedHandler(MonitorRequestHandler):
    feed: CANFeed

    def _serve(self, *, include_body: bool) -> None:
        if not loopback_request(self):
            status, value = HTTPStatus.FORBIDDEN, {"error": "Loopback Host required"}
        elif self.path == "/api/v1/handshake":
            status, value = HTTPStatus.OK, self.feed.details
        elif self.path == "/api/v1/live":
            status, value = HTTPStatus.OK, self.feed.snapshot()
        else:
            status, value = HTTPStatus.NOT_FOUND, {"error": "Unknown path"}
        self._send_json(status, value, include_body=include_body)


def build_feed(feed: CANFeed, port: int) -> LocalMonitorServer:
    handler = type("ConfiguredCANFeedHandler", (CANFeedHandler,), {"feed": feed})
    return LocalMonitorServer(("127.0.0.1", port), handler)


def simulate_frames(sender: Any, stop: threading.Event) -> None:
    """Send deterministic DBC fixture frames through a Python-CAN virtual bus."""
    from can import Message

    counter = 0
    while not stop.is_set():
        data = struct.pack("<Hh", 3700 + counter % 100, 120 + counter % 20)
        sender.send(Message(arbitration_id=0x100, is_extended_id=False, data=data))
        counter += 1
        stop.wait(0.2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CAN-PY as a monitoring worker")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--profile", type=Path, help="CAN-PY adapter and DBC profile")
    modes.add_argument("--simulate", type=Path, metavar="DBC", help="Run the virtual CAN fixture")
    parser.add_argument("--port", type=int, default=9420)
    args = parser.parse_args()
    if struct.calcsize("P") != 8:
        parser.error("The CAN worker requires 64-bit Python")
    try:
        import can
        from canpy import CANParser, ConfigManager
        from canpy.capture import CANCapture
    except ImportError as exc:
        parser.error(f"Install CAN-PY and its dependencies in the worker environment: {exc}")

    # Open the HTTP listener before acquiring any adapter. A second worker
    # aimed at the same endpoint cannot take ownership of the CAN device.
    capturer = sender = bus = None
    producer = receiver = None
    stop = threading.Event()
    try:
        if args.simulate:
            dbc = args.simulate.resolve()
            config_bytes = b"virtual-can-fixture-v1"
        else:
            profile = args.profile.resolve()
            config = ConfigManager()
            config.load_defaults_conf()
            config.load_user_conf(profile)
            dbc_setting = config.get_setting("dbc", "file")
            dbc = Path(dbc_setting).resolve() if dbc_setting else None
            config_bytes = profile.read_bytes()
            if config.get_setting("nhr", "service_url"):
                parser.error("M1 requires a monitoring profile without NHR forwarding")
            capturer = CANCapture(config)
        decoder = CANParser(str(dbc) if dbc else None)
        if dbc and decoder.db is None:
            parser.error(f"Unable to load DBC: {dbc}")
        feed = CANFeed(decoder, {
            "engine": "canpy",
            "pid": os.getpid(),
            "build": version("canpy"),
            "api_versions": ["v1"],
            "contracts": {"live_snapshot": LIVE_SCHEMA_VERSION},
            "capabilities": ["live_snapshot"] + (["decoded_signals"] if decoder.db else []),
            "config_sha256": hashlib.sha256(config_bytes + b"\0" + (dbc.read_bytes() if dbc else b"")).hexdigest(),
            "mode": "simulator" if args.simulate else "adapter",
        })
        with build_feed(feed, args.port) as server:
            if args.simulate:
                channel = "nhr-rt-bench-simulation"
                bus = can.Bus(interface="virtual", channel=channel)
                sender = can.Bus(interface="virtual", channel=channel)
            elif capturer.connect():
                bus = capturer.bus
            else:
                feed.state = "error"
                feed.error = "No CAN adapter could be opened. See the worker log."
            if bus is not None:
                receiver = threading.Thread(target=feed.receive, args=(bus, stop), daemon=True)
                receiver.start()
            if sender is not None:
                producer = threading.Thread(target=simulate_frames, args=(sender, stop), daemon=True)
                producer.start()
            print(f"CAN-PY monitoring: http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        for thread in (receiver, producer):
            if thread is not None:
                thread.join(timeout=1)
        if sender is not None:
            sender.shutdown()
        if capturer is not None:
            capturer.disconnect()
        elif bus is not None:
            bus.shutdown()


if __name__ == "__main__":
    main()
