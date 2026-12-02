"""Milestone 1 bench access and session-binding regressions."""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from nhr9300.bench import Bench, Engine, build_bench
from nhr9300.bench_can import CANFeed, build_feed
from nhr9300.monitor import MonitorRequestHandler
from nhr9300.service import NHRRequestHandler, build_server


@contextmanager
def running(server):
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.03})
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def url(server):
    return f"http://127.0.0.1:{server.server_port}"


def request(server, path, payload=None, *, headers=None):
    connection = HTTPConnection(*server.server_address, timeout=10)
    try:
        if payload is None:
            connection.request("GET", path, headers=headers or {})
        else:
            connection.request("POST", path, json.dumps(payload), {
                "Content-Type": "application/json", "Origin": url(server), **(headers or {}),
            })
        response = connection.getresponse()
        raw = response.read()
        return response.status, json.loads(raw) if response.headers.get_content_type() == "application/json" else raw
    finally:
        connection.close()


def open_session(server, mode, instrument=None):
    status, session = request(server, "/api/session", {
        "mode": mode, "instrument_id": instrument, "dut": "M1 DUT", "context": "simulated",
    })
    assert status == 200, session
    return {"session_id": session["session_id"]}


def source_status(server):
    status, body = request(server, "/api/status")
    assert status == 200
    return body["sources"]


def can_feed(**updates):
    feed = CANFeed(SimpleNamespace(db=None), {
        "engine": "canpy", "build": "test",
        "api_versions": ["v1"], "contracts": {"live_snapshot": "1.0"},
        "config_sha256": "test-can-configuration",
        "capabilities": ["live_snapshot", "decoded_signals"],
        **updates,
    })
    feed.signals[(256, "PackVoltage")] = {"name": "PackVoltage", "value": 370, "unit": "V", "can_id": 256}
    return feed


def test_three_modes_and_engine_loss(tmp_path):
    nhr, manager = build_server({
        "output_dir": str(tmp_path / "nhr-data"),
        "instruments": [
            {"id": "sim-1", "backend": "simulator", "rate_hz": 5},
            {"id": "sim-2", "backend": "simulator", "rate_hz": 10},
        ],
    }, port=0, announce=False)
    can = build_feed(can_feed(), port=0)
    # The first mode sees a bound but non-serving NHR port, equivalent to a
    # stopped engine for data availability but with a transport timeout.
    engines = {"nhr": Engine("nhr", url(nhr)), "can": Engine("can", url(can))}
    bench = Bench(engines, tmp_path / "sessions", tmp_path)
    try:
        with running(build_bench(bench, 0)) as server:
            with running(can):
                session_id = open_session(server, "can")
                sources = source_status(server)
                assert sources["nhr"]["state"] != "ready"
                assert sources["can"]["snapshot"]["signals"][0]["value"] == 370
                assert request(server, "/api/session/close", session_id)[0] == 200

            with running(nhr):
                session_id = open_session(server, "nhr", "sim-2")
                sources = source_status(server)
                assert sources["can"]["state"] == "offline"
                assert set(sources["nhr"]["inventory"]) == {"sim-1", "sim-2"}
                assert sources["nhr"]["inventory"]["sim-2"]["requested_rate_hz"] == 10
                assert request(server, "/api/session/connect", session_id)[0] == 200
                for _ in range(40):
                    snapshot = source_status(server)["nhr"]["snapshot"]
                    if snapshot["measurement"]["fresh"]:
                        break
                    time.sleep(0.05)
                assert snapshot["instrument"]["instrument_id"] == "sim-2"
                assert snapshot["measurement"]["fresh"]
                assert snapshot["capabilities"]["voltage_max"] > 0
                assert Path(snapshot["acquisition"]["evidence_path"]).parent.name == "sim-2"
                assert not manager.get("sim-1").instrument.connected
                assert request(server, "/api/session", {
                    "mode": "nhr", "instrument_id": "sim-1", "dut": "", "context": "",
                })[0] == 409
                assert request(server, "/api/session/close", session_id)[0] == 200

                with running(build_feed(can_feed(), port=0)) as restarted_can:
                    engines["can"] = Engine("can", url(restarted_can))
                    session_id = open_session(server, "combined", "sim-2")
                    sources = source_status(server)
                    assert sources["can"]["snapshot"]["signals"]
                    assert sources["nhr"]["snapshot"]["measurement"]["fresh"]
                    restored = Bench(engines, bench.root, tmp_path)
                    restored.restore()
                    assert restored.session["instrument_id"] == "sim-2"
                    assert restored.session["session_id"] == session_id["session_id"]
                    assert restored.session["engines"]["can"]["build"] == "test"

                sources = source_status(server)
                assert sources["can"]["state"] == "offline"
                assert sources["nhr"]["snapshot"]["measurement"]["fresh"]
    finally:
        nhr.server_close()
        manager.close()


