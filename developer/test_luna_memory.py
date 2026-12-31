"""Offline unit tests for luna_memory store, path policy, privileges, and recovery."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from luna_memory import (
    CheckCommand,
    FileChangeSpec,
    IGNORED_TREE_DIRS,
    LocalMemoryStore,
    PathPolicyError,
    WorkspaceProfile,
    advance_failure_count,
    is_sensitive_path,
    normalize_workspace_path,
    requires_elevated_privileges,
)


class LunaMemoryTests(unittest.TestCase):
    def test_recovery_streak(self):
        self.assertEqual(advance_failure_count(0, [False]), 1)
        self.assertEqual(advance_failure_count(1, [False, False]), 3)
        self.assertEqual(advance_failure_count(3, [True]), 0)
        self.assertEqual(advance_failure_count(2, [True, False]), 1)

    def test_workspace_path_normalization_and_traversal_refusal(self):
        scope = SimpleNamespace(app_path="/workspace")
        self.assertEqual(normalize_workspace_path(scope, "lib/score.dart"), "lib/score.dart")
        for bad in ("../secret.txt", "/etc/passwd", "C:/Windows/win.ini", "a\\b", "a//b", "a/./b", ""):
            with self.assertRaises(PathPolicyError):
                normalize_workspace_path(scope, bad)

    def test_sensitive_path_detection(self):
        self.assertTrue(is_sensitive_path(".env"))
        self.assertTrue(is_sensitive_path("config/.env.production"))
        self.assertTrue(is_sensitive_path("keys/server.pem"))
        self.assertTrue(is_sensitive_path("secrets/api_key.txt"))
        self.assertFalse(is_sensitive_path(".env.example"))
        self.assertFalse(is_sensitive_path("lib/score.dart"))
        self.assertIn(".git", IGNORED_TREE_DIRS)

    def test_privilege_policy_and_dataclasses(self):
        self.assertFalse(requires_elevated_privileges("action", "verify"))
        self.assertFalse(requires_elevated_privileges("action", "commit"))
        self.assertTrue(requires_elevated_privileges("action", "powershell"))
        self.assertTrue(requires_elevated_privileges("action", "sudo"))
        self.assertTrue(requires_elevated_privileges("admin", "verify"))

        spec = FileChangeSpec("lib/score.dart", "update", "abc", b"data")
        self.assertEqual(spec.payload, b"data")
        profile = WorkspaceProfile("/tmp", ("git",), (CheckCommand("pytest", "test", "tests"),))
        self.assertEqual(profile.check_commands, ("pytest",))

    def test_local_memory_store_persistence_dedup_and_recall(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalMemoryStore(tmp)
            e1 = store.remember_note("Prefer concise status updates for Flutter builds")
            e2 = store.remember_note("Prefer concise status updates for Flutter builds")
            self.assertEqual(e1["id"], e2["id"])
            store.remember_note("Use synthetic 800x600 viewport for desktop dry runs")

            all_rows = store.list_entries()
            self.assertEqual(len(all_rows), 2)

            hits = store.search_relevant("Flutter build updates", limit=4)
            self.assertEqual(len(hits), 1)
            self.assertIn("Flutter", hits[0]["text"])


if __name__ == "__main__":
    unittest.main()
