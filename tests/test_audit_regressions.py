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


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), True, 10**400])
def test_nonfinite_and_boolean_setpoint_rejected_before_backend_write(bad):
    from nhr9300.errors import NHRValidationError
    instrument, backend = make_instrument()
    with instrument:
        instrument.configure_safety_limits(approved_limits())
        instrument.arm()
        instrument.read_measurement()
        with pytest.raises(NHRValidationError):
            instrument.configure_setpoints(Setpoints(state=OperatingState.CHARGE, current=bad))
        assert not backend.enabled


@pytest.mark.parametrize('bad', ['false', 1, None])
def test_explicit_safety_approval_rejects_non_boolean(bad):
    from nhr9300.errors import NHRValidationError
    instrument, _ = make_instrument()
    with instrument:
        with pytest.raises(NHRValidationError):
            instrument.configure_safety_limits(approved_limits(approved=bad))


def test_first_csv_value_must_be_finite():
    from nhr9300.sequences import ProfilePoint, validate_profile_points
    from nhr9300.errors import NHRValidationError
    with pytest.raises(NHRValidationError):
        validate_profile_points([ProfilePoint(0, float('nan')), ProfilePoint(1, 0)])


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), True])
def test_controlled_stop_timeout_requires_finite_non_boolean(tmp_path, bad):
    from nhr9300.errors import NHRValidationError
    config = _config(tmp_path, _profile(tmp_path / 'workflow.json'))
    config['instruments'][0]['controlled_stop_policy'] = {'approved': True, 'profile_name': 'test', 'timeout_s': bad}
    with pytest.raises(NHRValidationError):
        InstrumentManager(config)


@pytest.mark.parametrize('bad', ['false', 1])
def test_profile_boolean_gates_are_strict(tmp_path, bad):
    import json
    from nhr9300.profiles import load_workflow_profile, validate_workflow_profile
    from nhr9300.errors import NHRValidationError
    path = _profile(tmp_path / 'workflow.json')
    original = json.loads(path.read_text())
    for section in ('watchdog_enabled', 'safety_limits', 'workflow_limits'):
        data = json.loads(json.dumps(original))
        if section == 'watchdog_enabled':
            data[section] = bad
        else:
            data[section]['approved'] = bad
        path.write_text(json.dumps(data))
        with pytest.raises(NHRValidationError):
            validate_workflow_profile(load_workflow_profile(path), hardware=False)


