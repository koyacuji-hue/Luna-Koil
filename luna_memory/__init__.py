"""Local workspace policy, recovery tracking, and SQLite-backed memory for Luna Koil."""

from .recovery import advance_failure_count
from .store import LocalMemoryStore
from .workspace_policy import (
    CheckCommand,
    FileChangeSpec,
    IGNORED_TREE_DIRS,
    PathPolicyError,
    WorkspaceProfile,
    is_sensitive_path,
    normalize_workspace_path,
    requires_elevated_privileges,
)

__all__ = [
    "CheckCommand",
    "FileChangeSpec",
    "IGNORED_TREE_DIRS",
    "LocalMemoryStore",
    "PathPolicyError",
    "WorkspaceProfile",
    "advance_failure_count",
    "is_sensitive_path",
    "normalize_workspace_path",
    "requires_elevated_privileges",
]
