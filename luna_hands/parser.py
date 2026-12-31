"""Strict line-oriented parser for supervised desktop action scripts."""

from __future__ import annotations

import shlex

from .models import ParsedAction, RejectedAction

_VALID_BUTTONS = frozenset({"left", "right", "middle"})


def quote_arg(text: str) -> str:
    """Quote plain single-line text for inclusion in a Luna Hands script."""
    if not isinstance(text, str):
        raise ValueError("Text argument must be a string")
    if any(ord(ch) < 32 for ch in text):
        raise ValueError("Control characters are not allowed in text arguments")
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _parse_int(token: str, label: str) -> int:
    try:
        return int(token, 10)
    except ValueError as exc:
        raise ValueError(f"Invalid {label}: {token!r}") from exc


def parse_line(line: str, width: int = 800, height: int = 600) -> ParsedAction | RejectedAction:
    """Parse a single non-empty action line."""
    raw = line.strip()
    try:
        tokens = shlex.split(raw, posix=True)
    except ValueError as exc:
        return RejectedAction(raw=raw, reason=f"Malformed syntax: {exc}")

    if not tokens:
        return RejectedAction(raw=raw, reason="Empty action")

    verb = tokens[0].lower()
    rest = tokens[1:]

    try:
        if verb == "move":
            if len(rest) != 2:
                return RejectedAction(raw=raw, reason="move expects: move <x> <y>")
            x = _parse_int(rest[0], "x")
            y = _parse_int(rest[1], "y")
            if not (0 <= x <= width and 0 <= y <= height):
                return RejectedAction(raw=raw, reason="Coordinates outside viewport bounds")
            return ParsedAction(verb="move", params={"x": x, "y": y}, raw=raw)

        if verb == "click":
            if not (2 <= len(rest) <= 4):
                return RejectedAction(raw=raw, reason="click expects: click <x> <y> [button] [count]")
            x = _parse_int(rest[0], "x")
            y = _parse_int(rest[1], "y")
            if not (0 <= x <= width and 0 <= y <= height):
                return RejectedAction(raw=raw, reason="Coordinates outside viewport bounds")
            button = rest[2].lower() if len(rest) >= 3 else "left"
            if button not in _VALID_BUTTONS:
                return RejectedAction(raw=raw, reason=f"Unsupported mouse button: {button}")
            count = _parse_int(rest[3], "count") if len(rest) >= 4 else 1
            if count < 1 or count > 3:
                return RejectedAction(raw=raw, reason="Click count must be between 1 and 3")
            return ParsedAction(
                verb="click",
                params={"x": x, "y": y, "button": button, "count": count},
                raw=raw,
            )

        if verb == "type":
            if len(rest) != 1:
                return RejectedAction(raw=raw, reason="type expects a single quoted text argument")
            text = rest[0]
            if not text or len(text) > 500 or any(ord(ch) < 32 for ch in text):
                return RejectedAction(raw=raw, reason="type requires 1-500 printable characters")
            return ParsedAction(verb="type", params={"text": text}, raw=raw)

        if verb == "say":
            if len(rest) != 1 or not rest[0] or len(rest[0]) > 500:
                return RejectedAction(raw=raw, reason="say expects a single message (1-500 chars)")
            return ParsedAction(verb="say", params={"text": rest[0]}, raw=raw)

        if verb == "done":
            if len(rest) > 1:
                return RejectedAction(raw=raw, reason="done accepts at most one summary string")
            summary = rest[0] if rest else ""
            if len(summary) > 500:
                return RejectedAction(raw=raw, reason="done summary too long")
            return ParsedAction(verb="done", params={"text": summary}, raw=raw)

        if verb == "press":
            if len(rest) != 1 or not rest[0]:
                return RejectedAction(raw=raw, reason="press expects a key specification")
            return ParsedAction(verb="press", params={"keys": rest[0]}, raw=raw)

        return RejectedAction(raw=raw, reason=f"Unknown verb: {verb}")
    except ValueError as exc:
        return RejectedAction(raw=raw, reason=str(exc))


def parse_script(script: str, width: int = 800, height: int = 600) -> list[ParsedAction | RejectedAction]:
    """Parse all non-empty lines in a Luna Hands script."""
    if not isinstance(script, str):
        raise ValueError("Script must be a string")
    results: list[ParsedAction | RejectedAction] = []
    for line in script.splitlines():
        if line.strip():
            results.append(parse_line(line, width=width, height=height))
    return results
