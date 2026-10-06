"""Composable safety interlocks, including future CAN/BMS providers."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol, Sequence

from .errors import NHRInterlockError, NHRValidationError
from .validation import finite_number
from .types import InterlockSignal


class InterlockProvider(Protocol):
    def signals(self) -> Sequence[InterlockSignal]:
        """Return the provider's latest safety signals."""


def _collect_signals(providers: Sequence[InterlockProvider]) -> list[InterlockSignal]:
    signals = []
    for provider in providers:
        current = tuple(provider.signals())
        if not current and not getattr(provider, "allows_empty_signals", False):
            raise NHRInterlockError("Required interlock provider returned no signals")
        signals.extend(current)
    return signals


class StaticInterlockProvider:
    """Simple provider useful for supervised benches and tests."""

    def __init__(self, safe: bool = True, name: str = "operator_supervision") -> None:
        self.safe = safe
        self.name = name
        self.detail = ""

    def signals(self) -> Sequence[InterlockSignal]:
        return [InterlockSignal(self.name, self.safe, time.monotonic(), self.detail)]


class CompositeInterlockProvider:
    """Combine independent providers without weakening fail-closed validation."""

    def __init__(self, providers: Sequence[InterlockProvider]) -> None:
        self.providers = tuple(providers)

    def signals(self) -> Sequence[InterlockSignal]:
        return _collect_signals(self.providers)


class CallbackInterlockProvider:
    """Adapt an external signal snapshot callback to the interlock protocol.

    The callback owns transport-specific decoding and timestamps. Empty,
    unsafe, or stale snapshots are rejected later by :func:`validate_interlocks`.
    """

    def __init__(self, callback: Callable[[], Sequence[InterlockSignal]]) -> None:
        self.callback = callback

    def signals(self) -> Sequence[InterlockSignal]:
        return tuple(self.callback())


def validate_interlocks(
    providers: Sequence[InterlockProvider],
    max_age_s: float,
    now: float | None = None,
) -> list[InterlockSignal]:
    checked_at = time.monotonic() if now is None else now
    signals = _collect_signals(providers)
    if not signals:
        raise NHRInterlockError("At least one interlock signal is required")
    try:
        finite_number(checked_at, "interlock evaluation time")
        if finite_number(max_age_s, "interlock max_age_s") <= 0:
            raise NHRValidationError("interlock max_age_s must be positive")
        for signal in signals:
            finite_number(signal.timestamp_monotonic, "interlock timestamp")
            if signal.max_age_s is not None and finite_number(signal.max_age_s, "signal max_age_s") <= 0:
                raise NHRValidationError("signal max_age_s must be positive")
    except NHRValidationError as exc:
        raise NHRInterlockError(f"Invalid interlock timing: {exc}") from exc
    failed = [
        signal
        for signal in signals
        if signal.safe is not True
        or signal.timestamp_monotonic > checked_at + 1.0
        or checked_at - signal.timestamp_monotonic
        > (signal.max_age_s if signal.max_age_s is not None else max_age_s)
    ]
    if failed:
        details = ", ".join(
            f"{signal.name} ({signal.detail or ('unsafe' if not signal.safe else 'stale')})"
            for signal in failed
        )
        raise NHRInterlockError(f"Unsafe or stale interlocks: {details}")
    return signals
