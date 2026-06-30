from app.schemas.jira_story import GeneratedStory, GeneratedSubtask


def _render_list(items: list[str]) -> str:
    if not items:
        return "- Not defined"

    return "\n".join(f"- {item}" for item in items)


def render_story_description(story: GeneratedStory) -> str:
    sections = [
        "## Description",
        story.description or "Not defined",
        "",
        "## Acceptance Criteria",
        _render_list(story.acceptance_criteria),
        "",
        "## Definition of Done",
        _render_list(story.definition_of_done),
        "",
        "## Deliverables",
        _render_list(story.deliverables),
    ]

    if story.implementation_notes:
        sections.extend(
            [
                "",
                "## Implementation Notes",
                _render_list(story.implementation_notes),
            ]
        )

    sections.extend(
        [
            "",
            "## Sprint Fit",
            f"- Fits in one sprint: {story.sprint_fit.fits_in_one_sprint}",
            f"- Risk level: {story.sprint_fit.risk_level}",
            f"- Reason: {story.sprint_fit.reason}",
        ]
    )

    return "\n".join(sections)


def render_subtask_description(subtask: GeneratedSubtask) -> str:
    sections = [
        "## Description",
        subtask.description or "Not defined",
        "",
        "## Acceptance Criteria",
        _render_list(subtask.acceptance_criteria),
        "",
        "## Definition of Done",
        _render_list(subtask.definition_of_done),
        "",
        "## Deliverables",
        _render_list(subtask.deliverables),
        "",
        "## Size",
        subtask.size,
    ]

    return "\n".join(sections)