from flask import Blueprint, current_app, redirect, render_template, request, url_for

from app.services.history_service import clear_history, list_history, record_jira_creation
from app.services.backlog_service import (
    BACKLOG_STATUSES,
    create_backlog_item,
    delete_backlog_item,
    duplicate_backlog_item,
    get_backlog_children,
    get_backlog_item,
    list_backlog_items,
    build_backlog_mind_map,
    mark_backlog_published,
    update_backlog_item,
)
from app.services.analytics_service import dashboard_metrics
from app.services.jira_service import JiraConfigError, create_story_and_subtasks
from app.services.template_service import (
    available_generation_modes,
    available_implementation_profiles,
    available_issue_types,
    available_story_intents,
)

web_bp = Blueprint("web", __name__)


def _app_status() -> dict:
    jira_required = [
        "ATLASSIAN_BASE_URL",
        "ATLASSIAN_EMAIL",
        "ATLASSIAN_API_TOKEN",
    ]
    jira_ready = all(bool(current_app.config.get(item)) for item in jira_required)
    ai_ready = bool(current_app.config.get("AI_API_KEY"))

    return {
        "ai_ready": ai_ready,
        "jira_ready": jira_ready,
        "jira_message": "Jira Create ready" if jira_ready else "Jira Create requires .env",
        "default_project": current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
        "ai_model": current_app.config.get("AI_MODEL", "not configured"),
        "atlassian_base_url": current_app.config.get("ATLASSIAN_BASE_URL", "not configured"),
    }


def _split_history_entries() -> tuple[list[dict], list[dict]]:
    """Return created Jira entries and generated prompt entries.

    Supports both the older history event names and the newer ones introduced
    during the UI iterations.
    """

    entries = list_history(limit=300)

    created_event_types = {
        "jira_created",
        "created_story",
        "jira_creation",
        "created_issues",
    }
    prompt_event_types = {
        "draft_generated",
        "prompt_generated",
        "generated_draft",
    }

    created_entries = []
    prompt_entries = []

    for entry in entries:
        event_type = entry.get("event_type", "")

        if event_type in created_event_types or entry.get("jira_result") or entry.get("jira_story_key"):
            created_entries.append(entry)
            continue

        if event_type in prompt_event_types or entry.get("draft"):
            prompt_entries.append(entry)
            continue

        # Unknown records are still useful, so show them under Prompt History.
        prompt_entries.append(entry)

    return created_entries, prompt_entries


def _text_to_list(value: str) -> list[str]:
    return [line.strip() for line in (value or "").splitlines() if line.strip()]


def _update_draft_from_form(item: dict) -> dict:
    draft = dict(item.get("draft") or {})
    story = dict(draft.get("story") or {})

    story["issue_type"] = request.form.get("issue_type", story.get("issue_type", "Story")).strip() or "Story"
    story["summary"] = request.form.get("summary", story.get("summary", "")).strip()
    story["description"] = request.form.get("story_description", story.get("description", "")).strip()
    story["acceptance_criteria"] = _text_to_list(request.form.get("acceptance_criteria", ""))
    story["definition_of_done"] = _text_to_list(request.form.get("definition_of_done", ""))
    story["deliverables"] = _text_to_list(request.form.get("deliverables", ""))
    story["implementation_notes"] = _text_to_list(request.form.get("implementation_notes", ""))

    draft["story"] = story
    is_epic_flow = story.get("issue_type") == "Epic" or request.form.get("generation_mode", item.get("generation_mode", "single_story")) == "epic_breakdown"
    for child in draft.get("subtasks") or []:
        if isinstance(child, dict):
            child["issue_type"] = "Story" if is_epic_flow else "Sub-task"
    return draft


@web_bp.get("/")
def index():
    return redirect(url_for("web.generate_page"))


@web_bp.get("/dashboard")
def dashboard():
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        status=_app_status(),
        ai_ready=bool(current_app.config.get("AI_API_KEY")),
        jira_ready=all(
            bool(current_app.config.get(item))
            for item in ["ATLASSIAN_BASE_URL", "ATLASSIAN_EMAIL", "ATLASSIAN_API_TOKEN"]
        ),
        story_intents=available_story_intents(),
        generation_modes=available_generation_modes(),
        implementation_profiles=available_implementation_profiles(),
        metrics=dashboard_metrics(),
    )


