from __future__ import annotations

import threading
import time
import uuid
from unittest.mock import Mock

import pytest

from nhr9300.dynamic_control import SoPController, SoPConfiguration, SoPTerminalRest
from nhr9300.errors import NHREvidencePersistenceError, NHRStateError
from nhr9300.service import InstrumentManager, build_server
from nhr9300.client import NHRServiceClient, NHRAPIError
from nhr9300.types import OperatingState, Setpoints
from test_workflow_service import _config, _profile
from test_instrument import make_instrument, approved_limits


@pytest.fixture
def audit_runtime(tmp_path):
    config = _config(tmp_path, _profile(tmp_path / 'workflow.json'))
    manager = InstrumentManager(config)
    controller = manager.get('sim-remote').workflow_controller
    yield manager, controller, config
    manager.close()


def reserve_fake(controller):
    run_id = str(uuid.uuid4())
    controller._runs[run_id] = {'run_id': run_id, 'state': 'running',
        'stop_requested': False, 'final_safe_state': {'verified': False}}
    controller._stops[run_id] = threading.Event()
    return run_id


def test_stop_persistence_failure_still_schedules_fallback(audit_runtime, monkeypatch):
    _, controller, _ = audit_runtime
    run_id = reserve_fake(controller)
    scheduled = threading.Event()
    controller.controlled_stop_timeout_s = 0.1
    with monkeypatch.context() as patch:
        patch.setattr(controller, '_enforce_stop_timeout', lambda *args: scheduled.set())
        patch.setattr(controller, '_persist', Mock(side_effect=NHREvidencePersistenceError('disk')))
        with pytest.raises(NHREvidencePersistenceError):
            controller.stop(run_id)
        assert scheduled.wait(1)
        assert controller._stops[run_id].is_set()
    controller._stop_monitors[run_id].join(1)
    _, first = controller.stop(run_id)
    assert not first


def test_deadline_persistence_failure_cannot_suppress_emergency(audit_runtime, monkeypatch):
    manager, controller, _ = audit_runtime
    run_id = reserve_fake(controller)
    controller._threads[run_id] = Mock(is_alive=Mock(return_value=True))
    emergency = Mock()
    with monkeypatch.context() as patch:
        patch.setattr(controller, '_persist', Mock(side_effect=NHREvidencePersistenceError('disk')))
        patch.setattr(manager.get('sim-remote').instrument, 'emergency_stop', emergency)
        controller._enforce_stop_timeout(run_id, 0.1)
    emergency.assert_called_once()
    assert 'persistence failed' in controller._runs[run_id]['error']


def test_initial_persistence_failure_releases_reservation_for_retry(audit_runtime, monkeypatch):
    _, controller, config = audit_runtime
    request = dict(request_id=str(uuid.uuid4()), workflow_id='approved-rest-v1',
        bundle_digest=config['workflow_registry'][0]['expected_bundle_digest'], operator_acknowledgement='')
    with monkeypatch.context() as patch:
        patch.setattr(controller, '_persist', Mock(side_effect=NHREvidencePersistenceError('disk')))
        with pytest.raises(NHREvidencePersistenceError):
            controller.start(**request)
    assert not controller.active
    assert request['request_id'] not in controller._request_ids
    result, created = controller.start(**request)
    assert created
    controller._threads[result['run_id']].join(5)
    assert controller.get(result['run_id'])['state'] == 'passed'


def test_failed_active_readback_retains_possible_energization(monkeypatch):
    instrument, backend = make_instrument()
    with instrument:
        instrument.configure_safety_limits(approved_limits())
        instrument.arm()
        instrument.read_measurement()
        with monkeypatch.context() as patch:
            patch.setattr(backend, 'read_status', Mock(side_effect=RuntimeError('readback')))
            with pytest.raises(RuntimeError):
                instrument.configure_setpoints(Setpoints(state=OperatingState.CHARGE, current=2, voltage=400,
                    power=500, current_enabled=True, voltage_enabled=True, power_enabled=True))
        assert backend.enabled
        assert instrument.may_be_energized
        instrument.emergency_stop()
        assert not instrument.may_be_energized


def test_failed_emergency_retains_uncertainty_and_requires_supervision(monkeypatch):
    instrument, backend = make_instrument()
    with instrument:
        backend.enabled = True
        with monkeypatch.context() as patch:
            patch.setattr(backend, 'set_state', Mock(side_effect=RuntimeError('driver')))
            patch.setattr(backend, 'set_enabled', Mock(side_effect=RuntimeError('driver')))
            with pytest.raises(NHRStateError):
                instrument.emergency_stop()
        assert backend.enabled
        assert instrument.may_be_energized
        with pytest.raises(Exception, match='arm'):
            instrument.check_runtime_safety()
        instrument.emergency_stop()


def test_sop_delayed_disable_requests_independent_fallback():
    entered = threading.Event()
    release = threading.Event()
    emergency = threading.Event()
    instrument = Mock()
    def disable():
        entered.set()
        assert release.wait(2)
    instrument.disable.side_effect = disable
    instrument.emergency_stop.side_effect = lambda *args: emergency.set()
    control = SoPController(SoPConfiguration('bms', 'c', 'd', 2, 10, 10, 2), Mock(),
        instrument, approved_limits(), 500, stop_timeout_s=0.05)
    control._base = Setpoints(state=OperatingState.CHARGE)
    def terminal():
        with pytest.raises(SoPTerminalRest):
            control._terminal('sop_zero_or_negative', {})
    worker = threading.Thread(target=terminal)
    worker.start()
    try:
        assert entered.wait(1)
        assert emergency.wait(1)
        assert worker.is_alive()
    finally:
        release.set()
        worker.join(2)
    assert not worker.is_alive()


def test_shutdown_rejects_http_start_and_reconnect(tmp_path):
    config = _config(tmp_path, _profile(tmp_path / 'workflow.json'))
    server, manager = build_server(config, port=0, announce=False)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = NHRServiceClient('http://%s:%s' % server.server_address)
    try:
        manager.close()
        with pytest.raises(NHRAPIError, match='shutting down'):
            client.start_workflow('sim-remote', request_id=str(uuid.uuid4()), workflow_id='approved-rest-v1',
                bundle_digest=config['workflow_registry'][0]['expected_bundle_digest'])
        with pytest.raises(NHRStateError, match='shutting down'):
            manager.get('sim-remote').ensure_running()
        assert not manager.get('sim-remote').instrument.connected
    finally:
        server.shutdown()
        thread.join(2)
        server.server_close()