def test_mismatch_and_limited_capability_are_reported(tmp_path):
    with (
        running(build_feed(can_feed(contracts={"live_snapshot": "2.0"}), port=0)) as mismatch,
        running(build_feed(can_feed(capabilities=[]), port=0)) as limited,
    ):
        assert Engine("can", url(mismatch)).inspect()["state"] == "incompatible"
        assert Engine("can", url(limited)).inspect()["state"] == "limited"
        assert Engine("can", url(limited), expected_build="other").inspect()["state"] == "incompatible"


def test_connect_response_timeout_reconciles_from_selected_cycler(tmp_path, monkeypatch):
    nhr, manager = build_server({
        "output_dir": str(tmp_path / "nhr-data"),
        "instruments": [{"id": "sim-1", "backend": "simulator"}],
    }, port=0, announce=False)
    original_request = Engine.request
    connects = []

    def lose_connect_reply(self, path, *, connect=False):
        result = original_request(self, path, connect=connect)
        if connect:
            connects.append(path)
            raise TimeoutError("Connect response was lost")
        return result

    monkeypatch.setattr(Engine, "request", lose_connect_reply)
    try:
        with running(nhr), running(build_feed(can_feed(), port=0)) as can:
            engines = {"nhr": Engine("nhr", url(nhr)), "can": Engine("can", url(can))}
            bench = Bench(engines, tmp_path / "sessions", tmp_path)
            with running(build_bench(bench, 0)) as server:
                session_id = open_session(server, "nhr", "sim-1")
                status, reply = request(server, "/api/session/connect", session_id)
                assert status == 202
                assert reply["state"] == "unconfirmed"
                _, body = request(server, "/api/status")
                assert body["session"]["connection_request"]["state"] == "confirmed"
                assert body["sources"]["nhr"]["snapshot"]["acquisition"]["active"]
                assert connects == ["/api/v1/instruments/sim-1/connect"]
    finally:
        manager.close()


@pytest.mark.parametrize("response", ["nhr", "monitor"])
def test_response_aborted_by_client_closes_http_connection(response):
    handler = Mock(path="/api/v1/test", close_connection=False)
    handler.wfile.write.side_effect = ConnectionAbortedError("HTTP client disconnected")
    if response == "nhr":
        NHRRequestHandler._send(handler, 200, {})
    else:
        MonitorRequestHandler._send_bytes(handler, 200, b"{}", "application/json")
    assert handler.close_connection is True
    assert handler.wfile.write.call_count == 1


def test_browser_routes_require_same_origin_and_no_arbitrary_commands(tmp_path):
    bench = Bench({}, tmp_path / "sessions", tmp_path)
    with running(build_bench(bench, 0)) as server:
        assert request(server, "/")[0] == 200
        assert request(server, "/assets/app.js")[0] == 200
        assert request(server, "/api/status", headers={"Host": "foreign.example"})[0] == 403
        assert request(server, "/api/launch", {}, headers={"Origin": "http://foreign.example"})[0] == 403
        assert request(server, "/api/service/shutdown", {})[0] == 404
        assert request(server, "/api/launch", {"source": "can", "command": ["other"]})[0] == 400
