"""Simulation-first action runner and dry-run event sink for Luna Hands."""

from __future__ import annotations

from typing import Protocol

from .clock import MonotonicClock
from .models import CanvasSnapshot, MappedEvent, ParsedAction, RunOutcome


class EventSink(Protocol):
    """Target that receives mapped events."""

    def post(self, event: MappedEvent) -> None: ...


class DryRunSink:
    """In-memory sink that records mapped events without posting OS input."""

    max_type_chars: int = 500
    is_live: bool = False

    def __init__(self) -> None:
        self.recorded: list[MappedEvent] = []

    def post(self, event: MappedEvent) -> None:
        self.recorded.append(event)


def create_sink(live: bool = False) -> DryRunSink:
    """Create a dry-run sink. Global live OS input sinks are intentionally unsupported."""
    if live:
        raise PermissionError("Global OS input is disabled; supply an explicit private target sink")
    return DryRunSink()


class ActionRunner:
    """Maps validated ParsedAction objects into events and dispatches them to a sink."""

    def __init__(self, sink: EventSink, clock: MonotonicClock, live: bool = False) -> None:
        self.sink = sink
        self.clock = clock
        self.live = bool(live)
        self._pressed: set[str] = set()

    async def run_step(
        self,
        action: ParsedAction,
        snapshot: CanvasSnapshot | None = None,
    ) -> RunOutcome:
        _ = snapshot
        events: list[MappedEvent] = []
        verb = action.verb

        if verb == "move":
            events.append(MappedEvent(kind="move", x=action.params["x"], y=action.params["y"]))
        elif verb == "click":
            x, y = action.params["x"], action.params["y"]
            btn = action.params.get("button", "left")
            events.extend(
                [
                    MappedEvent(kind="move", x=x, y=y),
                    MappedEvent(kind="mouse_down", x=x, y=y, button=btn),
                    MappedEvent(kind="mouse_up", x=x, y=y, button=btn),
                ]
            )
        elif verb == "type":
            text = action.params["text"]
            max_chars = getattr(self.sink, "max_type_chars", 500)
            if len(text) > max_chars:
                return RunOutcome(events=[], injected=False, error="Text exceeds sink limit")
            events.append(MappedEvent(kind="unicode", text=text))
        elif verb in ("say", "done"):
            events.append(MappedEvent(kind="note", detail=str(action.params.get("text", ""))))
        else:
            return RunOutcome(events=[], injected=False, error=f"Unsupported verb: {verb}")

        try:
            for ev in events:
                self.sink.post(ev)
        except Exception as exc:
            return RunOutcome(events=[], injected=False, error=str(exc))

        injected = bool(self.live and getattr(self.sink, "is_live", True))
        return RunOutcome(events=events, injected=injected, error=None)

    def release_all(self) -> None:
        """Clear any tracked virtual input state."""
        self._pressed.clear()
