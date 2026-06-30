# 📘 StoryForge

StoryForge is a small web-based AI-assisted Jira Story builder.

It helps turn rough delivery ideas into structured, reviewable Jira Stories and attached Sub-tasks, with a strong focus on **sprint-sized scope**, **requirement readiness**, **architecture review notes**, and **human approval before Jira creation**.

StoryForge is not intended to replace Product Owners, Scrum Masters, Solution Architects, or engineers. It is designed to help them avoid vague Jira work items, missing assumptions, and oversized implementation requests.

---

# 📘 Overview

StoryForge provides a lightweight Flask UI for generating Jira-ready work items from a high-level request.

Core capabilities include:

- AI-assisted Jira Story generation.
- Attached Sub-task generation.
- Story Intent selection.
- Implementation Profile selection.
- Story Readiness / Requirement Quality check.
- Risk and Sprint Fit explanation.
- Architecture & Delivery Recommendations.
- Sub-task watch-outs.
- Prompt history and created issue history using SQLite.
- Local Backlog staging area for generated drafts before Jira publication.
- Jira Cloud Story + Sub-task creation through Atlassian REST API v3.
- Local deterministic fallback generation when no AI API key is configured.

The main goal is simple:

> Generate better Jira work, but do not invent missing implementation detail.

If a request is too vague, too broad, or too large for one sprint, StoryForge should flag it and guide the user toward a discovery or clarification Story instead of fabricating an implementation plan.

---

# ✨ Main Features

## Story Readiness Check

StoryForge evaluates whether a request is ready for sprint-sized Story generation.

Readiness levels:

- `not_ready` — the request is too vague, too broad, or closer to an Epic/Feature.
- `needs_clarification` — the request can become a Story, but important boundaries are missing.
- `ready` — the request is sufficiently bounded for a sprint-sized draft.

The readiness panel can show:

- missing information
- assumptions
- readiness reason
- recommended action
- suggested generation mode

## Risk & Sprint Fit

StoryForge keeps Stories aligned with Agile delivery expectations.

A generated Story should fit into one sprint. If not, StoryForge should highlight the risk and recommend splitting the work.

Risk levels:

- `low` — clear, small scope, few dependencies
- `medium` — feasible, but needs scope control
- `high` — likely too broad or dependent on multiple systems/teams

## Architecture & Delivery Recommendations

StoryForge adds review notes that help identify what may have been forgotten before implementation starts.

Examples:

- architecture considerations
- dependency notes
- scope warnings
- questions to clarify
- recommended follow-up Stories

Each Sub-task can also include practical watch-outs.

## Local Backlog

StoryForge can save generated drafts into a local SQLite-backed backlog before creating anything in Jira.

The intended flow is:

```text
Prompt / Idea
   ↓
AI-generated draft
   ↓
Local StoryForge Backlog
   ↓
Review / edit / mark ready
   ↓
Publish selected item to Jira
```

Local backlog statuses:

- `Draft`
- `Needs Refinement`
- `Ready to Publish`
- `Published`
- `Rejected`
- `Archived`

This keeps Jira as the external system of record while allowing StoryForge to act as a safe staging and refinement workspace. No local backlog item is published to Jira unless the user explicitly clicks **Publish to Jira**.

## Story Intent and Implementation Profile

StoryForge separates the **purpose** of the work from the **technical area**.

Story Intent examples:

- Technical Delivery Story
- Terraform / IaC Story
- FinOps Feature Story
- Learning Enablement Story

Implementation Profile examples:

- Auto-detect
- Terraform / IaC
- API / SDK
- Database / SQL
- Jenkins / CI-CD
- UI / Frontend
- Monitoring / Reporting
- Backup Platform
- Mixed / Multiple Areas

This split helps avoid a common problem where technology keywords hijack the generated Story.

For example, a FinOps Story that mentions Terraform should not automatically become a generic infrastructure deployment Story.

---

# 📦 Project Structure

```text
StoryForge/
├── app/
│   ├── routes/
│   │   ├── api.py
│   │   └── web.py
│   ├── schemas/
│   │   └── jira_story.py
│   ├── services/
│   │   ├── adf.py
│   │   ├── generator.py
│   │   ├── history_service.py
│   │   ├── issue_renderer.py
│   │   ├── jira_service.py
│   │   └── template_service.py
│   ├── static/
│   │   ├── css/
│   │   ├── img/
│   │   └── js/
│   └── templates/
├── data/
│   └── storyforge.db
├── docs/
├── .env.example
├── requirements.txt
└── run.py
```

---

# 🚀 Usage

## 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 2. Install dependencies

```bash
pip install -r requirements.txt
```

## 3. Create local configuration

```bash
cp .env.example .env
```

Update `.env` with your local configuration.

## 4. Run StoryForge

```bash
python run.py
```

Open:

```text
http://localhost:5000
```

Or from another machine on the same network:

```text
http://<server-ip>:5000
```

---

# 🛠 Configuration

StoryForge uses environment variables loaded from `.env`.

## Flask

```env
FLASK_ENV=development
FLASK_DEBUG=true
SECRET_KEY=change-me-local-dev-secret
```

## Atlassian / Jira Cloud

