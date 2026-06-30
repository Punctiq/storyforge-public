import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret")
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

    ATLASSIAN_BASE_URL = os.getenv("ATLASSIAN_BASE_URL", "").rstrip("/")
    ATLASSIAN_EMAIL = os.getenv("ATLASSIAN_EMAIL", "")
    ATLASSIAN_API_TOKEN = os.getenv("ATLASSIAN_API_TOKEN", "")
    JIRA_DEFAULT_PROJECT_KEY = os.getenv("JIRA_DEFAULT_PROJECT_KEY", "CVBOH")
    JIRA_STORY_ISSUE_TYPE = os.getenv("JIRA_STORY_ISSUE_TYPE", "Story")
    JIRA_SUBTASK_ISSUE_TYPE = os.getenv("JIRA_SUBTASK_ISSUE_TYPE", "Sub-task")

    AI_API_BASE_URL = os.getenv("AI_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    AI_API_KEY = os.getenv("AI_API_KEY", "")
    AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini")
    STORYFORGE_SQLITE_DB = os.getenv("STORYFORGE_SQLITE_DB", "data/storyforge.db")
