"""Dynamic profiles and ordered routine sequences with shared acquisition."""

from __future__ import annotations

import csv
import io
import math
import re
import threading
import time
import uuid
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Literal, Sequence

from .acquisition import AcquisitionCollector, AcquisitionStatistics
from .errors import NHRRoutineError, NHRValidationError
from .validation import finite_number
from .instrument import NHR9300
from .qualification import require_disabled_inactive
from .routines import (
    Condition,
    ExternalTerminationCondition,
    ConfigureLimitsStep,
    DisableStep,
    Routine,
    RoutineRunner,
    SetpointsStep,
    StandbyStep,
    Step,
)
from .types import Measurement, OperatingState, RoutineResult, RoutineState, SafetyLimits, Setpoints


ProfileKind = Literal["current", "power"]


@dataclass(frozen=True, slots=True)
class ProfilePoint:
    time_s: float
    value: float


def load_profile_csv(path: str | Path, kind: ProfileKind, *, content: bytes | None = None) -> tuple[ProfilePoint, ...]:
    """Load a signed current or power profile whose last row marks the end time."""
    value_field = "current_a" if kind == "current" else "power_w"
    handle_source = (Path(path).open(newline="", encoding="utf-8-sig") if content is None
                     else io.StringIO(content.decode("utf-8-sig"), newline=""))
    with handle_source as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or set(reader.fieldnames) != {"time_s", value_field}:
            raise NHRValidationError(
                f"Profile CSV must contain exactly time_s,{value_field}"
            )
        try:
            points = tuple(
                ProfilePoint(float(row["time_s"]), float(row[value_field]))
                for row in reader
            )
        except (TypeError, ValueError) as exc:
            raise NHRValidationError(f"Invalid numeric CSV profile value: {exc}") from exc
    validate_profile_points(points)
    return points


def validate_profile_points(points: Sequence[ProfilePoint]) -> None:
    if len(points) < 2:
        raise NHRValidationError("A dynamic profile requires at least two rows")
    if points[0].time_s != 0.0:
        raise NHRValidationError("The first dynamic profile time must be 0")
    for point in points:
        finite_number(point.time_s, "profile time_s")
        finite_number(point.value, "profile value")
    for previous, current in zip(points, points[1:]):
        if not (math.isfinite(current.time_s) and math.isfinite(current.value)):
            raise NHRValidationError("Dynamic profile values must be finite")
        if current.time_s <= previous.time_s:
            raise NHRValidationError("Dynamic profile times must be strictly increasing")