```env
ATLASSIAN_BASE_URL=https://your-domain.atlassian.net
ATLASSIAN_EMAIL=your.email@example.com
ATLASSIAN_API_TOKEN=your-atlassian-api-token
JIRA_DEFAULT_PROJECT_KEY=DEMO
JIRA_STORY_ISSUE_TYPE=Story
JIRA_SUBTASK_ISSUE_TYPE=Sub-task
```

## OpenAI-compatible AI API

```env
AI_API_BASE_URL=https://api.openai.com/v1
AI_API_KEY=your-ai-api-key
AI_MODEL=gpt-4o-mini
```

If `AI_API_KEY` is not configured, StoryForge uses a local deterministic fallback generator.

## Local History

```env
STORYFORGE_SQLITE_DB=data/storyforge.db
```

The history database is local and should not be committed if it contains generated work items, prompts, project names, customer details, or operational context.

---

# 🔌 Jira Creation Flow

StoryForge creates Jira issues in this order:

1. Create the parent Story.
2. Read the returned Story key.
3. Create each Sub-task with `parent.key` set to the created Story key.
4. Return created issue keys to the UI.
5. Store creation history locally.

The Jira description uses Atlassian Document Format through the internal ADF renderer.

---

# 🧠 AI Behavior

StoryForge uses AI for drafting, not for automatic approval.

The generator is expected to:

- keep Stories sprint-sized
- avoid invented implementation details
- flag vague requirements
- preserve named technologies from the user input
- produce requirement readiness information
- explain risk and sprint fit
- provide architecture and delivery review notes
- generate actionable Sub-tasks

If the input is too broad, StoryForge should prefer a discovery or clarification Story.

Example of a vague request:

```text
deploy Dell PPDM in AWS using Terraform and n8n
```

This should not automatically become a full implementation Story. StoryForge should identify missing scope such as AWS environment, PPDM deployment method, n8n responsibility, validation evidence, and in-scope/out-of-scope boundaries.

---

# 🧪 Validation

Before creating a Pull Request, run at least:

```bash
python -m compileall app
```

Recommended local smoke checks:

```bash
python run.py
```

Then verify:

- `/generate` loads
- a draft can be generated
- Story Readiness Check appears
- Risk & Sprint Fit appears
- Architecture & Delivery Recommendations appear
- History records new drafts
- Jira creation is tested only with safe credentials and appropriate project permissions

---

# 🔖 Branching, Tags & Versioning

Recommended branch model:

```text
main        protected public/stable branch
develop     integration branch
feature/*   feature work
fix/*       bug fixes
docs/*      documentation-only changes
chore/*     maintenance changes
ci/*        CI/CD changes
```

Preferred contribution flow:

```text
feature/* -> develop -> main
```

External Pull Requests should target `develop` unless the change is an urgent hotfix.

Suggested first public tag:

```text
v0.1.0
```

Recommended versioning:

```text
vMAJOR.MINOR.PATCH
```

Examples:

```text
v0.1.0   initial public MVP
v0.2.0   new feature
v0.2.1   bug fix
```

---

# 🖼 Frontend Details

The UI is a cheerful light-themed Flask/Jinja application.

Current areas:

- Dashboard
- Generate
- Templates
- Projects
- History
- Settings

The UI includes generated image assets under:

```text
app/static/img/
```

These images are part of the user interface and should be treated as project assets.

---

# 🔐 Security Notes

Do not commit:

- `.env`
- Atlassian API tokens
- AI provider API keys
- generated customer/client prompts
- local SQLite history with sensitive content
- screenshots containing secrets or client data

See [`SECURITY.md`](SECURITY.md) for details.

---

# 👥 Contributors

StoryForge is currently maintained by Alexandru Raul.

AI tools may be used to support development, documentation, review, and refactoring, but all changes must remain human-reviewed before merge.

See [`AGENTS.md`](AGENTS.md) for AI-assisted contribution rules.

---

# 📄 License

StoryForge is licensed under the **GNU Affero General Public License v3.0 or later**.

This means that if you modify StoryForge and make it available to users over a network, you must make the corresponding source code available under the same license terms.

## Branding and Trademarks

The StoryForge name, logo, screenshots, visual identity, and project branding are not licensed for use in derivative products, hosted services, commercial offerings, modified distributions, or consulting packages without written permission from Alexandru Raul.

Forks and derivative projects should use a clearly different name and branding unless written permission is granted.

Commercial licensing, private deployments, and alternative licensing terms may be discussed separately with the author.

See also:

- [`LICENSE`](LICENSE)
- [`NOTICE`](NOTICE)
- [`TRADEMARKS.md`](TRADEMARKS.md)

## Local Backlog Dashboard & Token Usage

StoryForge now records token usage for each generated draft. When the configured AI provider returns a `usage` object, StoryForge stores provider-reported `prompt_tokens`, `completion_tokens`, and `total_tokens`. If the local fallback generator is used, StoryForge stores an estimated token count so the dashboard remains populated during offline development.

Generated token usage is visible in:

- the Generate page immediately after each generation;
- the Local Backlog list and item detail pages after saving a draft;
- the Dashboard token summary and recent generation activity.

The dashboard is populated from the local SQLite history and backlog stores. Local runtime data lives under `data/` and should not be committed.
