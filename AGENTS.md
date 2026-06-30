# AGENTS.md

This repository may be developed with help from AI tools, but it remains a human-owned project.

StoryForge is an AI-assisted Jira Story and Sub-task generator. Because it can influence delivery planning and create real Jira issues, AI-generated changes must be reviewed carefully.

---

## Ownership

StoryForge is maintained by Alexandru Raul.

AI tools may assist with:

- code generation
- refactoring
- documentation
- prompt design
- test planning
- UI copy
- review notes
- troubleshooting

AI tools must not be treated as final authority.

The human maintainer owns:

- architecture decisions
- security decisions
- merge decisions
- release decisions
- Jira creation behavior
- public repository content

---

## Core Product Principles

Agents working on this repository must preserve these principles:

1. **Human review first**  
   StoryForge generates drafts. It must not imply that AI output is automatically correct.

2. **Sprint-sized Stories**  
   Generated implementation Stories should fit into one sprint. Oversized requests should be split or turned into discovery/clarification work.

3. **Do not invent missing requirements**  
   If the input is vague, StoryForge should flag missing information instead of fabricating architecture or implementation details.

4. **Requirement Quality matters**  
   The Story Readiness Check is a core feature, not decorative UI.

5. **Review notes must be useful**  
   Architecture and delivery recommendations should be concrete, contextual, and actionable.

6. **Jira creation must be controlled**  
   The user must review generated content before creating Jira issues.

---

## AI-Assisted Development Rules

When using AI or code agents:

- inspect the existing code before changing it
- keep changes small and reviewable
- avoid unrelated refactoring
- preserve current route names and element IDs unless intentionally changing UI behavior
- do not remove existing safety checks
- do not weaken schema validation
- do not bypass Pydantic validation
- do not hide errors silently
- do not commit generated history, secrets, or local runtime files

---

## Required Validation

Before proposing a change, run:

```bash
python -m compileall app
```

For UI changes, also run the app locally:

```bash
python run.py
```

Then verify the affected page manually.

For generator changes, verify that generated drafts still include:

- `story`
- `subtasks`
- `follow_up_stories`
- `requirement_quality`
- `sprint_fit`
- `story.review_notes`
- `subtasks[].review_notes`

---

## Prompt and Generator Rules

Changes to `app/services/generator.py` must preserve the following behavior:

- output must be valid JSON
- generated content must be in English
- vague requests must not be treated as complete implementation specifications
- named technologies from the prompt must not be silently dropped
- Story Intent and Implementation Profile must remain separate concepts
- broad requests should produce follow-up Stories or discovery/clarification work
- review notes must contain useful architecture, dependency, scope, and clarification guidance

Do not change the prompt in a way that encourages fabrication.

---

## Schema Rules

Changes to `app/schemas/jira_story.py` must preserve compatibility with the UI and API.

Do not remove fields without updating:

- generator prompt
- API response handling
- `app/static/js/app.js`
- `app/templates/generate.html`
- `app/templates/history.html`
- Jira ADF rendering
- history rendering

Important fields:

```text
requirement_quality
story.sprint_fit
story.review_notes
subtasks[].review_notes
follow_up_stories
```

---

## Security Rules for Agents

Agents must never:

- commit `.env`
- commit API tokens
- commit generated history with sensitive content
- include customer/client data in examples
- expose internal project data in public documentation
- add telemetry without explicit approval
- send prompts to external services without clear configuration

---

## Contribution Style

Use clear commit messages.

Preferred branch names:

```text
feature/<short-name>
fix/<short-name>
docs/<short-name>
chore/<short-name>
ci/<short-name>
```

Preferred commit style:

```text
Add Story readiness quality gate
Fix Jira history rendering
Update public repository documentation
```

Conventional Commits are welcome but not mandatory.

---

## Final Note

StoryForge should behave like a careful delivery reviewer, not a confident guesser.

When in doubt, ask for clarification, generate a discovery Story, or recommend a follow-up item.
