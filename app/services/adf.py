def paragraph(text: str) -> dict:
    return {
        "type": "paragraph",
        "content": [{"type": "text", "text": str(text)}] if text else [],
    }


def heading(text: str, level: int = 3) -> dict:
    return {
        "type": "heading",
        "attrs": {"level": level},
        "content": [{"type": "text", "text": text}],
    }


def bullet_list(items: list[str]) -> dict:
    if not items:
        items = ["Not defined"]

    return {
        "type": "bulletList",
        "content": [
            {
                "type": "listItem",
                "content": [paragraph(item)],
            }
            for item in items
        ],
    }


def story_to_adf(story: dict) -> dict:
    sprint_fit = story.get("sprint_fit", {})
    content = [
        heading("Description", 3),
        paragraph(story.get("description", "")),
        heading("Acceptance Criteria", 3),
        bullet_list(story.get("acceptance_criteria", [])),
        heading("Definition of Done", 3),
        bullet_list(story.get("definition_of_done", [])),
        heading("Deliverables", 3),
        bullet_list(story.get("deliverables", [])),
        heading("Implementation Notes", 3),
        bullet_list(story.get("implementation_notes", [])),
        heading("Sprint Fit", 3),
        bullet_list(
            [
                f"Fits in one sprint: {sprint_fit.get('fits_in_one_sprint', True)}",
                f"Risk level: {sprint_fit.get('risk_level', 'medium')}",
                f"Reason: {sprint_fit.get('reason', '')}",
            ]
        ),
    ]
    return {"type": "doc", "version": 1, "content": content}


def subtask_to_adf(subtask: dict) -> dict:
    content = [
        heading("Description", 3),
        paragraph(subtask.get("description", "")),
        heading("Acceptance Criteria", 3),
        bullet_list(subtask.get("acceptance_criteria", [])),
        heading("Definition of Done", 3),
        bullet_list(subtask.get("definition_of_done", [])),
        heading("Deliverables", 3),
        bullet_list(subtask.get("deliverables", [])),
        heading("Size", 3),
        paragraph(subtask.get("size", "M")),
    ]
    return {"type": "doc", "version": 1, "content": content}