@dataclass(frozen=True, slots=True)
class DynamicProfileStep(Step):
    points: Sequence[ProfilePoint]
    kind: ProfileKind
    charge_voltage_limit_v: float
    discharge_voltage_limit_v: float
    current_limit_a: float
    power_limit_w: float
    duration_s: float | None = None
    voltage_limit_enabled: bool = True
    current_limit_enabled: bool = True
    power_limit_enabled: bool = True
    termination: Condition | None = None
    termination_conditions: tuple[Condition | ExternalTerminationCondition, ...] = ()
    poll_interval_s: float = 0.1
    arm_lease_s: float = 300.0
    name = "dynamic_profile"

    def _setpoint(
        self,
        value: float,
        *,
        mode: OperatingState | None = None,
    ) -> Setpoints:
        if mode is None:
            mode = OperatingState.CHARGE if value > 0 else OperatingState.DISCHARGE
        voltage = (
            self.charge_voltage_limit_v
            if mode == OperatingState.CHARGE
            else self.discharge_voltage_limit_v
        )
        magnitude = abs(value)
        if self.kind == "current":
            current, power = magnitude, self.power_limit_w
        else:
            current, power = self.current_limit_a, magnitude
        return Setpoints(
            state=mode,
            voltage=voltage,
            current=current,
            power=power,
            voltage_enabled=self.voltage_limit_enabled,
            current_enabled=self.current_limit_enabled,
            power_enabled=self.power_limit_enabled,
            control_mode=self.kind,
        )

    def execute(self, context) -> None:  # RoutineContext kept private to routines.py
        validate_profile_points(self.points)
        duration_s = self.duration_s if self.duration_s is not None else self.points[-1].time_s
        if duration_s < self.points[-1].time_s:
            raise NHRValidationError("CSV final time cannot exceed stage duration_s")
        supervisor = context.arm_lease_supervisor
        stage_deadline = (
            supervisor.begin_active_interval() if supervisor is not None else None
        )
        started = stage_deadline - duration_s if stage_deadline is not None else time.monotonic()
        stage_deadline = started + duration_s
        active_mode: OperatingState | None = None
        baseline: float | None = None
        accumulated = 0.0
        previous_actual: float | None = None
        conditions = self.termination_conditions or ((self.termination,) if self.termination else ())

        def finish_at_duration(measurement=None) -> None:
            context.result.termination_reason = "duration_limit"
            context.result.termination_measurement = measurement
            context.result.termination_detail = {
                "source": "duration", "configured_duration_s": duration_s,
                "condition_met": False, "condition_count": len(conditions),
                "csv_complete": False,
            }

        for point_index, (point, next_point) in enumerate(zip(self.points, self.points[1:])):
            if time.monotonic() >= stage_deadline:
                finish_at_duration(context.instrument.read_measurement())
                return
            value = point.value
            if value == 0.0:
                if active_mode is None:
                    context.instrument.disable()
                    if context.arm_lease_supervisor is not None:
                        context.arm_lease_supervisor.inactive_profile_point(
                            index=point_index, value=value
                        )
                else:
                    # Keep the existing direction/contactors and change only
                    # the primary current or power request to zero.
                    if context.sop_controller is not None:
                        context.sop_controller.apply_base(
                            self._setpoint(0.0, mode=active_mode),
                            profile_point=(point_index, value, active_mode),
                        )
                    elif context.arm_lease_supervisor is None:
                        context.instrument.configure_setpoints(
                            self._setpoint(0.0, mode=active_mode)
                        )
                    else:
                        context.arm_lease_supervisor.apply_profile_point(
                            index=point_index, value=value, mode=active_mode
                        )
            else:
                requested_mode = (
                    OperatingState.CHARGE if value > 0 else OperatingState.DISCHARGE
                )
                if requested_mode != active_mode:
                    if previous_actual is not None and baseline is not None:
                        accumulated += max(0.0, previous_actual - baseline)
                    if active_mode is None:
                        context.instrument.disable()
                        remaining = self.points[-1].time_s - point.time_s + 2.0
                        lease = min(self.arm_lease_s, max(2.0, remaining))
                        context.instrument.arm(lease)
                    context.instrument.read_measurement()
                    baseline = None
                    previous_actual = None
                if context.sop_controller is not None:
                    context.sop_controller.apply_base(
                        self._setpoint(value),
                        profile_point=(point_index, value, requested_mode),
                    )
                elif context.arm_lease_supervisor is None:
                    context.instrument.configure_setpoints(self._setpoint(value))
                else:
                    context.arm_lease_supervisor.apply_profile_point(
                        index=point_index, value=value, mode=requested_mode
                    )
                active_mode = requested_mode
            context.collector.set_context(
                context.result.routine_id,
                f"dynamic_{point_index:05d}",
            )

            segment_deadline = started + next_point.time_s
            while True:
                if context.stop_event.is_set():
                    raise InterruptedError("Routine stop requested")
                if context.collector.error:
                    raise NHRRoutineError(context.collector.error)
                context.instrument.check_interlocks()
                measurement = context.instrument.read_measurement()
                if context.sop_controller is not None and active_mode is not None:
                    context.sop_controller.checkpoint()
                stage_end_requested = getattr(context, "early_stage_end_requested", None)
                if stage_end_requested is not None and stage_end_requested():
                    context.result.termination_reason = "operator_stage_end"
                    context.result.termination_measurement = measurement
                    return
                if active_mode is not None and context.result.initial_active_measurement is None:
                    context.result.initial_active_measurement = measurement
                for index, condition in enumerate(conditions):
                    evidence = None
                    if isinstance(condition, ExternalTerminationCondition):
                        reader = context.external_signal_reader
                        if reader is None:
                            raise NHRRoutineError("External termination requires the service snapshot runtime")
                        actual, evidence = reader(condition)
                    elif active_mode is not None:
                        actual = condition.measurement_value(measurement, active_mode)
                        if actual is None:
                            raise NHRRoutineError(
                                f"Termination field {condition.field!r} is unavailable"
                            )
                    else:
                        continue
                    if isinstance(condition, Condition) and condition.relative:
                        if index != len(conditions) - 1 or condition is not self.termination:
                            raise NHRRoutineError("Relative multi-condition CSV termination is unsupported")
                        if baseline is None:
                            baseline = actual
                        compared = accumulated + max(0.0, actual - baseline)
                        previous_actual = actual
                    else:
                        compared = actual
                    if condition.evaluate_value(compared):
                        context.result.termination_reason = "condition"
                        context.result.termination_field = (
                            condition.signal if isinstance(condition, ExternalTerminationCondition)
                            else condition.field
                        )
                        context.result.termination_value = compared
                        context.result.termination_baseline = baseline
                        context.result.termination_measurement = measurement
                        context.result.termination_detail = {
                            "index": index,
                            "source": "external" if evidence is not None else "measurement",
                            "condition": condition,
                            "trigger": evidence,
                        }
                        return
                remaining = segment_deadline - time.monotonic()
                if remaining <= 0.0:
                    break
                duration_remaining = stage_deadline - time.monotonic()
                if duration_remaining <= 0.0:
                    finish_at_duration(measurement)
                    return
                arm_lease_supervisor = getattr(
                    context, "arm_lease_supervisor", None
                )
                if arm_lease_supervisor is not None:
                    arm_lease_supervisor.checkpoint(measurement)
                context.stop_event.wait(min(self.poll_interval_s, remaining, duration_remaining))

        context.instrument.check_interlocks()
        context.result.termination_measurement = context.instrument.read_measurement()
        context.result.termination_reason = "profile_end"


