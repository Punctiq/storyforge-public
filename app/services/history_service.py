from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import current_app

from app.services.sqlite_store import connection, encode_json, history_row_to_record


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _insert(record: dict[str, Any]) -> int | None:
    try:
        with connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO history_events (
                    event_type, created_at, project_key, description, story_intent,
                    implementation_profile, generation_mode, draft_json, drafts_json,
                    generated_story_count, generation_usage_json, jira_result_json,
                    request_payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.get("event_type", "draft_generated"),
                    record.get("created_at") or _now(),
                    record.get("project_key", ""),
                    record.get("description", ""),
                    record.get("story_intent", ""),
                    record.get("implementation_profile", ""),
                    record.get("generation_mode", "single_story"),
                    encode_json(record.get("draft"), {}),
                    encode_json(record.get("drafts"), []),
                    record.get("generated_story_count"),
                    encode_json(record.get("generation_usage"), {}),
                    encode_json(record.get("jira_result"), None),
                    encode_json(record.get("request_payload"), {}),
                ),
            )
            return int(cursor.lastrowid)
    except Exception as exc:  # pragma: no cover
        current_app.logger.warning("Could not write StoryForge SQLite history record: %s", exc)
        return None


def save_prompt_history(
    *,
    project_key: str = "",
    description: str = "",
    story_intent: str = "",
    implementation_profile: str = "",
    generation_mode: str = "single_story",
    draft: dict[str, Any] | None = None,
    drafts: list[dict[str, Any]] | None = None,
    generated_story_count: int | None = None,
    request_payload: dict[str, Any] | None = None,
    generation_usage: dict[str, Any] | None = None,
) -> int | None:
    saved_drafts = drafts or ([draft] if draft else [])
    return _insert(
        {
            "event_type": "draft_generated",
            "created_at": _now(),
            "project_key": project_key,
            "description": description,
            "story_intent": story_intent,
            "implementation_profile": implementation_profile,
            "generation_mode": generation_mode,
            "draft": draft or {},
            "drafts": saved_drafts,
            "generated_story_count": generated_story_count or len(saved_drafts),
            "generation_usage": generation_usage or {},
            "request_payload": request_payload or {},
        }
    )


def save_created_story(
    *,
    project_key: str = "",
    description: str = "",
    story_intent: str = "",
    implementation_profile: str = "",
    generation_mode: str = "single_story",
    draft: dict[str, Any] | None = None,
    jira_result: dict[str, Any] | None = None,
    request_payload: dict[str, Any] | None = None,
) -> int | None:
    return _insert(
        {
            "event_type": "jira_created",
            "created_at": _now(),
            "project_key": project_key,
            "description": description,
            "story_intent": story_intent,
            "implementation_profile": implementation_profile,
            "generation_mode": generation_mode,
            "draft": draft or {},
            "drafts": [],
            "generated_story_count": None,
            "generation_usage": {},
            "jira_result": jira_result or {},
            "request_payload": request_payload or {},
        }
    )


def list_history(limit: int = 200) -> list[dict[str, Any]]:
    try:
        with connection() as conn:
            rows = conn.execute(
                "SELECT * FROM history_events ORDER BY created_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [history_row_to_record(row) for row in rows]
    except Exception as exc:  # pragma: no cover
        current_app.logger.warning("Could not read StoryForge SQLite history: %s", exc)
        return []


def clear_history() -> None:
    with connection() as conn:
        conn.execute("DELETE FROM history_events")


# ---------------------------------------------------------------------------
# Backward-compatible aliases
# ---------------------------------------------------------------------------

def record_generated_draft(*args: Any, **kwargs: Any) -> int | None:
    if args:
        payload = args[0] if len(args) >= 1 and isinstance(args[0], dict) else {}
        draft = args[1] if len(args) >= 2 and isinstance(args[1], dict) else kwargs.get("draft", {})
        return save_prompt_history(
            project_key=payload.get("project_key", ""),
            description=payload.get("description", ""),
            story_intent=payload.get("story_intent") or payload.get("template_id", ""),
            implementation_profile=payload.get("implementation_profile", ""),
            generation_mode=payload.get("generation_mode", "single_story"),
            draft=draft,
            drafts=kwargs.get("drafts") or payload.get("drafts") or ([draft] if draft else []),
            generated_story_count=kwargs.get("generated_story_count") or payload.get("generated_story_count"),
            generation_usage=kwargs.get("generation_usage", payload.get("generation_usage", {})),
            request_payload=payload,
        )

    payload = kwargs.get("payload") or kwargs.get("request_payload") or {}
    draft = kwargs.get("draft", {})
    return save_prompt_history(
        project_key=kwargs.get("project_key", payload.get("project_key", "")),
        description=kwargs.get("description", payload.get("description", "")),
        story_intent=kwargs.get("story_intent", payload.get("story_intent") or payload.get("template_id", "")),
        implementation_profile=kwargs.get("implementation_profile", payload.get("implementation_profile", "")),
        generation_mode=kwargs.get("generation_mode", payload.get("generation_mode", "single_story")),
        draft=draft,
        drafts=kwargs.get("drafts") or payload.get("drafts") or ([draft] if draft else []),
        generated_story_count=kwargs.get("generated_story_count") or payload.get("generated_story_count"),
        generation_usage=kwargs.get("generation_usage", payload.get("generation_usage", {})),
        request_payload=payload,
    )


def record_created_story(*args: Any, **kwargs: Any) -> int | None:
    if args:
        payload = args[0] if len(args) >= 1 and isinstance(args[0], dict) else {}
        jira_result = args[1] if len(args) >= 2 and isinstance(args[1], dict) else kwargs.get("jira_result", {})
        draft = payload.get("draft", kwargs.get("draft", {}))
        return save_created_story(
            project_key=payload.get("project_key", ""),
            description=payload.get("description", ""),
            story_intent=payload.get("story_intent") or payload.get("template_id", ""),
            implementation_profile=payload.get("implementation_profile", ""),
            generation_mode=payload.get("generation_mode", "single_story"),
            draft=draft,
            jira_result=jira_result,
            request_payload=payload,
        )

    payload = kwargs.get("payload") or kwargs.get("request_payload") or {}
    return save_created_story(
        project_key=kwargs.get("project_key", payload.get("project_key", "")),
        description=kwargs.get("description", payload.get("description", "")),
        story_intent=kwargs.get("story_intent", payload.get("story_intent") or payload.get("template_id", "")),
        implementation_profile=kwargs.get("implementation_profile", payload.get("implementation_profile", "")),
        generation_mode=kwargs.get("generation_mode", payload.get("generation_mode", "single_story")),
        draft=kwargs.get("draft", payload.get("draft", {})),
        jira_result=kwargs.get("jira_result", {}),
        request_payload=payload,
    )


def record_jira_creation(*args: Any, **kwargs: Any) -> int | None:
    return record_created_story(*args, **kwargs)


def record_created_issues(*args: Any, **kwargs: Any) -> int | None:
    return record_created_story(*args, **kwargs)


def get_history_entries(limit: int = 200) -> list[dict[str, Any]]:
    return list_history(limit=limit)


def get_history(limit: int = 200) -> list[dict[str, Any]]:
    return list_history(limit=limit)


def clear_history_entries() -> None:
    clear_history()
