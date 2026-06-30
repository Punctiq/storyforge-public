def available_story_intents() -> list[dict]:
    return [
        {"id": "technical_delivery", "name": "Technical Delivery Story"},
        {"id": "terraform_iac_delivery", "name": "Terraform / IaC Story"},
        {"id": "finops_feature", "name": "FinOps Feature Story"},
        {"id": "learning_enablement", "name": "Learning Enablement Story"},
    ]


def available_implementation_profiles() -> list[dict]:
    return [
        {"id": "auto", "name": "Auto-detect"},
        {"id": "terraform_iac", "name": "Terraform / IaC"},
        {"id": "api_sdk", "name": "API / SDK"},
        {"id": "database_sql", "name": "Database / SQL"},
        {"id": "jenkins_cicd", "name": "Jenkins / CI-CD"},
        {"id": "ui_frontend", "name": "UI / Frontend"},
        {"id": "monitoring_reporting", "name": "Monitoring / Reporting"},
        {"id": "backup_platform", "name": "Backup Platform"},
        {"id": "mixed", "name": "Mixed / Multiple Areas"},
    ]


# Backward-compatible helper used by older templates/routes.
def available_templates() -> list[dict]:
    return available_story_intents()

def available_generation_modes() -> list[dict]:
    return [
        {"id": "single_story", "name": "Single Story", "description": "Generate one Jira Story with implementation subtasks."},
        {"id": "sprint_backlog", "name": "Sprint Backlog", "description": "Generate multiple independent Jira Stories for one sprint."},
        {"id": "epic_breakdown", "name": "Epic Breakdown", "description": "Break a larger initiative into several Jira Stories."},
        {"id": "subtask_expansion", "name": "Subtask Expansion", "description": "Expand one existing Story into stronger implementation subtasks."},
        {"id": "refinement_questions", "name": "Refinement Questions", "description": "Generate clarification questions before implementation."},
        {"id": "validation_review", "name": "Validation Review", "description": "Review a draft for readiness, risks and missing details."},
    ]



def available_issue_types() -> list[dict]:
    return [
        {"id": "Story", "name": "Story", "description": "Standard delivery story with subtasks."},
        {"id": "Task", "name": "Task", "description": "General Jira task."},
        {"id": "Bug", "name": "Bug", "description": "Defect or regression work."},
        {"id": "Epic", "name": "Epic", "description": "Larger initiative that should be broken down into child stories."},
    ]
