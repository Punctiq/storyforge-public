from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.services.sqlite_store import backlog_row_to_record, connection, encode_json

BACKLOG_STATUSES = {
    "Draft",
    "Needs Refinement",
    "Ready to Publish",
    "Published",
    "Rejected",
    "Archived",
}

MUTABLE_STATUSES = BACKLOG_STATUSES - {"Published"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_status(status: str | None, *, default: str = "Draft") -> str:
    if not status:
        return default

    normalized = status.strip().replace("_", " ").title()
    if normalized in BACKLOG_STATUSES:
        return normalized

    aliases = {
        "Needs Clarification": "Needs Refinement",
        "Ready": "Ready to Publish",
        "Ready To Publish": "Ready to Publish",
        "Published": "Published",
        "Rejected": "Rejected",
        "Archived": "Archived",
        "Draft": "Draft",
    }
    return aliases.get(normalized, default)


def _record_title(draft: dict[str, Any], fallback: str = "Untitled backlog item") -> str:
    story = draft.get("story") or {}
    title = story.get("summary") or story.get("title") or fallback
    return str(title).strip()[:180] or fallback


def create_backlog_item(
    *,
    project_key: str = "",
    description: str = "",
    story_intent: str = "technical_delivery",
    implementation_profile: str = "auto",
    generation_mode: str = "single_story",
    draft: dict[str, Any],
    status: str = "Draft",
    generation_usage: dict[str, Any] | None = None,
    batch_id: str | None = None,
    story_index: int | None = None,
    story_count: int | None = None,
    parent_id: str | None = None,
    relation_type: str | None = None,
    child_item_ids: list[str] | None = None,
    item_id: str | None = None,
) -> dict[str, Any]:
    item_id = item_id or uuid4().hex
    created_at = _now()
    normalized_status = _normalize_status(status)
    record = {
        "id": item_id,
        "batch_id": batch_id or uuid4().hex,
        "title": _record_title(draft),
        "status": normalized_status,
        "project_key": project_key,
        "description": description,
        "story_intent": story_intent,
        "implementation_profile": implementation_profile,
        "generation_mode": generation_mode,
        "story_index": story_index,
        "story_count": story_count,
        "parent_id": parent_id,
        "relation_type": relation_type,
        "child_item_ids": child_item_ids or [],
        "draft": draft,
        "generation_usage": generation_usage or {},
        "jira_result": None,
        "jira_story_key": None,
        "publication_events": [],
        "created_at": created_at,
        "updated_at": created_at,
    }
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO backlog_items (
                id, batch_id, title, status, project_key, description, story_intent,
                implementation_profile, generation_mode, story_index, story_count,
                parent_id, relation_type, child_item_ids_json, draft_json,
                generation_usage_json, jira_result_json, jira_story_key,
                publication_events_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"], record["batch_id"], record["title"], record["status"],
                record["project_key"], record["description"], record["story_intent"],
                record["implementation_profile"], record["generation_mode"],
                record["story_index"], record["story_count"], record["parent_id"],
                record["relation_type"], encode_json(record["child_item_ids"], []),
                encode_json(record["draft"], {}), encode_json(record["generation_usage"], {}),
                encode_json(record["jira_result"], None), record["jira_story_key"],
                encode_json(record["publication_events"], []), record["created_at"], record["updated_at"],
            ),
        )
    return record



def _is_epic_draft(draft: dict[str, Any], generation_mode: str = "single_story") -> bool:
    story = draft.get("story") or {}
    return story.get("issue_type") == "Epic" or generation_mode == "epic_breakdown"


