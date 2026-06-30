# Contributing to StoryForge

Thank you for your interest in contributing to StoryForge.

StoryForge is a small AI-assisted Jira Story and Sub-task generator focused on sprint-sized delivery, requirement readiness, architecture review notes, and controlled Jira creation.

---

## Branching Model

This repository uses a simple protected-branch workflow.

```text
main        public/stable branch
develop     integration branch
feature/*   feature branches
fix/*       bug fix branches
docs/*      documentation branches
chore/*     maintenance branches
ci/*        CI/CD branches
```

Preferred flow:

```text
feature/* -> develop -> main
```

External Pull Requests should target `develop`.

Do not open Pull Requests directly to `main` unless the maintainer explicitly asks for a hotfix.

---

## Local Development

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create local environment configuration:

```bash
cp .env.example .env
```

Run locally:

```bash
python run.py
```

Open:

```text
http://localhost:5000
```

---

## Required Checks

Before opening a Pull Request, run:

```bash
python -m compileall app
```

For UI or behavior changes, also run:

```bash
python run.py
```

Then manually verify the affected flow.

Recommended smoke checks:

- Generate page loads.
- Draft generation works.
- Story Readiness Check is displayed.
- Risk & Sprint Fit is displayed.
- Architecture & Delivery Recommendations are displayed.
- Sub-task watch-outs are displayed.
- History shows newly generated drafts.
- Jira creation is tested only against a safe Jira project.

---

## Pull Request Guidelines

A good Pull Request should include:

- clear title
- short summary
- what changed
- why it changed
- how it was validated
- screenshots for UI changes when relevant
- notes about any migration or compatibility concern

Example PR title:

```text
Add Story readiness quality gate
```

Example PR description structure:

```markdown
## Summary

## Changes

## Validation

## Notes
```

---

## Coding Guidelines

Keep changes focused.

Avoid:

- unrelated refactoring
- large formatting-only changes
- hardcoded secrets
- hidden network calls
- changing generated schema without updating UI and rendering
- removing safety checks without explanation

Prefer:

- small functions
- explicit validation
- clear fallback behavior
- readable prompt rules
- predictable JSON schema
- human-reviewable generated output

---

## AI-Assisted Contributions

AI tools may be used, but contributors are responsible for the final result.

If AI helped with a substantial change, mention it in the Pull Request notes.

AI-assisted code must still be reviewed, tested, and understood by the contributor.

Do not submit AI-generated changes that you cannot explain.

---

## Security and Privacy

Do not include:

- `.env`
- API keys
- Atlassian tokens
- AI provider tokens
- customer data
- personal data
- confidential prompts
- generated history containing sensitive content

Review [`SECURITY.md`](SECURITY.md) before contributing.

---

## Documentation Changes

Documentation should be written in clear English.

When updating behavior, also update relevant documentation:

- `README.md`
- `CHANGELOG.md`
- `AGENTS.md`
- `SECURITY.md`, if security-related
- `.env.example`, if configuration changes

---

## Changelog

User-facing changes should be reflected in `CHANGELOG.md` under `Unreleased`.

Use sections:

```markdown
### Added
### Changed
### Fixed
### Security
```

---

## Maintainer Notes

The maintainer may request changes to keep the repository aligned with its purpose:

> StoryForge should help create better Jira work items without inventing missing delivery detail.

Contributions that make the tool more speculative, less safe, or less reviewable may be rejected.
