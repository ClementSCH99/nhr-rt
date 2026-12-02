"""Continuous 1-10 Hz acquisition, in-memory publication and CSV logging."""

from __future__ import annotations

import csv
import queue
from contextlib import contextmanager
import threading
import time

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .errors import NHRValidationError
from .instrument import NHR9300
from .sinks import CsvMeasurementSink, MeasurementSink
from .types import InstrumentStatus, Measurement


@dataclass(frozen=True, slots=True)
class AcquisitionSample:
    measurement: Measurement
    routine_id: str = ""
    step: str = ""
    interlocks: str = "ok"
    error: str = ""


@dataclass(frozen=True, slots=True)
class AcquisitionStatistics:
    """Observed timing quality for a completed or running acquisition."""

    requested_rate_hz: float
    sample_count: int
    elapsed_s: float
    effective_rate_hz: float
    mean_interval_s: float | None
    max_interval_s: float | None
    overrun_count: int
    error: str | None


@dataclass(frozen=True, slots=True)
class AcquisitionState:
    requested_rate_hz: float
    active: bool
    sample_count: int
    first_sample_at: datetime | None
    observed_rate_hz: float
    csv_path: str | None
    last_error: str | None


class AcquisitionCollector:
    CSV_FIELDS = [
        "timestamp_utc",
        "monotonic_s",
        "instrument_id",
        "routine_id",
        "step",
        "state",
        "voltage_v",
        "current_a",
        "power_w",
        "capacity_charge_ah",
        "capacity_discharge_ah",
        "energy_charge_kwh",
        "energy_discharge_kwh",
        "temperature_c",
        "setpoint_voltage_v",
        "setpoint_current_a",
        "setpoint_power_w",
        "sop_scaled_w",
        "interlocks",
        "error",
    ]

    def __init__(
        self,
        instrument: NHR9300,
        rate_hz: float = 5.0,
        csv_path: Path | None = None,
        status_refresh_interval_s: float = 1.0,
        sinks: Sequence[MeasurementSink] = (),
    ) -> None:
        if not 1.0 <= rate_hz <= 10.0:
            raise NHRValidationError("Acquisition rate must be between 1 and 10 Hz")
        if status_refresh_interval_s <= 0:
            raise NHRValidationError("Status refresh interval must be positive")

        self.instrument = instrument
        self.rate_hz = rate_hz
        self._csv_template = Path(csv_path) if csv_path else None
        self.csv_path = self._unique_csv_path() if self._csv_template else None
        self._has_started = False
        self.status_refresh_interval_s = status_refresh_interval_s
        self._external_sinks = list(sinks)
        self.latest: AcquisitionSample | None = None
        self._subscribers: list[queue.Queue[AcquisitionSample]] = []
        self._subscribers_lock = threading.Lock()
        self._callbacks: list[Callable[[AcquisitionSample], None]] = []
        self._callbacks_lock = threading.Lock()
        self._error_callbacks: list[Callable[[str], None]] = []
        self._safety_failure_handler: Callable[[Exception], bool] | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._context_lock = threading.Lock()
        self._routine_id = ""
        self._step = ""
        self._started_monotonic: float | None = None
        self._stopped_monotonic: float | None = None
        self._sample_count = 0
        self._first_monotonic: float | None = None
        self._last_monotonic: float | None = None
        self._interval_sum = 0.0
        self._max_interval: float | None = None
        self.last_progress_monotonic: float | None = None
        self._first_sample_at: datetime | None = None
        self._overrun_count = 0
        self._statistics_lock = threading.Lock()
        self._sink_lock = threading.Lock()
        self._session_sink: CsvMeasurementSink | None = None
        self._session_error: str | None = None
        self._sop_limit_reader: Callable[[], Mapping[str, Any] | None] | None = None
        self._cached_status: InstrumentStatus | None = None
        self._cached_status_generation: int | None = None
        self._status_read_monotonic: float | None = None
        self.error: str | None = None

    def _unique_csv_path(self) -> Path:
        assert self._csv_template is not None
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        template = self._csv_template
        candidate = template.with_name(f"{template.stem}_{stamp}{template.suffix}")
        index = 1
        while candidate.exists():
            candidate = template.with_name(
                f"{template.stem}_{stamp}_{index}{template.suffix}"
            )
            index += 1
        return candidate

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_context(self, routine_id: str = "", step: str = "") -> None:
        with self._context_lock:
            self._routine_id = routine_id
            self._step = step
        # A step transition may change state or setpoints; refresh on next row.
        self._cached_status = None

    def subscribe(self, maxsize: int = 100) -> queue.Queue[AcquisitionSample]:
        target: queue.Queue[AcquisitionSample] = queue.Queue(maxsize=maxsize)
        with self._subscribers_lock:
            self._subscribers.append(target)
        return target

    def unsubscribe(self, target: queue.Queue[AcquisitionSample]) -> None:
        with self._subscribers_lock:
            try:
                self._subscribers.remove(target)
            except ValueError:
                pass

    @property
    def subscriber_count(self) -> int:
        with self._subscribers_lock:
            return len(self._subscribers)

    def add_callback(self, callback: Callable[[AcquisitionSample], None]) -> None:
        with self._callbacks_lock:
            self._callbacks.append(callback)

    def remove_callback(self, callback: Callable[[AcquisitionSample], None]) -> None:
        with self._callbacks_lock:
            try:
                self._callbacks.remove(callback)
            except ValueError:
                pass

    def add_error_callback(self, callback: Callable[[str], None]) -> None:
        with self._callbacks_lock:
            self._error_callbacks.append(callback)

    def set_safety_failure_handler(
        self, callback: Callable[[Exception], bool] | None
    ) -> None:
        """Install the service-owned workflow response for runtime safety faults."""
        with self._callbacks_lock:
            self._safety_failure_handler = callback

    def start(self) -> AcquisitionCollector:
        if self.running:
            return self
        if self._csv_template is not None and self._has_started:
            self.csv_path = self._unique_csv_path()
        self._has_started = True
        with self._statistics_lock:
            self._started_monotonic = time.monotonic()
            self._stopped_monotonic = None
            self._sample_count = 0
            self._first_monotonic = None
            self._last_monotonic = None
            self._interval_sum = 0.0
            self._max_interval = None
            self.last_progress_monotonic = None
            self._first_sample_at = None
            self._overrun_count = 0
            self.error = None
            self.latest = None
        self._cached_status = None
        self._status_read_monotonic = None
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name=f"acquisition-{self.instrument.instrument_id}",
            daemon=True,
        )
        self._thread.start()
        return self

    def state(self) -> AcquisitionState:
        stats = self.statistics()
        with self._statistics_lock:
            first_sample = self._first_sample_at
        return AcquisitionState(
            requested_rate_hz=self.rate_hz,
            active=self.running,
            sample_count=stats.sample_count,
            first_sample_at=first_sample,
            observed_rate_hz=stats.effective_rate_hz,
            csv_path=(
                str(self.csv_path.resolve()) if self.csv_path is not None else None
            ),
            last_error=stats.error,
        )

    def stop(self, timeout: float = 3.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
            if self._thread.is_alive():
                raise TimeoutError(
                    f"Acquisition for {self.instrument.instrument_id} did not stop "
                    f"within {timeout:.1f} s"
                )
            self._thread = None

    def _record_sample_time(self, sample_time: float) -> None:
        with self._statistics_lock:
            if self._last_monotonic is not None:
                interval = sample_time - self._last_monotonic
                self._interval_sum += interval
                self._max_interval = max(self._max_interval or 0.0, interval)
            else:
                self._first_monotonic = sample_time
            self._last_monotonic = sample_time
            self._sample_count += 1

    def statistics(self) -> AcquisitionStatistics:
        """Return constant-memory timing evidence without touching the instrument."""
        with self._statistics_lock:
            elapsed = (0.0 if self._started_monotonic is None else
                       max(0.0, (self._stopped_monotonic or time.monotonic()) - self._started_monotonic))
            count = self._sample_count
            span = (0.0 if count < 2 else self._last_monotonic - self._first_monotonic)
            return AcquisitionStatistics(
                requested_rate_hz=self.rate_hz, sample_count=count, elapsed_s=elapsed,
                effective_rate_hz=((count - 1) / span if span else 0.0),
                mean_interval_s=(self._interval_sum / (count - 1) if count > 1 else None),
                max_interval_s=self._max_interval, overrun_count=self._overrun_count, error=self.error,
            )

    def set_sop_limit_reader(
        self, reader: Callable[[], Mapping[str, Any] | None],
    ) -> None:
        """Bind the service-owned limit snapshot before acquisition starts."""
        self._sop_limit_reader = reader

    def start_session_recording(self, path: Path) -> None:
        """Open a run-owned CSV, independent of collector restarts/observers."""
        with self._sink_lock:
            if self._session_sink is not None:
                raise NHRValidationError("A session recording is already open")
            sink = CsvMeasurementSink(path)
            try:
                sink.open(self.CSV_FIELDS)
            except Exception:
                sink.close()
                raise
            self._session_sink = sink
            self._session_error = None

    def finalize_session_recording(self) -> None:
        """Close only the session file; monitoring and safety keep running.

        The sink lock excludes in-flight writes. A failed close is retained for
        explicit recovery and cannot be reported as a finalized recording.
        """
        with self._sink_lock:
            sink = self._session_sink
            if sink is not None:
                try:
                    sink.close()
                finally:
                    # A close error must fail this recording, but it must not
                    # leave the collector permanently reserved by a dead sink.
                    self._session_sink = None
            if self._session_error:
                raise OSError(self._session_error)

    @contextmanager
    def csv_snapshot_rows(self):
        """Stream only the complete records present at the snapshot boundary.

        Writers flush every row under the sink lock. Capture their byte boundary
        briefly, then read that immutable prefix without holding up acquisition.
        """
        if self.csv_path is None:
            raise NHRValidationError("Acquisition has no CSV path")
        with self._sink_lock:
            boundary = self.csv_path.stat().st_size
        with self.csv_path.open("rb") as handle:
            def lines():
                while handle.tell() < boundary:
                    yield handle.readline().decode("utf-8")
            reader = csv.DictReader(lines())
            if reader.fieldnames is None:
                raise NHRValidationError("Acquisition CSV has no header")
            yield list(reader.fieldnames), reader

    def csv_snapshot(self) -> tuple[list[str], list[dict[str, str]]]:
        """Materialize a small snapshot; long-run evidence uses csv_snapshot_rows."""
        with self.csv_snapshot_rows() as (fields, rows):
            return fields, list(rows)

    def _publish(self, sample: AcquisitionSample) -> None:
        self.latest = sample
        with self._subscribers_lock:
            subscribers = list(self._subscribers)
        for target in subscribers:
            try:
                target.put_nowait(sample)
            except queue.Full:
                try:
                    target.get_nowait()
                    target.put_nowait(sample)
                except queue.Empty:
                    pass
        with self._callbacks_lock:
            callbacks = list(self._callbacks)
        for callback in callbacks:
            callback(sample)

    def _row(self, sample: AcquisitionSample) -> dict[str, object]:
        measurement = sample.measurement
        now = time.monotonic()
        if (
            self._cached_status is None
            or self._cached_status_generation != self.instrument.status_generation
            or self._status_read_monotonic is None
            or now - self._status_read_monotonic >= self.status_refresh_interval_s
        ):
            generation = self.instrument.status_generation
            self._cached_status = self.instrument.read_status()
            self._cached_status_generation = generation
            self._status_read_monotonic = now
        status = self._cached_status
        direction = status.state.name.lower()
        sop_scaled_w = None
        if status.enabled and status.setpoints.power_enabled and self._sop_limit_reader is not None:
            limit = self._sop_limit_reader()
            if limit is not None and limit["direction"] == direction:
                sop_scaled_w = -limit["sop_w"] if direction == "discharge" else limit["sop_w"]
        return {
            "timestamp_utc": measurement.timestamp_utc.isoformat(),
            "monotonic_s": f"{measurement.monotonic_s:.6f}",
            "instrument_id": measurement.instrument_id,
            "routine_id": sample.routine_id,
            "step": sample.step,
            "state": direction,
            "voltage_v": measurement.voltage_v,
            "current_a": measurement.current_a,
            "power_w": measurement.power_w,
            "capacity_charge_ah": measurement.capacity_charge_ah,
            "capacity_discharge_ah": measurement.capacity_discharge_ah,
            "energy_charge_kwh": measurement.energy_charge_kwh,
            "energy_discharge_kwh": measurement.energy_discharge_kwh,
            "temperature_c": measurement.temperature_c,
            "setpoint_voltage_v": status.setpoints.voltage,
            "setpoint_current_a": status.setpoints.current,
            "setpoint_power_w": status.setpoints.power,
            "sop_scaled_w": sop_scaled_w,
            "interlocks": sample.interlocks,
            "error": sample.error,
        }

    def _run(self) -> None:
        period = 1.0 / self.rate_hz
        active_sinks = list(self._external_sinks)
        try:
            if self.csv_path is not None:
                active_sinks.insert(0, CsvMeasurementSink(self.csv_path))
            for sink in active_sinks:
                sink.open(self.CSV_FIELDS)
            deadline = time.monotonic()
            while not self._stop.is_set():
                try:
                    measurement = self.instrument.read_measurement()
                    self.instrument.check_runtime_safety()
                    with self._context_lock:
                        sample = AcquisitionSample(
                            measurement, self._routine_id, self._step
                        )
                    self._publish(sample)
                    with self._statistics_lock:
                        if self._first_sample_at is None:
                            self._first_sample_at = measurement.timestamp_utc
                    self._record_sample_time(measurement.monotonic_s)
                    if active_sinks or self._session_sink is not None:
                        row = self._row(sample)
                        with self._sink_lock:
                            for sink in active_sinks:
                                sink.write(row)
                            if self._session_sink is not None:
                                try:
                                    self._session_sink.write(row)
                                except Exception as exc:
                                    self._session_error = f"Session recording failed: {exc}"
                                    raise
                except Exception as exc:
                    self.error = str(exc)
                    with self._callbacks_lock:
                        error_callbacks = list(self._error_callbacks)
                        safety_failure_handler = self._safety_failure_handler
                    handled = False
                    if safety_failure_handler is not None:
                        try:
                            handled = safety_failure_handler(exc)
                        except Exception:
                            handled = False
                    for callback in error_callbacks:
                        try:
                            callback(self.error)
                        except Exception:
                            pass
                    if self.instrument.may_be_energized and not handled:
                        try:
                            self.instrument.emergency_stop(
                                f"Acquisition/interlock failure: {exc}"
                            )
                        except Exception as stop_exc:
                            self.error = f"{self.error}; emergency stop: {stop_exc}"
                    break
                self.last_progress_monotonic = time.monotonic()
                deadline += period
                if time.monotonic() > deadline:
                    with self._statistics_lock:
                        self._overrun_count += 1
                self._stop.wait(max(0.0, deadline - time.monotonic()))
        finally:
            with self._statistics_lock:
                self._stopped_monotonic = time.monotonic()
            with self._sink_lock:
                for sink in reversed(active_sinks):
                    sink.close()