def dynamic_profile_routine(
    *,
    name: str,
    limits: SafetyLimits,
    points: Sequence[ProfilePoint],
    kind: ProfileKind,
    charge_voltage_limit_v: float,
    discharge_voltage_limit_v: float,
    current_limit_a: float,
    power_limit_w: float,
    duration_s: float | None = None,
    voltage_limit_enabled: bool = True,
    current_limit_enabled: bool = True,
    power_limit_enabled: bool = True,
    termination: Condition | None = None,
    termination_conditions: tuple[Condition | ExternalTerminationCondition, ...] = (),
    configure_limits: bool = True,
) -> Routine:
    steps: list[Step] = []
    if configure_limits:
        steps.append(ConfigureLimitsStep(limits))
    steps.extend(
        (
            DynamicProfileStep(
                points=points,
                kind=kind,
                charge_voltage_limit_v=charge_voltage_limit_v,
                discharge_voltage_limit_v=discharge_voltage_limit_v,
                current_limit_a=current_limit_a,
                power_limit_w=power_limit_w,
                duration_s=duration_s,
                voltage_limit_enabled=voltage_limit_enabled,
                current_limit_enabled=current_limit_enabled,
                power_limit_enabled=power_limit_enabled,
                termination=termination,
                termination_conditions=termination_conditions,
            ),
            StandbyStep(),
            DisableStep(),
        )
    )
    return Routine(name=name, steps=tuple(steps))


@dataclass(frozen=True, slots=True)
class SequenceStage:
    name: str
    routine: Routine
    mode: OperatingState | None = None
    type: str | None = None
    duration_s: float | None = None


@dataclass(slots=True)
class SequenceResult:
    sequence_id: str
    state: RoutineState = RoutineState.PENDING
    reason: str = ""
    stages: list[RoutineResult] = field(default_factory=list)
    global_csv_path: str | None = None
    global_acquisition: AcquisitionStatistics | None = None
    stage_sample_counts: list[int] = field(default_factory=list)
    skipped_stages: list[str] = field(default_factory=list)
    terminal_cause: dict[str, Any] | None = None
    capacity_charge_ah: float = 0.0
    capacity_discharge_ah: float = 0.0
    energy_charge_wh: float = 0.0
    energy_discharge_wh: float = 0.0


def _csv_directional_totals(path: str | None) -> dict[str, float]:
    totals = {
        "capacity_charge_ah": 0.0,
        "capacity_discharge_ah": 0.0,
        "energy_charge_wh": 0.0,
        "energy_discharge_wh": 0.0,
    }
    if path is None:
        return totals
    previous: dict[str, float] = {}
    previous_state = ""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            state = row["state"]
            if state not in {"charge", "discharge"}:
                previous_state = state
                continue
            pairs = (
                ("capacity_charge_ah", 1.0),
                ("capacity_discharge_ah", 1.0),
                ("energy_charge_kwh", 1000.0),
                ("energy_discharge_kwh", 1000.0),
            )
            for field_name, scale in pairs:
                raw = row[field_name]
                if raw == "":
                    continue
                current = abs(float(raw))
                delta = current if state != previous_state else max(
                    0.0, current - previous.get(field_name, current)
                )
                if state == "charge" and "charge" in field_name:
                    target = "energy_charge_wh" if "energy" in field_name else "capacity_charge_ah"
                    totals[target] += delta * scale
                elif state == "discharge" and "discharge" in field_name:
                    target = "energy_discharge_wh" if "energy" in field_name else "capacity_discharge_ah"
                    totals[target] += delta * scale
                previous[field_name] = current
            previous_state = state
    return totals


