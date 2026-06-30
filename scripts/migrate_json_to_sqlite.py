#!/usr/bin/env python3
"""Migrate legacy StoryForge TinyDB JSON files into SQLite.

Usage:
  python scripts/migrate_json_to_sqlite.py

The script is idempotent for backlog items because backlog item ids are kept.
History rows from legacy JSON do not have stable ids, so run it once before
removing the old JSON files.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app import create_app
from app.services.backlog_service import create_backlog_item, get_backlog_item, update_backlog_item
from app.services.history_service import save_created_story, save_prompt_history


def _tinydb_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    if isinstance(data, dict) and "_default" in data:
        default_table = data.get("_default") or {}
        if isinstance(default_table, dict):
            return [record for record in default_table.values() if isinstance(record, dict)]
    if isinstance(data, list):
        return [record for record in data if isinstance(record, dict)]
    return []


def migrate_backlog(path: Path) -> int:
    migrated = 0
    for record in _tinydb_records(path):
        item_id = record.get("id")
        if item_id and get_backlog_item(item_id):
            continue
        item = create_backlog_item(
            project_key=record.get("project_key", ""),
            description=record.get("description", ""),
            story_intent=record.get("story_intent", "technical_delivery"),
            implementation_profile=record.get("implementation_profile", "auto"),
            generation_mode=record.get("generation_mode", "single_story"),
            draft=record.get("draft") or {},
            status=record.get("status", "Draft"),
            generation_usage=record.get("generation_usage") or {},
            batch_id=record.get("batch_id"),
            story_index=record.get("story_index"),
            story_count=record.get("story_count"),
            parent_id=record.get("parent_id"),
            relation_type=record.get("relation_type"),
            child_item_ids=record.get("child_item_ids") or [],
            item_id=item_id,
        )
        updates = {
            "jira_result": record.get("jira_result"),
            "jira_story_key": record.get("jira_story_key"),
            "publication_events": record.get("publication_events") or [],
        }
        update_backlog_item(item["id"], updates)
        migrated += 1
    return migrated


def migrate_history(path: Path) -> int:
    migrated = 0
    for record in _tinydb_records(path):
        if record.get("jira_result") or record.get("event_type") == "jira_created":
            save_created_story(
                project_key=record.get("project_key", ""),
                description=record.get("description", ""),
                story_intent=record.get("story_intent", ""),
                implementation_profile=record.get("implementation_profile", ""),
                generation_mode=record.get("generation_mode", "single_story"),
                draft=record.get("draft") or {},
                jira_result=record.get("jira_result") or {},
                request_payload=record.get("request_payload") or {},
            )
        else:
            save_prompt_history(
                project_key=record.get("project_key", ""),
                description=record.get("description", ""),
                story_intent=record.get("story_intent", ""),
                implementation_profile=record.get("implementation_profile", ""),
                generation_mode=record.get("generation_mode", "single_story"),
                draft=record.get("draft") or {},
                drafts=record.get("drafts") or [],
                generated_story_count=record.get("generated_story_count"),
                generation_usage=record.get("generation_usage") or {},
                request_payload=record.get("request_payload") or {},
            )
        migrated += 1
    return migrated


def main() -> None:
    app = create_app()
    with app.app_context():
        data_dir = Path.cwd() / "data"
        backlog_count = migrate_backlog(data_dir / "storyforge_backlog.json")
        history_count = migrate_history(data_dir / "storyforge_history.json")
        print(f"Migrated backlog items: {backlog_count}")
        print(f"Migrated history events: {history_count}")
        print(f"SQLite DB: {app.config.get('STORYFORGE_SQLITE_DB', 'data/storyforge.db')}")


if __name__ == "__main__":
    main()
