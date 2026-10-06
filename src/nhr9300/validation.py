"""Small shared validators for safety quantities and explicit configuration gates."""
from __future__ import annotations

import math
from dataclasses import fields
from typing import Any

from .errors import NHRValidationError
from .types import SafetyLimits, Setpoints


def finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NHRValidationError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (ValueError, OverflowError) as exc:
        raise NHRValidationError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise NHRValidationError(f"{name} must be a finite number")
    return number


def require_boolean(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise NHRValidationError(f"{name} must be true or false")
    return value


def reject_json_constant(value: str) -> None:
    raise NHRValidationError(f"Non-finite JSON constant is forbidden: {value}")


def validate_safety_values(limits: SafetyLimits) -> None:
    require_boolean(limits.approved, "safety_limits.approved")
    for field in fields(limits):
        if field.name in {"approved", "profile_name"}:
            continue
        value = getattr(limits, field.name)
        if value is not None:
            number = finite_number(value, field.name)
            if field.name != "uut_temperature_max" and number < 0:
                raise NHRValidationError(f"{field.name} cannot be negative")


def validate_setpoint_values(values: Setpoints) -> None:
    for field in fields(values):
        if field.name in {"state", "control_mode"}:
            continue
        value = getattr(values, field.name)
        if field.name.endswith("_enabled") or field.name == "power_ceiling_enforced":
            require_boolean(value, field.name)
        elif value is not None and finite_number(value, field.name) < 0:
            raise NHRValidationError(f"{field.name} cannot be negative")
