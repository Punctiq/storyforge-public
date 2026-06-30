# Changelog

All notable changes to StoryForge will be documented in this file.

This project follows a simple changelog structure inspired by Keep a Changelog.

Versioning is intended to follow:

```text
vMAJOR.MINOR.PATCH
```

---

## [Unreleased]

### Added

- Story Readiness / Requirement Quality gate.
- Readiness scores:
  - `not_ready`
  - `needs_clarification`
  - `ready`
- UI panel for Story Readiness Check.
- Risk & Sprint Fit explanation.
- Architecture & Delivery Recommendations.
- Sub-task Recommendations / Watch-outs.
- Story Intent and Implementation Profile selection.
- Prompt history and Jira creation history through SQLite.
- Jira Cloud Story + Sub-task creation flow.
- AI generation with local fallback when no AI API key is configured.
- Public repository documentation:
  - `README.md`
  - `SECURITY.md`
  - `AGENTS.md`
  - `CONTRIBUTING.md`
  - `CHANGELOG.md`

### Changed

- Strengthened generator behavior to avoid inventing missing implementation details.
- Improved generated Story structure for sprint-sized delivery.
- Improved generated Sub-task structure and reviewability.
- Improved UI around requirement clarity, risk, and delivery recommendations.

### Fixed

- Preserved AI-generated review fields in the Pydantic schema.
- Preserved `sprint_fit.risk_factors` and `sprint_fit.recommendation`.
- Improved History rendering for generated drafts and created Jira issues.
- Improved Settings and secondary page styling.

### Security

- Added public security guidance.
- Documented handling of `.env`, Atlassian tokens, AI provider keys, and local history data.

---

## [0.1.0] - Initial public MVP

### Added

- Minimal Flask application.
- Generate page for Jira Story and Sub-task drafts.
- Atlassian Jira Cloud issue creation support.
- OpenAI-compatible AI API configuration.
- Deterministic fallback generator.
- Local `.env.example`.
- Basic README.

---

[Unreleased]: https://github.com/OWNER/REPOSITORY/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/OWNER/REPOSITORY/releases/tag/v0.1.0
