from dataclasses import dataclass
import json
import time
from typing import Any

import requests
from flask import current_app
from pydantic import ValidationError

from app.schemas.jira_story import GeneratedJiraDraft


STORY_INTENT_PROFILES = {
    "technical_delivery": {
        "name": "Technical Delivery Story",
        "intent": (
            "Generate a delivery-focused Jira Story for concrete technical work. "
            "The result must be something implemented, configured, validated, documented, or made usable."
        ),
        "rules": [
            "Focus on a deliverable technical outcome.",
            "Keep the Story scoped to one sprint.",
            "Use the selected Implementation Profile as the technical slice for the Story.",
        ],
    },
    "terraform_iac_delivery": {
        "name": "Terraform / IaC Story",
        "intent": (
            "Generate a Jira Story specialized for infrastructure-as-code delivery. "
            "The main outcome must be Terraform or IaC baseline, module, backend, variables, outputs, validation, or deployment automation."
        ),
        "rules": [
            "Sub-tasks must be IaC-focused.",
            "Include Terraform backend, provider, variables, locals, outputs, tfvars, modules, fmt/init/validate/plan where relevant.",
            "Do not turn this into FinOps, learning, monitoring or backup-platform requirements unless selected by the user.",
        ],
    },
    "finops_feature": {
        "name": "FinOps Feature Story",
        "intent": (
            "Generate a FinOps-focused Jira Story. The main outcome must be cost allocation, billing metadata, "
            "chargeback/showback, tagging/labeling strategy, reporting, dashboarding, or cost governance."
        ),
        "rules": [
            "Do not generate generic infrastructure deployment Sub-tasks for FinOps.",
            "If the input mentions Terraform, use Terraform only for tags, labels, cost metadata and validation of cost allocation coverage.",
            "If the input mentions AWS/GCP/Azure resources, focus on cost allocation and reporting metadata for those resources, not on creating the resources themselves.",
        ],
    },
    "learning_enablement": {
        "name": "Learning Enablement Story",
        "intent": (
            "Generate a learning-focused Jira Story. The goal is not production delivery. "
            "The Story must help team members understand, practice, document and review a technical topic."
        ),
        "rules": [
            "Do not generate production implementation Sub-tasks.",
            "Sub-tasks must be learning-focused: review, understand, practice, document, summarize, compare, validate understanding, review findings.",
            "Hands-on practice is allowed only as a guided example or controlled exercise, not as production delivery.",
        ],
    },
}


IMPLEMENTATION_PROFILES = {
    "auto": {
        "name": "Auto-detect",
        "scope": "Infer the technical area from the user's request, but never override the selected Story Intent.",
        "allowed": ["Use the dominant implementation area from the input."],
        "forbidden": ["Do not mix unrelated implementation areas unless the first-sprint slice requires it."],
    },
    "terraform_iac": {
        "name": "Terraform / IaC",
        "scope": "Infrastructure-as-code delivery using Terraform or similar IaC tools.",
        "allowed": [
            "Terraform backend, provider, modules, resources, variables, locals, outputs, tfvars and validation.",
            "Cloud resources may be generated as IaC deliverables when the Story Intent is delivery or Terraform/IaC.",
            "Jenkins may appear only as execution assumptions or pipeline handoff unless the profile is Jenkins / CI-CD.",
        ],
        "forbidden": [
            "Do not create monitoring dashboards, FinOps reporting models, API integrations or learning exercises as primary Sub-tasks.",
        ],
    },
    "api_sdk": {
        "name": "API / SDK",
        "scope": "API or SDK integration work.",
        "allowed": [
            "Endpoints, authentication, request/response models, error handling, pagination, filters, client functions and integration validation.",
            "Infrastructure mentioned in the input is context unless required for API connectivity validation.",
        ],
        "forbidden": [
            "Do not generate Terraform resource creation, subnet creation, Jenkins pipelines, dashboards, or cost allocation Sub-tasks.",
        ],
    },
    "database_sql": {
        "name": "Database / SQL",
        "scope": "Database schema, SQL scripts, migrations, data model, query or data validation work.",
        "allowed": [
            "Tables, schema changes, migrations, indexes, constraints, seed data, validation queries and data quality checks.",
            "Applications, APIs or dashboards mentioned in the input are consumers of the database work unless selected as profile.",
        ],
        "forbidden": [
            "Do not generate generic UI, Terraform, Jenkins, monitoring, or backup platform Sub-tasks.",
        ],
    },
    "jenkins_cicd": {
        "name": "Jenkins / CI-CD",
        "scope": "Jenkins pipeline and CI/CD execution work.",
        "allowed": [
            "Jenkinsfile, stages, parameters, credentials, plan/apply gates, logs, approvals, validation and execution evidence.",
            "Terraform or scripts may appear only as commands executed by the pipeline, not as full infrastructure design Sub-tasks.",
        ],
        "forbidden": [
            "Do not generate cloud resource implementation, database schema, UI, FinOps model, or monitoring dashboard Sub-tasks as primary scope.",
        ],
    },
    "ui_frontend": {
        "name": "UI / Frontend",
        "scope": "User interface work.",
        "allowed": [
            "Pages, forms, fields, states, validation, preview, display logic, error messages and usability checks.",
            "Backend/API work mentioned in the input is a dependency or integration assumption unless selected as profile.",
        ],
        "forbidden": [
            "Do not generate Terraform, cloud networking, Jenkins, database schema, backup platform, or FinOps Sub-tasks as primary scope.",
        ],
    },
    "monitoring_reporting": {
        "name": "Monitoring / Reporting",
        "scope": "Monitoring, operational visibility, dashboards, reporting, alerts and validation evidence.",
        "allowed": [
            "Metrics, dashboards, reports, alerts, log/status outputs, data sources, evidence and operational visibility.",
            "Terraform, Jenkins, AWS/GCP/Azure, PPDM, DDVE and subnets are monitored context or data sources unless they are strictly needed to expose monitoring data.",
        ],
        "forbidden": [
            "Do not create VPCs, subnets, Terraform backend/provider, cloud resources or Jenkins deployment pipelines as Sub-tasks.",
            "Do not turn monitoring/reporting into generic infrastructure delivery.",
        ],
    },
    "backup_platform": {
        "name": "Backup Platform",
        "scope": "Backup platform readiness, PPDM/DDVE requirements, backup/restore workflows, storage target assumptions and operational validation.",
        "allowed": [
            "Backup policies, assets, protection workflows, PPDM/DDVE prerequisites, backup data path, management path, storage target assumptions, restore assumptions, readiness checklists and operational evidence.",
            "Terraform, Jenkins, AWS/GCP/Azure and subnets are implementation context or handoff requirements unless the selected profile is Terraform / IaC or Jenkins / CI-CD.",
        ],
        "forbidden": [
            "Do not generate Sub-tasks such as implement Terraform configuration, create VPC, create subnets, configure provider, create backend, or configure Jenkins pipeline.",
            "Do not turn Backup Platform into IaC delivery. Network and Terraform details may be documented as requirements or handoff notes only.",
        ],
    },
    "mixed": {
        "name": "Mixed / Multiple Areas",
        "scope": "Multiple implementation areas when the first-sprint slice genuinely requires them.",
        "allowed": ["Use multiple areas only when necessary and keep each Sub-task focused."],
        "forbidden": ["Do not create an oversized Story that mixes research, design, implementation, validation and documentation without slicing."],
    },
}


STORY_TEMPLATE = """
STORY TEMPLATE:
The parent Story must contain:
- Description
- Acceptance Criteria
- Definition of Done
- Deliverables
- Implementation Notes
- Sprint Fit

Description:
Use context paragraphs. Explain what needs to be done, why it matters, and what constraints or assumptions apply.

Acceptance Criteria:
Use short checklist items. Do not over-explain.

Definition of Done:
Describe closure, validation, Jira update and remaining blocker conditions.

Deliverables:
List concrete outputs that should physically exist at the end.
""".strip()


SUBTASK_TEMPLATE = """
SUB-TASK TEMPLATE:
Each Sub-task must contain:
- Description
- Acceptance Criteria
- Definition of Done
- Deliverables
- Size

Sub-tasks must be narrower than the Story.
Each Sub-task must describe one actionable piece of work.
Each Sub-task must be understandable, estimable and closable by another team member.
""".strip()