@web_bp.get("/generate")
def generate_page():
    return render_template(
        "generate.html",
        active_page="generate",
        status=_app_status(),
        generation_modes=available_generation_modes(),
        issue_types=available_issue_types(),
        story_intents=available_story_intents(),
        implementation_profiles=available_implementation_profiles(),
        default_project=current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
        default_project_key=request.args.get("project_key") or current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
        selected_issue_type=request.args.get("issue_type") or current_app.config.get("JIRA_STORY_ISSUE_TYPE", "Story"),
        selected_generation_mode=request.args.get("generation_mode") or "single_story",
        selected_story_intent=request.args.get("story_intent") or "technical_delivery",
        selected_implementation_profile=request.args.get("implementation_profile") or "auto",
        prefill_description=request.args.get("description") or "",
    )


@web_bp.get("/templates")
def templates_page():
    intent_descriptions = {
        "technical_delivery": "General technical delivery work with concrete implementation, validation and deliverables.",
        "terraform_iac_delivery": "Infrastructure-as-code delivery focused on Terraform modules, backends, variables, outputs and validation.",
        "finops_feature": "Cost allocation, billing dimensions, labels/tags, cost reporting and FinOps governance.",
        "learning_enablement": "Learning, practice, documentation, enablement and follow-up delivery identification.",
    }
    profile_descriptions = {
        "auto": "Let StoryForge infer the profile from the request.",
        "terraform_iac": "Terraform, IaC modules, provider configuration, backends, tfvars, plan/validate outputs.",
        "api_sdk": "API contracts, SDK usage, authentication, request/response mapping and integration validation.",
        "database_sql": "Schema, migrations, SQL queries, data model, validation and database deliverables.",
        "jenkins_cicd": "Pipelines, stages, credentials, execution assumptions, validation and CI/CD documentation.",
        "ui_frontend": "Pages, forms, user interactions, validation, display logic and frontend deliverables.",
        "monitoring_reporting": "Metrics, dashboards, reports, alerts, evidence and operational visibility.",
        "backup_platform": "PPDM/DDVE, backup platform readiness, backup data path, management path and backup validation.",
        "mixed": "Multiple implementation areas when one profile would be too narrow.",
    }
    return render_template(
        "templates.html",
        active_page="templates",
        status=_app_status(),
        story_intents=available_story_intents(),
        implementation_profiles=available_implementation_profiles(),
        intent_descriptions=intent_descriptions,
        profile_descriptions=profile_descriptions,
    )


@web_bp.get("/projects")
def projects_page():
    return render_template(
        "projects.html",
        active_page="projects",
        status=_app_status(),
        default_project=current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
        default_project_key=current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
    )


@web_bp.get("/history")
def history_page():
    created_entries, prompt_entries = _split_history_entries()
    active_tab = request.args.get("tab", "prompts")

    if active_tab not in {"created", "prompts"}:
        active_tab = "prompts"

    return render_template(
        "history.html",
        active_page="history",
        status=_app_status(),
        active_tab=active_tab,
        created_entries=created_entries,
        prompt_entries=prompt_entries,
    )


@web_bp.post("/history/clear")
def clear_history_page():
    clear_history()
    return redirect("/history")


@web_bp.get("/backlog")
def backlog_page():
    status_filter = request.args.get("status", "").strip()
    items = list_backlog_items(status=status_filter or None, limit=300)
    return render_template(
        "backlog.html",
        active_page="backlog",
        status=_app_status(),
        backlog_items=items,
        backlog_statuses=sorted(BACKLOG_STATUSES),
        status_filter=status_filter,
    )


@web_bp.get("/map")
def mindmap_page():
    return render_template(
        "mindmap.html",
        active_page="map",
        status=_app_status(),
        mind_map=build_backlog_mind_map(),
    )


@web_bp.get("/backlog/<item_id>")
def backlog_item_page(item_id: str):
    item = get_backlog_item(item_id)
    if not item:
        return redirect(url_for("web.backlog_page"))

    return render_template(
        "backlog_item.html",
        active_page="backlog",
        status=_app_status(),
        item=item,
        parent_item=get_backlog_item(item.get("parent_id")) if item.get("parent_id") else None,
        child_items=get_backlog_children(item_id),
        backlog_statuses=sorted(BACKLOG_STATUSES),
        issue_types=available_issue_types(),
        default_project=current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", ""),
    )