def test_source_latches_each_unsafe_submission_before_safe_replacement():
    from datetime import datetime, timezone
    from nhr9300.external_interlocks import ExternalInterlockManager, ExternalInterlockRule
    source = ExternalInterlockManager()
    def send(seq, value, health='ok'):
        source.submit('bms', {'sequence': seq, 'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'health': health, 'signals': {'v': value}})
    send(0, 90)
    source.activate([ExternalInterlockRule('voltage', 'bms', 'v', 'maximum', 'V', 'both', 2, maximum=100)],
        phase='runtime', latch_runtime=True)
    send(1, 110)
    send(2, 90)
    signal = source.signals()[0]
    assert not signal.safe
    assert signal.value == 110
    assert signal.source_sequence == 1


def test_overflow_rejection_is_latched_before_healthy_replacement():
    from datetime import datetime, timezone
    from nhr9300.external_interlocks import ExternalInterlockManager, ExternalInterlockRule
    from nhr9300.errors import NHRValidationError
    source = ExternalInterlockManager()
    def send(seq, value):
        source.submit('bms', {'sequence': seq, 'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'health': 'ok', 'signals': {'v': value}})
    send(0, 90)
    source.activate([ExternalInterlockRule('voltage', 'bms', 'v', 'maximum', 'V', 'both', 2, maximum=100)],
        phase='runtime', latch_runtime=True)
    with pytest.raises(NHRValidationError):
        send(1, 10**400)
    send(2, 90)
    assert source.signals()[0].reason.startswith('source_rejected')


def test_bundle_validation_uses_captured_profile_bytes(tmp_path, monkeypatch):
    import json
    import nhr9300.workflow_registry as registry
    path = _profile(tmp_path / 'workflow.json')
    original_bytes = path.read_bytes()
    original_loader = registry.load_workflow_profile
    def edit_during_parse(source, **kwargs):
        changed = json.loads(original_bytes)
        changed['workflow_limits']['max_power_w'] = 499
        path.write_text(json.dumps(changed))
        return original_loader(source, **kwargs)
    monkeypatch.setattr(registry, 'load_workflow_profile', edit_during_parse)
    bundle = registry.WorkflowBundle.load(path, hardware=False)
    assert bundle.configuration.workflow_limits.max_power_w == 500
    assert bundle.files['workflow.json'] == original_bytes
    path.write_bytes(original_bytes)
    bundle.verify_unchanged()


def test_csv_loader_accepts_frozen_content_without_live_file(tmp_path):
    from nhr9300.sequences import load_profile_csv
    points = load_profile_csv(tmp_path / 'missing.csv', 'current', content=b'time_s,current_a\n0,2\n1,0\n')
    assert points[0].value == 2


@pytest.mark.parametrize('headers', [
    {'Origin': 'https://audit.invalid', 'Content-Type': 'application/json'},
    {'Host': 'audit.invalid', 'Content-Type': 'application/json'},
    {'Content-Type': 'text/plain'},
])
def test_control_http_rejects_foreign_origin_host_and_simple_media_type(tmp_path, headers):
    import json
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError
    config = _config(tmp_path, _profile(tmp_path / 'workflow.json'))
    server, manager = build_server(config, port=0, announce=False)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        payload = dict(request_id=str(uuid.uuid4()), workflow_id='approved-rest-v1',
            bundle_digest=config['workflow_registry'][0]['expected_bundle_digest'])
        request = Request('http://%s:%s/api/v1/instruments/sim-remote/workflow-runs' % server.server_address,
            data=json.dumps(payload).encode(), headers=headers, method='POST')
        with pytest.raises(HTTPError) as error:
            urlopen(request, timeout=2)
        assert error.value.code in (400, 403)
        error.value.close()
        assert not manager.get('sim-remote').workflow_controller.active
    finally:
        server.shutdown()
        thread.join(2)
        manager.close()
        server.server_close()


def test_ipv6_listener_is_explicitly_unsupported():
    from nhr9300.errors import NHRValidationError
    from nhr9300.monitor import build_monitor
    with pytest.raises(NHRValidationError, match='IPv4'):
        build_server({}, host='::1', announce=False)
    with pytest.raises(ValueError, match='IPv4'):
        build_monitor(lambda: {}, 'sim', host='::1')


def test_renewal_refuses_stalled_acquisition_despite_fresh_control_measurement():
    from dataclasses import replace
    from types import SimpleNamespace
    from test_arm_lease import _active_runtime, _close
    instrument, _, _, collector, _, supervisor, measurement = _active_runtime()
    try:
        collector.latest = SimpleNamespace(measurement=replace(measurement, monotonic_s=time.monotonic() - 100))
        collector.last_progress_monotonic = time.monotonic() - 100
        with pytest.raises(NHRStateError, match='not progressing'):
            supervisor._require_safe_renewal(measurement, instrument.read_status().setpoints)
    finally:
        _close(instrument)


def test_csv_command_transition_invalidates_status_cache():
    from nhr9300.acquisition import AcquisitionCollector, AcquisitionSample
    from dataclasses import replace
    instrument, _ = make_instrument()
    with instrument:
        instrument.configure_safety_limits(approved_limits())
        instrument.arm()
        instrument.read_measurement()
        settings = Setpoints(state=OperatingState.CHARGE, current=2, voltage=400, power=500,
            current_enabled=True, voltage_enabled=True, power_enabled=True)
        instrument.configure_setpoints(settings)
        collector = AcquisitionCollector(instrument)
        assert collector._row(AcquisitionSample(instrument.read_measurement()))['state'] == 'charge'
        instrument.configure_setpoints(replace(settings, state=OperatingState.DISCHARGE, current=3, voltage=300))
        row = collector._row(AcquisitionSample(instrument.read_measurement()))
        assert row['state'] == 'discharge'
        assert row['setpoint_current_a'] == 3
        instrument.emergency_stop()


def test_online_statistics_preserve_count_rate_mean_and_max_without_history():
    from nhr9300.acquisition import AcquisitionCollector
    collector = AcquisitionCollector(Mock())
    for stamp in (1.0, 1.2, 1.5, 1.7):
        collector._record_sample_time(stamp)
    stats = collector.statistics()
    assert stats.sample_count == 4
    assert stats.effective_rate_hz == pytest.approx(3 / .7)
    assert stats.mean_interval_s == pytest.approx(.7 / 3)
    assert stats.max_interval_s == pytest.approx(.3)
    for index in range(10000):
        collector._record_sample_time(2 + index * .2)
    assert collector.statistics().sample_count == 10004
    assert not hasattr(collector, '_sample_times')


def test_csv_stream_snapshot_excludes_later_appends_and_does_not_materialize(tmp_path):
    import csv
    from nhr9300.acquisition import AcquisitionCollector
    collector = AcquisitionCollector(Mock(), csv_path=tmp_path / 'global.csv')
    path = collector.csv_path
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['routine_id', 'value'])
        writer.writerow(['first', 1])
    with collector.csv_snapshot_rows() as (fields, rows):
        assert fields == ['routine_id', 'value']
        assert not isinstance(rows, list)
        with path.open('a', newline='', encoding='utf-8') as handle:
            csv.writer(handle).writerow(['later', 2])
        assert list(rows) == [{'routine_id': 'first', 'value': '1'}]


def test_sequence_csv_extraction_streams_large_generator_with_bounded_memory(tmp_path):
    import tracemalloc
    from nhr9300.sequences import _split_global_csv, SequenceStage
    from nhr9300.routines import rest_period
    from nhr9300.types import RoutineResult
    stage = SequenceStage('rest', rest_period(name='rest', duration_s=.1))
    result = RoutineResult('rest')
    result.routine_id = 'audit'
    rows = ({'routine_id': 'audit', 'value': str(index)} for index in range(30000))
    tracemalloc.start()
    try:
        _, counts = _split_global_csv(str(tmp_path / 'global.csv'), [stage], [result],
            snapshot=(['routine_id', 'value'], rows), evidence_dir=tmp_path / 'evidence')
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert counts == [30000]
    assert peak < 1024 * 1024


def test_required_empty_provider_and_nonfinite_time_fail_closed():
    from nhr9300.interlocks import validate_interlocks, CallbackInterlockProvider, StaticInterlockProvider, CompositeInterlockProvider
    from nhr9300.external_interlocks import ExternalInterlockManager
    from nhr9300.types import InterlockSignal
    from nhr9300.errors import NHRInterlockError
    safe = StaticInterlockProvider()
    with pytest.raises(NHRInterlockError):
        validate_interlocks([CompositeInterlockProvider([safe, CallbackInterlockProvider(lambda: [])])], 2)
    with pytest.raises(NHRInterlockError):
        validate_interlocks([safe, CallbackInterlockProvider(lambda: [InterlockSignal('bms', True, float('nan'))])], 2)
    assert validate_interlocks([safe, ExternalInterlockManager()], 2)


def test_silent_sse_peer_cannot_keep_closed_observer_alive():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from nhr9300.client import ManagedEventObserver
    connected = threading.Event()
    release = threading.Event()
    class Silent(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            self.wfile.flush()
            connected.set()
            release.wait(3)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Silent)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    observer = ManagedEventObserver(NHRServiceClient('http://%s:%s' % server.server_address), 'audit').start()
    try:
        assert connected.wait(1)
        observer.close(timeout_s=2)
        assert not observer._thread.is_alive()
    finally:
        release.set()
        observer.close()
        server.shutdown()
        thread.join(2)
        server.server_close()


def test_backend_timeout_fences_late_active_commands_and_keeps_stop_available():
    from nhr9300 import NHR9300, SimulatedBackend, StaticInterlockProvider
    from nhr9300.errors import NHRConnectionError
    from dataclasses import replace
    backend = SimulatedBackend('bounded')
    instrument = NHR9300('bounded', backend, interlocks=[StaticInterlockProvider()], backend_call_timeout_s=.1)
    instrument.connect()
    instrument.configure_safety_limits(approved_limits())
    instrument.arm()
    instrument.read_measurement()
    settings = Setpoints(state=OperatingState.CHARGE, current=1, voltage=400, power=500,
        current_enabled=True, voltage_enabled=True, power_enabled=True)
    instrument.configure_setpoints(settings)
    entered = threading.Event()
    release = threading.Event()
    errors = []
    def blocked():
        entered.set()
        release.wait(3)
    def call(fn):
        try:
            fn()
        except Exception as exc:
            errors.append(exc)
    first = threading.Thread(target=call, args=(lambda: instrument._call(blocked),))
    second = threading.Thread(target=call, args=(lambda: instrument.configure_setpoints(replace(settings, current=2)),))
    first.start()
    try:
        assert entered.wait(1)
        second.start()
        first.join(1)
        second.join(1)
        assert not first.is_alive() and not second.is_alive()
        assert len(errors) == 2 and all(isinstance(exc, NHRConnectionError) for exc in errors)
        assert instrument.may_be_energized
        with pytest.raises(NHRConnectionError, match='fenced'):
            instrument.connect()
        release.set()
        instrument.emergency_stop()
        assert backend.setpoints.current == 1
        assert not backend.enabled
    finally:
        release.set()
        first.join(2)
        if second.ident is not None:
            second.join(2)
        instrument.close()


def test_close_of_stalled_worker_returns_error_instead_of_hanging():
    from nhr9300 import NHR9300, SimulatedBackend, StaticInterlockProvider
    from nhr9300.errors import NHRConnectionError
    backend = SimulatedBackend('bounded-close')
    instrument = NHR9300('bounded-close', backend, interlocks=[StaticInterlockProvider()], backend_call_timeout_s=.05)
    instrument.connect()
    entered = threading.Event()
    release = threading.Event()
    def blocking():
        entered.set()
        release.wait(3)
    def caller():
        with pytest.raises(NHRConnectionError):
            instrument._call(blocking)
    thread = threading.Thread(target=caller)
    thread.start()
    try:
        assert entered.wait(1)
        thread.join(1)
        start = time.monotonic()
        with pytest.raises(NHRConnectionError, match='unverified'):
            instrument.close()
        assert time.monotonic() - start < 1
        assert instrument.may_be_energized
    finally:
        release.set()
        thread.join(2)
        instrument._thread.join(2)
        instrument.close()
    assert not backend.connected


def test_execution_evidence_failure_releases_accepted_run(audit_runtime, monkeypatch):
    _, controller, config = audit_runtime
    original = controller._persist
    calls = 0
    def fail_after_acceptance(run_id):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise NHREvidencePersistenceError('disk after acceptance')
        original(run_id)
    with monkeypatch.context() as patch:
        patch.setattr(controller, '_persist', fail_after_acceptance)
        result, created = controller.start(request_id=str(uuid.uuid4()), workflow_id='approved-rest-v1',
            bundle_digest=config['workflow_registry'][0]['expected_bundle_digest'], operator_acknowledgement='')
        assert created
        controller._threads[result['run_id']].join(2)
        assert not controller.active
        state = controller.get(result['run_id'])
        assert state['state'] == 'failed'
        assert 'terminal persistence failed' in state['error']
        assert controller._recovery_required


def test_arm_deadline_stop_precedes_evidence_callback_failure():
    from test_arm_lease import _active_runtime, _close
    instrument, _, _, _, _, supervisor, _ = _active_runtime()
    stopped = threading.Event()
    try:
        supervisor.deadline_callback = lambda reason: stopped.set()
        supervisor.event_callback = Mock(side_effect=NHREvidencePersistenceError('disk'))
        supervisor.clock = lambda: time.monotonic() + 2000
        with supervisor._condition:
            supervisor._condition.notify_all()
        assert stopped.wait(1)
    finally:
        supervisor.event_callback = None
        supervisor.close('test cleanup')
        _close(instrument)


@pytest.mark.parametrize("unsafe_first", [False, True])
def test_snapshot_ack_and_latching_do_not_wait_for_facade_lock(tmp_path, unsafe_first):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone
    from nhr9300.external_interlocks import ExternalInterlockRule

    config = _config(tmp_path, _profile(tmp_path / 'workflow.json'))
    server, manager = build_server(config, port=0, announce=False)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    managed = manager.get('sim-remote')
    managed.external_interlocks.activate([
        ExternalInterlockRule('gate', 'test-gate', 'Permissive', 'equals', 'bool',
                              'both', 10, expected=True)
    ], phase='runtime', latch_runtime=True)
    events = managed.event_broker.subscribe()
    client = NHRServiceClient('http://%s:%s' % server.server_address)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            # Same facade lock held by connect/close during physical preflight.
            # HTTP receipt and atomic rule evaluation must complete while held.
            with managed.instrument._lock:
                def publish():
                    first = client.submit_external_snapshot('sim-remote', 'test-gate',
                        sequence=1, timestamp_utc=datetime.now(timezone.utc).isoformat(),
                        health='ok', signals={'Permissive': not unsafe_first}, timeout_s=1)
                    second = client.submit_external_snapshot('sim-remote', 'test-gate',
                        sequence=2, timestamp_utc=datetime.now(timezone.utc).isoformat(),
                        health='ok', signals={'Permissive': True}, timeout_s=1)
                    return first, second
                first, second = executor.submit(publish).result(timeout=3)
                assert (first['sequence'], second['sequence']) == (1, 2)
                signal = managed.external_interlocks.signals()[0]
                assert signal.safe is not unsafe_first
                if unsafe_first:
                    assert signal.value is False
                    assert signal.source_sequence == 1
            # Notification retains the ordinary event payload after lock release.
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                event = events.get(timeout=max(0.01, deadline - time.monotonic()))
                if event.event == 'interlock':
                    assert event.data['instrument_id'] == 'sim-remote'
                    assert event.data['results'][1]['safe'] is not unsafe_first
                    break
            else:
                pytest.fail('Deferred interlock notification not delivered')
    finally:
        managed.event_broker.unsubscribe(events)
        server.shutdown()
        thread.join(2)
        manager.close()
        server.server_close()
