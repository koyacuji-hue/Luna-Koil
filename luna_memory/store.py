"""Local SQLite-backed memory store with lexical relevance recall."""

from __future__ import annotations

import re
import sqlite3
import time
import uuid
from pathlib import Path

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOP_WORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "with",
        "this",
        "from",
        "have",
        "will",
        "your",
        "about",
        "into",
        "when",
        "what",
        "where",
        "which",
        "there",
        "their",
        "been",
        "were",
        "they",
        "them",
        "just",
        "also",
        "than",
        "then",
    }
)


def _tokenize(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall((text or "").lower()) if t not in _STOP_WORDS}


class LocalMemoryStore:
    """Offline, per-workspace SQLite memory store with zero network calls."""

    def __init__(self, storage_dir: str | Path) -> None:
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.storage_dir / "memory.sqlite"
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL UNIQUE,
                    created_at REAL NOT NULL
                )
                """
            )

    def list_entries(self) -> list[dict]:
        """Return all stored entries ordered oldest to newest."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, text, created_at FROM memory_entries ORDER BY created_at ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def remember_note(self, text: str) -> dict | None:
        """Persist a trimmed note if non-empty and not already present."""
        cleaned = (text or "").strip()[:600]
        if not cleaned:
            return None
        entry = {
            "id": uuid.uuid4().hex,
            "text": cleaned,
            "created_at": time.time(),
        }
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, text, created_at FROM memory_entries WHERE text = ?",
                (cleaned,),
            ).fetchone()
            if existing is not None:
                return dict(existing)
            conn.execute(
                "INSERT INTO memory_entries (id, text, created_at) VALUES (?, ?, ?)",
                (entry["id"], entry["text"], entry["created_at"]),
            )
        return entry

    def search_relevant(
        self,
        query: str,
        entries: list[dict] | None = None,
        limit: int = 4,
    ) -> list[dict]:
        """Rank stored entries by lexical overlap with query."""
        pool = entries if entries is not None else self.list_entries()
        if not pool or limit <= 0:
            return []

        q_lower = (query or "").strip().lower()
        q_tokens = _tokenize(q_lower)
        if not q_tokens:
            return []

        scored: list[tuple[float, float, dict]] = []
        for row in pool:
            body = str(row.get("text", ""))
            b_lower = body.lower()
            b_tokens = _tokenize(b_lower)
            overlap = q_tokens & b_tokens
            if not overlap:
                continue
            score = float(len(overlap)) / float(len(q_tokens))
            if q_lower and q_lower in b_lower:
                score += 1.0
            created = float(row.get("created_at", 0.0))
            scored.append((score, created, row))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:limit]]
