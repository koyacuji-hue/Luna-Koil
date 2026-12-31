"""Workspace path validation, sensitivity filtering, and task privilege policy."""

from __future__ import annotations

import re
from dataclasses import dataclass

IGNORED_TREE_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".idea",
        ".vscode",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".dart_tool",
        ".next",
        "node_modules",
        "dist",
        "build",
        "out",
        "coverage",
    }
)

_SENSITIVE_EXACT_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        ".npmrc",
        ".pypirc",
        ".netrc",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
        "credentials.json",
        "service-account.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "keystore.jks",
    }
)

_SENSITIVE_SUFFIXES: tuple[str, ...] = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
    ".kdbx",
    ".crt",
)

_SENSITIVE_PATTERN = re.compile(
    r"(?i)(^|/)\.env(\.[^/]+)?$"
    r"|(credential|password|passwd|secret|private[_-]?key|access[_-]?token|api[_-]?key|auth[_-]?token)"
)

_ALLOWED_SAFE_ACTIONS: frozenset[str] = frozenset(
    {
        "deps",
        "verify",
        "analyze",
        "init",
        "branch",
        "add",
        "commit",
        "docs",
        "proposal",
        "head",
        "status",
        "diff",
        "test",
        "lint",
        "read",
        "review",
    }
)

_ELEVATED_ACTION_PATTERN = re.compile(
    r"(?i)(admin|sudo|runas|elevat|root|system|registry|regedit|service|firewall|"
    r"powershell|cmd|shell|exec|eval|shutdown|reboot|format|disk|driver|policy|"
    r"chmod|chown|grant|revoke|network|curl|wget|ssh|scp)"
)


class PathPolicyError(PermissionError):
    """Raised when a requested path violates workspace boundary rules."""


@dataclass(frozen=True)
class FileChangeSpec:
    """Validated file write specification."""

    path: str
    operation: str
    expected_sha256: str | None
    payload: bytes


@dataclass(frozen=True)
class CheckCommand:
    """Declared verification command for a workspace."""

    command: str
    kind: str
    target: str


@dataclass(frozen=True)
class WorkspaceProfile:
    """Declared tool and verification capabilities for a bounded workspace."""

    workspace_root: str
    allowed_tools: tuple[str, ...]
    checks: tuple[CheckCommand, ...] = ()

    @property
    def check_commands(self) -> tuple[str, ...]:
        return tuple(c.command for c in self.checks)


def normalize_workspace_path(scope: object, rel_path: str) -> str:
    """Validate and normalize a relative POSIX path inside a workspace scope.

    Refuses absolute paths, drive letters, backslashes, NUL bytes, empty segments,
    and '.' or '..' traversal components.
    """
    _ = scope
    if not isinstance(rel_path, str) or not rel_path:
        raise PathPolicyError("Path must be a non-empty string")
    if "\x00" in rel_path or "\\" in rel_path:
        raise PathPolicyError("Backslashes and NUL bytes are not allowed")
    if rel_path.startswith("/") or re.match(r"^[A-Za-z]:", rel_path):
        raise PathPolicyError("Absolute or drive-qualified paths are refused")

    parts = rel_path.split("/")
    for part in parts:
        if not part or part in (".", ".."):
            raise PathPolicyError("Traversal or empty path segments are refused")
        if any(ord(ch) < 32 for ch in part):
            raise PathPolicyError("Control characters in path are refused")

    return "/".join(parts)


def is_sensitive_path(rel_path: str) -> bool:
    """Return True if a relative path refers to likely secrets or credentials."""
    if not isinstance(rel_path, str) or not rel_path:
        return True
    normalized = rel_path.replace("\\", "/").strip()
    lower = normalized.lower()
    base = lower.rsplit("/", 1)[-1]

    if base == ".env.example":
        return False
    if base in _SENSITIVE_EXACT_NAMES:
        return True
    if any(base.endswith(ext) for ext in _SENSITIVE_SUFFIXES):
        return True
    if _SENSITIVE_PATTERN.search(normalized):
        return True
    return False


def requires_elevated_privileges(scope: str, action: str) -> bool:
    """Return True if a task action requires elevated/admin privileges."""
    if not isinstance(action, str) or not action.strip():
        return True
    token = action.strip().lower()
    if token in _ALLOWED_SAFE_ACTIONS and str(scope).strip().lower() != "admin":
        return False
    if _ELEVATED_ACTION_PATTERN.search(token):
        return True
    return str(scope).strip().lower() == "admin"
