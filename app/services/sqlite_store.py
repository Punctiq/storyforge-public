from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from flask import current_app

SCHEMA_VERSION = 1


def _db_path() -> Path:
    configured = current_app.config.get("STORYFORGE_SQLITE_DB", "data/storyforge.db")
    path = Path(configured)
    if not path.is_absolute():
        path = Path.cwd() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        init_db(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _json_dumps(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False, sort_keys=True)


def _json_loads(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def init_db(conn: sqlite3.Connection | None = None) -> None:
    owns_connection = conn is None
    if conn is None:
        conn = sqlite3.connect(_db_path())
        conn.row_factory = sqlite3.Row

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS backlog_items (
            id TEXT PRIMARY KEY,
            batch_id TEXT,
            title TEXT NOT NULL,
            status TEXT NOT NULL,
            project_key TEXT,
            description TEXT,
            story_intent TEXT,
            implementation_profile TEXT,
            generation_mode TEXT,
            story_index INTEGER,
            story_count INTEGER,
            parent_id TEXT,
            relation_type TEXT,
            child_item_ids_json TEXT NOT NULL DEFAULT '[]',
            draft_json TEXT NOT NULL DEFAULT '{}',
            generation_usage_json TEXT NOT NULL DEFAULT '{}',
            jira_result_json TEXT,
            jira_story_key TEXT,
            publication_events_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(parent_id) REFERENCES backlog_items(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_backlog_status ON backlog_items(status);
        CREATE INDEX IF NOT EXISTS idx_backlog_updated ON backlog_items(updated_at);
        CREATE INDEX IF NOT EXISTS idx_backlog_batch ON backlog_items(batch_id);
        CREATE INDEX IF NOT EXISTS idx_backlog_parent ON backlog_items(parent_id);

        CREATE TABLE IF NOT EXISTS history_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            created_at TEXT NOT NULL,
            project_key TEXT,
            description TEXT,
            story_intent TEXT,
            implementation_profile TEXT,
            generation_mode TEXT,
            draft_json TEXT NOT NULL DEFAULT '{}',
            drafts_json TEXT NOT NULL DEFAULT '[]',
            generated_story_count INTEGER,
            generation_usage_json TEXT NOT NULL DEFAULT '{}',
            jira_result_json TEXT,
            request_payload_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE INDEX IF NOT EXISTS idx_history_created ON history_events(created_at);
        CREATE INDEX IF NOT EXISTS idx_history_event_type ON history_events(event_type);
        """
    )
    conn.execute(
        "INSERT OR IGNORE INTO schema_migrations(version) VALUES (?)",
        (SCHEMA_VERSION,),
    )

    if owns_connection:
        conn.commit()
        conn.close()


def backlog_row_to_record(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "batch_id": row["batch_id"],
        "title": row["title"],
        "status": row["status"],
        "project_key": row["project_key"] or "",
        "description": row["description"] or "",
        "story_intent": row["story_intent"] or "",
        "implementation_profile": row["implementation_profile"] or "",
        "generation_mode": row["generation_mode"] or "single_story",
        "story_index": row["story_index"],
        "story_count": row["story_count"],
        "parent_id": row["parent_id"],
        "relation_type": row["relation_type"],
        "child_item_ids": _json_loads(row["child_item_ids_json"], []),
        "draft": _json_loads(row["draft_json"], {}),
        "generation_usage": _json_loads(row["generation_usage_json"], {}),
        "jira_result": _json_loads(row["jira_result_json"], None),
        "jira_story_key": row["jira_story_key"],
        "publication_events": _json_loads(row["publication_events_json"], []),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def history_row_to_record(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "event_type": row["event_type"],
        "created_at": row["created_at"],
        "project_key": row["project_key"] or "",
        "description": row["description"] or "",
        "story_intent": row["story_intent"] or "",
        "implementation_profile": row["implementation_profile"] or "",
        "generation_mode": row["generation_mode"] or "single_story",
        "draft": _json_loads(row["draft_json"], {}),
        "drafts": _json_loads(row["drafts_json"], []),
        "generated_story_count": row["generated_story_count"],
        "generation_usage": _json_loads(row["generation_usage_json"], {}),
        "jira_result": _json_loads(row["jira_result_json"], None),
        "request_payload": _json_loads(row["request_payload_json"], {}),
    }


def encode_json(value: Any, fallback: Any = None) -> str:
    return _json_dumps(value if value is not None else fallback)