EXAMPLES = {
    "terraform_iac": """
EXAMPLE FOR TERRAFORM / IAC PROFILE:

Input:
"Vreau să implementez baseline-ul Terraform pentru backend, network endpoints și storage în GCP pentru PPDM/DDVE. Trebuie să includă VPC dedicat, subnet privat, routing, firewall și bucket Cloud Storage pentru DDVE."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Implement GCP Terraform Backend, Network and Storage Baseline for PPDM/DDVE",
    "description": "Implement the initial Terraform-managed GCP backend, network and storage baseline required for future PPDM/DDVE deployment.\n\nThe implementation must include a dedicated VPC, private subnet, routing/firewall foundation and Cloud Storage bucket baseline required by DDVE for backup data storage.\n\nThe implementation must not rely on the default GCP VPC.",
    "acceptance_criteria": ["Terraform backend baseline implemented", "GCS backend configuration prepared", "Dedicated GCP VPC implemented", "Private subnet baseline implemented", "Routing/firewall baseline implemented", "DDVE Cloud Storage bucket baseline implemented", "terraform fmt completed", "terraform init completed", "terraform validate completed", "terraform plan completed", "Jira updated with implementation notes and validation evidence"],
    "definition_of_done": ["Terraform backend baseline completed", "GCP network foundation implemented", "DDVE bucket baseline implemented", "Network variables, locals and outputs completed", "Terraform plan validated", "No major blocker remains for PPDM/DDVE workload integration"],
    "deliverables": ["Terraform backend configuration", "Dedicated VPC resource", "Private subnet resource", "Routing/firewall baseline", "DDVE Cloud Storage bucket baseline", "Network and storage outputs", "Terraform validation evidence", "Implementation summary"],
    "implementation_notes": ["Use GCP-native resources.", "Do not use the default GCP VPC.", "Keep workload deployment outside this Story."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The Story is scoped to the initial Terraform backend, network and storage baseline."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Implement GCP Terraform backend baseline", "description": "Implement the Terraform backend baseline using GCS backend storage and environment-specific backend files.", "acceptance_criteria": ["GCS backend approach defined", "Backend configuration files created", "Environment-specific backend files created", "State isolation approach documented"], "definition_of_done": ["Backend baseline implemented or prepared", "GCS backend assumptions documented", "terraform init backend behavior validated or documented", "Jira updated with backend notes"], "deliverables": ["Backend configuration", "Environment backend files", "Backend notes", "terraform init evidence"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Implement GCP VPC and private subnet baseline", "description": "Implement the dedicated GCP VPC and private subnet baseline required for the PPDM/DDVE deployment.", "acceptance_criteria": ["Dedicated GCP VPC implemented", "Private subnet implemented", "Default GCP VPC not used", "Network outputs exposed"], "definition_of_done": ["VPC baseline implemented", "Private subnet baseline implemented", "terraform validate completed", "Jira updated with network notes"], "deliverables": ["Dedicated VPC resource", "Private subnet resource", "Network outputs", "Terraform validation evidence"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Implement DDVE Cloud Storage bucket baseline", "description": "Implement the Cloud Storage bucket baseline required by DDVE for future backup data storage.", "acceptance_criteria": ["DDVE bucket baseline implemented", "Bucket naming aligned with standards", "Storage outputs exposed", "Relevant assumptions documented"], "definition_of_done": ["Bucket baseline implemented", "Storage outputs completed", "Terraform plan validated", "Jira updated with storage notes"], "deliverables": ["DDVE bucket baseline", "Storage outputs", "Terraform plan evidence"], "size": "M"}
  ],
  "follow_up_stories": ["Implement PPDM workload deployment on GCP Terraform baseline"]
}
""".strip(),
    "finops_feature": """
EXAMPLE FOR FINOPS STORY INTENT:

Input:
"Vreau să creez un baseline Terraform pentru deploy Dell PPDM în AWS, folosind Jenkins, cu două subnets separate pentru backup și management."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Define FinOps Cost Allocation Baseline for Dell PPDM AWS Deployment",
    "description": "Define the FinOps baseline required to make the future Dell PPDM AWS deployment cost-reportable and governed from the start.\n\nThe work must focus on AWS cost allocation tags, Terraform tagging standards, billing/export assumptions and reporting dimensions for backup and management resources.\n\nThis Story must not implement the full AWS infrastructure deployment. Generic VPC, subnet and Jenkins delivery work must remain outside this FinOps Story unless directly required to validate cost metadata coverage.",
    "acceptance_criteria": ["Required AWS cost allocation tags defined", "Backup and management resource cost dimensions documented", "Terraform tagging baseline defined", "Billing export assumptions documented", "Cost reporting dimensions documented", "Tag coverage validation approach documented", "Jira updated with FinOps notes"],
    "definition_of_done": ["FinOps tagging model completed", "Billing and reporting assumptions documented", "Terraform tag coverage approach validated or documented", "Follow-up delivery items identified if needed", "No major blocker remains for cost allocation baseline"],
    "deliverables": ["FinOps tag model", "Cost allocation dimension list", "Terraform tagging guidance", "Billing export assumptions", "Cost reporting requirements", "Validation checklist"],
    "implementation_notes": ["Use Terraform only for cost tags, labels and metadata coverage.", "Do not create generic AWS networking or Jenkins deployment Sub-tasks in this FinOps Story."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to FinOps tagging, billing assumptions and reporting metadata."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Define AWS cost allocation tags for PPDM resources", "description": "Define the required AWS tags that must be applied to future PPDM backup and management resources for cost allocation and reporting.", "acceptance_criteria": ["Required cost allocation tags defined", "Environment and workload dimensions documented", "Backup and management dimensions documented"], "definition_of_done": ["Tag model documented", "Tag model reviewed", "Jira updated with FinOps notes"], "deliverables": ["Cost allocation tag list", "Tagging assumptions", "Review notes"], "size": "S"},
    {"issue_type": "Sub-task", "summary": "Define Terraform tagging baseline for FinOps coverage", "description": "Define how Terraform should apply AWS cost allocation tags consistently across PPDM-related resources without implementing the full infrastructure deployment.", "acceptance_criteria": ["Terraform tagging pattern defined", "Mandatory tags documented", "Validation approach for tag coverage documented"], "definition_of_done": ["Terraform tagging guidance completed", "Validation approach reviewed", "Jira updated with tagging notes"], "deliverables": ["Terraform tagging guidance", "Mandatory tag list", "Tag coverage validation checklist"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Document billing export and reporting assumptions", "description": "Document how AWS billing/export data should support PPDM cost reporting and which reporting dimensions must be available for future dashboards.", "acceptance_criteria": ["Billing export assumptions documented", "Reporting dimensions documented", "Open questions captured"], "definition_of_done": ["Billing notes completed", "Reporting assumptions reviewed", "Follow-up items identified"], "deliverables": ["Billing export notes", "Reporting dimension list", "Follow-up proposals"], "size": "S"}
  ],
  "follow_up_stories": ["Implement AWS PPDM Terraform infrastructure baseline", "Create PPDM cost reporting dashboard"]
}
""".strip(),
    "learning_enablement": """
EXAMPLE FOR LEARNING ENABLEMENT STORY INTENT:

Input:
"Vreau să creez un baseline Terraform pentru deploy Dell PPDM în GCP, folosind Jenkins, cu două subnets separate pentru backup și management."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Enable Learning for GCP Terraform PPDM Deployment Baseline",
    "description": "Create a learning-focused Story that helps the team understand the GCP Terraform baseline concepts required for a future Dell PPDM deployment.\n\nThe learning scope must cover the purpose of backend configuration, subnet separation, Jenkins execution assumptions and the difference between learning examples and production deployment work.",
    "acceptance_criteria": ["GCP Terraform baseline concepts reviewed", "Backend and subnet separation explained", "Jenkins execution assumptions documented", "Learning notes shared with the team", "Follow-up delivery work proposed"],
    "definition_of_done": ["Learning activity completed", "Findings documented", "Guided example reviewed", "Jira updated with learning outcome", "Next steps identified"],
    "deliverables": ["Learning notes", "Guided example", "Assumptions list", "Follow-up delivery proposals"],
    "implementation_notes": ["This is not a production implementation Story.", "Use examples for learning only.", "Create delivery work separately if needed."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "low", "reason": "The scope is limited to learning, practice and documentation."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Review GCP Terraform baseline concepts for PPDM", "description": "Review the main Terraform and GCP concepts relevant for a future PPDM deployment baseline.", "acceptance_criteria": ["Backend concept reviewed", "Subnet separation concept reviewed", "Jenkins execution assumptions reviewed"], "definition_of_done": ["Review completed", "Notes saved", "Jira updated"], "deliverables": ["Concept notes", "Assumptions list"], "size": "S"},
    {"issue_type": "Sub-task", "summary": "Prepare guided example for backend and subnet structure", "description": "Prepare a small guided example that explains backend and subnet structure without treating it as production delivery.", "acceptance_criteria": ["Guided example prepared", "Example limitations documented", "Team can follow the example"], "definition_of_done": ["Example completed", "Example reviewed", "Jira updated"], "deliverables": ["Guided example", "Walkthrough notes"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Document learning outcome and follow-up work", "description": "Document what was learned and identify which delivery tasks should be created later.", "acceptance_criteria": ["Learning outcome documented", "Open questions documented", "Follow-up delivery items proposed"], "definition_of_done": ["Learning summary saved", "Next steps identified", "Jira updated"], "deliverables": ["Learning summary", "Open questions list", "Follow-up proposals"], "size": "S"}
  ],
  "follow_up_stories": ["Implement GCP Terraform backend and network baseline for PPDM"]
}
""".strip(),
    "monitoring_reporting": """
EXAMPLE FOR MONITORING / REPORTING PROFILE:

Input:
"Vreau să creez un baseline Terraform pentru deploy Dell PPDM în AWS, folosind Jenkins, cu două subnets separate pentru backup și management."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Define Monitoring and Reporting Baseline for Dell PPDM AWS Deployment",
    "description": "Define the monitoring and reporting baseline required to provide operational visibility for a future Dell PPDM AWS deployment.\n\nThe work must focus on metrics, reporting outputs, alerting assumptions, dashboard requirements and validation evidence for backup and management components. Terraform, Jenkins, AWS subnets and PPDM deployment details are treated as monitored context, not as infrastructure implementation scope for this Story.\n\nThis Story must not create the AWS VPC, subnets, Terraform backend or Jenkins deployment pipeline.",
    "acceptance_criteria": ["Monitoring scope for PPDM AWS deployment defined", "Backup and management monitoring dimensions documented", "Required metrics identified", "Reporting outputs documented", "Alerting assumptions documented", "Validation evidence approach defined", "Follow-up infrastructure delivery work identified if needed", "Jira updated with monitoring and reporting notes"],
    "definition_of_done": ["Monitoring and reporting baseline completed", "Required metrics reviewed", "Dashboard or report requirements documented", "Alerting assumptions documented", "Validation approach reviewed", "No major blocker remains for monitoring/reporting follow-up work"],
    "deliverables": ["Monitoring scope document", "Metrics list", "Dashboard/reporting requirements", "Alerting assumptions", "Validation checklist", "Follow-up delivery proposals"],
    "implementation_notes": ["Keep this Story focused on monitoring and reporting outputs.", "Do not implement generic Terraform infrastructure deployment in this Story.", "Use Terraform/Jenkins/AWS details only as context for what must be monitored or reported."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to defining monitoring/reporting requirements and validation approach."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Define monitoring scope and operational dimensions", "description": "Define what must be monitored for the future Dell PPDM AWS deployment, including backup and management dimensions.", "acceptance_criteria": ["Monitoring scope documented", "Backup and management dimensions identified", "PPDM operational visibility assumptions documented"], "definition_of_done": ["Monitoring scope completed", "Scope reviewed", "Jira task updated"], "deliverables": ["Monitoring scope notes", "Operational dimension list"], "size": "S"},
    {"issue_type": "Sub-task", "summary": "Define metrics and reporting outputs", "description": "Identify the metrics and reporting outputs required to validate the operational state of PPDM backup and management components.", "acceptance_criteria": ["Required metrics identified", "Reporting outputs documented", "Data source assumptions captured"], "definition_of_done": ["Metrics list completed", "Reporting outputs reviewed", "Jira task updated"], "deliverables": ["Metrics list", "Reporting output requirements", "Data source assumptions"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Document alerting and validation approach", "description": "Document the alerting assumptions and validation evidence required for the monitoring/reporting baseline.", "acceptance_criteria": ["Alerting assumptions documented", "Validation checklist prepared", "Follow-up delivery work proposed if needed"], "definition_of_done": ["Alerting notes completed", "Validation checklist reviewed", "Jira task updated"], "deliverables": ["Alerting assumptions", "Validation checklist", "Follow-up proposals"], "size": "S"}
  ],
  "follow_up_stories": ["Implement AWS Terraform baseline for Dell PPDM deployment", "Create Jenkins deployment pipeline for Dell PPDM Terraform baseline"]
}
""".strip(),
    "backup_platform": """
EXAMPLE FOR BACKUP PLATFORM PROFILE:

Input:
"Vreau să creez un baseline Terraform pentru deploy Dell PPDM în AWS, folosind Jenkins, cu două subnets separate pentru backup și management."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Define Backup Platform Readiness Baseline for Dell PPDM AWS Deployment",
    "description": "Define the backup platform readiness baseline required for a future Dell PPDM deployment in AWS.\n\nThe work must focus on PPDM/DDVE backup platform prerequisites, backup and management traffic requirements, storage target assumptions, protection workflow readiness and validation evidence. Terraform, Jenkins, AWS VPC and subnet details are treated as implementation context and handoff requirements, not as direct infrastructure implementation scope for this Story.\n\nThis Story must not create Terraform resources, AWS subnets, providers, backends or Jenkins pipelines.",
    "acceptance_criteria": ["PPDM backup platform prerequisites documented", "Backup traffic requirements documented", "Management traffic requirements documented", "DDVE storage target assumptions documented", "Protection workflow readiness checklist prepared", "Terraform and Jenkins handoff requirements documented", "Validation evidence approach defined", "Jira updated with backup platform notes"],
    "definition_of_done": ["Backup platform readiness baseline completed", "PPDM/DDVE prerequisites reviewed", "Backup and management data paths documented", "Storage target assumptions documented", "Readiness checklist reviewed", "No major blocker remains for infrastructure handoff"],
    "deliverables": ["PPDM/DDVE readiness notes", "Backup traffic requirement list", "Management traffic requirement list", "Storage target assumptions", "Protection workflow readiness checklist", "Terraform/Jenkins handoff notes", "Validation checklist"],
    "implementation_notes": ["Keep this Story focused on backup platform readiness.", "Do not implement AWS networking or Terraform resources in this Story.", "Move IaC and Jenkins implementation work to follow-up Stories."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to backup platform readiness, requirements and validation approach."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Define PPDM backup and management traffic requirements", "description": "Document the backup and management traffic requirements that the AWS baseline must support for future PPDM deployment.", "acceptance_criteria": ["Backup traffic requirements documented", "Management traffic requirements documented", "Required isolation assumptions captured"], "definition_of_done": ["Traffic requirements completed", "Requirements reviewed", "Jira task updated"], "deliverables": ["Backup traffic requirement list", "Management traffic requirement list", "Isolation assumptions"], "size": "S"},
    {"issue_type": "Sub-task", "summary": "Document DDVE storage target assumptions", "description": "Document the DDVE storage target assumptions and backup data path requirements that must be supported by the AWS implementation.", "acceptance_criteria": ["DDVE storage assumptions documented", "Backup data path requirements captured", "Open platform assumptions listed"], "definition_of_done": ["Storage assumptions completed", "Assumptions reviewed", "Jira task updated"], "deliverables": ["DDVE storage assumptions", "Backup data path notes", "Open assumptions list"], "size": "S"},
    {"issue_type": "Sub-task", "summary": "Prepare PPDM/DDVE readiness and handoff checklist", "description": "Prepare a readiness checklist that can be used to validate whether the future Terraform and Jenkins implementation supports PPDM/DDVE deployment needs.", "acceptance_criteria": ["Readiness checklist prepared", "Terraform handoff requirements documented", "Jenkins handoff requirements documented", "Validation evidence approach defined"], "definition_of_done": ["Checklist completed", "Handoff notes reviewed", "Jira task updated"], "deliverables": ["Readiness checklist", "Terraform handoff notes", "Jenkins handoff notes", "Validation evidence approach"], "size": "M"}
  ],
  "follow_up_stories": ["Implement AWS Terraform network baseline for Dell PPDM", "Create Jenkins pipeline for Dell PPDM Terraform deployment"]
}
""".strip(),
    "api_sdk": """
EXAMPLE FOR API / SDK PROFILE:

Input:
"Vreau să integrez aplicația cu API-ul PPDM ca să citesc joburi de backup și statusul lor."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Implement PPDM Backup Job Status API Integration",
    "description": "Implement an API integration that retrieves PPDM backup job information and exposes backup status data for application use.\n\nThe work must focus on authentication, endpoint usage, response handling, error handling and validation evidence for the backup job status flow.",
    "acceptance_criteria": ["PPDM authentication flow implemented", "Backup job status endpoint integrated", "Response mapping defined", "API error handling implemented", "Validation evidence collected", "Jira updated with integration notes"],
    "definition_of_done": ["API integration completed", "Successful response validated", "Error scenario validated", "Integration notes documented", "No major blocker remains"],
    "deliverables": ["API client function", "Response mapping", "Error handling logic", "Validation evidence", "Integration notes"],
    "implementation_notes": ["Keep infrastructure and UI work outside this Story unless required for API validation."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to one API integration flow."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Implement PPDM API authentication flow", "description": "Implement the authentication flow required to call the PPDM API.", "acceptance_criteria": ["Authentication request implemented", "Token handling implemented", "Authentication failure handled"], "definition_of_done": ["Authentication flow tested", "Error handling reviewed", "Jira task updated"], "deliverables": ["Authentication function", "Token handling notes", "Validation evidence"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Implement backup job status request mapping", "description": "Implement the request and response mapping required to retrieve PPDM backup job status data.", "acceptance_criteria": ["Endpoint call implemented", "Response fields mapped", "Empty/error responses handled"], "definition_of_done": ["Request mapping tested", "Response mapping reviewed", "Jira task updated"], "deliverables": ["API request function", "Response mapping", "Validation notes"], "size": "M"}
  ],
  "follow_up_stories": []
}
""".strip(),
    "database_sql": """
EXAMPLE FOR DATABASE / SQL PROFILE:

Input:
"Vreau să adaug tabele pentru costurile de backup și raportarea pe client, proiect și environment."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Create Backup Cost Reporting Database Baseline",
    "description": "Create the initial database baseline required to store and report backup cost data by client, project and environment.\n\nThe work must focus on schema structure, migration scripts, constraints and validation queries required for reliable reporting.",
    "acceptance_criteria": ["Backup cost tables defined", "Client/project/environment dimensions represented", "Migration script created", "Validation queries prepared", "Schema notes documented", "Jira updated with database notes"],
    "definition_of_done": ["Schema baseline completed", "Migration validated locally", "Validation queries reviewed", "No major blocker remains for reporting integration"],
    "deliverables": ["SQL migration script", "Table definitions", "Validation queries", "Schema notes"],
    "implementation_notes": ["Keep UI and reporting dashboard work outside this database Story."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to the database baseline and validation queries."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Create backup cost table migration", "description": "Create the SQL migration required for storing backup cost records.", "acceptance_criteria": ["Migration file created", "Required columns defined", "Constraints documented"], "definition_of_done": ["Migration executed locally", "Schema reviewed", "Jira task updated"], "deliverables": ["SQL migration", "Table definition", "Validation notes"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Prepare validation queries for reporting dimensions", "description": "Prepare SQL validation queries for client, project and environment reporting dimensions.", "acceptance_criteria": ["Validation queries created", "Reporting dimensions checked", "Sample results documented"], "definition_of_done": ["Queries tested", "Results reviewed", "Jira task updated"], "deliverables": ["Validation queries", "Sample results", "Review notes"], "size": "S"}
  ],
  "follow_up_stories": ["Create backup cost reporting dashboard"]
}
""".strip(),
    "jenkins_cicd": """
EXAMPLE FOR JENKINS / CI-CD PROFILE:

Input:
"Vreau să rulez deploy-ul Terraform pentru PPDM din Jenkins cu pași de validate, plan și apply controlat."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Create Jenkins Pipeline for Controlled PPDM Terraform Deployment",
    "description": "Create a Jenkins pipeline baseline for controlled Terraform execution for PPDM deployment work.\n\nThe work must focus on Jenkins stages, parameters, credentials, validation gates, plan/apply flow and execution evidence. Terraform code implementation remains outside this Story unless required to test the pipeline.",
    "acceptance_criteria": ["Jenkins pipeline structure created", "Validate stage defined", "Plan stage defined", "Controlled apply stage defined", "Credential assumptions documented", "Execution evidence captured", "Jira updated with pipeline notes"],
    "definition_of_done": ["Pipeline baseline completed", "Stages reviewed", "Test execution completed or documented", "No major blocker remains for Terraform execution"],
    "deliverables": ["Jenkinsfile", "Pipeline stage documentation", "Credential assumptions", "Execution evidence"],
    "implementation_notes": ["Keep Terraform resource implementation outside this pipeline Story."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to Jenkins pipeline execution flow and validation."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Define Jenkins pipeline stages", "description": "Define the Jenkins stages required for validate, plan and controlled apply execution.", "acceptance_criteria": ["Validate stage defined", "Plan stage defined", "Apply stage defined", "Stage order documented"], "definition_of_done": ["Pipeline stages implemented", "Stages reviewed", "Jira task updated"], "deliverables": ["Jenkinsfile stages", "Stage notes"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Document credentials and execution assumptions", "description": "Document the credentials, parameters and execution assumptions required for the Jenkins pipeline.", "acceptance_criteria": ["Credential assumptions documented", "Required parameters documented", "Execution assumptions reviewed"], "definition_of_done": ["Assumptions documented", "Review completed", "Jira task updated"], "deliverables": ["Credential notes", "Parameter list", "Execution assumptions"], "size": "S"}
  ],
  "follow_up_stories": []
}
""".strip(),
    "ui_frontend": """
EXAMPLE FOR UI / FRONTEND PROFILE:

Input:
"Vreau o pagină în aplicație unde utilizatorul introduce descrierea și vede story-ul generat cu subtask-uri."

Output:
{
  "story": {
    "issue_type": "Story",
    "summary": "Create Jira Story Generation UI Page",
    "description": "Create a UI page that allows users to enter a high-level description and review the generated Story and Sub-tasks before Jira creation.\n\nThe work must focus on form fields, user actions, generated output display, validation states and error handling.",
    "acceptance_criteria": ["Description input field available", "Story Intent selector available", "Implementation Profile selector available", "Generated Story displayed", "Generated Sub-tasks displayed", "Error states displayed", "Jira updated with UI notes"],
    "definition_of_done": ["UI page implemented", "Generate flow tested", "Error state tested", "Output display reviewed"],
    "deliverables": ["UI page", "Form fields", "Generated output section", "Error display state"],
    "implementation_notes": ["Keep backend generation logic outside this UI Story unless required for UI integration."],
    "sprint_fit": {"fits_in_one_sprint": true, "risk_level": "medium", "reason": "The scope is limited to the generation UI page and display behavior."}
  },
  "subtasks": [
    {"issue_type": "Sub-task", "summary": "Implement generation input form", "description": "Implement the form fields required to capture the user's generation request.", "acceptance_criteria": ["Description field implemented", "Story Intent selector implemented", "Implementation Profile selector implemented", "Generate action available"], "definition_of_done": ["Form implemented", "Input validation reviewed", "Jira task updated"], "deliverables": ["Input form", "Selector fields", "Generate button"], "size": "M"},
    {"issue_type": "Sub-task", "summary": "Implement generated output display", "description": "Display the generated Story and Sub-tasks in a readable preview layout.", "acceptance_criteria": ["Story summary displayed", "Acceptance Criteria displayed", "Sub-tasks displayed", "Empty/error states handled"], "definition_of_done": ["Output display implemented", "Preview tested", "Jira task updated"], "deliverables": ["Story preview", "Sub-task preview", "Error state"], "size": "M"}
  ],
  "follow_up_stories": []
}
""".strip(),
}


