"""Safety guard for Luna Hands actions (simulation-first, deny-by-default)."""

from __future__ import annotations

import re

from .models import CanvasSnapshot, GuardDecision, ParsedAction

_SAFE_VERBS = frozenset({"move", "click", "type", "say", "done"})
_EDITABLE_ROLES = frozenset({"axtextarea", "axtextfield", "edit", "textbox", "textarea"})
_SECRET_TEXT_RE = re.compile(
    r"(?i)(?:password|passwd|api[_-]?key|private[_-]?key|access[_-]?token|bearer\s+\S+|"
    r"sk-[a-z0-9_-]{8,}|ghp_[a-z0-9]{10,}|BEGIN\s+[A-Z ]*PRIVATE\s+KEY)"
)


class ActionGuard:
    """Evaluates ParsedAction instances against strict safety invariants."""

    def __init__(self, live: bool = False, platform: str = "windows") -> None:
        self.live = bool(live)
        self.platform = str(platform)

    async def evaluate(
        self,
        action: ParsedAction,
        snapshot: CanvasSnapshot | None = None,
        *,
        goal: str = "",
        target_desc: str = "",
        target_elements: list[dict] | None = None,
    ) -> GuardDecision:
        """Return a GuardDecision allowing or blocking the action."""
        _ = goal
        if not isinstance(action, ParsedAction):
            return GuardDecision(False, "block", "Action must be a ParsedAction")

        verb = action.verb
        if verb not in _SAFE_VERBS:
            return GuardDecision(False, "block", f"Verb {verb!r} is not permitted by safety policy")

        if self.live and verb != "type":
            return GuardDecision(
                False,
                "block",
                "Live mode permits text replay into a private editor only",
            )

        if verb in ("move", "click"):
            x = action.params.get("x")
            y = action.params.get("y")
            if not isinstance(x, int) or not isinstance(y, int) or x < 0 or y < 0:
                return GuardDecision(False, "block", "Invalid coordinates")
            if snapshot is not None and (x > snapshot.width or y > snapshot.height):
                return GuardDecision(False, "block", "Coordinates exceed snapshot dimensions")
            if verb == "click":
                if action.params.get("button", "left") != "left" or action.params.get("count", 1) != 1:
                    return GuardDecision(False, "block", "Only a single left click is permitted")
            return GuardDecision(True, "allow", "Coordinate action permitted in dry-run")

        if verb == "type":
            text = action.params.get("text", "")
            if not isinstance(text, str) or not (1 <= len(text) <= 500):
                return GuardDecision(False, "block", "Typed text must be 1-500 characters")
            if any(ord(ch) < 32 for ch in text):
                return GuardDecision(False, "block", "Control characters are blocked in typed text")
            if _SECRET_TEXT_RE.search(text):
                return GuardDecision(False, "block", "Potential secret or credential text blocked")

            has_desc = "text area" in (target_desc or "").lower() or "editor" in (target_desc or "").lower()
            has_role = any(
                str(el.get("role", "")).lower() in _EDITABLE_ROLES
                for el in (target_elements or [])
                if isinstance(el, dict)
            )
            if not (has_desc and has_role):
                return GuardDecision(False, "block", "Target must be an explicit focused text area")
            return GuardDecision(True, "allow", "Plain-text input permitted for focused editor")

        # say / done
        text = str(action.params.get("text", ""))
        if len(text) > 500 or any(ord(ch) < 32 for ch in text):
            return GuardDecision(False, "block", "Message text violates length or character limits")
        if _SECRET_TEXT_RE.search(text):
            return GuardDecision(False, "block", "Potential secret or credential text blocked")
        return GuardDecision(True, "allow", "Annotation action permitted")
