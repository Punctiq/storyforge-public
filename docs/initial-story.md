# Build AI Agent for Jira Story and Subtask Generation

## Description

Create a minimal web application that allows users to enter a high-level work description and generate a structured Jira Story with automatically generated Subtasks attached to it.

The agent must use predefined templates for Story generation and separate templates for Subtask generation. The generated output must be reviewed and edited by the user before being created in Jira. After approval, the application must create the Story first and then create the Subtasks linked to the Story as their parent.

The generated Story must be scoped to fit within a maximum of one sprint. If the requested work is too large, the agent must warn the user and suggest splitting the work into follow-up stories.

## Acceptance Criteria

- User can enter a high-level work description.
- User can select a Jira project key.
- User can select a Story template.
- Agent generates a structured Story draft.
- Agent generates Subtasks using a separate Subtask format.
- User can review and edit the generated Story and Subtasks before creation.
- Application can create the Story in Jira.
- Application can create Subtasks automatically attached to the created Story.
- Application displays the created Jira issue keys/links.
- Agent warns when the requested scope does not fit into one sprint.
- A single Story does not generate more than 6 Subtasks by default.
