"""Supervised desktop command parsing, safety guard, and dry-run simulation for Luna Koil."""

from .clock import MonotonicClock
from .guard import ActionGuard
from .models import (
    CanvasSnapshot,
    GuardDecision,
    MappedEvent,
    ParsedAction,
    RejectedAction,
    RunOutcome,
    ScreenBounds,
)
from .parser import parse_script, quote_arg
from .runner import ActionRunner, DryRunSink, create_sink

__all__ = [
    "ActionGuard",
    "ActionRunner",
    "CanvasSnapshot",
    "DryRunSink",
    "GuardDecision",
    "MappedEvent",
    "MonotonicClock",
    "ParsedAction",
    "RejectedAction",
    "RunOutcome",
    "ScreenBounds",
    "create_sink",
    "parse_script",
    "quote_arg",
]
