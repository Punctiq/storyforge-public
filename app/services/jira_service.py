import requests
from flask import current_app
from .adf import story_to_adf, subtask_to_adf


class JiraConfigError(RuntimeError):
    pass


def _auth():
    email = current_app.config.get("ATLASSIAN_EMAIL")
    token = current_app.config.get("ATLASSIAN_API_TOKEN")
    base_url = current_app.config.get("ATLASSIAN_BASE_URL")
    if not email or not token or not base_url:
        raise JiraConfigError("Missing ATLASSIAN_BASE_URL, ATLASSIAN_EMAIL or ATLASSIAN_API_TOKEN in .env")
    return base_url, (email, token)


def create_issue(fields: dict) -> dict:
    base_url, auth = _auth()
    url = f"{base_url}/rest/api/3/issue"
    response = requests.post(
        url,
        auth=auth,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        json={"fields": fields},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def create_story_and_subtasks(project_key: str, draft: dict, issue_type: str | None = None) -> dict:
    configured_story_issue_type = current_app.config["JIRA_STORY_ISSUE_TYPE"]
    subtask_issue_type = current_app.config["JIRA_SUBTASK_ISSUE_TYPE"]

    story = draft["story"]
    story_issue_type = issue_type or story.get("issue_type") or configured_story_issue_type or "Story"
    parent = create_issue(
        {
            "project": {"key": project_key},
            "summary": story["summary"],
            "description": story_to_adf(story),
            "issuetype": {"name": story_issue_type},
        }
    )

    created_subtasks = []
    created_child_issues = []
    is_epic_parent = str(story_issue_type).strip().lower() == "epic"

    for subtask in draft.get("subtasks", [])[:6]:
        if is_epic_parent:
            # Safe MVP behavior: publishing an Epic creates only the Epic.
            # Generated child Stories are stored/reviewed as separate local backlog items
            # and can be published independently after refinement.
            continue
        else:
            created_subtasks.append(
                create_issue(
                    {
                        "project": {"key": project_key},
                        "parent": {"key": parent["key"]},
                        "summary": subtask["summary"],
                        "description": subtask_to_adf(subtask),
                        "issuetype": {"name": subtask_issue_type},
                    }
                )
            )

    return {"story": parent, "subtasks": created_subtasks, "child_issues": created_child_issues}
