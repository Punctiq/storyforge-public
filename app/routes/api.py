from flask import Blueprint, jsonify, request
from pydantic import ValidationError
from app.services.generator import generate_drafts_with_usage
from app.services.jira_service import create_story_and_subtasks, JiraConfigError
from app.services.history_service import (
    clear_history,
    list_history,
    record_generated_draft,
    record_jira_creation,
)
from app.services.backlog_service import (
    create_backlog_batch,
    create_backlog_item,
    get_backlog_item,
    list_backlog_items,
    mark_backlog_published,
    update_backlog_item,
    build_backlog_mind_map,
)

api_bp = Blueprint("api", __name__)


def _apply_issue_type(drafts: list[dict], issue_type: str, generation_mode: str = "single_story") -> list[dict]:
    normalized = (issue_type or "Story").strip() or "Story"
    normalized_generation_mode = (generation_mode or "single_story").strip() or "single_story"
    is_epic_flow = normalized == "Epic" or normalized_generation_mode == "epic_breakdown"
    keeps_child_work = is_epic_flow or normalized == "Story" or normalized_generation_mode == "subtask_expansion"

    for draft in drafts:
        story = draft.setdefault("story", {})
        story["issue_type"] = "Epic" if is_epic_flow else normalized

        if not keeps_child_work:
            # A Jira Task/Bug request should return only the requested parent item by default.
            # Subtasks remain available through the explicit Subtask Expansion mode.
            draft["subtasks"] = []
            continue

        if is_epic_flow:
            for child in draft.get("subtasks") or []:
                if isinstance(child, dict):
                    child["issue_type"] = "Story"
        else:
            for child in draft.get("subtasks") or []:
                if isinstance(child, dict):
                    child["issue_type"] = "Sub-task"
    return drafts


@api_bp.post("/generate")
def generate():
    payload = request.get_json(force=True)
    description = payload.get("description", "").strip()
    # Backward compatibility: older UI sent template_id.
    story_intent = payload.get("story_intent") or payload.get("template_id") or "technical_delivery"
    implementation_profile = payload.get("implementation_profile", "auto")
    generation_mode = payload.get("generation_mode", "single_story")

    if not description:
        return jsonify({"error": "Description is required."}), 400

    try:
        result = generate_drafts_with_usage(description, story_intent, implementation_profile, generation_mode, payload.get("issue_type") or "Story")
        draft_payloads = [draft.model_dump() for draft in result.drafts]
        draft_payloads = _apply_issue_type(draft_payloads, payload.get("issue_type") or "Story", result.generation_mode)
        primary_draft = draft_payloads[0] if draft_payloads else {}
        generation_usage = result.usage
        record_generated_draft(
            description=description,
            story_intent=story_intent,
            implementation_profile=implementation_profile,
            generation_mode=result.generation_mode,
            draft=primary_draft,
            drafts=draft_payloads,
            generated_story_count=len(draft_payloads),
            generation_usage=generation_usage,
            request_payload={**payload, "generated_story_count": len(draft_payloads)},
        )
        return jsonify({
            "draft": primary_draft,
            "drafts": draft_payloads,
            "generated_story_count": len(draft_payloads),
            "generation_mode": result.generation_mode,
            "backlog_summary": result.backlog_summary,
            "generation_usage": generation_usage,
        }), 200
    except ValidationError as exc:
        return jsonify({"error": "Generated response failed schema validation.", "details": exc.errors()}), 422
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@api_bp.post("/jira/create")
def create_in_jira():
    payload = request.get_json(force=True)
    project_key = payload.get("project_key", "").strip()
    draft = payload.get("draft")

    if not project_key:
        return jsonify({"error": "Project key is required."}), 400
    if not draft:
        return jsonify({"error": "Draft is required."}), 400

    try:
        result = create_story_and_subtasks(project_key, draft, issue_type=payload.get("issue_type") or (draft.get("story") or {}).get("issue_type") or "Story")
        record_jira_creation(project_key=project_key, draft=draft, jira_result=result)
        return jsonify(result), 201
    except JiraConfigError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@api_bp.post("/backlog/save")
def save_to_backlog():
    payload = request.get_json(force=True)
    draft = payload.get("draft")
    drafts = payload.get("drafts")

    if not draft and not (isinstance(drafts, list) and drafts):
        return jsonify({"error": "Draft is required."}), 400

    if isinstance(drafts, list) and drafts:
        items = create_backlog_batch(
            project_key=payload.get("project_key", "").strip(),
            description=payload.get("description", "").strip(),
            story_intent=payload.get("story_intent") or payload.get("template_id") or "technical_delivery",
            implementation_profile=payload.get("implementation_profile", "auto"),
            generation_mode=payload.get("generation_mode", "single_story"),
            drafts=drafts,
            status=payload.get("status", "Draft"),
            generation_usage=payload.get("generation_usage") or {},
        )
        return jsonify({"items": items, "item": items[0] if items else None}), 201

    item = create_backlog_item(
        project_key=payload.get("project_key", "").strip(),
        description=payload.get("description", "").strip(),
        story_intent=payload.get("story_intent") or payload.get("template_id") or "technical_delivery",
        implementation_profile=payload.get("implementation_profile", "auto"),
        generation_mode=payload.get("generation_mode", "single_story"),
        draft=draft,
        status=payload.get("status", "Draft"),
        generation_usage=payload.get("generation_usage") or {},
    )
    return jsonify({"item": item, "items": [item]}), 201


@api_bp.get("/backlog")
def backlog_items():
    status = request.args.get("status")
    return jsonify({"items": list_backlog_items(status=status)}), 200


@api_bp.post("/backlog/<item_id>/status")
def backlog_status(item_id: str):
    payload = request.get_json(force=True)
    item = update_backlog_item(item_id, {"status": payload.get("status", "Draft")})
    if not item:
        return jsonify({"error": "Backlog item not found."}), 404
    return jsonify({"item": item}), 200


@api_bp.post("/backlog/<item_id>/publish")
def publish_backlog_item(item_id: str):
    item = get_backlog_item(item_id)
    if not item:
        return jsonify({"error": "Backlog item not found."}), 404
    if item.get("status") == "Published":
        return jsonify({"error": "Backlog item is already published. Duplicate it before publishing again."}), 409

    payload = request.get_json(silent=True) or {}
    project_key = (payload.get("project_key") or item.get("project_key") or "").strip()
    if not project_key:
        return jsonify({"error": "Project key is required."}), 400

    try:
        result = create_story_and_subtasks(project_key, item.get("draft") or {}, issue_type=((item.get("draft") or {}).get("story") or {}).get("issue_type") or "Story")
        updated = mark_backlog_published(item_id, result)
        record_jira_creation(project_key=project_key, draft=item.get("draft") or {}, jira_result=result)
        return jsonify({"item": updated, "jira_result": result}), 201
    except JiraConfigError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500




@api_bp.get("/backlog/map")
def backlog_map():
    return jsonify(build_backlog_mind_map()), 200

@api_bp.get("/history")
def history():
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"items": list_history(limit=limit)}), 200


@api_bp.delete("/history")
def delete_history():
    clear_history()
    return jsonify({"status": "cleared"}), 200