def _stage_csv_path(global_path: Path, index: int, name: str) -> Path:
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.") or "stage"
    return global_path.with_name(
        f"{global_path.stem}__{index + 1:02d}_{safe_name}{global_path.suffix}"
    )


def _split_global_csv(
    global_path: str,
    stages: Sequence[SequenceStage],
    results: Sequence[RoutineResult],
    *,
    snapshot: tuple[list[str], Iterable[dict[str, str]]] | None = None,
    evidence_dir: Path | None = None,
) -> tuple[str, list[int]]:
    path = Path(global_path)
    if evidence_dir is None:
        sequence_path = path.with_name(f"{path.stem}__sequence_{results[0].routine_id[:8]}{path.suffix}")
        stage_dir = sequence_path.parent
    else:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        sequence_path = evidence_dir / "sequence.csv"
        stage_dir = evidence_dir / "stages"
        stage_dir.mkdir(parents=True, exist_ok=True)
    counts = [0] * len(results)
    with ExitStack() as stack:
        if snapshot is None:
            reader = csv.DictReader(stack.enter_context(path.open(newline="", encoding="utf-8")))
            if reader.fieldnames is None:
                raise NHRRoutineError("Global acquisition CSV has no header")
            fieldnames, rows = list(reader.fieldnames), reader
        else:
            fieldnames, rows = snapshot
        sequence_writer = csv.DictWriter(stack.enter_context(sequence_path.open("w", newline="", encoding="utf-8")), fieldnames=fieldnames)
        sequence_writer.writeheader()
        writers = {}
        for index, (stage, result) in enumerate(zip(stages, results)):
            if evidence_dir is None:
                stage_path = _stage_csv_path(sequence_path, index, stage.name)
            else:
                safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", stage.name).strip("-.") or "stage"
                stage_path = stage_dir / f"{index + 1:02d}-{safe_name}.csv"
            writer = csv.DictWriter(stack.enter_context(stage_path.open("w", newline="", encoding="utf-8")), fieldnames=fieldnames)
            writer.writeheader()
            writers[result.routine_id] = (index, writer)
            result.csv_path = str(stage_path.resolve())
        for row in rows:
            target = writers.get(row["routine_id"])
            if target is not None:
                index, writer = target
                sequence_writer.writerow(row)
                writer.writerow(row)
                counts[index] += 1
    return str(sequence_path.resolve()), counts


