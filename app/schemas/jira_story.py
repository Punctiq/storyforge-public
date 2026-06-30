from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


RiskLevel = Literal["low", "medium", "high"]
Size = Literal["S", "M", "L"]


class SprintFit(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fits_in_one_sprint: bool = True
    risk_level: RiskLevel = "medium"
    reason: str = ""
    risk_factors: list[str] = Field(default_factory=list)
    recommendation: str = ""

    @field_validator("risk_level", mode="before")
    @classmethod
    def normalize_risk_level(cls, value):
        if not isinstance(value, str):
            return "medium"

        normalized = value.strip().lower()
        if normalized in {"low", "medium", "high"}:
            return normalized

        return "medium"


class ReviewNotes(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    architecture_considerations: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("architecture_considerations", "architectureConsiderations", "architecture"),
    )
    dependency_notes: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("dependency_notes", "dependencyNotes", "dependencies"),
    )
    scope_warnings: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("scope_warnings", "scopeWarnings", "warnings"),
    )
    questions_to_clarify: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("questions_to_clarify", "questionsToClarify", "questions"),
    )
    recommended_followups: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("recommended_followups", "recommendedFollowups", "followups", "follow_ups"),
    )


ReadinessScore = Literal["not_ready", "needs_clarification", "ready"]


class RequirementQuality(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    score: ReadinessScore = "needs_clarification"
    ready_for_story_generation: bool = False
    reason: str = ""
    missing_information: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("missing_information", "missingInformation"),
    )
    assumptions: list[str] = Field(default_factory=list)
    recommended_action: str = Field(
        default="Clarify missing information before implementation.",
        validation_alias=AliasChoices("recommended_action", "recommendedAction"),
    )
    suggested_mode: str = Field(
        default="discovery_story",
        validation_alias=AliasChoices("suggested_mode", "suggestedMode"),
    )

    @field_validator("score", mode="before")
    @classmethod
    def normalize_score(cls, value):
        if not isinstance(value, str):
            return "needs_clarification"

        normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
        if normalized in {"low", "not_ready", "notready"}:
            return "not_ready"
        if normalized in {"medium", "needs_clarification", "needs_clarification"}:
            return "needs_clarification"
        if normalized in {"high", "ready"}:
            return "ready"

        return "needs_clarification"


class GeneratedStory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    issue_type: Literal["Story", "Task", "Bug", "Epic"] = "Story"
    summary: str = Field(validation_alias=AliasChoices("summary", "title", "name"))
    description: str = ""
    acceptance_criteria: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("acceptance_criteria", "acceptanceCriteria"),
    )
    definition_of_done: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("definition_of_done", "definitionOfDone", "dod"),
    )
    deliverables: list[str] = Field(default_factory=list)
    implementation_notes: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("implementation_notes", "implementationNotes"),
    )
    sprint_fit: SprintFit = Field(default_factory=SprintFit)
    review_notes: ReviewNotes = Field(default_factory=ReviewNotes)


class GeneratedSubtask(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    issue_type: Literal["Sub-task", "Story", "Task", "Bug"] = "Sub-task"
    summary: str = Field(validation_alias=AliasChoices("summary", "title", "name"))
    description: str = ""
    acceptance_criteria: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("acceptance_criteria", "acceptanceCriteria"),
    )
    definition_of_done: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("definition_of_done", "definitionOfDone", "dod"),
    )
    deliverables: list[str] = Field(default_factory=list)
    size: Size = "M"
    review_notes: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("review_notes", "reviewNotes", "watch_outs", "watchouts"),
    )

    @field_validator("size", mode="before")
    @classmethod
    def normalize_size(cls, value):
        if not isinstance(value, str):
            return "M"

        normalized = value.strip().upper()
        if normalized in {"S", "M", "L"}:
            return normalized

        return "M"


class GeneratedJiraDraft(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    story: GeneratedStory
    requirement_quality: RequirementQuality = Field(default_factory=RequirementQuality)
    subtasks: list[GeneratedSubtask] = Field(
        default_factory=list,
        validation_alias=AliasChoices("subtasks", "sub_tasks", "tasks"),
    )
    follow_up_stories: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("follow_up_stories", "follow_up", "followUpStories"),
    )


class GenerateRequest(BaseModel):
    description: str
    project_key: str | None = None
    # Backward compatibility with the first MVP UI.
    template_id: str | None = None
    # New model: Story Intent decides the nature of work; Implementation Profile decides the technical area.
    story_intent: str = "technical_delivery"
    implementation_profile: str = "auto"
    # Generation Mode decides whether StoryForge should return one Story or a multi-Story backlog.
    generation_mode: str = "single_story"
    issue_type: str = "Story"


class CreateJiraRequest(BaseModel):
    project_key: str
    draft: GeneratedJiraDraft