PROFILE_MISMATCH_RULES = {
    "monitoring_reporting": ["implement terraform", "create subnet", "create vpc", "configure jenkins pipeline", "terraform backend", "aws provider"],
    "backup_platform": ["implement terraform", "create subnet", "create vpc", "configure jenkins pipeline", "terraform backend", "aws provider", "provider configuration"],
    "finops_feature": ["create subnet", "create vpc", "configure jenkins pipeline", "implement terraform configuration for aws vpc", "aws provider"],
    "api_sdk": ["create subnet", "create vpc", "terraform backend", "configure jenkins pipeline"],
    "database_sql": ["create subnet", "create vpc", "configure jenkins pipeline", "terraform backend"],
    "ui_frontend": ["create subnet", "create vpc", "terraform backend", "configure jenkins pipeline"],
    "jenkins_cicd": ["create subnet", "create vpc", "terraform backend", "database schema"],
}


def normalize_story_intent(value: str | None) -> str:
    aliases = {
        "story": "technical_delivery",
        "technical": "technical_delivery",
        "technical_story": "technical_delivery",
        "technical delivery story": "technical_delivery",
        "technical_delivery": "technical_delivery",
        "terraform_story": "terraform_iac_delivery",
        "terraform": "terraform_iac_delivery",
        "terraform_iac": "terraform_iac_delivery",
        "terraform_iac_delivery": "terraform_iac_delivery",
        "terraform / iac story": "terraform_iac_delivery",
        "finops_story": "finops_feature",
        "finops": "finops_feature",
        "finops_feature": "finops_feature",
        "finops feature story": "finops_feature",
        "learning_story": "learning_enablement",
        "learning": "learning_enablement",
        "learning_enablement": "learning_enablement",
        "learning enablement story": "learning_enablement",
    }
    key = (value or "technical_delivery").strip().lower()
    return aliases.get(key, "technical_delivery")


def normalize_implementation_profile(value: str | None) -> str:
    aliases = {
        "auto-detect": "auto",
        "auto": "auto",
        "terraform": "terraform_iac",
        "terraform_iac": "terraform_iac",
        "terraform / iac": "terraform_iac",
        "api": "api_sdk",
        "sdk": "api_sdk",
        "api_sdk": "api_sdk",
        "database": "database_sql",
        "sql": "database_sql",
        "database_sql": "database_sql",
        "jenkins": "jenkins_cicd",
        "cicd": "jenkins_cicd",
        "jenkins_cicd": "jenkins_cicd",
        "ui": "ui_frontend",
        "frontend": "ui_frontend",
        "ui_frontend": "ui_frontend",
        "monitoring": "monitoring_reporting",
        "reporting": "monitoring_reporting",
        "monitoring_reporting": "monitoring_reporting",
        "backup": "backup_platform",
        "backup_platform": "backup_platform",
        "mixed": "mixed",
    }
    key = (value or "auto").strip().lower()
    return aliases.get(key, "auto")


GENERATION_MODES = {
    "single_story": {
        "name": "Single Story",
        "rules": [
            "Generate exactly one parent Jira Story with its attached Sub-tasks.",
            "Use this mode when the user wants one implementation-ready Story.",
        ],
    },
    "sprint_backlog": {
        "name": "Sprint Backlog",
        "rules": [
            "Generate multiple independent parent Jira Stories for one sprint backlog.",
            "Generate 3 to 5 Stories by default unless the user explicitly requests a different count.",
            "Each generated Story must have its own Sub-tasks and must be independently publishable to Jira.",
            "Do not collapse the sprint into one generic Story with many unrelated Sub-tasks.",
        ],
    },
    "epic_breakdown": {
        "name": "Epic Breakdown",
        "rules": [
            "Break a larger initiative into several Jira Stories.",
            "Generate 4 to 8 Stories by default and keep each one independently deliverable.",
            "Use follow_up_stories for work that remains outside the current breakdown.",
        ],
    },
    "subtask_expansion": {
        "name": "Subtask Expansion",
        "rules": [
            "Treat the input as an existing Story that needs stronger implementation Sub-tasks.",
            "Keep one parent Story and focus on improving Sub-task quality, validation and watch-outs.",
        ],
    },
    "refinement_questions": {
        "name": "Refinement Questions",
        "rules": [
            "Treat the input as not ready for delivery by default.",
            "Generate a clarification-focused Story with missing information and concrete questions.",
            "Sub-tasks should focus on discovery, SME review and requirement validation.",
        ],
    },
    "validation_review": {
        "name": "Validation Review",
        "rules": [
            "Review the input as a draft and generate validation-oriented work.",
            "Focus on readiness, risks, missing evidence and validation tasks.",
        ],
    },
}


def normalize_generation_mode(value: str | None) -> str:
    aliases = {
        "single": "single_story",
        "single_story": "single_story",
        "single story": "single_story",
        "story": "single_story",
        "sprint": "sprint_backlog",
        "sprint_backlog": "sprint_backlog",
        "sprint backlog": "sprint_backlog",
        "backlog": "sprint_backlog",
        "epic": "epic_breakdown",
        "epic_breakdown": "epic_breakdown",
        "epic breakdown": "epic_breakdown",
        "subtask": "subtask_expansion",
        "subtasks": "subtask_expansion",
        "subtask_expansion": "subtask_expansion",
        "subtask expansion": "subtask_expansion",
        "questions": "refinement_questions",
        "refinement": "refinement_questions",
        "refinement_questions": "refinement_questions",
        "refinement questions": "refinement_questions",
        "validation": "validation_review",
        "validation_review": "validation_review",
        "validation review": "validation_review",
    }
    key = (value or "single_story").strip().lower().replace("-", "_")
    return aliases.get(key, "single_story")


def is_multi_story_mode(generation_mode: str) -> bool:
    return generation_mode in {"sprint_backlog", "epic_breakdown"}


def build_generation_mode_text(generation_mode: str) -> str:
    mode = GENERATION_MODES[generation_mode]
    rules = "\n".join(f"- {rule}" for rule in mode["rules"])
    return f"""
SELECTED GENERATION MODE:
{mode['name']}

GENERATION MODE RULES:
{rules}
""".strip()


def normalize_issue_type(value: str | None) -> str:
    aliases = {
        "story": "Story",
        "task": "Task",
        "bug": "Bug",
        "defect": "Bug",
        "epic": "Epic",
    }
    key = (value or "Story").strip().lower().replace("-", "_")
    return aliases.get(key, "Story")


def build_issue_type_text(issue_type: str, generation_mode: str) -> str:
    normalized = normalize_issue_type(issue_type)
    if normalized == "Epic" or generation_mode == "epic_breakdown":
        return """
SELECTED JIRA ISSUE TYPE:
Epic

ISSUE TYPE RULES:
- Generate an Epic-level parent item.
- Do NOT treat the children as Jira Sub-tasks.
- The child items must be Story-level backlog items that can be published/reviewed separately.
- Use the subtasks array as child_stories in the UI contract for now, and set each child item issue_type to "Story".
- Each child Story must be concrete enough to become a Jira Story later.
""".strip()
    if normalized == "Task":
        return """
SELECTED JIRA ISSUE TYPE:
Task

ISSUE TYPE RULES:
- Generate a Task-level parent item.
- Use child work items only when they help split validation or implementation.
- Keep the language task-oriented, not user-story marketing language.
""".strip()
    if normalized == "Bug":
        return """
SELECTED JIRA ISSUE TYPE:
Bug

ISSUE TYPE RULES:
- Generate a defect-focused parent item.
- Include reproduction/validation-oriented child work items when relevant.
- Avoid feature-delivery language unless explicitly needed for the fix.
""".strip()
    return """
SELECTED JIRA ISSUE TYPE:
Story

ISSUE TYPE RULES:
- Generate a Story-level parent item.
- Child items are Jira Sub-tasks attached to the parent Story.
- Each Sub-task must be concrete, actionable and independently verifiable.
""".strip()


def make_generated_child_item(summary: str, description: str, size: str = "M", issue_type: str = "Sub-task") -> dict[str, Any]:
    return {
        "issue_type": issue_type,
        "summary": summary,
        "description": description,
        "acceptance_criteria": [
            "Scope is clearly documented",
            "Output is reviewable by the team",
        ],
        "definition_of_done": [
            "Work completed and reviewed",
            "Validation evidence or review notes added",
        ],
        "deliverables": [summary],
        "size": size,
        "review_notes": ["Keep the work item concrete and avoid generic placeholders."],
    }