class SequenceRunner:
    """Run independent routines in order and stop at the first failed stage."""

    def __init__(
        self,
        instrument: NHR9300,
        collector: AcquisitionCollector,
        *,
        manage_collector: bool = True,
        stop_event: threading.Event | None = None,
        progress_callback: Callable[[int, SequenceStage, str | None], None] | None = None,
        failure_handler: Callable[[Exception], bool] | None = None,
        arm_lease_supervisor=None,
        sop_controller=None,
        evidence_dir: Path | None = None,
        external_signal_reader=None,
        early_stage_end_requested: Callable[[int], bool] | None = None,
        early_stage_end_applied: Callable[[int], None] | None = None,
    ) -> None:
        self.instrument = instrument
        self.collector = collector
        self.manage_collector = manage_collector
        self.stop_event = stop_event or threading.Event()
        self.progress_callback = progress_callback
        self.failure_handler = failure_handler
        self.arm_lease_supervisor = arm_lease_supervisor
        self.sop_controller = sop_controller
        self.evidence_dir = evidence_dir
        self.external_signal_reader = external_signal_reader
        self.early_stage_end_requested = early_stage_end_requested
        self.early_stage_end_applied = early_stage_end_applied

    def run(self, stages: Sequence[SequenceStage]) -> SequenceResult:
        if not stages:
            raise NHRValidationError("A sequence requires at least one stage")
        result = SequenceResult(sequence_id=str(uuid.uuid4()), state=RoutineState.RUNNING)
        if self.manage_collector:
            self.collector.start()
        elif not self.collector.running:
            raise NHRRoutineError("The service-owned acquisition is not running")
        result.global_csv_path = (
            str(self.collector.csv_path.resolve())
            if self.collector.csv_path is not None
            else None
        )
        try:
            executed_stages: list[SequenceStage] = []
            terminal_rest_requested = False
            for stage_index, stage in enumerate(stages):
                if terminal_rest_requested and stage_index != len(stages) - 1:
                    result.skipped_stages.append(stage.name)
                    continue
                if self.sop_controller is not None:
                    self.sop_controller.begin_stage(stage.name)
                if self.progress_callback is not None:
                    self.progress_callback(stage_index, stage, None)
                if self.arm_lease_supervisor is not None:
                    profile_step = next(
                        (step for step in stage.routine.steps if isinstance(step, DynamicProfileStep)),
                        None,
                    )
                    self.arm_lease_supervisor.begin_stage(
                        index=stage_index,
                        name=stage.name,
                        stage_type=stage.type,
                        duration_s=stage.duration_s,
                        profile_step=profile_step,
                        approved_setpoints=next(
                            (step.setpoints for step in stage.routine.steps
                             if isinstance(step, SetpointsStep)), None,
                        ),
                    )
                try:
                    stage_result = RoutineRunner(
                        self.instrument,
                        self.collector,
                        manage_collector=False,
                        stop_event=self.stop_event,
                        progress_callback=(
                            lambda step, _event, index=stage_index, current=stage: (
                                self.progress_callback(index, current, step)
                                if self.progress_callback is not None
                                else None
                            )
                        ),
                        failure_handler=self.failure_handler,
                        arm_lease_supervisor=self.arm_lease_supervisor,
                        external_signal_reader=self.external_signal_reader,
                        early_stage_end_requested=(
                            (lambda index=stage_index: self.early_stage_end_requested(index))
                            if self.early_stage_end_requested is not None else None
                        ),
                        sop_controller=self.sop_controller,
                    ).run(stage.routine)
                finally:
                    if self.arm_lease_supervisor is not None:
                        self.arm_lease_supervisor.end_stage()
                    if self.sop_controller is not None:
                        self.sop_controller.end_stage()
                result.stages.append(stage_result)
                if stage_result.termination_reason == "operator_stage_end" and stage_result.state == RoutineState.PASSED:
                    status = self.instrument.read_status()
                    require_disabled_inactive(status)
                    if self.early_stage_end_applied is not None:
                        self.early_stage_end_applied(stage_index)
                executed_stages.append(stage)
                if stage_result.termination_reason in ("sop_terminal_rest", "duration_limit"):
                    terminal_rest_requested = True
                    if stage_result.termination_reason == "duration_limit":
                        result.reason = f"Duration limit reached in stage {stage.name!r}"
                        result.terminal_cause = {
                            "origin": "duration_limit",
                            "detail": {"stage": stage.name,
                                       "configured_duration_s": stage.duration_s,
                                       "condition_met": False},
                        }
                    else:
                        result.reason = "SoP terminal rest: " + stage_result.reason
                        result.terminal_cause = {"origin": "sop_control"}
                    self.instrument.disable()
                    safe_status = self.instrument.read_status()
                    require_disabled_inactive(safe_status)
                    if stages[-1].type != "rest":
                        raise NHRRoutineError("Terminal rest stage is not configured")
                    continue
                if stage_result.state != RoutineState.PASSED:
                    result.state = stage_result.state
                    result.reason = (
                        f"Stage {stage.name!r} {stage_result.state.value}: "
                        f"{stage_result.reason}"
                    )
                    break
            else:
                if terminal_rest_requested:
                    result.state = RoutineState.STOPPED
                else:
                    result.state = RoutineState.PASSED
                    result.reason = "All sequence stages passed"
        finally:
            self.collector.set_context()
            if self.manage_collector:
                self.collector.stop()
            result.global_acquisition = self.collector.statistics()
        if result.global_csv_path is None:
            raise NHRRoutineError("Sequence acquisition did not produce a global CSV")
        with self.collector.csv_snapshot_rows() as snapshot:
            result.global_csv_path, result.stage_sample_counts = _split_global_csv(
                result.global_csv_path, executed_stages, result.stages,
                snapshot=snapshot, evidence_dir=self.evidence_dir,
            )
        for stage_result in result.stages:
            totals = _csv_directional_totals(stage_result.csv_path)
            result.capacity_charge_ah += totals["capacity_charge_ah"]
            result.capacity_discharge_ah += totals["capacity_discharge_ah"]
            result.energy_charge_wh += totals["energy_charge_wh"]
            result.energy_discharge_wh += totals["energy_discharge_wh"]
        return result
