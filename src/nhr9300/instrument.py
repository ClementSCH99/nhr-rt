"""Thread-confined, safety-checked public NHR9300 class."""

from __future__ import annotations

import queue
import threading
import time
from concurrent.futures import Future, TimeoutError as FutureTimeoutError
from dataclasses import replace
from typing import Any, Callable, Sequence, TypeVar

from .backends.base import NHRBackend
from .capability_manifest import CapabilityManifest
from .errors import (
    NHRConnectionError,
    NHRInterlockError,
    NHRNotArmedError,
    NHRStateError,
    NHRValidationError,
)
from .validation import finite_number, require_boolean, validate_safety_values, validate_setpoint_values
from .interlocks import InterlockProvider, validate_interlocks
from .types import (
    Capabilities,
    Identity,
    InstrumentStatus,
    Measurement,
    OperatingState,
    SafetyLimits,
    SafetyLimitsReadback,
    Setpoints,
)

T = TypeVar("T")


class NHR9300:
    """Safe facade over an NHR backend.

    Backend access is serialized on a dedicated worker thread. Connecting never
    resets, disables, enables, or otherwise normalizes the observed hardware.
    """

    def __init__(
        self,
        instrument_id: str,
        backend: NHRBackend,
        *,
        interlocks: Sequence[InterlockProvider],
        interlock_max_age_s: float = 2.0,
        measurement_max_age_s: float = 2.0,
        capability_manifest: CapabilityManifest | None = None,
        backend_call_timeout_s: float = 10.0,
    ) -> None:
        self.instrument_id = instrument_id
        self._backend = backend
        self._backend_call_timeout_s = finite_number(backend_call_timeout_s, "backend_call_timeout_s")
        if self._backend_call_timeout_s <= 0:
            raise NHRValidationError("backend_call_timeout_s must be positive")
        self._worker_fault: str | None = None
        self._interlocks = list(interlocks)
        self._interlock_max_age_s = interlock_max_age_s
        self._measurement_max_age_s = measurement_max_age_s
        self._capability_manifest = capability_manifest
        self._requests: queue.Queue[
            tuple[Callable[..., Any] | None, tuple[Any, ...], Future[Any]]
        ] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._connected = False
        self._capabilities: Capabilities | None = None
        self._identity: Identity | None = None
        self._limits: SafetyLimits | None = None
        self._armed_until: float | None = None
        self._last_measurement: Measurement | None = None
        self._last_status: InstrumentStatus | None = None
        self._last_error: str | None = None
        self._may_be_energized = False
        self._status_generation = 0
        self._lock = threading.RLock()

    def __enter__(self) -> NHR9300:
        return self.connect()

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    def _worker(self) -> None:
        while True:
            function, args, future = self._requests.get()
            if function is None:
                future.set_result(None)
                return
            if not future.set_running_or_notify_cancel():
                continue
            try:
                if self._worker_fault is not None and not self._is_stop_operation(function, args):
                    raise NHRConnectionError(self._worker_fault)
                future.set_result(function(*args))
            except BaseException as exc:
                future.set_exception(exc)

    def _start_worker(self) -> None:
        if self._worker_fault is not None:
            raise NHRConnectionError(self._worker_fault)
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(
                target=self._worker,
                name=f"nhr9300-{self.instrument_id}",
                daemon=True,
            )
            self._thread.start()

    def _is_stop_operation(self, function: Callable[..., Any], args: tuple[Any, ...]) -> bool:
        return (function == self._backend.close
                or (function == self._backend.set_state and args == (OperatingState.STANDBY,))
                or (function == self._backend.set_enabled and args == (False,)))

    def _call(self, function: Callable[..., T], *args: Any) -> T:
        stopping = self._is_stop_operation(function, args)
        if self._worker_fault is not None and not stopping:
            raise NHRConnectionError(self._worker_fault)
        if self._thread is None or not self._thread.is_alive():
            raise NHRConnectionError(f"{self.instrument_id} worker is not running")
        future: Future[T] = Future()
        self._requests.put((function, args, future))
        try:
            return future.result(timeout=self._backend_call_timeout_s)
        except FutureTimeoutError as exc:
            if future.done():
                raise
            self._worker_fault = (
                f"{self.instrument_id} backend call exceeded {self._backend_call_timeout_s:g} s; "
                "worker fenced, output state unknown. Use independent stop/watchdog procedure; "
                "restart service only after checking the bench."
            )
            self._last_error = self._worker_fault
            self._may_be_energized = True
            # Never replay a pending active command after a late driver return.
            # Pending stop/close operations remain eligible to drain safely.
            if not stopping:
                future.cancel()
            raise NHRConnectionError(self._worker_fault) from exc

    def _require_connected(self) -> None:
        if not self._connected:
            raise NHRConnectionError(f"{self.instrument_id} is not connected")

    @property
    def connected(self) -> bool:
        """Return service-owned connection state without touching the backend."""
        return self._connected

    def observability_state(self) -> dict[str, Any]:
        """Return cached safety state without performing a backend operation."""
        now = time.monotonic()
        with self._lock:
            limits = self._limits
            measurement_max_age_s = self._measurement_max_age_s
            interlock_max_age_s = self._interlock_max_age_s
            last_error = self._last_error
            providers = tuple(self._interlocks)
        signals = [
            signal for provider in providers for signal in provider.signals()
        ]
        return {
            "measurement_max_age_s": measurement_max_age_s,
            "interlock_max_age_s": interlock_max_age_s,
            "last_error": last_error,
            "safety_limits": limits,
            "interlocks": [
                {
                    "name": signal.name,
                    "safe": signal.safe,
                    "fresh": now - signal.timestamp_monotonic
                    <= (
                        signal.max_age_s
                        if signal.max_age_s is not None
                        else interlock_max_age_s
                    ),
                    "age_s": max(0.0, now - signal.timestamp_monotonic),
                    "max_age_s": (
                        signal.max_age_s
                        if signal.max_age_s is not None
                        else interlock_max_age_s
                    ),
                    "detail": signal.detail,
                    "source_id": signal.source_id,
                    "signal": signal.signal,
                    "value": signal.value,
                    "unit": signal.unit,
                    "reason": signal.reason,
                    "source_sequence": signal.source_sequence,
                    "source_timestamp_utc": signal.source_timestamp_utc,
                    "source_received_at_utc": signal.source_received_at_utc,
                    "source_age_s_at_evaluation": signal.source_age_s_at_evaluation,
                }
                for signal in signals
            ],
        }

    def connect(self) -> NHR9300:
        with self._lock:
            if self._worker_fault is not None:
                raise NHRConnectionError(self._worker_fault)
            if self._connected:
                return self
            self._start_worker()
            self._call(self._backend.connect)
            self._connected = True
            try:
                if self._capability_manifest is None:
                    self._capabilities = self._call(self._backend.read_capabilities)
                else:
                    self._identity = self._call(self._backend.read_identity)
                    resource_name = str(
                        getattr(self._backend, "resource_name", self.instrument_id)
                    )
                    self._capability_manifest.verify_binding(
                        instrument_id=self.instrument_id,
                        resource_name=resource_name,
                        identity=self._identity,
                    )
                    self._capabilities = (
                        self._capability_manifest.effective_capabilities
                    )
                observed = self._call(self._backend.read_status)
                self._last_status = observed
                self._may_be_energized = observed.enabled and observed.state in (
                    OperatingState.CHARGE,
                    OperatingState.DISCHARGE,
                    OperatingState.BATTERY_EMULATION,
                )
            except Exception:
                self.close()
                raise
            return self

    def reset_simulator_initial_state(self, initial_voltage_v: float) -> None:
        """Reset a disconnected simulator before a workflow.

        This deliberately fails for physical backends. Keeping the operation on
        the facade preserves the rule that workflow code never reaches through
        :class:`NHR9300` to a backend implementation.
        """
        with self._lock:
            if self._connected:
                raise NHRStateError("Cannot reset simulator while connected")
            reset = getattr(self._backend, "reset_initial_state", None)
            if reset is None:
                raise NHRStateError("The configured backend is not a simulator")
            self._start_worker()
            self._call(reset, float(initial_voltage_v))

    def close(self) -> None:
        with self._lock:
            self._armed_until = None
            if self._thread is None:
                return
            if not self._thread.is_alive():
                self._thread = None
                return
            close_error: BaseException | None = None
            if self._connected:
                try:
                    self._call(self._backend.close)
                except BaseException as exc:
                    close_error = exc
                finally:
                    self._connected = False
            future: Future[None] = Future()
            self._requests.put((None, (), future))
            try:
                future.result(timeout=self._backend_call_timeout_s)
            except FutureTimeoutError as exc:
                self._may_be_energized = True
                raise NHRConnectionError("Backend worker did not close; output remains unverified") from exc
            self._thread.join(timeout=self._backend_call_timeout_s)
            if self._thread.is_alive():
                raise NHRConnectionError("Backend worker did not exit")
            self._thread = None
            if close_error is not None:
                raise close_error

    def read_identity(self) -> Identity:
        self._require_connected()
        if self._capability_manifest is None:
            return self._call(self._backend.read_identity)
        if self._identity is None:
            self._identity = self._call(self._backend.read_identity)
        return self._identity

    def read_capabilities(self) -> Capabilities:
        self._require_connected()
        if self._capabilities is None:
            self._capabilities = self._call(self._backend.read_capabilities)
        return self._capabilities

    def cached_capabilities(self) -> Capabilities | None:
        """Return the effective capabilities from the current connection."""
        return self._capabilities if self._connected else None

    def read_status(self) -> InstrumentStatus:
        self._require_connected()
        raw = self._call(self._backend.read_status)
        validate_setpoint_values(raw.setpoints)
        self._last_status = raw
        return InstrumentStatus(
            instrument_id=raw.instrument_id,
            connected=raw.connected,
            remote=raw.remote,
            enabled=raw.enabled,
            state=raw.state,
            setpoints=raw.setpoints,
            armed_until_monotonic=self._armed_until,
            last_error=self._last_error,
        )

    @property
    def status_generation(self) -> int:
        with self._lock:
            return self._status_generation

    def _invalidate_status(self) -> None:
        with self._lock:
            self._status_generation += 1

    def cached_status(self) -> InstrumentStatus | None:
        """Return the last observed status without touching the backend."""
        with self._lock:
            raw = self._last_status
            if raw is None:
                return None
            return InstrumentStatus(
                instrument_id=raw.instrument_id,
                connected=self._connected and raw.connected,
                remote=raw.remote,
                enabled=raw.enabled,
                state=raw.state,
                setpoints=raw.setpoints,
                armed_until_monotonic=self._armed_until,
                last_error=self._last_error,
            )

    def read_measurement(self) -> Measurement:
        self._require_connected()
        measurement = self._call(self._backend.read_measurement)
        for name in ("monotonic_s", "voltage_v", "current_a", "power_w", "capacity_charge_ah",
                     "capacity_discharge_ah", "energy_charge_kwh", "energy_discharge_kwh", "temperature_c"):
            value = getattr(measurement, name)
            if value is not None:
                finite_number(value, name)
        self._last_measurement = measurement
        return measurement

    def _validate_limits(self, limits: SafetyLimits) -> None:
        validate_safety_values(limits)
        if not limits.approved or not limits.profile_name.strip():
            raise NHRValidationError(
                "Safety limits require approved=True and a non-empty profile_name"
            )
        caps = self.read_capabilities()
        values = (
            limits.charge_current,
            limits.charge_voltage_max,
            limits.charge_power,
            limits.discharge_current,
            limits.discharge_voltage_min,
            limits.discharge_power,
        )
        if any(value < 0 for value in values):
            raise NHRValidationError("Safety limits cannot be negative")
        if not caps.voltage_min <= limits.discharge_voltage_min <= caps.voltage_max:
            raise NHRValidationError("Discharge voltage limit is outside capabilities")
        if not caps.voltage_min <= limits.charge_voltage_max <= caps.voltage_max:
            raise NHRValidationError("Charge voltage limit is outside capabilities")
        if limits.charge_current > caps.charge_current_max:
            raise NHRValidationError("Charge current limit exceeds capability")
        if limits.discharge_current > caps.discharge_current_max:
            raise NHRValidationError("Discharge current limit exceeds capability")
        if limits.charge_power > caps.charge_power_max:
            raise NHRValidationError("Charge power limit exceeds capability")
        if limits.discharge_power > caps.discharge_power_max:
            raise NHRValidationError("Discharge power limit exceeds capability")

    def configure_safety_limits(self, limits: SafetyLimits) -> None:
        self._require_connected()
        self._validate_limits(limits)
        self._call(self._backend.configure_safety_limits, limits)
        self._limits = limits
        self._armed_until = None

    def read_safety_limits(self) -> SafetyLimitsReadback:
        self._require_connected()
        return self._call(self._backend.read_safety_limits)

    def _validate_setpoints(self, setpoints: Setpoints) -> None:
        validate_setpoint_values(setpoints)
        if not isinstance(setpoints.state, OperatingState):
            raise NHRValidationError("Setpoint state must be an OperatingState")
        if self._limits is None:
            raise NHRValidationError("Configure approved safety limits first")
        if setpoints.control_mode not in {"current", "power"}:
            raise NHRValidationError("control_mode must be current or power")
        limits = self._limits
        if setpoints.current < 0 or setpoints.power < 0 or setpoints.voltage < 0:
            raise NHRValidationError("Setpoint magnitudes cannot be negative")
        if setpoints.state == OperatingState.CHARGE:
            if setpoints.current_enabled and setpoints.current > limits.charge_current:
                raise NHRValidationError("Charge current exceeds approved limit")
            if setpoints.power_enabled and setpoints.power > limits.charge_power:
                raise NHRValidationError("Charge power exceeds approved limit")
            if setpoints.voltage_enabled and setpoints.voltage > limits.charge_voltage_max:
                raise NHRValidationError("Charge voltage exceeds approved limit")
        elif setpoints.state == OperatingState.DISCHARGE:
            if setpoints.current_enabled and setpoints.current > limits.discharge_current:
                raise NHRValidationError("Discharge current exceeds approved limit")
            if setpoints.power_enabled and setpoints.power > limits.discharge_power:
                raise NHRValidationError("Discharge power exceeds approved limit")
            if (
                setpoints.voltage_enabled
                and setpoints.voltage < limits.discharge_voltage_min
            ):
                raise NHRValidationError("Discharge voltage is below approved limit")

    def configure_setpoints(self, setpoints: Setpoints) -> None:
        self._require_connected()
        self._validate_setpoints(setpoints)
        active_state = setpoints.state in (
            OperatingState.CHARGE,
            OperatingState.DISCHARGE,
            OperatingState.BATTERY_EMULATION,
        )
        if active_state:
            self._require_arm()
            self._require_fresh_measurement()
        if active_state:
            self._may_be_energized = True
        self._invalidate_status()
        self._call(self._backend.configure_setpoints, setpoints)
        status = self.read_status()
        self._may_be_energized = status.enabled and active_state

    def arm(self, duration_s: float = 30.0) -> float:
        self._require_connected()
        if self._limits is None:
            raise NHRStateError("Approved safety limits must be configured before arming")
        finite_number(duration_s, "arm duration_s")
        if not 1.0 <= duration_s <= 300.0:
            raise NHRValidationError("Arm duration must be between 1 and 300 seconds")
        status = self.read_status()
        if status.state not in (OperatingState.OFF, OperatingState.STANDBY):
            raise NHRStateError(f"Cannot arm from {status.state.name}")
        if status.enabled:
            raise NHRStateError(
                "Cannot arm while the module is enabled; explicitly disable it first"
            )
        validate_interlocks(self._interlocks, self._interlock_max_age_s)
        self._armed_until = time.monotonic() + duration_s
        return self._armed_until

    def renew_arm(self, duration_s: float = 30.0) -> float:
        """Extend an active software arm lease after fresh safety checks.

        This does not write to the backend. It exists for bounded long profiles
        whose control loop is still healthy and continuously observed.
        """
        self._require_connected()
        self._require_arm()
        self._require_fresh_measurement()
        finite_number(duration_s, "arm duration_s")
        if not 1.0 <= duration_s <= 300.0:
            raise NHRValidationError("Arm duration must be between 1 and 300 seconds")
        self._armed_until = time.monotonic() + duration_s
        return self._armed_until

    def _require_arm(self) -> None:
        if self._armed_until is None or time.monotonic() >= self._armed_until:
            self._armed_until = None
            raise NHRNotArmedError("No valid arm lease")
        validate_interlocks(self._interlocks, self._interlock_max_age_s)

    def check_interlocks(self) -> None:
        """Raise when any configured interlock is unsafe or stale."""
        self._require_connected()
        validate_interlocks(self._interlocks, self._interlock_max_age_s)

    @property
    def may_be_energized(self) -> bool:
        return self._may_be_energized

    def check_runtime_safety(self) -> None:
        """Validate the arm lease and interlocks only while energy may flow."""
        if self._may_be_energized:
            self._require_arm()

    def enable(self) -> None:
        self._require_connected()
        self._require_arm()
        self._require_fresh_measurement()
        self._may_be_energized = True
        self._invalidate_status()
        self._call(self._backend.set_enabled, True)
        status = self.read_status()
        self._may_be_energized = status.state in (
            OperatingState.CHARGE,
            OperatingState.DISCHARGE,
            OperatingState.BATTERY_EMULATION,
        )

    def _require_fresh_measurement(self) -> None:
        if self._last_measurement is None:
            raise NHRStateError(
                "A fresh measurement is required before an active state"
            )
        if time.monotonic() - self._last_measurement.monotonic_s > self._measurement_max_age_s:
            raise NHRStateError("The latest measurement is stale")

    def standby(self) -> None:
        self._require_connected()
        self._invalidate_status()
        self._call(self._backend.set_state, OperatingState.STANDBY)
        if self._last_status is not None:
            self._last_status = replace(
                self._last_status, state=OperatingState.STANDBY
            )
        self._may_be_energized = False

    def disable(self) -> None:
        self._require_connected()
        self._invalidate_status()
        try:
            self._call(self._backend.set_state, OperatingState.STANDBY)
        finally:
            self._call(self._backend.set_enabled, False)
            if self._last_status is not None:
                self._last_status = replace(
                    self._last_status,
                    enabled=False,
                    state=OperatingState.STANDBY,
                )
            self._armed_until = None
            self._may_be_energized = False

    def emergency_stop(self, reason: str = "emergency stop requested") -> None:
        self._invalidate_status()
        self._last_error = reason
        self._armed_until = None
        # Stop writes can fail after partial effects: retain uncertainty.
        self._may_be_energized = True
        failures: list[Exception] = []
        for operation, argument in (
            (self._backend.set_state, OperatingState.STANDBY),
            (self._backend.set_enabled, False),
        ):
            try:
                self._call(operation, argument)
            except Exception as exc:
                failures.append(exc)
        if not failures:
            self._may_be_energized = False
        if self._last_status is not None and not failures:
            self._last_status = replace(
                self._last_status,
                enabled=False,
                state=OperatingState.STANDBY,
            )
        if failures:
            raise NHRStateError(
                f"Emergency stop incomplete: {'; '.join(map(str, failures))}"
            ) from failures[-1]

    def set_watchdog(self, enabled: bool) -> None:
        """Explicit opt-in only; validate watchdog behavior on the bench first."""
        self._require_connected()
        require_boolean(enabled, "watchdog enabled")
        self._call(self._backend.set_watchdog, enabled)

    def read_watchdog(self) -> bool:
        """Read the hardware value instead of trusting the last requested value."""
        self._require_connected()
        return self._call(self._backend.read_watchdog)