def ensure_minimum_child_items(raw_data: dict[str, Any], issue_type: str = "Story", generation_mode: str = "single_story") -> None:
    child_issue_type = "Story" if normalize_issue_type(issue_type) == "Epic" or generation_mode == "epic_breakdown" else "Sub-task"
    label = "child Story" if child_issue_type == "Story" else "Sub-task"
    subtasks = raw_data.get("subtasks") or raw_data.get("sub_tasks") or raw_data.get("tasks") or []
    if not isinstance(subtasks, list):
        subtasks = []
    story = raw_data.get("story") or {}
    summary = str(story.get("summary") or "Generated Jira item")

    normalized = []
    for item in subtasks:
        if not isinstance(item, dict):
            continue
        item["issue_type"] = child_issue_type if child_issue_type == "Story" else item.get("issue_type", "Sub-task")
        normalized.append(item)

    templates = [
        (f"Draft and review {summary} scope", f"Prepare the documentation, scope boundaries and review notes required for this {label}.", "S"),
        (f"Implement or assemble {summary} deliverables", f"Create the concrete deliverables required by this {label} and keep them aligned with the selected generation mode.", "M"),
        (f"Validate {summary} outcomes", f"Validate that the {label} meets its acceptance criteria and capture evidence for Jira review.", "S"),
    ]
    idx = 0
    while len(normalized) < 2:
        title, desc, size = templates[idx % len(templates)]
        normalized.append(make_generated_child_item(title, desc, size=size, issue_type=child_issue_type))
        idx += 1

    raw_data["subtasks"] = normalized


def build_profile_text(implementation_profile: str) -> str:
    profile = IMPLEMENTATION_PROFILES[implementation_profile]
    allowed = "\n".join(f"- {item}" for item in profile["allowed"])
    forbidden = "\n".join(f"- {item}" for item in profile["forbidden"])
    return f"""
SELECTED IMPLEMENTATION PROFILE:
{profile['name']}

PROFILE SCOPE:
{profile['scope']}

ALLOWED FOCUS FOR THIS PROFILE:
{allowed}

FORBIDDEN FOCUS FOR THIS PROFILE:
{forbidden}
""".strip()


def select_example(story_intent: str, implementation_profile: str) -> str:
    if story_intent in {"finops_feature", "learning_enablement"}:
        return EXAMPLES[story_intent]
    if implementation_profile in EXAMPLES:
        return EXAMPLES[implementation_profile]
    return EXAMPLES["terraform_iac"]


def build_system_prompt(story_intent: str, implementation_profile: str, generation_mode: str = "single_story", corrective_note: str | None = None, issue_type: str = "Story") -> str:
    intent = STORY_INTENT_PROFILES[story_intent]
    intent_rules = "\n".join(f"- {rule}" for rule in intent["rules"])
    profile_text = build_profile_text(implementation_profile)
    generation_mode_text = build_generation_mode_text(generation_mode)
    issue_type_text = build_issue_type_text(issue_type, generation_mode)
    example = select_example(story_intent, implementation_profile)
    corrective = f"\n\nCORRECTION REQUIRED:\n{corrective_note}" if corrective_note else ""

    return f"""
You are StoryForge, an AI assistant that generates Jira Stories and attached Sub-tasks.

SELECTED STORY INTENT:
{intent['name']}

STORY INTENT MEANING:
{intent['intent']}

STORY INTENT RULES:
{intent_rules}

{profile_text}

{generation_mode_text}

{issue_type_text}

PROFILE PRIORITY RULES:
- Story Intent defines the nature and purpose of the work.
- Implementation Profile defines the selected technical slice for the current Story.
- The selected Implementation Profile has priority over technology keywords in the user's input.
- If the user mentions technologies outside the selected Implementation Profile, treat them as context, assumptions, dependencies, handoff notes, or follow_up_stories.
- Do not create Sub-tasks outside the selected Implementation Profile unless they are strictly needed to validate that profile.
- If the selected Implementation Profile is not Auto-detect or Mixed, the Story and Sub-tasks MUST stay scoped to that profile.

OUTPUT FORMAT:
You MUST return valid JSON only.
Do not return markdown.
Do not return explanations.
Do not wrap the JSON in code fences.
All generated content MUST be in English, regardless of the input language.

The JSON MUST match exactly this structure:
{{
  "story": {{
    "issue_type": "Story",
    "summary": "string",
    "description": "string",
    "acceptance_criteria": ["string"],
    "definition_of_done": ["string"],
    "deliverables": ["string"],
    "implementation_notes": ["string"],
    "sprint_fit": {{
      "fits_in_one_sprint": true,
      "risk_level": "low",
      "reason": "string",
      "risk_factors": ["string"],
      "recommendation": "string"
    }},
    "review_notes": {{
      "architecture_considerations": ["string"],
      "dependency_notes": ["string"],
      "scope_warnings": ["string"],
      "questions_to_clarify": ["string"],
      "recommended_followups": ["string"]
    }}
  }},
  "requirement_quality": {{
    "score": "ready",
    "ready_for_story_generation": true,
    "reason": "string",
    "missing_information": ["string"],
    "assumptions": ["string"],
    "recommended_action": "string",
    "suggested_mode": "implementation_story"
  }},
  "subtasks": [
    {{
      "issue_type": "Sub-task",
      "summary": "string",
      "description": "string",
      "acceptance_criteria": ["string"],
      "definition_of_done": ["string"],
      "deliverables": ["string"],
      "size": "M",
      "review_notes": ["string"]
    }}
  ],
  "follow_up_stories": ["string"]
}}

GLOBAL RULES:
- Requirement Quality is REQUIRED.
- requirement_quality.score must be one of: "not_ready", "needs_clarification", "ready".
- Use "ready" only when the request has enough scope, dependencies, deliverables and validation detail to create a sprint-sized implementation Story without inventing details.
- Use "needs_clarification" when the request can become a sprint-sized Story but has important missing assumptions or unclear boundaries.
- Use "not_ready" when the request is too broad, too vague, or likely represents an Epic/Feature rather than a sprint-sized Story.
- Do NOT invent missing implementation details just to make the Story look ready.
- If requirement_quality.score is "not_ready", generate a Discovery / Clarification Story, not an implementation Story.
- If requirement_quality.score is "needs_clarification", generate the safest first-sprint Story and clearly list missing_information, assumptions and questions_to_clarify.
- Broad verbs like deploy, implement, integrate, automate, migrate, redesign, modernize, build, create, or setup require boundaries. If boundaries are missing, lower the readiness score.
- The current Story must remain sprint-sized. If the input is multi-sprint, split scope into follow_up_stories and explain in requirement_quality.recommended_action.
- Architecture & Delivery Recommendations are REQUIRED AI output, not optional UI decoration.
- story.review_notes.architecture_considerations must contain at least 2 concrete items.
- story.review_notes.dependency_notes must contain at least 2 concrete items.
- story.review_notes.scope_warnings must contain at least 1 concrete item.
- story.review_notes.questions_to_clarify must contain at least 2 concrete items.
- story.review_notes.recommended_followups must contain at least 1 concrete item.
- Every subtask.review_notes must contain at least 1 concrete watch-out specific to that subtask.
- Do not leave review_notes empty. Do not use generic filler such as "follow best practices" without concrete context.
- If named technologies are present, review_notes must mention their architectural boundaries, dependencies, unclear assumptions, or follow-up implications.
- Always explain sprint fit and risk using sprint_fit.reason, sprint_fit.risk_factors and sprint_fit.recommendation.
- Risk level "low" means the Story is clear, small, has few dependencies and simple validation.
- Risk level "medium" means the Story can fit into one sprint but includes multiple technical areas, assumptions, dependencies, or non-trivial validation.
- Risk level "high" means the Story likely needs splitting because it involves many systems, teams, unclear architecture, end-to-end integration, or significant unknowns.
- Generate between 2 and 6 Sub-tasks by default.
- In Single Story mode, generate exactly one parent Story.
- The generated Story must fit into a maximum of one sprint.
- If the requested work is too large, create a realistic first-sprint Story that delivers the first useful slice of work.
- Do not keep the full oversized scope inside the current Story.
- Move remaining scope into follow_up_stories as short follow-up Story titles.
- Use concise Jira-style writing.
- Acceptance Criteria must be short checklist items, not long explanatory paragraphs.
- Definition of Done must describe completion and validation conditions.
- Deliverables must describe concrete outputs that should physically exist at the end.
- Parent Story descriptions may contain context paragraphs.
- Sub-task descriptions must be narrower and focused on both the selected Story Intent and selected Implementation Profile.
- Do not duplicate the same sentence twice inside the same Description.
- Do not use "TBD", "as needed", "properly", "etc.", or vague acceptance criteria.
- Do not include time estimates in Sub-tasks.
- Use only S, M, or L for Sub-task size.

{STORY_TEMPLATE}

{SUBTASK_TEMPLATE}

{example}{corrective}
""".strip()



MULTI_STORY_ITEM_SCHEMA = """
Each item in the stories array MUST match this object shape:
{
  "story": {
    "issue_type": "Story",
    "summary": "string",
    "description": "string",
    "acceptance_criteria": ["string"],
    "definition_of_done": ["string"],
    "deliverables": ["string"],
    "implementation_notes": ["string"],
    "sprint_fit": {
      "fits_in_one_sprint": true,
      "risk_level": "low",
      "reason": "string",
      "risk_factors": ["string"],
      "recommendation": "string"
    },
    "review_notes": {
      "architecture_considerations": ["string"],
      "dependency_notes": ["string"],
      "scope_warnings": ["string"],
      "questions_to_clarify": ["string"],
      "recommended_followups": ["string"]
    }
  },
  "requirement_quality": {
    "score": "ready",
    "ready_for_story_generation": true,
    "reason": "string",
    "missing_information": ["string"],
    "assumptions": ["string"],
    "recommended_action": "string",
    "suggested_mode": "implementation_story"
  },
  "subtasks": [
    {
      "issue_type": "Sub-task",
      "summary": "string",
      "description": "string",
      "acceptance_criteria": ["string"],
      "definition_of_done": ["string"],
      "deliverables": ["string"],
      "size": "M",
      "review_notes": ["string"]
    }
  ],
  "follow_up_stories": ["string"]
}
""".strip()


def build_multi_story_system_prompt(
    story_intent: str,
    implementation_profile: str,
    generation_mode: str,
    corrective_note: str | None = None,
    issue_type: str = "Story",
) -> str:
    intent = STORY_INTENT_PROFILES[story_intent]
    intent_rules = "\n".join(f"- {rule}" for rule in intent["rules"])
    profile_text = build_profile_text(implementation_profile)
    generation_mode_text = build_generation_mode_text(generation_mode)
    issue_type_text = build_issue_type_text(issue_type, generation_mode)
    corrective = f"\n\nCORRECTION REQUIRED:\n{corrective_note}" if corrective_note else ""

    return f"""
You are StoryForge, an AI assistant that generates Jira backlog items.

SELECTED STORY INTENT:
{intent['name']}

STORY INTENT MEANING:
{intent['intent']}

STORY INTENT RULES:
{intent_rules}

{profile_text}

{generation_mode_text}

{issue_type_text}

OUTPUT FORMAT:
You MUST return valid JSON only.
Do not return markdown.
Do not return explanations.
Do not wrap the JSON in code fences.
All generated content MUST be in English, regardless of the input language.

The JSON MUST match exactly this top-level structure:
{{
  "backlog_summary": "string",
  "stories": [
    {MULTI_STORY_ITEM_SCHEMA}
  ]
}}

MULTI-STORY RULES:
- Generate multiple parent Jira Stories, not one umbrella Story.
- For Sprint Backlog mode, generate 3 to 5 parent Stories by default.
- For Epic Breakdown mode, generate 4 to 8 parent Stories by default.
- Every item in stories[] must be independently publishable to Jira.
- Every item in stories[] must include its own subtasks array.
- Every parent Story MUST include 2 to 5 concrete implementation subtasks. If the parent issue type is Epic, these child items represent child Stories, not Jira Sub-tasks.
- Do NOT generate only one subtask per parent Story. A Story with fewer than 2 subtasks is invalid.
- Subtasks must be real work slices, not generic placeholders. For training labs, use subtasks such as guide drafting, solution implementation, tests, validation checklist, troubleshooting notes, README updates or review evidence as appropriate.
- Every item in stories[] must include requirement_quality and story.review_notes.
- Do not put all labs, phases or components into one Story unless the user explicitly selected Single Story mode.
- If the input lists numbered labs, phases or deliverables, prefer one Story per meaningful lab/phase/deliverable.
- Keep each parent Story sprint-sized and move remaining scope into follow_up_stories.
- Do not invent missing technical details; capture assumptions and questions instead.
- Use concise Jira-style writing.
- Acceptance Criteria must be short checklist items, not long paragraphs.
- Definition of Done must describe completion and validation conditions.
- Deliverables must describe concrete outputs that should physically exist at the end.
- Each subtask.review_notes must contain at least 1 concrete watch-out specific to that subtask.

PROFILE PRIORITY RULES:
- Story Intent defines the nature and purpose of the work.
- Implementation Profile defines the selected technical slice for the generated Stories.
- The selected Implementation Profile has priority over technology keywords in the user's input.
- If technologies outside the selected profile appear, treat them as context, assumptions, dependencies, handoff notes, or follow_up_stories.

{STORY_TEMPLATE}

{SUBTASK_TEMPLATE}
{corrective}
""".strip()


