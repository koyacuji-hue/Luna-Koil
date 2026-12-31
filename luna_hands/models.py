"""Data models for Luna Hands command parsing, safety checks, and execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ScreenBounds:
    """Logical screen geometry for coordinate validation."""

    offset_x: int
    offset_y: int
    width: int
    height: int
    scale: float = 1.0


@dataclass(frozen=True)
class CanvasSnapshot:
    """Snapshot metadata passed into safety evaluation and execution."""

    pixels: bytes
    width: int
    height: int
    timestamp: float = 0.0
    bounds: ScreenBounds | None = None


@dataclass(frozen=True)
class ParsedAction:
    """A syntactically valid action line."""

    verb: str
    params: dict[str, Any]
    raw: str


@dataclass(frozen=True)
class RejectedAction:
    """An action line that failed parsing or bounds validation."""

    raw: str
    reason: str


@dataclass(frozen=True)
class MappedEvent:
    """A single low-level event emitted by the action runner."""

    kind: str
    x: int | None = None
    y: int | None = None
    button: str | None = None
    text: str | None = None
    detail: str = ""


@dataclass(frozen=True)
class GuardDecision:
    """Result returned by ActionGuard.evaluate."""

    allowed: bool
    verdict: str
    reason: str = ""


@dataclass
class RunOutcome:
    """Result of executing a single ParsedAction against a sink."""

    events: list[MappedEvent] = field(default_factory=list)
    injected: bool = False
    error: str | None = None