@web_bp.post("/backlog/<item_id>/update")
def update_backlog_item_page(item_id: str):
    item = get_backlog_item(item_id)
    if not item:
        return redirect(url_for("web.backlog_page"))

    draft = _update_draft_from_form(item)
    update_backlog_item(
        item_id,
        {
            "project_key": request.form.get("project_key", item.get("project_key", "")).strip(),
            "description": request.form.get("description", item.get("description", "")).strip(),
            "story_intent": request.form.get("story_intent", item.get("story_intent", "technical_delivery")),
            "implementation_profile": request.form.get("implementation_profile", item.get("implementation_profile", "auto")),
            "generation_mode": request.form.get("generation_mode", item.get("generation_mode", "single_story")),
            "status": request.form.get("status", item.get("status", "Draft")),
            "draft": draft,
        },
    )
    return redirect(url_for("web.backlog_item_page", item_id=item_id))


@web_bp.post("/backlog/<item_id>/publish")
def publish_backlog_item_page(item_id: str):
    item = get_backlog_item(item_id)
    if not item:
        return redirect(url_for("web.backlog_page"))

    if item.get("status") == "Published":
        return redirect(url_for("web.backlog_item_page", item_id=item_id))

    project_key = request.form.get("project_key", item.get("project_key", "")).strip()
    if not project_key:
        project_key = current_app.config.get("JIRA_DEFAULT_PROJECT_KEY", "")

    try:
        result = create_story_and_subtasks(project_key, item.get("draft") or {}, issue_type=(item.get("draft") or {}).get("story", {}).get("issue_type") or "Story")
        mark_backlog_published(item_id, result)
        record_jira_creation(project_key=project_key, draft=item.get("draft") or {}, jira_result=result)
    except JiraConfigError as exc:
        current_app.logger.warning("Backlog publish failed due to Jira config: %s", exc)
    except Exception as exc:  # pragma: no cover - surfaced through logs/UI state in this MVP
        current_app.logger.exception("Backlog publish failed: %s", exc)

    return redirect(url_for("web.backlog_item_page", item_id=item_id))


@web_bp.post("/backlog/<item_id>/archive")
def archive_backlog_item_page(item_id: str):
    update_backlog_item(item_id, {"status": "Archived"})
    return redirect(url_for("web.backlog_page"))


@web_bp.post("/backlog/<item_id>/duplicate")
def duplicate_backlog_item_page(item_id: str):
    duplicate = duplicate_backlog_item(item_id)
    if not duplicate:
        return redirect(url_for("web.backlog_page"))
    return redirect(url_for("web.backlog_item_page", item_id=duplicate["id"]))


@web_bp.post("/backlog/<item_id>/delete")
def delete_backlog_item_page(item_id: str):
    delete_backlog_item(item_id)
    return redirect(url_for("web.backlog_page"))


@web_bp.get("/settings")
def settings_page():
    env_settings = [
        ("AI_API_KEY", bool(current_app.config.get("AI_API_KEY")), "AI draft generation"),
        ("AI_MODEL", bool(current_app.config.get("AI_MODEL")), "AI model name"),
        ("ATLASSIAN_BASE_URL", bool(current_app.config.get("ATLASSIAN_BASE_URL")), "Jira base URL"),
        ("ATLASSIAN_EMAIL", bool(current_app.config.get("ATLASSIAN_EMAIL")), "Atlassian account email"),
        ("ATLASSIAN_API_TOKEN", bool(current_app.config.get("ATLASSIAN_API_TOKEN")), "Atlassian API token"),
        ("JIRA_DEFAULT_PROJECT_KEY", bool(current_app.config.get("JIRA_DEFAULT_PROJECT_KEY")), "Default Jira project"),
        ("JIRA_STORY_ISSUE_TYPE", bool(current_app.config.get("JIRA_STORY_ISSUE_TYPE")), "Parent Story issue type"),
        ("JIRA_SUBTASK_ISSUE_TYPE", bool(current_app.config.get("JIRA_SUBTASK_ISSUE_TYPE")), "Sub-task issue type"),
        ("JIRA_CREATE_ENABLED", bool(current_app.config.get("JIRA_CREATE_ENABLED")), "Real Jira create enabled"),
        ("JIRA_DRY_RUN", bool(current_app.config.get("JIRA_DRY_RUN")), "Dry-run mode"),
        ("JIRA_DEFAULT_LABELS", bool(current_app.config.get("JIRA_DEFAULT_LABELS")), "Default Jira labels"),
        ("JIRA_STORY_POINTS_FIELD", bool(current_app.config.get("JIRA_STORY_POINTS_FIELD")), "Story Points custom field"),
        ("JIRA_EXTERNAL_REFERENCE_FIELD", bool(current_app.config.get("JIRA_EXTERNAL_REFERENCE_FIELD")), "External System Reference field"),
    ]

    return render_template(
        "settings.html",
        active_page="settings",
        status=_app_status(),
        env_settings=env_settings,
        config=current_app.config,
    )