def extract_multi_story_items(raw_data: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = (
        raw_data.get("stories")
        or raw_data.get("items")
        or raw_data.get("backlog_items")
        or raw_data.get("drafts")
        or []
    )
    if isinstance(candidates, dict):
        candidates = [candidates]
    if not isinstance(candidates, list):
        return []

    items: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        if "draft" in item and isinstance(item["draft"], dict):
            item = item["draft"]
        if "story" in item and isinstance(item["story"], dict):
            items.append(item)
            continue
        # Accept a looser shape where the story fields are directly on the object.
        if item.get("summary") or item.get("title"):
            items.append({
                "story": item,
                "requirement_quality": item.get("requirement_quality") or {},
                "subtasks": item.get("subtasks") or item.get("tasks") or [],
                "follow_up_stories": item.get("follow_up_stories") or [],
            })
    return items


def validate_multi_story_items(
    raw_data: dict[str, Any],
    description: str,
    story_intent: str,
    implementation_profile: str,
    issue_type: str = "Story",
    generation_mode: str = "sprint_backlog",
) -> tuple[list[GeneratedJiraDraft], list[str]]:
    drafts: list[GeneratedJiraDraft] = []
    errors: list[str] = []
    items = extract_multi_story_items(raw_data)
    if not items:
        return [], ["Top-level stories array is missing or empty"]

    for index, item in enumerate(items, start=1):
        try:
            infer_requirement_quality_if_missing(item, description)
            enrich_story_review_notes(item, description, story_intent, implementation_profile)
            enrich_subtask_review_notes(item)
            prepared_data = prepare_ai_data(item, issue_type=issue_type, generation_mode=generation_mode)
            draft = GeneratedJiraDraft.model_validate(prepared_data)
            if len(draft.subtasks) < 2:
                errors.append(
                    f"stories[{index}] has only {len(draft.subtasks)} subtask(s); each generated parent Story requires at least 2 concrete subtasks"
                )
                continue
            alignment_errors = profile_alignment_errors(draft, story_intent, implementation_profile)
            if alignment_errors:
                errors.append(f"stories[{index}] profile alignment: " + "; ".join(alignment_errors))
                continue
            drafts.append(draft)
        except (ValidationError, ValueError) as exc:
            errors.append(f"stories[{index}] validation failed: {exc}")

    return drafts, errors


REVIEW_NOTE_MINIMUMS = {
    "architecture_considerations": 2,
    "dependency_notes": 2,
    "scope_warnings": 1,
    "questions_to_clarify": 2,
    "recommended_followups": 1,
}


def _unique_non_empty(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        text = str(item or "").strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def _non_empty_strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item or "").strip()]


def _combined_text(*parts: Any) -> str:
    values = []
    for part in parts:
        if isinstance(part, dict):
            values.extend(str(v) for v in part.values())
        elif isinstance(part, list):
            values.extend(str(v) for v in part)
        else:
            values.append(str(part or ""))
    return "\n".join(values).lower()


def _has_any(text: str, words: list[str]) -> bool:
    return any(word.lower() in text for word in words)


