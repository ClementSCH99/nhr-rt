"""Local bench launcher, session binding and read-only monitoring."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import struct
import subprocess
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
from importlib.resources import files
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from .evidence import atomic_write_json
from .monitor import ASSETS, LocalMonitorServer, MonitorRequestHandler
from .observability import RUNTIME_SCHEMA_VERSION

MODES = {"can": ("can",), "nhr": ("nhr",), "combined": ("can", "nhr")}
INSTRUMENT_ID = re.compile(r"[\w.-]+", re.ASCII)
NHR_ROOT = "/api/v1"
CAN_ROOT = "/api/v1"
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
READ_TIMEOUT_S = 2.5
CONNECT_TIMEOUT_S = 10.0
LOGGER = logging.getLogger(__name__)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class BenchError(Exception):
    """An operator-facing bench error."""

    def __init__(self, message: str, status: HTTPStatus = HTTPStatus.CONFLICT):
        super().__init__(message)
        self.status = status


class EngineProtocolError(Exception):
    """The listener did not answer with the expected engine protocol."""


@dataclass
class Engine:
    """An explicitly configured local engine and optional launch command."""

    name: str
    url: str
    command: tuple[str, ...] = ()
    expected_build: str | None = None
    expected_config_sha256: str | None = None
    process: subprocess.Popen | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        address = urlsplit(self.url)
        if (
            address.scheme != "http"
            or address.hostname not in {"127.0.0.1", "localhost"}
            or not address.port or address.username is not None
            or address.path not in {"", "/"} or address.query or address.fragment
        ):
            raise ValueError(f"{self.name} requires an explicit IPv4 loopback HTTP URL and port")
        self.url = self.url.rstrip("/")

    def request(self, path: str, *, connect: bool = False) -> Any:
        address = urlsplit(self.url)
        timeout = CONNECT_TIMEOUT_S if connect else READ_TIMEOUT_S
        connection = HTTPConnection("127.0.0.1", address.port, timeout=timeout)
        try:
            if connect:
                connection.request("POST", path, "{}", {"Content-Type": "application/json"})
            else:
                connection.request("GET", path)
            response = connection.getresponse()
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise EngineProtocolError("Engine response exceeded the size limit")
            if response.status != HTTPStatus.OK:
                try:
                    detail = json.loads(body).get("error", response.reason)
                except (ValueError, AttributeError):
                    detail = response.reason
                raise EngineProtocolError(f"HTTP {response.status}: {detail}")
            try:
                return json.loads(body)
            except (ValueError, UnicodeError) as exc:
                raise EngineProtocolError("Engine returned invalid JSON") from exc
        finally:
            connection.close()

    def inspect(self) -> dict:
        result: dict[str, Any] = {"url": self.url, "launch_configured": bool(self.command)}
        nhr = self.name == "nhr"
        expected_engine = "nhr9300" if nhr else "canpy"
        expected_contract = "runtime_snapshot" if nhr else "live_snapshot"
        expected_version = RUNTIME_SCHEMA_VERSION if nhr else "1.0"
        path = NHR_ROOT + "/configuration" if nhr else CAN_ROOT + "/handshake"
        try:
            details = self.request(path)
            if not isinstance(details, dict) or details.get("engine") != expected_engine:
                raise EngineProtocolError(f"Expected the {expected_engine} handshake")
            result["details"] = details
            contracts = details.get("contracts")
            if (
                not isinstance(contracts, dict)
                or contracts.get(expected_contract) != expected_version
                or "v1" not in (details.get("api_versions") or [])
                or not details.get("config_sha256")
            ):
                raise EngineProtocolError(f"Requires API v1 and {expected_contract} {expected_version}")
            if self.expected_build is not None and details.get("build") != self.expected_build:
                raise EngineProtocolError(f"Requires {expected_engine} build {self.expected_build}")
            if (self.expected_config_sha256 is not None
                    and details["config_sha256"] != self.expected_config_sha256):
                raise EngineProtocolError("Engine reported a different configuration fingerprint")
            capabilities = details.get("capabilities")
            if not isinstance(capabilities, list):
                raise EngineProtocolError("Engine capabilities are missing")
            result["state"] = "ready" if expected_contract in capabilities else "limited"
            if result["state"] == "limited":
                result["error"] = f"{expected_contract} is unavailable"
        except ConnectionRefusedError:
            exit_code = self.process.poll() if self.process is not None else None
            if self.process is not None and exit_code is None:
                result.update(state="starting", error="Process has not opened its API yet")
            else:
                message = "Engine is not listening"
                if exit_code is not None:
                    message = f"Engine exited ({exit_code}). See {self.name}.log in the sessions root."
                result.update(state="offline", error=message)
        except (EngineProtocolError, TypeError) as exc:
            result.update(state="incompatible", error=str(exc))
        except (OSError, HTTPException) as exc:
            result.update(state="unreachable", error=str(exc))
        return result

    def launch(self, logs: Path, cwd: Path) -> None:
        state = self.inspect()
        if state["state"] in {"ready", "starting", "limited"}:
            return
        if state["state"] != "offline":
            raise BenchError(state["error"])
        if not self.command:
            raise BenchError(f"No launch command is configured for {self.name.upper()}")
        # Keep the engines running when the launcher or browser exits.
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        with (logs / f"{self.name}.log").open("ab") as log:
            self.process = subprocess.Popen(
                self.command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                creationflags=flags, start_new_session=os.name != "nt",
            )

    def identity(self, state: dict) -> dict:
        details = state.get("details", {})
        return {"url": self.url, **{key: details.get(key) for key in
                ("engine", "build", "config_sha256", "contracts")}}


def load_configuration(path: Path) -> tuple[dict[str, Engine], Path]:
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    engines = {}
    for name in ("can", "nhr"):
        item = config[name]
        command = item.get("command", [])
        if not isinstance(command, list) or not all(isinstance(arg, str) and arg for arg in command):
            raise ValueError(f"{name}.command must be a list of nonempty arguments")
        if command:
            command[0] = str((path.parent / command[0]).resolve())
        engines[name] = Engine(
            name, item["url"], tuple(command),
            expected_build=item.get("expected_build"),
            expected_config_sha256=item.get("expected_config_sha256"),
        )
    if urlsplit(engines["can"].url).port == urlsplit(engines["nhr"].url).port:
        raise ValueError("CAN and NHR require different ports")
    return engines, (path.parent / config["sessions_root"]).resolve()


class Bench:
    """Own one active, durable operator session per bench configuration."""

    def __init__(self, engines: dict[str, Engine], root: Path, cwd: Path):
        self.engines = engines
        self.root = root
        self.cwd = cwd
        self.lock = threading.RLock()
        self.root.mkdir(parents=True, exist_ok=True)
        self.session = None

    def restore(self) -> None:
        for path in self.root.glob("*/operator-session.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            if (record["schema_version"] != "1.0" or record["session_id"] != path.parent.name
                    or record["state"] not in {"open", "closed"}
                    or record["mode"] not in MODES
                    or set(record["engines"]) != set(MODES[record["mode"]])):
                raise ValueError(f"Invalid operator session record: {path}")
            if record["state"] == "open":
                if self.session is not None:
                    raise ValueError("Multiple open operator sessions require reconciliation")
                self.session = record

    def _write_session(self, **changes: Any) -> None:
        record = {**(self.session or {}), **changes}
        atomic_write_json(self.root / record["session_id"] / "operator-session.json", record)
        self.session = record

    def _inventory(self, state: dict) -> dict[str, dict]:
        details = state.get("details", {})
        configured = details.get("instruments", [])
        if not isinstance(configured, list):
            raise EngineProtocolError("Engine configuration is missing the cycler inventory")
        inventory = {}
        for item in configured:
            key = item.get("instrument_id") if isinstance(item, dict) else None
            if isinstance(key, str) and INSTRUMENT_ID.fullmatch(key) and key not in {".", ".."}:
                inventory[key] = dict(item)
        live = self.engines["nhr"].request(NHR_ROOT + "/instruments?cached=1")
        if not isinstance(live, list):
            raise EngineProtocolError("Service returned an invalid cycler inventory")
        for item in live:
            if isinstance(item, dict) and isinstance(item.get("instrument_id"), str):
                selected = inventory.get(item["instrument_id"])
                if selected is not None:
                    selected["connected"] = item.get("connected", False)
        return inventory

    def _bound(self, name: str, state: dict, session: dict) -> bool:
        identity = session["engines"].get(name)
        if self.engines[name].identity(state) == identity:
            return True
        state.update(state="incompatible", error="Engine configuration or version differs from the open session")
        return False

    def _read_source(self, name: str, session: dict | None) -> dict:
        engine = self.engines[name]
        state = engine.inspect()
        if state["state"] != "ready":
            return state
        active = session and name in MODES[session["mode"]]
        if active and not self._bound(name, state, session):
            return state
        try:
            if name == "nhr":
                state["inventory"] = self._inventory(state)
                if active:
                    selected = session["instrument_id"]
                    if selected not in state["inventory"]:
                        raise EngineProtocolError(f"Selected cycler {selected} is absent")
                    snapshot = engine.request(f"{NHR_ROOT}/instruments/{selected}/runtime")
                    if (
                        not isinstance(snapshot, dict)
                        or snapshot.get("schema_version") != RUNTIME_SCHEMA_VERSION
                        or not isinstance(snapshot.get("instrument"), dict)
                        or snapshot["instrument"].get("instrument_id") != selected
                    ):
                        raise EngineProtocolError("Runtime snapshot identity or schema differs from the selection")
                    state["snapshot"] = {key: snapshot.get(key) for key in
                                         ("instrument", "measurement", "capabilities", "acquisition")}
            elif active:
                snapshot = engine.request(CAN_ROOT + "/live")
                if not isinstance(snapshot, dict) or snapshot.get("schema_version") != "1.0":
                    raise EngineProtocolError("Invalid CAN live snapshot")
                state["snapshot"] = snapshot
        except (OSError, HTTPException, EngineProtocolError) as exc:
            state.update(state="unreachable", error=str(exc))
        return state

    def status(self) -> dict:
        with self.lock:
            session = self.session
        with ThreadPoolExecutor(max_workers=2) as executor:
            tasks = {name: executor.submit(self._read_source, name, session) for name in self.engines}
            sources = {name: task.result() for name, task in tasks.items()}
        if session:
            snapshot = sources["nhr"].get("snapshot") or {}
            request = session.get("connection_request") or {}
            if (request.get("state") in {"pending", "unconfirmed"}
                    and (snapshot.get("instrument") or {}).get("connected")
                    and (snapshot.get("acquisition") or {}).get("active")):
                with self.lock:
                    if self.session is session:
                        try:
                            self._write_session(connection_request={
                                **request, "state": "confirmed", "confirmed_at_utc": utc_now(),
                            })
                            session = self.session
                        except OSError:
                            LOGGER.exception("Could not record the confirmed cycler connection")
        return {"session": session, "sources": sources}

    def act(self, route: str, body: dict) -> dict:
        with self.lock:
            if route == "/api/launch" and set(body) == {"source"} and body["source"] in ("can", "nhr"):
                name = body["source"]
                if self.session and name not in MODES[self.session["mode"]]:
                    raise BenchError("This source is outside the open session mode")
                self.engines[name].launch(self.root, self.cwd)
                return {}
            if route == "/api/session":
                return self._open(body)
            if route in {"/api/session/close", "/api/session/connect"}:
                if set(body) != {"session_id"} or not self.session or body["session_id"] != self.session["session_id"]:
                    raise BenchError("The active session changed. Refresh and try again.")
                if route.endswith("/close"):
                    self._write_session(state="closed", closed_at_utc=utc_now())
                    self.session = None
                    return {}
                return self._connect()
            raise BenchError("Invalid bench request", HTTPStatus.BAD_REQUEST)

    def _open(self, body: dict) -> dict:
        if self.session:
            raise BenchError("Close the current session before changing mode or cycler")
        if set(body) != {"mode", "instrument_id", "dut", "context"}:
            raise BenchError("Invalid session fields", HTTPStatus.BAD_REQUEST)
        mode = body["mode"]
        selected = body["instrument_id"]
        if mode not in ("can", "nhr", "combined") or (
            mode == "can" and selected is not None
        ) or (
            mode != "can" and (
                not isinstance(selected, str) or not INSTRUMENT_ID.fullmatch(selected) or selected in {".", ".."}
            )
        ):
            raise BenchError("Select a mode and its cycler", HTTPStatus.BAD_REQUEST)
        for key in ("dut", "context"):
            if not isinstance(body[key], str) or len(body[key]) > 256:
                raise BenchError(f"Invalid {key}", HTTPStatus.BAD_REQUEST)
        states = {name: self.engines[name].inspect() for name in MODES[mode]}
        if "nhr" in states:
            if states["nhr"]["state"] != "ready" or selected not in self._inventory(states["nhr"]):
                raise BenchError("Select a cycler from a compatible NHR service")
        if "can" in states and states["can"]["state"] != "ready":
            raise BenchError("CAN worker is unavailable")
        self._write_session(
            schema_version="1.0", session_id=str(uuid4()), state="open",
            opened_at_utc=utc_now(), **body,
            engines={name: self.engines[name].identity(state) for name, state in states.items()},
        )
        return self.session

    def _connect(self) -> dict:
        assert self.session is not None
        selected = self.session["instrument_id"]
        if selected is None:
            raise BenchError("The session has no NHR cycler")
        engine = self.engines["nhr"]
        state = engine.inspect()
        if state["state"] != "ready" or not self._bound("nhr", state, self.session):
            raise BenchError(state.get("error", "NHR service unavailable"))
        if selected not in self._inventory(state):
            raise BenchError(f"Selected cycler {selected} is absent")
        request = {"requested_at_utc": utc_now(), "state": "pending"}
        self._write_session(connection_request=request)
        try:
            result = engine.request(f"{NHR_ROOT}/instruments/{selected}/connect", connect=True)
            if (not isinstance(result, dict) or result.get("instrument_id") != selected
                    or result.get("connected") is not True):
                raise EngineProtocolError("Cycler connection response could not be confirmed")
        except (TimeoutError, ConnectionError):
            unconfirmed = {**request, "state": "unconfirmed"}
            self._write_session(connection_request=unconfirmed)
            return unconfirmed
        except (OSError, HTTPException, EngineProtocolError):
            self._write_session(connection_request={**request, "state": "unconfirmed"})
            raise
        self._write_session(connection_request={**request, "state": "confirmed",
                                                "confirmed_at_utc": utc_now()})
        return result


def loopback_request(handler: MonitorRequestHandler, *, mutation: bool = False) -> bool:
    authority = handler.headers.get("Host")
    port = handler.server.server_address[1]
    if authority not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
        return False
    origin = handler.headers.get("Origin")
    return (origin == f"http://{authority}") if mutation else origin in (None, f"http://{authority}")


class BenchHandler(MonitorRequestHandler):
    """Expose only fixed, same-origin bench actions and bundled assets."""

    bench: Bench
    routes = {"/api/launch", "/api/session", "/api/session/close", "/api/session/connect"}

    def _serve(self, *, include_body: bool) -> None:
        if not loopback_request(self):
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Loopback Host and Origin required"},
                            include_body=include_body)
        elif self.path == "/api/status":
            self._send_json(HTTPStatus.OK, self.bench.status(), include_body=include_body)
        elif self.path in ASSETS:
            name, content_type = ASSETS[self.path]
            body = files("nhr9300").joinpath("bench_assets", name).read_bytes()
            self._send_bytes(HTTPStatus.OK, body, content_type, include_body=include_body)
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown path"}, include_body=include_body)

    def do_POST(self) -> None:
        try:
            if not loopback_request(self, mutation=True):
                raise BenchError("Same-origin browser request required", HTTPStatus.FORBIDDEN)
            if self.path not in self.routes:
                raise BenchError("Unknown action", HTTPStatus.NOT_FOUND)
            if self.headers.get_content_type() != "application/json":
                raise BenchError("JSON required", HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid request size")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("JSON object required")
            result = self.bench.act(self.path, body)
        except BenchError as exc:
            self._send_json(exc.status, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except (OSError, HTTPException, EngineProtocolError) as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        else:
            status = (HTTPStatus.ACCEPTED
                      if self.path == "/api/session/connect" and result.get("state") == "unconfirmed"
                      else HTTPStatus.OK)
            self._send_json(status, result)


def build_bench(bench: Bench, port: int = 9410) -> LocalMonitorServer:
    handler = type("ConfiguredBenchHandler", (BenchHandler,), {"bench": bench})
    return LocalMonitorServer(("127.0.0.1", port), handler)


def lock_sessions(stream: Any) -> None:
    """Hold the OS lock until the launcher closes its session root."""
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


def main() -> None:
    parser = argparse.ArgumentParser(description="Open the local NHR-RT bench interface")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--port", type=int, default=9410)
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening it")
    args = parser.parse_args()
    if struct.calcsize("P") != 8:
        parser.error("The bench application requires 64-bit Python")
    config = args.config.resolve()
    try:
        engines, root = load_configuration(config)
        bench = Bench(engines, root, config.parent)
        with (root / ".launcher.lock").open("a+b") as stream:
            try:
                lock_sessions(stream)
            except OSError:
                parser.error("Another bench launcher owns this sessions root")
            bench.restore()
            with build_bench(bench, args.port) as server:
                url = f"http://127.0.0.1:{server.server_port}"
                print(f"NHR-RT Bench: {url}", flush=True)
                try:
                    if not args.no_browser:
                        webbrowser.open(url)
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