def _child_story_to_draft(child: dict[str, Any], parent_draft: dict[str, Any]) -> dict[str, Any]:
    """Convert an Epic child candidate into a standalone Story draft.

    Internally older generator versions place Epic child Stories in the
    `subtasks` array for schema compatibility. The local backlog should store
    them as separate editable Story backlog items, not as Jira Sub-tasks.
    """

    parent_quality = deepcopy(parent_draft.get("requirement_quality") or {})
    return {
        "story": {
            "issue_type": child.get("issue_type") or "Story",
            "summary": child.get("summary") or "Untitled child Story",
            "description": child.get("description") or "Child Story generated from an Epic breakdown.",
            "acceptance_criteria": deepcopy(child.get("acceptance_criteria") or []),
            "definition_of_done": deepcopy(child.get("definition_of_done") or []),
            "deliverables": deepcopy(child.get("deliverables") or []),
            "implementation_notes": deepcopy(child.get("review_notes") or []),
            "sprint_fit": {
                "fits_in_one_sprint": True,
                "risk_level": "medium",
                "reason": "Child Story generated from an Epic breakdown and must be refined before sprint commitment.",
                "risk_factors": ["Generated from Epic context", "Needs independent review"],
                "recommendation": "Review this child Story and generate implementation Sub-tasks separately when ready.",
            },
            "review_notes": {
                "architecture_considerations": ["Validate this Story boundary against the parent Epic."],
                "dependency_notes": ["Confirm dependency on the parent Epic and other child Stories."],
                "scope_warnings": ["Do not publish without reviewing child Story scope."],
                "questions_to_clarify": [],
                "recommended_followups": ["Generate Sub-tasks for this Story after refinement."],
            },
        },
        "requirement_quality": parent_quality or {
            "score": "needs_clarification",
            "ready_for_story_generation": True,
            "reason": "Child Story candidate generated from Epic breakdown.",
            "missing_information": [],
            "assumptions": ["Parent Epic exists in local backlog"],
            "recommended_action": "Refine and generate Sub-tasks before publishing.",
            "suggested_mode": "single_story",
        },
        "subtasks": [],
        "follow_up_stories": [],
    }


def create_epic_backlog_tree(
    *,
    project_key: str = "",
    description: str = "",
    story_intent: str = "technical_delivery",
    implementation_profile: str = "auto",
    generation_mode: str = "epic_breakdown",
    draft: dict[str, Any],
    status: str = "Draft",
    generation_usage: dict[str, Any] | None = None,
    batch_id: str | None = None,
) -> list[dict[str, Any]]:
    """Persist an Epic and its generated child Stories as separate backlog items."""

    epic_draft = deepcopy(draft)
    child_candidates = list(epic_draft.get("subtasks") or [])
    epic_draft["subtasks"] = []
    batch = batch_id or uuid4().hex

    epic_item = create_backlog_item(
        project_key=project_key,
        description=description,
        story_intent=story_intent,
        implementation_profile=implementation_profile,
        generation_mode=generation_mode,
        draft=epic_draft,
        status=status,
        generation_usage=generation_usage or {},
        batch_id=batch,
        story_index=1,
        story_count=1 + len(child_candidates),
        relation_type="epic",
    )

    child_items: list[dict[str, Any]] = []
    for index, child in enumerate(child_candidates, start=1):
        if not isinstance(child, dict):
            continue
        child_draft = _child_story_to_draft(child, epic_draft)
        child_items.append(
            create_backlog_item(
                project_key=project_key,
                description=description,
                story_intent=story_intent,
                implementation_profile=implementation_profile,
                generation_mode="single_story",
                draft=child_draft,
                status=status,
                generation_usage=generation_usage or {},
                batch_id=batch,
                story_index=index,
                story_count=len(child_candidates),
                parent_id=epic_item["id"],
                relation_type="epic_child_story",
            )
        )

    if child_items:
        update_backlog_item(epic_item["id"], {"child_item_ids": [item["id"] for item in child_items]})
        epic_item = get_backlog_item(epic_item["id"]) or epic_item

    return [epic_item, *child_items]


