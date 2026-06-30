# GitHub Repository Metadata

Use this file as a reference when preparing the public GitHub repository settings.

---

## About

```text
AI-assisted Jira Story and Sub-task generator with sprint-readiness, requirement readiness, and architecture review checks.
```

Alternative shorter version:

```text
AI-assisted Jira Story builder with requirement readiness, risk review, and Jira Cloud integration.
```

---

## Topics / Tags

Recommended GitHub topics:

```text
ai
jira
atlassian
flask
python
agile
scrum
story-generator
subtask-generator
requirements-engineering
ai-agents
project-management
developer-tools
automation
agpl-3
open-source
```

Alternative technical set:

```text
python
flask
jira
atlassian
ai
llm
agile
scrum
requirements
story-generation
delivery-planning
automation
agpl-3
```

---

## Website

If no public website exists yet, leave the repository website field empty.

If StoryForge later gets a public page, use that project page URL.

---

## License

```text
AGPL-3.0-or-later
```

StoryForge is licensed under the GNU Affero General Public License v3.0 or later.

The StoryForge name, logo, screenshots, visual identity, and project branding are not licensed for use in derivative products, hosted services, commercial offerings, modified distributions, or consulting packages without written permission from Alexandru Raul.

Forks and derivative projects should use a clearly different name and branding unless written permission is granted.

Commercial licensing, private deployments, and alternative licensing terms may be discussed separately with the author.

---

## Suggested Release Tag

```text
v0.1.0
```

---

## Suggested Repository Description

```text
AI-assisted Jira Story and Sub-task generator focused on sprint-sized delivery, requirement readiness, and architecture review notes.
```

---

## Suggested Social Preview Text

```text
Turn rough delivery ideas into structured, reviewable Jira work items with AI-assisted refinement, readiness checks, backlog staging, and controlled Jira publishing.
```

---

## Public Positioning

```text
StoryForge helps teams create better Jira work items. It does not replace Product Owners, Scrum Masters, Solution Architects, Product Managers, Business Analysts, or engineers. It helps structure unclear input, identify missing context, and keep generated work reviewable before it reaches Jira.
```

---

## Repository Visibility Checklist

Before making the repository public, confirm that the public copy does not include:

```text
.env
.env.*
real API keys
real Atlassian tokens
real AI provider keys
local SQLite databases
local backlog JSON files
local history JSON files
customer or client data
internal project keys
internal company URLs
screenshots containing sensitive data
__pycache__ directories
compiled Python files
```

Expected safe local runtime files should be ignored by Git:

```text
data/storyforge.db
data/storyforge_backlog.json
data/storyforge_history.json
```

The public repository may keep the `data/` directory only through:

```text
data/.gitkeep
```

---

## Suggested GitHub About Settings

Repository description:

```text
AI-assisted Jira Story and Sub-task generator focused on sprint-sized delivery, requirement readiness, and architecture review notes.
```

Website:

```text
Leave empty unless a public StoryForge page exists.
```

Topics:

```text
ai, jira, atlassian, flask, python, agile, scrum, requirements-engineering, ai-agents, developer-tools, automation, agpl-3
```

---

## Suggested First Public Release

Release tag:

```text
v0.1.0
```

Release title:

```text
StoryForge v0.1.0 - Initial Open Source Release
```

Release summary:

```text
Initial public release of StoryForge, an AI-assisted Jira work item generator focused on requirement readiness, sprint-sized delivery, local backlog staging, and controlled Jira publishing.
```

Suggested release notes:

```markdown
## Highlights

- Generate structured Jira Stories, Tasks, Epics, and Sub-tasks from rough delivery input.
- Review requirement readiness before creating Jira issues.
- Use generation modes for single items, sprint backlog planning, epic breakdown, and refinement questions.
- Save generated drafts to a local backlog before publishing to Jira.
- Track generation history and token usage locally.
- Publish reviewed work items to Jira Cloud through controlled user action.
- Use local fallback generation when no AI provider key is configured.

## License

StoryForge is licensed under AGPL-3.0-or-later.

The StoryForge name, logo, screenshots, visual identity, and branding are not licensed for derivative products, hosted services, or modified distributions without written permission.
```
