# Security Policy

StoryForge is a local-first, AI-assisted Jira Story generation tool.

It can handle prompts, generated work items, Jira issue data, Atlassian credentials, AI provider credentials, and local history records. Treat the repository and runtime environment as sensitive.

---

## Supported Versions

Security updates are expected to target the active development branch and the latest public release.

| Version | Supported |
| --- | --- |
| `main` | Yes |
| latest tagged release | Yes |
| older experimental branches | No |

---

## Reporting a Vulnerability

Please do not open a public GitHub issue for security-sensitive reports.

Report vulnerabilities privately to the repository owner/maintainer.

Include:

- a clear description of the issue
- affected files or components
- reproduction steps, if safe to share
- expected impact
- suggested remediation, if known

Do not include real secrets, production tokens, customer data, or confidential prompts in the report.

---

## Secrets and Credentials

Never commit:

- `.env`
- Atlassian API tokens
- AI provider API keys
- Jira project credentials
- browser session data
- generated history containing confidential information
- screenshots that expose tokens, names, emails, internal project keys, client data, or infrastructure details

Use `.env.example` for placeholders only.

Good:

```env
ATLASSIAN_BASE_URL=https://your-domain.atlassian.net
ATLASSIAN_EMAIL=your.email@example.com
ATLASSIAN_API_TOKEN=your-atlassian-api-token
AI_API_KEY=your-ai-api-key
```

Bad:

```env
ATLASSIAN_API_TOKEN=do-not-commit-real-token
AI_API_KEY=do-not-commit-real-key
```

---

## Local History Data

StoryForge can store prompt and generation history in SQLite:

```env
STORYFORGE_SQLITE_DB=data/storyforge.db
```

This file may contain sensitive generated content.

Do not commit local history unless it has been reviewed and sanitized.

Recommended `.gitignore` patterns:

```gitignore
.env
data/*.json
*.log
__pycache__/
.venv/
```

---

## AI Provider Safety

StoryForge can send user-provided prompts to an OpenAI-compatible API.

Before using the AI mode, make sure the prompt does not include:

- client names
- personal data
- secrets
- internal system names that should not leave your environment
- confidential architecture details
- production incident details
- credentials or tokens

StoryForge is designed to help generate Jira drafts, not to process sensitive data without review.

---

## Jira / Atlassian Safety

StoryForge can create real Jira Stories and Sub-tasks.

Before enabling Jira creation:

- use a dedicated Atlassian API token
- restrict account permissions to the minimum required
- test against a safe project
- review generated drafts before creating issues
- avoid sending confidential or customer-specific data unless approved

The application should never create Jira issues without a human reviewing the generated draft.

---

## Dependency Security

Install dependencies from `requirements.txt` inside a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Recommended checks before release:

```bash
python -m compileall app
pip list --outdated
```

Optional checks:

```bash
pip-audit
```

---

## Development Server Warning

StoryForge currently runs with Flask's development server in local mode:

```bash
python run.py
```

Do not expose the development server directly to the internet.

For production-like hosting, use a proper WSGI server, reverse proxy, TLS termination, authentication, and network controls.

---

## Security Expectations for Contributions

Contributions must not:

- introduce hardcoded credentials
- weaken `.gitignore`
- log secrets
- expose `.env`
- send data to external APIs without clear user control
- bypass human review before Jira creation
- remove requirement quality checks without justification

Security-sensitive changes should be small, easy to review, and clearly explained in the Pull Request.