def create_backlog_batch(
    *,
    project_key: str = "",
    description: str = "",
    story_intent: str = "technical_delivery",
    implementation_profile: str = "auto",
    generation_mode: str = "single_story",
    drafts: list[dict[str, Any]],
    status: str = "Draft",
    generation_usage: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    batch_id = uuid4().hex
    total = len(drafts)
    items = []
    for index, draft in enumerate(drafts, start=1):
        if _is_epic_draft(draft, generation_mode):
            items.extend(
                create_epic_backlog_tree(
                    project_key=project_key,
                    description=description,
                    story_intent=story_intent,
                    implementation_profile=implementation_profile,
                    generation_mode=generation_mode,
                    draft=draft,
                    status=status,
                    generation_usage=generation_usage or {},
                    batch_id=batch_id,
                )
            )
            continue

        items.append(
            create_backlog_item(
                project_key=project_key,
                description=description,
                story_intent=story_intent,
                implementation_profile=implementation_profile,
                generation_mode=generation_mode,
                draft=draft,
                status=status,
                generation_usage=generation_usage or {},
                batch_id=batch_id,
                story_index=index,
                story_count=total,
            )
        )
    return items

def list_backlog_items(status: str | None = None, limit: int = 300) -> list[dict[str, Any]]:
    normalized_status = _normalize_status(status, default="") if status else None
    with connection() as conn:
        if normalized_status:
            rows = conn.execute(
                "SELECT * FROM backlog_items WHERE status = ? ORDER BY updated_at DESC, created_at DESC LIMIT ?",
                (normalized_status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM backlog_items ORDER BY updated_at DESC, created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [backlog_row_to_record(row) for row in rows]


def get_backlog_item(item_id: str) -> dict[str, Any] | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM backlog_items WHERE id = ?", (item_id,)).fetchone()
    return backlog_row_to_record(row) if row else None


def update_backlog_item(item_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    existing = get_backlog_item(item_id)
    if not existing:
        return None

    if existing.get("status") == "Published":
        allowed_after_publish = {"status"}
        updates = {key: value for key, value in updates.items() if key in allowed_after_publish}
        if updates.get("status") != "Archived":
            updates = {}

    if "status" in updates:
        updates["status"] = _normalize_status(updates.get("status"), default=existing.get("status", "Draft"))

    if "draft" in updates:
        draft = updates.get("draft") or {}
        updates["title"] = _record_title(draft, existing.get("title", "Untitled backlog item"))

    updates["updated_at"] = _now()
    column_map = {
        "batch_id": "batch_id",
        "title": "title",
        "status": "status",
        "project_key": "project_key",
        "description": "description",
        "story_intent": "story_intent",
        "implementation_profile": "implementation_profile",
        "generation_mode": "generation_mode",
        "story_index": "story_index",
        "story_count": "story_count",
        "parent_id": "parent_id",
        "relation_type": "relation_type",
        "child_item_ids": "child_item_ids_json",
        "draft": "draft_json",
        "generation_usage": "generation_usage_json",
        "jira_result": "jira_result_json",
        "jira_story_key": "jira_story_key",
        "publication_events": "publication_events_json",
        "updated_at": "updated_at",
    }
    json_fields = {"child_item_ids", "draft", "generation_usage", "jira_result", "publication_events"}
    assignments = []
    values = []
    for key, value in updates.items():
        column = column_map.get(key)
        if not column:
            continue
        assignments.append(f"{column} = ?")
        values.append(encode_json(value, [] if key in {"child_item_ids", "publication_events"} else {}) if key in json_fields else value)

    if assignments:
        values.append(item_id)
        with connection() as conn:
            conn.execute(f"UPDATE backlog_items SET {', '.join(assignments)} WHERE id = ?", values)

    return get_backlog_item(item_id)


def delete_backlog_item(item_id: str) -> bool:
    with connection() as conn:
        cursor = conn.execute("DELETE FROM backlog_items WHERE id = ?", (item_id,))
        return cursor.rowcount > 0


def duplicate_backlog_item(item_id: str) -> dict[str, Any] | None:
    existing = get_backlog_item(item_id)
    if not existing:
        return None

    draft = deepcopy(existing.get("draft") or {})
    duplicate = create_backlog_item(
        project_key=existing.get("project_key", ""),
        description=existing.get("description", ""),
        story_intent=existing.get("story_intent", "technical_delivery"),
        implementation_profile=existing.get("implementation_profile", "auto"),
        generation_mode=existing.get("generation_mode", "single_story"),
        draft=draft,
        status="Draft",
        generation_usage=deepcopy(existing.get("generation_usage") or {}),
        story_index=existing.get("story_index"),
        story_count=existing.get("story_count"),
        parent_id=existing.get("parent_id"),
        relation_type=existing.get("relation_type"),
        child_item_ids=deepcopy(existing.get("child_item_ids") or []),
    )
    duplicate["title"] = f"Copy of {existing.get('title', 'Untitled backlog item')}"[:180]
    return update_backlog_item(duplicate["id"], {"title": duplicate["title"]}) or duplicate


def mark_backlog_published(item_id: str, jira_result: dict[str, Any]) -> dict[str, Any] | None:
    existing = get_backlog_item(item_id)
    if not existing:
        return None

    event = {
        "target_system": "jira",
        "published_at": _now(),
        "result": jira_result,
    }
    events = list(existing.get("publication_events") or [])
    events.append(event)
    story_key = (jira_result.get("story") or {}).get("key")

    return update_backlog_item(
        item_id,
        {
            "status": "Published",
            "jira_result": jira_result,
            "jira_story_key": story_key,
            "publication_events": events,
        },
    )



def get_backlog_children(parent_id: str) -> list[dict[str, Any]]:
    records = list_backlog_items(limit=1000)
    children = [item for item in records if item.get("parent_id") == parent_id]
    children.sort(key=lambda item: item.get("story_index") or item.get("created_at") or "")
    return children


def build_backlog_mind_map() -> dict[str, Any]:
    """Build a UI-friendly tree of Epics, Stories and child work items."""

    records = list_backlog_items(limit=1000)
    by_id = {item.get("id"): item for item in records if item.get("id")}
    roots = [item for item in records if not item.get("parent_id")]

    def story_of(item: dict[str, Any]) -> dict[str, Any]:
        return ((item.get("draft") or {}).get("story") or {})

    def node_for(item: dict[str, Any]) -> dict[str, Any]:
        story = story_of(item)
        issue_type = story.get("issue_type") or "Story"
        child_nodes = [node_for(by_id[child_id]) for child_id in item.get("child_item_ids") or [] if child_id in by_id]

        # Non-Epic Stories may still carry generated Sub-tasks. Represent them as leaf nodes.
        if issue_type != "Epic":
            for index, subtask in enumerate((item.get("draft") or {}).get("subtasks") or [], start=1):
                if not isinstance(subtask, dict):
                    continue
                child_nodes.append({
                    "id": f"{item.get('id')}:subtask:{index}",
                    "title": subtask.get("summary") or f"Sub-task {index}",
                    "issue_type": subtask.get("issue_type") or "Sub-task",
                    "status": "Generated",
                    "url": None,
                    "tokens": 0,
                    "children": [],
                })

        return {
            "id": item.get("id"),
            "title": story.get("summary") or item.get("title") or "Untitled backlog item",
            "issue_type": issue_type,
            "status": item.get("status", "Draft"),
            "url": f"/backlog/{item.get('id')}",
            "tokens": (item.get("generation_usage") or {}).get("total_tokens", 0),
            "children": child_nodes,
        }

    epic_roots = [node_for(item) for item in roots if story_of(item).get("issue_type") == "Epic"]
    other_roots = [node_for(item) for item in roots if story_of(item).get("issue_type") != "Epic"]
    return {
        "roots": epic_roots + other_roots,
        "total_items": len(records),
        "epic_count": sum(1 for item in records if story_of(item).get("issue_type") == "Epic"),
        "story_count": sum(1 for item in records if story_of(item).get("issue_type") == "Story"),
    }
