from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from app.services.backlog_service import BACKLOG_STATUSES, list_backlog_items
from app.services.history_service import list_history


def _safe_usage(record: dict[str, Any]) -> dict[str, Any]:
    usage = record.get("generation_usage") or {}
    if not isinstance(usage, dict):
        return {}
    return usage


def _token_value(usage: dict[str, Any], key: str) -> int:
    try:
        return int(usage.get(key) or 0)
    except (TypeError, ValueError):
        return 0


def _created_display(value: str | None) -> str:
    if not value:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return value


def _story_title_from_draft(draft: dict[str, Any] | None, fallback: str = "Untitled Story") -> str:
    story = (draft or {}).get("story") or {}
    return story.get("summary") or story.get("title") or fallback


def dashboard_metrics() -> dict[str, Any]:
    backlog_items = list_backlog_items(limit=500)
    history_items = list_history(limit=500)

    generated_entries = [
        item for item in history_items
        if item.get("event_type") in {"draft_generated", "prompt_generated", "generated_draft"} or item.get("generation_usage")
    ]
    jira_entries = [
        item for item in history_items
        if item.get("event_type") in {"jira_created", "created_story", "jira_creation", "created_issues"} or item.get("jira_result")
    ]

    status_counts = Counter(item.get("status", "Draft") for item in backlog_items)
    for status in BACKLOG_STATUSES:
        status_counts.setdefault(status, 0)

    token_entries = []
    for item in generated_entries:
        usage = _safe_usage(item)
        if usage:
            token_entries.append(usage)

    total_prompt = sum(_token_value(usage, "prompt_tokens") for usage in token_entries)
    total_completion = sum(_token_value(usage, "completion_tokens") for usage in token_entries)
    total_tokens = sum(_token_value(usage, "total_tokens") for usage in token_entries)

    recent_generations = []
    for entry in generated_entries[:6]:
        usage = _safe_usage(entry)
        recent_generations.append(
            {
                "title": _story_title_from_draft(entry.get("draft"), "Generated draft"),
                "created_at": _created_display(entry.get("created_at")),
                "generation_mode": entry.get("generation_mode") or "single_story",
                "story_intent": entry.get("story_intent") or "-",
                "implementation_profile": entry.get("implementation_profile") or "-",
                "total_tokens": _token_value(usage, "total_tokens"),
                "estimated": bool(usage.get("estimated")) if usage else False,
                "model": usage.get("model", "-") if usage else "-",
            }
        )

    recent_backlog = []
    for item in backlog_items[:6]:
        usage = _safe_usage(item)
        recent_backlog.append(
            {
                "id": item.get("id"),
                "title": _story_title_from_draft(item.get("draft"), item.get("title", "Backlog item")),
                "status": item.get("status", "Draft"),
                "project_key": item.get("project_key") or "-",
                "generation_mode": item.get("generation_mode") or "single_story",
                "story_index": item.get("story_index"),
                "story_count": item.get("story_count"),
                "updated_at": _created_display(item.get("updated_at") or item.get("created_at")),
                "jira_story_key": item.get("jira_story_key"),
                "total_tokens": _token_value(usage, "total_tokens"),
            }
        )

    ready_to_publish = status_counts.get("Ready to Publish", 0)
    draft_count = status_counts.get("Draft", 0) + status_counts.get("Needs Refinement", 0)
    published_count = status_counts.get("Published", 0)

    return {
        "backlog_total": len(backlog_items),
        "generated_total": len(generated_entries),
        "jira_published_total": len(jira_entries),
        "draft_or_refinement_total": draft_count,
        "ready_to_publish_total": ready_to_publish,
        "published_backlog_total": published_count,
        "status_counts": dict(status_counts),
        "token_totals": {
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_tokens,
            "generations_with_usage": len(token_entries),
        },
        "recent_generations": recent_generations,
        "recent_backlog": recent_backlog,
    }