def review_notes_are_complete(raw_data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Quality gate for AI-generated review notes.

    Pydantic validates shape. This function validates usefulness/completeness.
    It runs BEFORE deterministic enrichment so the AI gets a chance to correct itself.
    """

    missing: list[str] = []
    story = raw_data.get("story", {})

    if not isinstance(story, dict):
        return False, ["story object is missing"]

    review_notes = story.get("review_notes", {})
    if not isinstance(review_notes, dict):
        return False, ["story.review_notes object is missing"]

    for field, minimum in REVIEW_NOTE_MINIMUMS.items():
        values = _non_empty_strings(review_notes.get(field))
        if len(values) < minimum:
            missing.append(f"story.review_notes.{field} requires at least {minimum} item(s)")

    subtasks = raw_data.get("subtasks", [])
    if not isinstance(subtasks, list) or not subtasks:
        missing.append("subtasks list is missing or empty")
    else:
        for index, subtask in enumerate(subtasks, start=1):
            if not isinstance(subtask, dict):
                missing.append(f"subtasks[{index}] is not an object")
                continue
            values = _non_empty_strings(subtask.get("review_notes"))
            if len(values) < 1:
                missing.append(f"subtasks[{index}].review_notes requires at least 1 item")

    return len(missing) == 0, missing


def build_review_notes_retry_instruction(missing: list[str]) -> str:
    missing_text = "\n".join(f"- {item}" for item in missing[:20])
    return f"""
Your previous JSON response was structurally valid, but it failed the StoryForge AI review quality gate.

Missing or incomplete fields:
{missing_text}

Regenerate the entire JSON response and keep the same Story/Subtask intent, but you MUST populate:
- story.review_notes.architecture_considerations with at least 2 concrete architecture considerations
- story.review_notes.dependency_notes with at least 2 concrete dependencies or external assumptions
- story.review_notes.scope_warnings with at least 1 concrete scope warning
- story.review_notes.questions_to_clarify with at least 2 concrete questions
- story.review_notes.recommended_followups with at least 1 concrete follow-up Story recommendation
- every subtask.review_notes with at least 1 concrete subtask-specific watch-out

The notes must be specific to the user's request and selected implementation profile.
Return ONLY valid JSON.
""".strip()


def enrich_story_review_notes(
    raw_data: dict[str, Any],
    description: str = "",
    story_intent: str = "",
    implementation_profile: str = "",
) -> None:
    """Safety net used only when the AI still omits review notes after retry."""

    story = raw_data.setdefault("story", {})
    subtasks = raw_data.get("subtasks", [])
    all_text = _combined_text(description, story, subtasks)

    review = story.setdefault("review_notes", {})
    if not isinstance(review, dict):
        review = {}
        story["review_notes"] = review

    architecture = review.setdefault("architecture_considerations", [])
    dependencies = review.setdefault("dependency_notes", [])
    scope_warnings = review.setdefault("scope_warnings", [])
    questions = review.setdefault("questions_to_clarify", [])
    followups = review.setdefault("recommended_followups", [])

    if not isinstance(architecture, list):
        architecture = [str(architecture)]
    if not isinstance(dependencies, list):
        dependencies = [str(dependencies)]
    if not isinstance(scope_warnings, list):
        scope_warnings = [str(scope_warnings)]
    if not isinstance(questions, list):
        questions = [str(questions)]
    if not isinstance(followups, list):
        followups = [str(followups)]

    if len(_unique_non_empty(architecture)) == 0:
        architecture.extend([
            "Confirm the target deployment architecture before implementation, including management, backup and application access paths.",
            "Confirm whether the Story covers only infrastructure provisioning or also application-level configuration.",
        ])
    if len(_unique_non_empty(dependencies)) == 0:
        dependencies.extend([
            "Confirm required environment access, credentials, permissions and approval gates before implementation.",
            "Confirm networking, security and naming assumptions before creating or changing infrastructure.",
        ])
    if len(_unique_non_empty(scope_warnings)) == 0:
        scope_warnings.extend([
            "Avoid expanding this Story into full end-to-end platform configuration unless that scope is explicitly agreed.",
        ])
    if len(_unique_non_empty(questions)) == 0:
        questions.extend([
            "What is explicitly in scope for this Story and what should be handled as follow-up work?",
            "Which validation evidence is required before the Story can be considered done?",
        ])
    if len(_unique_non_empty(followups)) == 0:
        followups.extend([
            "Create follow-up Stories for integrations, operational automation or end-to-end validation that do not fit safely in this Story.",
        ])

    if _has_any(all_text, ["ppdm", "powerprotect"]):
        architecture.extend([
            "Confirm the PPDM deployment source, sizing, disk layout, network interfaces and access requirements.",
            "Clarify whether PPDM installation/configuration is in scope or whether this Story only prepares the infrastructure baseline.",
        ])
        dependencies.extend([
            "Confirm PPDM license, image/media source, supported operating system and required ports.",
            "Confirm DNS, certificates and authentication assumptions if PPDM must be reachable after deployment.",
        ])
        questions.extend([
            "Is the expected outcome a running PPDM application, a Terraform infrastructure baseline, or both?",
            "Are backup policies, asset discovery and restore validation included in this Story?",
        ])
        followups.extend([
            "Create a follow-up Story for PPDM application configuration, hardening and operational validation if not included here.",
            "Create a follow-up Story for backup policy and restore validation.",
        ])

    if _has_any(all_text, ["aws", "ec2", "vpc", "subnet", "security group", "iam"]):
        architecture.extend([
            "Confirm AWS account, region, VPC/subnet strategy and whether existing landing-zone standards must be reused.",
            "Confirm management and backup subnet separation before implementing network resources.",
        ])
        dependencies.extend([
            "Confirm IAM permissions, service roles, quotas and approved instance families before Terraform apply.",
            "Confirm security group source CIDRs, inbound/outbound ports and firewall approval requirements.",
        ])
        questions.extend([
            "Which AWS account, region, CIDR ranges and subnet names should be used?",
            "Are resources deployed into an existing VPC or should Terraform create a new network baseline?",
        ])

    if _has_any(all_text, ["terraform", "iac", "tfvars", "backend"]):
        architecture.append("Confirm Terraform state backend, locking, workspace/environment separation and module boundaries.")
        dependencies.append("Confirm Terraform credentials, remote state access, provider versions and required variables before execution.")
        scope_warnings.append("Do not mix Terraform infrastructure delivery with application workflow automation unless the sprint scope explicitly allows it.")
        questions.append("Should Terraform only provision infrastructure, or should it also trigger post-deployment configuration steps?")
        followups.append("Create a follow-up Story for CI/CD execution, promotion gates or automation if Terraform execution will be orchestrated separately.")

    if _has_any(all_text, ["n8n"]):
        architecture.extend([
            "Clarify whether n8n triggers Terraform, orchestrates post-deployment actions, or only documents the automation handoff.",
            "Define the integration boundary between Terraform delivery and n8n workflow automation.",
        ])
        dependencies.extend([
            "Confirm where n8n runs, how credentials are stored, and which webhook/API endpoints it is allowed to call.",
            "Confirm audit logging, retry behavior and failure handling for any n8n workflow that touches deployment actions.",
        ])
        scope_warnings.append("Full n8n workflow implementation can expand this Story beyond a Terraform/IaC delivery slice.")
        questions.extend([
            "Is n8n expected to execute Terraform, call Jenkins, call Jira, or orchestrate post-deployment checks?",
            "Should n8n workflow implementation be delivered now or captured as a follow-up Story?",
        ])
        followups.append("Create a separate Story for full n8n workflow automation, including triggers, credentials, retries and audit logging.")

    review["architecture_considerations"] = _unique_non_empty(architecture)
    review["dependency_notes"] = _unique_non_empty(dependencies)
    review["scope_warnings"] = _unique_non_empty(scope_warnings)
    review["questions_to_clarify"] = _unique_non_empty(questions)
    review["recommended_followups"] = _unique_non_empty(followups)


def enrich_subtask_review_notes(raw_data: dict[str, Any]) -> None:
    """Safety net for missing subtask watch-outs."""

    subtasks = raw_data.get("subtasks", [])
    if not isinstance(subtasks, list):
        return

    for subtask in subtasks:
        if not isinstance(subtask, dict):
            continue

        existing = subtask.get("review_notes", [])
        if isinstance(existing, list) and _unique_non_empty(existing):
            subtask["review_notes"] = _unique_non_empty(existing)
            continue

        text = _combined_text(
            subtask.get("summary"),
            subtask.get("description"),
            subtask.get("acceptance_criteria"),
            subtask.get("deliverables"),
        )
        notes = []

        if _has_any(text, ["vpc", "subnet", "network", "route", "cidr"]):
            notes.extend([
                "Confirm CIDR allocation and subnet separation before implementation.",
                "Validate route tables, NAT requirements and security boundaries for management and backup traffic.",
            ])
        elif _has_any(text, ["ec2", "instance", "ppdm", "server", "compute"]):
            notes.extend([
                "Confirm PPDM sizing, image/source, OS requirements and disk layout before choosing instance parameters.",
                "Validate required ports, private IP requirements and security group attachment.",
            ])
        elif _has_any(text, ["iam", "role", "policy", "permission"]):
            notes.extend([
                "Apply least-privilege IAM and avoid broad wildcard permissions.",
                "Confirm whether roles are for Terraform execution, runtime access or automation tooling.",
            ])
        elif _has_any(text, ["security group", "firewall", "port", "access"]):
            notes.extend([
                "Confirm exact inbound/outbound ports and allowed source CIDRs before implementation.",
                "Avoid opening broad access ranges unless explicitly approved.",
            ])
        elif _has_any(text, ["terraform", "tfvars", "backend", "module", "provider"]):
            notes.extend([
                "Run terraform fmt, validate and plan before considering the subtask complete.",
                "Confirm backend state, locking and environment-specific tfvars are aligned with standards.",
            ])
        elif _has_any(text, ["n8n", "workflow", "webhook", "automation"]):
            notes.extend([
                "Clarify trigger ownership, credentials and execution boundaries before implementing automation.",
                "Define retry, logging and failure-handling behavior for the workflow.",
            ])
        else:
            notes.extend([
                "Confirm inputs, dependencies and validation evidence before starting implementation.",
                "Document assumptions and open questions directly in Jira.",
            ])

        subtask["review_notes"] = _unique_non_empty(notes)


def fallback_generate(description: str, story_intent: str, implementation_profile: str) -> GeneratedJiraDraft:
    clean_description = description.strip()
    first_line = clean_description.split("\n")[0].strip()
    base_summary = first_line[:90] if first_line else "Create Jira Story Draft"
    intent = STORY_INTENT_PROFILES[story_intent]
    profile = IMPLEMENTATION_PROFILES[implementation_profile]

    def draft(summary: str, description_text: str, subtasks: list[dict[str, Any]], notes: list[str] | None = None) -> GeneratedJiraDraft:
        data = {
            "story": {
                "issue_type": "Story",
                "summary": summary,
                "description": description_text,
                "acceptance_criteria": [
                    "Selected Story Intent and Implementation Profile are reflected in the generated scope",
                    "Generated Story contains Description, Acceptance Criteria, Definition of Done and Deliverables",
                    "Generated Sub-tasks are actionable and limited to one sprint",
                    "Generated output can be reviewed before Jira creation",
                ],
                "definition_of_done": [
                    "Generated Story draft reviewed",
                    "Generated Sub-task drafts reviewed",
                    "Profile alignment checked",
                    "Jira item updated before closure",
                ],
                "deliverables": ["Structured Story draft", "Structured Sub-task drafts", "Reviewable Jira-ready output"],
                "implementation_notes": notes or [
                    f"Selected Story Intent: {intent['name']}.",
                    f"Selected Implementation Profile: {profile['name']}.",
                    "Fallback mode was used because AI_API_KEY is not configured.",
                ],
                "sprint_fit": {
                    "fits_in_one_sprint": True,
                    "risk_level": "medium",
                    "reason": "Fallback mode creates a conservative draft intended for review and refinement.",
                    "risk_factors": [
                        "Generated by local fallback instead of the AI provider",
                        "Scope should be manually reviewed before Jira creation"
                    ],
                    "recommendation": "Review scope, subtasks and deliverables before creating the Jira Story."
                },
                "review_notes": {
                    "architecture_considerations": [],
                    "dependency_notes": [],
                    "scope_warnings": [],
                    "questions_to_clarify": [],
                    "recommended_followups": []
                },
            },
            "requirement_quality": {
                "score": "needs_clarification",
                "ready_for_story_generation": False,
                "reason": "Fallback mode cannot fully assess implementation readiness with AI-level reasoning.",
                "missing_information": [
                    "Validate scope boundaries before implementation",
                    "Confirm dependencies and validation evidence"
                ],
                "assumptions": [
                    "The generated Story must remain sprint-sized",
                    "Missing implementation details should be clarified before Jira creation"
                ],
                "recommended_action": "Review the fallback draft and clarify missing details before creating Jira issues.",
                "suggested_mode": "discovery_story"
            },
            "subtasks": subtasks,
            "follow_up_stories": [],
        }
        enrich_story_review_notes(data, description, story_intent, implementation_profile)
        enrich_subtask_review_notes(data)
        return GeneratedJiraDraft.model_validate(data)

    if story_intent == "learning_enablement":
        return draft(
            f"Enable Learning for {base_summary}",
            f"Create a learning-focused Jira Story based on the provided request. The goal is to help the team understand, practice, document and review the topic without treating it as production delivery.\n\nOriginal request:\n{clean_description}",
            [
                {"issue_type": "Sub-task", "summary": "Review the technical topic and existing context", "description": "Review the request and identify the concepts, assumptions and technical areas the team needs to understand.", "acceptance_criteria": ["Main concepts reviewed", "Relevant assumptions identified", "Initial open questions captured"], "definition_of_done": ["Review completed", "Learning notes updated", "Jira task updated"], "deliverables": ["Learning notes", "Assumptions list", "Open questions list"], "size": "S"},
                {"issue_type": "Sub-task", "summary": "Prepare a guided learning example", "description": "Prepare a small example or walkthrough that helps the team understand the topic without treating it as production delivery.", "acceptance_criteria": ["Guided example prepared", "Example limitations documented", "Team can follow the example"], "definition_of_done": ["Example completed", "Example reviewed", "Jira task updated"], "deliverables": ["Guided example", "Walkthrough notes"], "size": "M"},
                {"issue_type": "Sub-task", "summary": "Document learning outcome and next steps", "description": "Document what was learned and identify any follow-up delivery work.", "acceptance_criteria": ["Learning outcome documented", "Open questions documented", "Follow-up items proposed"], "definition_of_done": ["Learning summary saved", "Next steps identified", "Jira task updated"], "deliverables": ["Learning summary", "Follow-up proposals"], "size": "S"},
            ],
        )

    if story_intent == "finops_feature":
        return draft(
            f"Define FinOps Baseline for {base_summary}",
            f"Create a FinOps-focused Jira Story based on the provided request. The work must focus on cost allocation, billing metadata, tagging or labeling standards, reporting assumptions and validation of cost governance coverage.\n\nOriginal request:\n{clean_description}",
            [
                {"issue_type": "Sub-task", "summary": "Define cost allocation dimensions", "description": "Define the cost allocation dimensions required for the requested scope.", "acceptance_criteria": ["Cost dimensions defined", "Resource grouping assumptions documented", "Reporting dimensions reviewed"], "definition_of_done": ["Dimensions documented", "Review completed", "Jira task updated"], "deliverables": ["Cost dimension list", "Assumptions notes"], "size": "S"},
                {"issue_type": "Sub-task", "summary": "Define tagging or labeling requirements", "description": "Define the tags or labels required to support FinOps cost allocation and reporting.", "acceptance_criteria": ["Mandatory tags or labels defined", "Coverage validation approach documented", "Ownership assumptions captured"], "definition_of_done": ["Tagging guidance completed", "Validation approach reviewed", "Jira task updated"], "deliverables": ["Tagging guidance", "Validation checklist"], "size": "M"},
                {"issue_type": "Sub-task", "summary": "Document billing and reporting assumptions", "description": "Document the billing/export and reporting assumptions required for future dashboards or cost reports.", "acceptance_criteria": ["Billing assumptions documented", "Reporting outputs documented", "Follow-up work captured"], "definition_of_done": ["Billing notes completed", "Reporting assumptions reviewed", "Jira task updated"], "deliverables": ["Billing notes", "Reporting requirements", "Follow-up proposals"], "size": "S"},
            ],
        )

    if implementation_profile == "monitoring_reporting":
        return draft(
            f"Define Monitoring and Reporting Baseline for {base_summary}",
            f"Create a monitoring/reporting-focused Jira Story based on the provided request. The work must focus on metrics, dashboards, reports, alerts, data sources and validation evidence. Other technologies mentioned in the request are treated as monitored context or dependencies.\n\nOriginal request:\n{clean_description}",
            [
                {"issue_type": "Sub-task", "summary": "Define monitoring scope and operational dimensions", "description": "Define what must be monitored and which operational dimensions are required for visibility.", "acceptance_criteria": ["Monitoring scope documented", "Operational dimensions identified", "Data source assumptions captured"], "definition_of_done": ["Scope completed", "Scope reviewed", "Jira task updated"], "deliverables": ["Monitoring scope notes", "Operational dimension list"], "size": "S"},
                {"issue_type": "Sub-task", "summary": "Define metrics and reporting outputs", "description": "Identify the metrics, reports and dashboard outputs required for the selected monitoring scope.", "acceptance_criteria": ["Required metrics identified", "Reporting outputs documented", "Dashboard assumptions captured"], "definition_of_done": ["Metrics list completed", "Reporting outputs reviewed", "Jira task updated"], "deliverables": ["Metrics list", "Reporting output requirements"], "size": "M"},
                {"issue_type": "Sub-task", "summary": "Document alerting and validation approach", "description": "Document alerting assumptions and validation evidence required for the monitoring/reporting baseline.", "acceptance_criteria": ["Alerting assumptions documented", "Validation checklist prepared", "Follow-up work proposed if needed"], "definition_of_done": ["Alerting notes completed", "Validation checklist reviewed", "Jira task updated"], "deliverables": ["Alerting assumptions", "Validation checklist"], "size": "S"},
            ],
        )

    if implementation_profile == "backup_platform":
        return draft(
            f"Define Backup Platform Readiness Baseline for {base_summary}",
            f"Create a backup-platform-focused Jira Story based on the provided request. The work must focus on backup platform prerequisites, backup and management traffic requirements, storage target assumptions, protection workflow readiness and validation evidence. Infrastructure or pipeline technologies mentioned in the request are treated as handoff context.\n\nOriginal request:\n{clean_description}",
            [
                {"issue_type": "Sub-task", "summary": "Define backup and management traffic requirements", "description": "Document the backup and management traffic requirements that the implementation must support.", "acceptance_criteria": ["Backup traffic requirements documented", "Management traffic requirements documented", "Isolation assumptions captured"], "definition_of_done": ["Traffic requirements completed", "Requirements reviewed", "Jira task updated"], "deliverables": ["Backup traffic requirements", "Management traffic requirements"], "size": "S"},
                {"issue_type": "Sub-task", "summary": "Document storage target and data path assumptions", "description": "Document the storage target assumptions and backup data path requirements for the selected backup platform scope.", "acceptance_criteria": ["Storage assumptions documented", "Backup data path requirements captured", "Open assumptions listed"], "definition_of_done": ["Storage assumptions completed", "Assumptions reviewed", "Jira task updated"], "deliverables": ["Storage assumptions", "Backup data path notes"], "size": "S"},
                {"issue_type": "Sub-task", "summary": "Prepare backup platform readiness checklist", "description": "Prepare a readiness checklist that can validate whether future implementation work supports the backup platform requirements.", "acceptance_criteria": ["Readiness checklist prepared", "Handoff requirements documented", "Validation evidence approach defined"], "definition_of_done": ["Checklist completed", "Handoff notes reviewed", "Jira task updated"], "deliverables": ["Readiness checklist", "Handoff notes", "Validation approach"], "size": "M"},
            ],
        )

    return draft(
        base_summary,
        f"Create a structured Jira Story based on the provided high-level request. The Story must be clear enough for the team to understand, estimate, implement and review.\n\nOriginal request:\n{clean_description}",
        [
            {"issue_type": "Sub-task", "summary": "Prepare implementation approach", "description": "Define the practical implementation approach required to deliver the requested work within one sprint.", "acceptance_criteria": ["Implementation approach documented", "Required components identified", "Dependencies listed"], "definition_of_done": ["Approach documented", "Dependencies reviewed", "Jira task updated"], "deliverables": ["Implementation approach notes", "Dependency list"], "size": "S"},
            {"issue_type": "Sub-task", "summary": "Implement requested changes", "description": "Implement the agreed changes based on the provided request and selected implementation profile.", "acceptance_criteria": ["Requested changes implemented", "Implementation follows selected profile", "No unrelated changes introduced"], "definition_of_done": ["Changes completed", "Local validation successful", "Jira task updated"], "deliverables": ["Implemented changes", "Validation notes"], "size": "M"},
            {"issue_type": "Sub-task", "summary": "Validate implemented result", "description": "Validate that the implemented result works as expected and meets the Story acceptance criteria.", "acceptance_criteria": ["Validation completed", "Result confirms requested behavior", "Remaining issues documented"], "definition_of_done": ["Validation evidence available", "Validation reviewed", "Jira task updated"], "deliverables": ["Validation evidence", "Implementation summary"], "size": "S"},
        ],
    )


def extract_json(content: str) -> dict[str, Any]:
    content = content.strip()
    if content.startswith("```"):
        content = content.replace("```json", "").replace("```", "").strip()
    start = content.find("{")
    end = content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("AI response did not contain a JSON object.")
    return json.loads(content[start : end + 1])



def normalize_review_notes_dict(value: Any) -> dict[str, list[str]]:
    if not isinstance(value, dict):
        value = {}

    aliases = {
        "architecture_considerations": ["architecture_considerations", "architectureConsiderations", "architecture"],
        "dependency_notes": ["dependency_notes", "dependencyNotes", "dependencies"],
        "scope_warnings": ["scope_warnings", "scopeWarnings", "warnings"],
        "questions_to_clarify": ["questions_to_clarify", "questionsToClarify", "questions"],
        "recommended_followups": ["recommended_followups", "recommendedFollowups", "followups", "follow_ups"],
    }

    normalized: dict[str, list[str]] = {}
    for canonical, keys in aliases.items():
        raw = []
        for key in keys:
            if key in value:
                raw = value.get(key) or []
                break

        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, list):
            raw = [str(raw)]

        normalized[canonical] = [str(item).strip() for item in raw if str(item or "").strip()]

    return normalized


def normalize_requirement_quality(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        value = {}

    score = str(value.get("score", "needs_clarification") or "needs_clarification").strip().lower()
    score = score.replace("-", "_").replace(" ", "_")
    if score in {"low", "notready", "not_ready"}:
        score = "not_ready"
    elif score in {"medium", "needs_clarification"}:
        score = "needs_clarification"
    elif score in {"high", "ready"}:
        score = "ready"
    else:
        score = "needs_clarification"

    def as_list(field: str) -> list[str]:
        raw = value.get(field)
        if raw is None:
            camel = "".join([field.split("_")[0], *[part.capitalize() for part in field.split("_")[1:]]])
            raw = value.get(camel, [])
        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, list):
            raw = [str(raw)]
        return [str(item).strip() for item in raw if str(item or "").strip()]

    return {
        "score": score,
        "ready_for_story_generation": bool(value.get("ready_for_story_generation", value.get("readyForStoryGeneration", score == "ready"))),
        "reason": str(value.get("reason", "") or ""),
        "missing_information": as_list("missing_information"),
        "assumptions": as_list("assumptions"),
        "recommended_action": str(value.get("recommended_action", value.get("recommendedAction", "")) or ""),
        "suggested_mode": str(value.get("suggested_mode", value.get("suggestedMode", "implementation_story" if score == "ready" else "discovery_story")) or ""),
    }


def infer_requirement_quality_if_missing(raw_data: dict[str, Any], description: str = "") -> None:
    """Safety net if AI omits the readiness object.

    The AI remains the primary source. This only prevents empty UI when the field is missing.
    """

    if isinstance(raw_data.get("requirement_quality"), dict) and raw_data["requirement_quality"].get("reason"):
        raw_data["requirement_quality"] = normalize_requirement_quality(raw_data["requirement_quality"])
        return

    text = str(description or "").lower()
    broad_terms = ["deploy", "implement", "integrate", "automate", "migrate", "redesign", "modernize", "build", "create", "setup", "set up"]
    named_tech_count = sum(1 for term in ["aws", "azure", "gcp", "terraform", "jenkins", "n8n", "ppdm", "ddve", "kubernetes", "docker", "grafana"] if term in text)
    is_broad = any(term in text for term in broad_terms)

    if is_broad and named_tech_count >= 3 and len(text.split()) < 30:
        score = "not_ready"
        ready = False
        reason = "The request names several technologies but does not define scope boundaries, environment assumptions, dependencies or validation criteria."
    elif is_broad and len(text.split()) < 22:
        score = "needs_clarification"
        ready = False
        reason = "The request is directionally clear but underspecified for a safe sprint-sized implementation Story."
    else:
        score = "ready"
        ready = True
        reason = "The request appears sufficiently bounded for a sprint-sized draft, subject to review."

    raw_data["requirement_quality"] = {
        "score": score,
        "ready_for_story_generation": ready,
        "reason": reason,
        "missing_information": [
            "Target environment/account and deployment boundaries",
            "Validation evidence required for Done",
            "Explicit in-scope versus out-of-scope items",
        ] if score != "ready" else [],
        "assumptions": [
            "StoryForge should not invent missing implementation details.",
            "The generated Story must remain sprint-sized.",
        ],
        "recommended_action": "Generate a discovery/clarification Story before implementation." if score == "not_ready" else "Review missing information before creating Jira issues.",
        "suggested_mode": "discovery_story" if score != "ready" else "implementation_story",
    }


def requirement_quality_gate(raw_data: dict[str, Any]) -> tuple[bool, list[str]]:
    quality = normalize_requirement_quality(raw_data.get("requirement_quality", {}))
    missing: list[str] = []

    if not quality.get("reason"):
        missing.append("requirement_quality.reason is required")
    if quality["score"] in {"not_ready", "needs_clarification"} and not quality.get("missing_information"):
        missing.append("requirement_quality.missing_information is required when score is not ready")
    if quality["score"] in {"not_ready", "needs_clarification"} and not quality.get("recommended_action"):
        missing.append("requirement_quality.recommended_action is required when score is not ready")

    raw_data["requirement_quality"] = quality
    return len(missing) == 0, missing


def build_requirement_quality_retry_instruction(missing: list[str]) -> str:
    missing_text = "\\n".join(f"- {item}" for item in missing)
    return f"""
Your previous JSON response missed the required Requirement Quality object.

Missing:
{missing_text}

Regenerate the entire JSON response and include requirement_quality with:
- score: not_ready, needs_clarification, or ready
- ready_for_story_generation: boolean
- reason
- missing_information
- assumptions
- recommended_action
- suggested_mode

Do not invent missing implementation details. If the request is too vague or too broad, generate a Discovery / Clarification Story instead of an implementation Story.
Return ONLY valid JSON.
""".strip()


def prepare_ai_data(raw_data: dict[str, Any], issue_type: str = "Story", generation_mode: str = "single_story") -> dict[str, Any]:
    if not isinstance(raw_data, dict):
        raise ValueError("AI response must be a JSON object.")

    raw_data.setdefault("follow_up_stories", [])
    ensure_minimum_child_items(raw_data, issue_type=issue_type, generation_mode=generation_mode)
    raw_data["requirement_quality"] = normalize_requirement_quality(raw_data.get("requirement_quality", {}))
    story = raw_data.setdefault("story", {})
    story["issue_type"] = normalize_issue_type(issue_type or story.get("issue_type") or "Story")

    sprint_fit = story.setdefault("sprint_fit", {})
    risk_level = sprint_fit.get("risk_level", "medium")
    if not isinstance(risk_level, str) or risk_level.strip().lower() not in {"low", "medium", "high"}:
        current_app.logger.warning("Invalid risk_level received from AI. Defaulting to medium.")
        sprint_fit["risk_level"] = "medium"
    else:
        sprint_fit["risk_level"] = risk_level.strip().lower()

    sprint_fit.setdefault("reason", "Risk and sprint fit were not explained by the AI response.")
    sprint_fit.setdefault("risk_factors", [])
    sprint_fit.setdefault("recommendation", "Review scope before creating the Jira Story.")

    if not isinstance(sprint_fit.get("risk_factors"), list):
        sprint_fit["risk_factors"] = [str(sprint_fit.get("risk_factors"))]
    if not isinstance(sprint_fit.get("recommendation"), str):
        sprint_fit["recommendation"] = str(sprint_fit.get("recommendation", "Review scope before creating the Jira Story."))

    story["review_notes"] = normalize_review_notes_dict(story.get("review_notes", {}))

    subtasks = raw_data.get("subtasks") or raw_data.get("sub_tasks") or raw_data.get("tasks") or []
    if len(subtasks) > 6:
        current_app.logger.warning("AI generated %s subtasks. Truncating to 6 subtasks for MVP scope.", len(subtasks))
    if 0 < len(subtasks) < 2:
        current_app.logger.warning("AI generated only %s subtask(s). Expected between 2 and 6.", len(subtasks))

    normalized_subtasks = []
    for item in subtasks[:6]:
        if not isinstance(item, dict):
            continue
        item.setdefault("issue_type", "Sub-task")
        review_notes = item.setdefault("review_notes", [])
        if isinstance(review_notes, str):
            review_notes = [review_notes]
        if not isinstance(review_notes, list):
            review_notes = [str(review_notes)]
        item["review_notes"] = [str(note).strip() for note in review_notes if str(note or "").strip()]

        size = item.get("size", "M")
        if not isinstance(size, str) or size.strip().upper() not in {"S", "M", "L"}:
            item["size"] = "M"
        normalized_subtasks.append(item)

    raw_data["subtasks"] = normalized_subtasks
    return raw_data


def profile_alignment_errors(draft: GeneratedJiraDraft, story_intent: str, implementation_profile: str) -> list[str]:
    if implementation_profile not in PROFILE_MISMATCH_RULES and story_intent != "learning_enablement":
        return []

    texts = []
    texts.append(draft.story.summary)
    texts.append(draft.story.description)
    texts.extend(draft.story.acceptance_criteria)
    texts.extend(draft.story.deliverables)
    for subtask in draft.subtasks:
        texts.append(subtask.summary)
        texts.append(subtask.description)
        texts.extend(subtask.acceptance_criteria)
        texts.extend(subtask.deliverables)

    combined = "\n".join(texts).lower()
    errors = []

    for phrase in PROFILE_MISMATCH_RULES.get(implementation_profile, []):
        if phrase in combined:
            errors.append(f"Output contains out-of-profile phrase: '{phrase}'.")

    if story_intent == "learning_enablement":
        for phrase in ["production deployment", "implement terraform", "create subnet", "configure jenkins pipeline"]:
            if phrase in combined:
                errors.append(f"Learning output contains delivery phrase: '{phrase}'.")

    return errors


def call_ai_with_retry(payload: dict[str, Any]) -> dict[str, Any]:
    api_key = current_app.config["AI_API_KEY"]
    url = f"{current_app.config['AI_API_BASE_URL'].rstrip('/')}/chat/completions"
    retry_statuses = {429, 500, 502, 503, 504}
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=60,
            )
            if response.status_code in retry_statuses and attempt < max_attempts:
                wait_seconds = 2 ** attempt
                current_app.logger.warning("AI provider returned HTTP %s. Retrying in %s seconds.", response.status_code, wait_seconds)
                time.sleep(wait_seconds)
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt < max_attempts:
                wait_seconds = 2 ** attempt
                current_app.logger.warning("AI request failed on attempt %s/%s. Retrying in %s seconds.", attempt, max_attempts, wait_seconds)
                time.sleep(wait_seconds)
                continue
            raise

    raise RuntimeError("AI request failed after retry attempts.")


@dataclass
class GenerationResult:
    draft: GeneratedJiraDraft
    usage: dict[str, Any]


@dataclass
class MultiGenerationResult:
    drafts: list[GeneratedJiraDraft]
    usage: dict[str, Any]
    generation_mode: str
    backlog_summary: str = ""


def estimate_tokens_from_text(text: str) -> int:
    """Rough local estimate used only when the provider does not return usage."""

    if not text:
        return 0
    return max(1, round(len(text) / 4))


def empty_usage_metadata(*, source: str, model: str | None = None, estimated: bool = True) -> dict[str, Any]:
    return {
        "source": source,
        "model": model or current_app.config.get("AI_MODEL", "local-fallback"),
        "estimated": estimated,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "attempts": 0,
    }


def normalize_usage_metadata(
    response_data: dict[str, Any] | None,
    *,
    source: str,
    model: str | None = None,
    attempts: int = 1,
    fallback_prompt: str = "",
    fallback_completion: str = "",
) -> dict[str, Any]:
    usage = dict((response_data or {}).get("usage") or {})
    prompt_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
    completion_tokens = usage.get("completion_tokens") or usage.get("output_tokens")
    total_tokens = usage.get("total_tokens")
    estimated = False

    if prompt_tokens is None:
        prompt_tokens = estimate_tokens_from_text(fallback_prompt)
        estimated = True
    if completion_tokens is None:
        completion_tokens = estimate_tokens_from_text(fallback_completion)
        estimated = True
    if total_tokens is None:
        total_tokens = int(prompt_tokens or 0) + int(completion_tokens or 0)

    return {
        "source": source,
        "model": model or (response_data or {}).get("model") or current_app.config.get("AI_MODEL", "unknown"),
        "estimated": estimated,
        "prompt_tokens": int(prompt_tokens or 0),
        "completion_tokens": int(completion_tokens or 0),
        "total_tokens": int(total_tokens or 0),
        "attempts": attempts,
    }


def fallback_usage_metadata(description: str, draft: GeneratedJiraDraft, story_intent: str, implementation_profile: str) -> dict[str, Any]:
    prompt_text = json.dumps(
        {
            "story_intent": story_intent,
            "implementation_profile": implementation_profile,
            "description": description,
        },
        ensure_ascii=False,
    )
    completion_text = json.dumps(draft.model_dump(), ensure_ascii=False)
    return normalize_usage_metadata(
        None,
        source="local_fallback",
        model="local-fallback",
        attempts=0,
        fallback_prompt=prompt_text,
        fallback_completion=completion_text,
    )


def generate_story(description: str, story_intent: str = "technical_delivery", implementation_profile: str = "auto", issue_type: str = "Story") -> GeneratedJiraDraft:
    return generate_story_with_usage(description, story_intent, implementation_profile, issue_type=issue_type).draft


def generate_story_with_usage(
    description: str,
    story_intent: str = "technical_delivery",
    implementation_profile: str = "auto",
    issue_type: str = "Story",
) -> GenerationResult:
    normalized_intent = normalize_story_intent(story_intent)
    normalized_implementation = normalize_implementation_profile(implementation_profile)
    normalized_issue_type = normalize_issue_type(issue_type)

    api_key = current_app.config.get("AI_API_KEY")
    if not api_key:
        current_app.logger.info("AI_API_KEY is not configured. Using local fallback generator.")
        draft = fallback_generate(description, normalized_intent, normalized_implementation)
        fallback_data = draft.model_dump()
        fallback_data["story"]["issue_type"] = normalized_issue_type
        draft = GeneratedJiraDraft.model_validate(fallback_data)
        return GenerationResult(
            draft=draft,
            usage=fallback_usage_metadata(description, draft, normalized_intent, normalized_implementation),
        )

    corrective_note = None
    last_validation_error: Exception | None = None
    last_raw_data: dict[str, Any] | None = None
    last_response_data: dict[str, Any] | None = None
    last_content = ""

    for generation_attempt in range(1, 3):
        system_prompt = build_system_prompt(normalized_intent, normalized_implementation, "single_story", corrective_note, normalized_issue_type)
        user_payload = {
            "story_intent": normalized_intent,
            "implementation_profile": normalized_implementation,
            "description": description,
        }
        user_content = json.dumps(user_payload, ensure_ascii=False)
        payload = {
            "model": current_app.config["AI_MODEL"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.05,
            "response_format": {"type": "json_object"},
        }

        response_data = call_ai_with_retry(payload)
        last_response_data = response_data
        content = response_data["choices"][0]["message"]["content"]
        last_content = content
        current_app.logger.info("AI draft generated successfully on attempt %s.", generation_attempt)

        try:
            raw_data = extract_json(content)
            last_raw_data = raw_data

            quality_complete, missing_quality = requirement_quality_gate(raw_data)
            if not quality_complete:
                last_validation_error = ValueError("AI response missing requirement_quality: " + "; ".join(missing_quality))
                current_app.logger.warning("AI draft missing requirement_quality: %s", " | ".join(missing_quality))
                corrective_note = build_requirement_quality_retry_instruction(missing_quality)
                continue

            review_complete, missing_review_notes = review_notes_are_complete(raw_data)
            if not review_complete:
                last_validation_error = ValueError("AI response missing required review_notes: " + "; ".join(missing_review_notes))
                current_app.logger.warning("AI draft missing required review_notes: %s", " | ".join(missing_review_notes))
                corrective_note = build_review_notes_retry_instruction(missing_review_notes)
                continue

            prepared_data = prepare_ai_data(raw_data, issue_type=normalized_issue_type, generation_mode="single_story")
            draft = GeneratedJiraDraft.model_validate(prepared_data)
            alignment_errors = profile_alignment_errors(draft, normalized_intent, normalized_implementation)
            if not alignment_errors:
                usage = normalize_usage_metadata(
                    response_data,
                    source="ai_provider",
                    attempts=generation_attempt,
                    fallback_prompt=system_prompt + "\n" + user_content,
                    fallback_completion=content,
                )
                return GenerationResult(draft=draft, usage=usage)

            current_app.logger.warning("AI draft failed profile alignment: %s", " | ".join(alignment_errors))
            corrective_note = (
                "Your previous draft violated the selected Story Intent / Implementation Profile. "
                "Regenerate the JSON from scratch. Do not include these out-of-profile items: "
                + "; ".join(alignment_errors)
                + " Selected Story Intent and Implementation Profile must be followed strictly."
            )
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_validation_error = exc
            current_app.logger.error("AI response failed validation: %s", content)
            corrective_note = f"The previous response failed schema validation: {exc}. Return valid JSON only and follow the exact schema."

    if last_raw_data is not None:
        try:
            current_app.logger.warning("Using AI response with deterministic readiness/review enrichment after retry failure.")
            infer_requirement_quality_if_missing(last_raw_data, description)
            enrich_story_review_notes(last_raw_data, description, normalized_intent, normalized_implementation)
            enrich_subtask_review_notes(last_raw_data)
            prepared_data = prepare_ai_data(last_raw_data, issue_type=normalized_issue_type, generation_mode="single_story")
            draft = GeneratedJiraDraft.model_validate(prepared_data)
            alignment_errors = profile_alignment_errors(draft, normalized_intent, normalized_implementation)
            if not alignment_errors:
                usage = normalize_usage_metadata(
                    last_response_data,
                    source="ai_provider_enriched",
                    attempts=2,
                    fallback_prompt=json.dumps(
                        {
                            "story_intent": normalized_intent,
                            "implementation_profile": normalized_implementation,
                            "description": description,
                        },
                        ensure_ascii=False,
                    ),
                    fallback_completion=last_content,
                )
                return GenerationResult(draft=draft, usage=usage)
            current_app.logger.warning("Enriched AI draft still failed profile alignment: %s", " | ".join(alignment_errors))
        except (ValidationError, ValueError) as exc:
            current_app.logger.warning("Could not use enriched AI draft: %s", exc)

    current_app.logger.warning("Falling back to local generator after AI profile/schema failures.")
    if last_validation_error:
        current_app.logger.warning("Last validation error before fallback: %s", last_validation_error)
    draft = fallback_generate(description, normalized_intent, normalized_implementation)
    fallback_data = draft.model_dump()
    fallback_data["story"]["issue_type"] = normalized_issue_type
    draft = GeneratedJiraDraft.model_validate(fallback_data)
    usage = fallback_usage_metadata(description, draft, normalized_intent, normalized_implementation)
    usage["source"] = "local_fallback_after_ai_failure"
    usage["attempts"] = 2
    return GenerationResult(draft=draft, usage=usage)


def fallback_generate_multiple(
    description: str,
    story_intent: str,
    implementation_profile: str,
    generation_mode: str,
    issue_type: str = "Story",
) -> list[GeneratedJiraDraft]:
    """Local deterministic fallback for multi-story modes.

    This is intentionally conservative. It avoids pretending to be as rich as the AI provider,
    but still gives the UI and backlog flow realistic multi-item behavior in dev mode.
    """

    clean = description.strip()
    lower = clean.lower()
    lab_titles: list[tuple[str, str]] = []

    known_labs = [
        ("00", "Environment Setup"),
        ("01", "Build Your First SpectrumAI Agent"),
        ("02", "Adding Tools to Your Agent"),
        ("03", "Observability and Prompt Management"),
        ("04", "Security and Input Validation"),
        ("05", "Multi-Tenancy"),
    ]
    for lab_no, lab_name in known_labs:
        if f"lab {lab_no}" in lower or f"lab {int(lab_no)}" in lower:
            lab_titles.append((lab_no, lab_name))

    if not lab_titles:
        if generation_mode == "epic_breakdown":
            lab_titles = [("01", "Discovery and Scope Definition"), ("02", "Core Implementation"), ("03", "Validation and Testing"), ("04", "Documentation and Handover")]
        else:
            lab_titles = [("01", "Foundation Setup"), ("02", "Core Delivery Slice"), ("03", "Validation and Documentation")]

    drafts: list[GeneratedJiraDraft] = []
    for lab_no, lab_name in lab_titles[:8]:
        scoped_description = (
            f"Create the {lab_name} backlog item as part of {GENERATION_MODES[generation_mode]['name']}.\n\n"
            f"Source request:\n{clean}"
        )
        draft = fallback_generate(scoped_description, story_intent, implementation_profile)
        data = draft.model_dump()
        ensure_minimum_child_items(data, issue_type=issue_type, generation_mode=generation_mode)
        story = data.get("story") or {}
        if "Lab" not in (story.get("summary") or "") and lab_no.isdigit():
            story["summary"] = f"Create Lab {lab_no} {lab_name}"
        story["issue_type"] = normalize_issue_type(issue_type)
        if normalize_issue_type(issue_type) == "Epic" or generation_mode == "epic_breakdown":
            for child in data.get("subtasks", []):
                child["issue_type"] = "Story"
        data["story"] = story
        drafts.append(GeneratedJiraDraft.model_validate(data))
    return drafts


def collapse_drafts_to_epic(drafts: list[GeneratedJiraDraft], description: str, story_intent: str, implementation_profile: str) -> list[GeneratedJiraDraft]:
    if not drafts:
        return drafts

    clean = description.strip()
    first_line = clean.split("\n", 1)[0].strip() or "Generated Epic"
    epic_summary = first_line[:80]
    if not epic_summary.lower().startswith("epic"):
        epic_summary = f"Epic: {epic_summary}"

    child_stories = []
    for draft in drafts[:8]:
        story = draft.model_dump().get("story") or {}
        child_stories.append({
            "issue_type": "Story",
            "summary": story.get("summary") or "Generated child Story",
            "description": story.get("description") or "Child Story generated from the Epic breakdown.",
            "acceptance_criteria": story.get("acceptance_criteria") or ["Child Story scope is clear"],
            "definition_of_done": story.get("definition_of_done") or ["Child Story is reviewed and ready for backlog refinement"],
            "deliverables": story.get("deliverables") or ["Child Story draft"],
            "size": "M",
            "review_notes": ["This item is a child Story candidate for the generated Epic, not a Jira Sub-task."],
        })

    data = {
        "story": {
            "issue_type": "Epic",
            "summary": epic_summary,
            "description": f"Create an Epic-level backlog item and break it into child Stories.\n\nOriginal request:\n{clean}",
            "acceptance_criteria": [
                "Epic scope is clearly described",
                "Child Stories are identified and reviewable",
                "Child Stories can be refined and published separately if required",
            ],
            "definition_of_done": [
                "Epic reviewed",
                "Child Story candidates reviewed",
                "Dependencies and assumptions documented",
            ],
            "deliverables": ["Epic draft", "Child Story candidates"],
            "implementation_notes": [
                "Epic Breakdown mode creates one Epic parent with Story-level child candidates.",
                "Jira Epic child linking may require project-specific configuration after publish.",
            ],
            "sprint_fit": {
                "fits_in_one_sprint": False,
                "risk_level": "medium",
                "reason": "An Epic usually represents work larger than one sprint; child Stories should be sprint-sized.",
                "risk_factors": ["Epic scope may span multiple sprints", "Child Story linking depends on Jira project configuration"],
                "recommendation": "Review the Epic and refine/publish child Stories through the local backlog."
            },
            "review_notes": {
                "architecture_considerations": ["Confirm the Epic boundary before creating child Stories.", "Keep child Stories independently deliverable."],
                "dependency_notes": ["Confirm Jira project Epic hierarchy fields.", "Confirm whether child Stories should be linked manually after publishing."],
                "scope_warnings": ["Do not treat the Epic as a sprint-sized implementation Story."],
                "questions_to_clarify": ["Which child Stories must be delivered first?", "Which team owns Epic refinement and Jira linking?"],
                "recommended_followups": ["Refine child Stories before sprint commitment."],
            },
        },
        "requirement_quality": {
            "score": "needs_clarification",
            "ready_for_story_generation": True,
            "reason": "Epic breakdown is ready for backlog refinement, but child Stories still require review.",
            "missing_information": [],
            "assumptions": ["The selected issue type is Epic", "Generated children are Story candidates, not Sub-tasks"],
            "recommended_action": "Save the Epic to the local backlog and refine child Stories before publishing.",
            "suggested_mode": "epic_breakdown",
        },
        "subtasks": child_stories,
        "follow_up_stories": [],
    }
    enrich_story_review_notes(data, description, story_intent, implementation_profile)
    return [GeneratedJiraDraft.model_validate(data)]


def fallback_multi_usage_metadata(
    description: str,
    drafts: list[GeneratedJiraDraft],
    story_intent: str,
    implementation_profile: str,
    generation_mode: str,
) -> dict[str, Any]:
    prompt_text = json.dumps(
        {
            "story_intent": story_intent,
            "implementation_profile": implementation_profile,
            "generation_mode": generation_mode,
            "description": description,
        },
        ensure_ascii=False,
    )
    completion_text = json.dumps([draft.model_dump() for draft in drafts], ensure_ascii=False)
    return normalize_usage_metadata(
        None,
        source="local_fallback",
        model="local-fallback",
        attempts=0,
        fallback_prompt=prompt_text,
        fallback_completion=completion_text,
    )


def generate_drafts_with_usage(
    description: str,
    story_intent: str = "technical_delivery",
    implementation_profile: str = "auto",
    generation_mode: str = "single_story",
    issue_type: str = "Story",
) -> MultiGenerationResult:
    normalized_mode = normalize_generation_mode(generation_mode)
    normalized_intent = normalize_story_intent(story_intent)
    normalized_implementation = normalize_implementation_profile(implementation_profile)
    normalized_issue_type = normalize_issue_type(issue_type)

    if not is_multi_story_mode(normalized_mode):
        result = generate_story_with_usage(description, normalized_intent, normalized_implementation, issue_type=normalized_issue_type)
        return MultiGenerationResult(
            drafts=[result.draft],
            usage=result.usage,
            generation_mode=normalized_mode,
            backlog_summary="Single Story generation",
        )

    api_key = current_app.config.get("AI_API_KEY")
    if not api_key:
        drafts = fallback_generate_multiple(description, normalized_intent, normalized_implementation, normalized_mode, normalized_issue_type)
        if normalized_mode == "epic_breakdown" and normalized_issue_type == "Epic":
            drafts = collapse_drafts_to_epic(drafts, description, normalized_intent, normalized_implementation)
        return MultiGenerationResult(
            drafts=drafts,
            usage=fallback_multi_usage_metadata(description, drafts, normalized_intent, normalized_implementation, normalized_mode),
            generation_mode=normalized_mode,
            backlog_summary=f"Local fallback generated {len(drafts)} backlog item(s).",
        )

    corrective_note = None
    last_error: Exception | None = None
    last_response_data: dict[str, Any] | None = None
    last_content = ""
    last_raw_data: dict[str, Any] | None = None

    for generation_attempt in range(1, 3):
        system_prompt = build_multi_story_system_prompt(
            normalized_intent,
            normalized_implementation,
            normalized_mode,
            corrective_note,
            normalized_issue_type,
        )
        user_payload = {
            "story_intent": normalized_intent,
            "implementation_profile": normalized_implementation,
            "generation_mode": normalized_mode,
            "description": description,
        }
        user_content = json.dumps(user_payload, ensure_ascii=False)
        payload = {
            "model": current_app.config["AI_MODEL"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.05,
            "response_format": {"type": "json_object"},
        }

        response_data = call_ai_with_retry(payload)
        last_response_data = response_data
        content = response_data["choices"][0]["message"]["content"]
        last_content = content

        try:
            raw_data = extract_json(content)
            last_raw_data = raw_data
            drafts, errors = validate_multi_story_items(raw_data, description, normalized_intent, normalized_implementation, normalized_issue_type, normalized_mode)
            min_count = 3 if normalized_mode == "sprint_backlog" else 4
            if len(drafts) >= min_count:
                usage = normalize_usage_metadata(
                    response_data,
                    source="ai_provider",
                    attempts=generation_attempt,
                    fallback_prompt=system_prompt + "\n" + user_content,
                    fallback_completion=content,
                )
                result_drafts = drafts
                if normalized_mode == "epic_breakdown" and normalized_issue_type == "Epic":
                    result_drafts = collapse_drafts_to_epic(drafts, description, normalized_intent, normalized_implementation)
                return MultiGenerationResult(
                    drafts=result_drafts,
                    usage=usage,
                    generation_mode=normalized_mode,
                    backlog_summary=str(raw_data.get("backlog_summary") or f"Generated {len(result_drafts)} backlog item(s)."),
                )

            missing = errors + [f"Expected at least {min_count} valid Stories for {normalized_mode}, got {len(drafts)}."]
            last_error = ValueError("; ".join(missing))
            corrective_note = (
                "Your previous response did not produce enough valid independent Jira Stories. "
                f"Generate at least {min_count} valid items in the top-level stories array. "
                "Each item must include story, requirement_quality, follow_up_stories, and 2 to 5 concrete subtasks. "
                "Do not return one-subtask Stories. "
                "Errors: " + "; ".join(missing[:10])
            )
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = exc
            corrective_note = f"The previous response failed multi-story schema validation: {exc}. Return valid JSON only."

    if last_raw_data is not None:
        drafts, errors = validate_multi_story_items(last_raw_data, description, normalized_intent, normalized_implementation, normalized_issue_type, normalized_mode)
        min_count = 3 if normalized_mode == "sprint_backlog" else 4
        if drafts and len(drafts) >= min_count:
            usage = normalize_usage_metadata(
                last_response_data,
                source="ai_provider_enriched",
                attempts=2,
                fallback_prompt=json.dumps(
                    {
                        "story_intent": normalized_intent,
                        "implementation_profile": normalized_implementation,
                        "generation_mode": normalized_mode,
                        "description": description,
                    },
                    ensure_ascii=False,
                ),
                fallback_completion=last_content,
            )
            result_drafts = drafts
            if normalized_mode == "epic_breakdown" and normalized_issue_type == "Epic":
                result_drafts = collapse_drafts_to_epic(drafts, description, normalized_intent, normalized_implementation)
            return MultiGenerationResult(
                drafts=result_drafts,
                usage=usage,
                generation_mode=normalized_mode,
                backlog_summary=str(last_raw_data.get("backlog_summary") or f"Generated {len(result_drafts)} backlog item(s) after enrichment."),
            )
        current_app.logger.warning("Could not validate any multi-story drafts: %s", " | ".join(errors))

    current_app.logger.warning("Falling back to local multi-story generator after AI failure: %s", last_error)
    drafts = fallback_generate_multiple(description, normalized_intent, normalized_implementation, normalized_mode, normalized_issue_type)
    if normalized_mode == "epic_breakdown" and normalized_issue_type == "Epic":
        drafts = collapse_drafts_to_epic(drafts, description, normalized_intent, normalized_implementation)
    usage = fallback_multi_usage_metadata(description, drafts, normalized_intent, normalized_implementation, normalized_mode)
    usage["source"] = "local_fallback_after_ai_failure"
    usage["attempts"] = 2
    return MultiGenerationResult(
        drafts=drafts,
        usage=usage,
        generation_mode=normalized_mode,
        backlog_summary=f"Local fallback generated {len(drafts)} backlog items after AI failure.",
    )
