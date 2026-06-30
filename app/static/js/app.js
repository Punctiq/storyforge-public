(() => {
  const STORAGE_KEY = "storyforge.generate.state.v2";

  let currentDraft = null;
  let currentDrafts = [];
  let currentDraftIndex = 0;
  let currentGenerationUsage = null;
  let currentGenerationMode = "single_story";
  let currentBacklogSummary = "";

  const $ = (id) => document.getElementById(id);

  const fields = {
    projectKey: $("projectKey"),
    issueType: $("issueType"),
    generationMode: $("generationMode"),
    storyIntent: $("storyIntent"),
    implementationProfile: $("implementationProfile"),
    descriptionInput: $("descriptionInput"),
    charCount: $("charCount"),
    generateButton: $("generateButton"),
    regenerateButton: $("regenerateButton"),
    autoGenerateButton: $("autoGenerateButton"),
    clearButton: $("clearButton"),
    insertShortTemplateButton: $("insertShortTemplateButton"),
    insertDetailedTemplateButton: $("insertDetailedTemplateButton"),
    saveDraftButton: $("saveDraftButton"),
    createJiraButton: $("createJiraButton"),
    tokenUsagePanel: $("tokenUsagePanel"),
    tokenUsageTotal: $("tokenUsageTotal"),
    tokenUsagePrompt: $("tokenUsagePrompt"),
    tokenUsageCompletion: $("tokenUsageCompletion"),
    tokenUsageModel: $("tokenUsageModel"),
    tokenUsageSource: $("tokenUsageSource"),
    tokenUsageEstimated: $("tokenUsageEstimated"),
    multiStoryPanel: $("multiStoryPanel"),
    multiStoryTitle: $("multiStoryTitle"),
    multiStorySummary: $("multiStorySummary"),
    multiStoryList: $("multiStoryList"),
    parentIssueLabel: $("parentIssueLabel"),
    readinessIssueLabel: $("readinessIssueLabel"),

    emptyStoryState: $("emptyStoryState"),
    storyOutput: $("storyOutput"),
    sprintFitPill: $("sprintFitPill"),
    storySummary: $("storySummary"),
    storyDescription: $("storyDescription"),
    storyAcceptanceCriteria: $("storyAcceptanceCriteria"),
    storyDefinitionOfDone: $("storyDefinitionOfDone"),
    storyDeliverables: $("storyDeliverables"),
    storyImplementationNotes: $("storyImplementationNotes"),
    architectureConsiderationsList: $("architectureConsiderationsList"),
    dependencyNotesList: $("dependencyNotesList"),
    scopeWarningsList: $("scopeWarningsList"),
    questionsToClarifyList: $("questionsToClarifyList"),
    recommendedFollowupsList: $("recommendedFollowupsList"),
    qualityScoreBadge: $("qualityScoreBadge"),
    qualityReadyValue: $("qualityReadyValue"),
    qualityActionValue: $("qualityActionValue"),
    qualityReasonValue: $("qualityReasonValue"),
    qualityMissingList: $("qualityMissingList"),
    qualityAssumptionsList: $("qualityAssumptionsList"),

    resultGrid: $("resultGrid"),
    requestStatus: $("requestStatus"),
    requestStatusIcon: $("requestStatusIcon"),
    requestStatusTitle: $("requestStatusTitle"),
    requestStatusText: $("requestStatusText"),

    childWorkPanel: $("childWorkPanel"),
    emptySubtasksState: $("emptySubtasksState"),
    emptyChildWorkTitle: $("emptyChildWorkTitle"),
    emptyChildWorkText: $("emptyChildWorkText"),
    subtasksOutput: $("subtasksOutput"),
    subtaskCount: $("subtaskCount"),
    childWorkTitle: $("childWorkTitle"),
  };


  const REQUIREMENT_TEMPLATES = {
    short: {
      default: `Goal:
I want to ...

Scope:
In scope:
- 

Out of scope:
- 

Deliverables:
- 

Validation:
- 

Dependencies / assumptions:
- `,
      terraform_iac: `Goal:
Create a sprint-sized Jira Story for ...

Scope:
In scope:
- Terraform module/code changes:
- Environment instantiation code:
- Variables/locals/outputs:
- Validation:

Out of scope:
- Application configuration:
- CI/CD pipeline implementation:
- Other integrations:

Target environment:
- Cloud/provider:
- Environment:
- Existing resources:
- New resources:

Deliverables:
- main.tf / variables.tf / outputs.tf / locals.tf where appropriate
- Example environment tfvars
- README or usage notes

Validation:
- terraform fmt
- terraform validate
- terraform plan

Open questions:
- `,
      backup_platform: `Goal:
Create a sprint-sized Jira Story for ...

Scope:
In scope:
- Backup platform component:
- Infrastructure/configuration boundary:
- Validation:

Out of scope:
- Full end-to-end platform rollout:
- Backup policy configuration:
- Restore testing beyond this Story:

Target environment:
- Platform:
- Environment:
- Existing dependencies:

Deliverables:
- 
- 

Validation:
- 

Open questions:
- `,
      finops: `Goal:
Create a sprint-sized Jira Story for ...

Scope:
In scope:
- Cost allocation / billing / reporting:
- Tagging or ownership metadata:
- Dashboard/reporting output:

Out of scope:
- Generic infrastructure deployment:
- Unrelated optimization work:

Deliverables:
- 
- 

Validation:
- 

Open questions:
- `,
    },
    detailed: {
      default: `Goal:
I want to ...

Business / delivery reason:
This is needed so that ...

Scope:
In scope:
- 
- 

Out of scope:
- 
- 

Target environment:
- Cloud / platform:
- Environment:
- Existing resources:
- New resources:

Technical approach:
- Tools / technologies:
- Code or module structure:
- Integration boundaries:
- What should not be implemented now:

Deliverables:
- 
- 
- 

Validation / Definition of Done:
- 
- 
- 

Dependencies:
- 
- 

Security / access:
- 

Documentation:
- 

Open questions:
- `,
      terraform_iac: `Goal:
Create a sprint-sized Jira Story for Terraform/IaC delivery.

Business / delivery reason:
This is needed so that infrastructure can be provisioned repeatably, reviewed safely and validated before deployment.

Scope:
In scope:
- Reusable Terraform module:
- Environment instantiation code:
- Variables, locals and outputs:
- Example tfvars:
- Documentation and validation evidence:

Out of scope:
- Application-level configuration:
- DDVE / additional platform components:
- n8n workflow implementation:
- Jenkins pipeline implementation:
- Production handover:

Target environment:
- Cloud/provider:
- Environment:
- Existing VPC/subnets or new network:
- Public/private access requirements:

Technical approach:
- Terraform provider:
- Module boundary:
- Resource types:
- State/backend assumptions:
- Naming/tagging assumptions:

Deliverables:
- main.tf
- variables.tf
- locals.tf
- outputs.tf
- example environment tfvars
- README / usage notes
- fmt / validate / plan evidence

Validation / Definition of Done:
- terraform fmt passes
- terraform validate passes
- terraform plan succeeds
- Useful outputs are exposed
- Jira is updated with implementation notes and validation evidence

Dependencies:
- Cloud account / subscription / project access:
- IAM permissions:
- Existing networking:
- Approved image / instance sizing / disk layout:

Open questions:
- `,
      backup_platform: `Goal:
Create a sprint-sized Jira Story for backup platform delivery.

Business / delivery reason:
This is needed so that the backup platform capability can be implemented or prepared in a controlled and reviewable way.

Scope:
In scope:
- Backup product/component:
- Infrastructure/configuration boundary:
- Access/network/storage assumptions:
- Validation evidence:

Out of scope:
- Full platform rollout:
- Backup policy design:
- Restore campaign:
- Monitoring/reporting integration:
- Automation workflow implementation:

Target environment:
- Platform/cloud:
- Environment:
- Existing dependencies:
- New resources:

Technical approach:
- Product/version:
- Deployment method:
- Integration points:
- Security/access model:

Deliverables:
- 
- 
- 

Validation / Definition of Done:
- 
- 
- 

Dependencies:
- 
- 

Open questions:
- `,
      finops: `Goal:
Create a sprint-sized Jira Story for FinOps delivery.

Business / delivery reason:
This is needed so that cost ownership, allocation, reporting or optimization can become actionable.

Scope:
In scope:
- Cost allocation / ownership model:
- Tagging or metadata requirements:
- Billing/reporting data:
- Dashboard/report output:
- Validation of coverage or accuracy:

Out of scope:
- Generic infrastructure deployment:
- Unrelated platform changes:
- Manual cost investigation without repeatable output:

Target environment:
- Cloud/provider:
- Account/subscription/project:
- Cost data source:
- Reporting destination:

Deliverables:
- 
- 
- 

Validation / Definition of Done:
- 
- 
- 

Dependencies:
- 
- 

Open questions:
- `,
    },
  };

  function currentTemplateProfile() {
    const profile = fields.implementationProfile?.value || "default";
    const intent = fields.storyIntent?.value || "";

    if (profile.includes("terraform") || intent.includes("terraform")) return "terraform_iac";
    if (profile.includes("backup")) return "backup_platform";
    if (intent.includes("finops") || profile.includes("finops")) return "finops";

    return "default";
  }

  function insertRequirementTemplate(kind) {
    if (!fields.descriptionInput) return;

    const profile = currentTemplateProfile();
    const templateSet = REQUIREMENT_TEMPLATES[kind] || REQUIREMENT_TEMPLATES.short;
    const template = templateSet[profile] || templateSet.default;

    const currentValue = fields.descriptionInput.value.trim();

    if (currentValue.length > 0) {
      const shouldAppend = window.confirm(
        "The description already contains text. Press OK to append the template below the existing text, or Cancel to replace it."
      );

      fields.descriptionInput.value = shouldAppend
        ? `${fields.descriptionInput.value.trim()}\n\n---\n\n${template}`
        : template;
    } else {
      fields.descriptionInput.value = template;
    }

    fields.descriptionInput.focus();
    updateCharCount();
    saveState();
  }


  function asTextList(value) {
    if (Array.isArray(value)) {
      return value.filter(Boolean).join("\n");
    }
    return value || "";
  }

  function setQualityClass(element, score) {
    if (!element) return;
    element.classList.remove("quality-not_ready", "quality-needs_clarification", "quality-ready");
    element.classList.add(`quality-${score || "needs_clarification"}`);
  }

  function renderPlainList(element, items) {
    if (!element) return;
    const list = Array.isArray(items) ? items.filter(Boolean) : [];
    if (!list.length) {
      element.innerHTML = "<li>No items recorded.</li>";
      return;
    }
    element.innerHTML = list.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  }

  function textToList(value) {
    if (!value) {
      return [];
    }
    return String(value)
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean);
  }

  function safeStory(draft) {
    return draft?.story || {};
  }

  function safeSubtasks(draft) {
    return Array.isArray(draft?.subtasks) ? draft.subtasks : [];
  }

  function selectedIssueType() {
    return fields.issueType?.value || safeStory(currentDraft).issue_type || "Story";
  }

  function isEpicFlow() {
    return selectedIssueType() === "Epic" || (fields.generationMode?.value || currentGenerationMode) === "epic_breakdown";
  }

  function supportsChildWorkPanel() {
    const issueType = selectedIssueType();
    const generationMode = fields.generationMode?.value || currentGenerationMode || "single_story";

    if (isEpicFlow()) return true;
    if (generationMode === "subtask_expansion") return true;

    return issueType === "Story";
  }

  function normalizeSubtasksForCurrentMode(subtasks) {
    const list = Array.isArray(subtasks) ? subtasks : [];
    return supportsChildWorkPanel() ? list : [];
  }

  function updateChildWorkPanelVisibility(subtasks = safeSubtasks(currentDraft)) {
    const showChildWork = supportsChildWorkPanel();

    fields.childWorkPanel?.classList.toggle("hidden", !showChildWork);
    fields.resultGrid?.classList.toggle("single-result", !showChildWork);

    if (!showChildWork) {
      if (fields.subtaskCount) fields.subtaskCount.textContent = "0";
      if (fields.subtasksOutput) {
        fields.subtasksOutput.innerHTML = "";
        fields.subtasksOutput.classList.add("hidden");
      }
      fields.emptySubtasksState?.classList.add("hidden");
      return;
    }

    if (fields.emptySubtasksState) {
      fields.emptySubtasksState.classList.toggle("hidden", subtasks.length > 0);
    }
    if (fields.subtasksOutput) {
      fields.subtasksOutput.classList.toggle("hidden", subtasks.length === 0);
    }
  }

  function childWorkLabel(plural = true) {
    if (isEpicFlow()) return plural ? "Child Stories" : "Child Story";
    return plural ? "Subtasks" : "Subtask";
  }

  function parentIssueLabel() {
    return selectedIssueType() || safeStory(currentDraft).issue_type || "Item";
  }

  function updateModeAwareUiLabels() {
    const plural = childWorkLabel(true);
    const parent = parentIssueLabel();
    if (fields.parentIssueLabel) fields.parentIssueLabel.textContent = parent;
    if (fields.readinessIssueLabel) fields.readinessIssueLabel.textContent = parent;
    if (fields.childWorkTitle) fields.childWorkTitle.textContent = plural;
    if (fields.emptyChildWorkTitle) fields.emptyChildWorkTitle.textContent = plural;
    if (fields.emptyChildWorkText) {
      fields.emptyChildWorkText.textContent = isEpicFlow()
        ? "Break the Epic into concrete Story-level backlog items. They are saved separately under the Epic."
        : "Break the item into actionable steps with AI assistance.";
    }
    if (fields.createJiraButton) {
      fields.createJiraButton.textContent = isEpicFlow() ? "◆ Publish Epic Only" : "◆ Publish to Jira";
    }

    updateChildWorkPanelVisibility();
  }

  function formatNumber(value) {
    return new Intl.NumberFormat().format(Number(value || 0));
  }

  function renderTokenUsage(usage) {
    currentGenerationUsage = usage || null;

    if (!fields.tokenUsagePanel) return;

    if (!currentGenerationUsage) {
      fields.tokenUsagePanel.classList.add("hidden");
      return;
    }

    fields.tokenUsagePanel.classList.remove("hidden");
    if (fields.tokenUsageTotal) fields.tokenUsageTotal.textContent = formatNumber(currentGenerationUsage.total_tokens);
    if (fields.tokenUsagePrompt) fields.tokenUsagePrompt.textContent = formatNumber(currentGenerationUsage.prompt_tokens);
    if (fields.tokenUsageCompletion) fields.tokenUsageCompletion.textContent = formatNumber(currentGenerationUsage.completion_tokens);
    if (fields.tokenUsageModel) fields.tokenUsageModel.textContent = currentGenerationUsage.model || "unknown";
    if (fields.tokenUsageSource) fields.tokenUsageSource.textContent = currentGenerationUsage.source || "unknown";
    if (fields.tokenUsageEstimated) {
      fields.tokenUsageEstimated.textContent = currentGenerationUsage.estimated ? "Estimated" : "Provider reported";
    }
  }

  function renderMultiStoryPanel(drafts, generationMode, backlogSummary) {
    currentDrafts = Array.isArray(drafts) && drafts.length ? drafts : (currentDraft ? [currentDraft] : []);
    currentGenerationMode = generationMode || "single_story";
    currentBacklogSummary = backlogSummary || "";

    if (!fields.multiStoryPanel) return;

    if (currentDrafts.length <= 1) {
      fields.multiStoryPanel.classList.add("hidden");
      if (fields.multiStoryList) fields.multiStoryList.innerHTML = "";
      return;
    }

    fields.multiStoryPanel.classList.remove("hidden");
    if (fields.multiStoryTitle) {
      fields.multiStoryTitle.textContent = isEpicFlow() ? `1 Epic with ${safeSubtasks(currentDrafts[0]).length} child Stories` : `${currentDrafts.length} generated Stories`;
    }
    if (fields.multiStorySummary) {
      fields.multiStorySummary.textContent = currentBacklogSummary || (isEpicFlow() ? "Save to Backlog stores the Epic and each child Story as linked local backlog items." : "Save to Backlog creates separate local backlog items for each generated Story.");
    }
    if (fields.multiStoryList) {
      fields.multiStoryList.innerHTML = currentDrafts.map((draft, index) => {
        const story = safeStory(draft);
        const subtasks = safeSubtasks(draft);
        const selectedClass = index === currentDraftIndex ? " selected" : "";
        return `
          <button class="multi-story-item${selectedClass}" type="button" data-story-index="${index}" aria-label="Preview generated Story ${index + 1}">
            <span class="chip chip-purple">#${index + 1}</span>
            <div>
              <strong>${escapeHtml(story.summary || `Generated ${parentIssueLabel()} ${index + 1}`)}</strong>
              <small>${subtasks.length} ${escapeHtml(childWorkLabel(true).toLowerCase())} · ${escapeHtml(draft?.requirement_quality?.score || "needs_clarification")}</small>
            </div>
          </button>
        `;
      }).join("");
      fields.multiStoryList.querySelectorAll("[data-story-index]").forEach((button) => {
        button.addEventListener("click", () => selectGeneratedStory(Number(button.dataset.storyIndex || 0)));
      });
    }
  }

  function getGeneratePayload() {
    const generationMode = fields.generationMode?.value || "single_story";
    const storyIntent = fields.storyIntent?.value || "technical_delivery";
    const implementationProfile = fields.implementationProfile?.value || "auto";

    return {
      project_key: fields.projectKey?.value || "CVBOH",
      issue_type: fields.issueType?.value || "Story",
      generation_mode: generationMode,
      story_intent: storyIntent,
      implementation_profile: implementationProfile,

      // Backward compatibility with earlier backend payload.
      template_id: storyIntent,

      description: fields.descriptionInput?.value?.trim() || "",
    };
  }

  function collectEditedDraft() {
    const base = currentDraft || { story: {}, subtasks: [], follow_up_stories: [] };

    return {
      ...base,
      story: {
        ...safeStory(base),
        issue_type: fields.issueType?.value || safeStory(base).issue_type || "Story",
        summary: fields.storySummary?.value || "",
        description: fields.storyDescription?.value || "",
        acceptance_criteria: textToList(fields.storyAcceptanceCriteria?.value),
        definition_of_done: textToList(fields.storyDefinitionOfDone?.value),
        deliverables: textToList(fields.storyDeliverables?.value),
        implementation_notes: textToList(fields.storyImplementationNotes?.value),
      },
      subtasks: normalizeSubtasksForCurrentMode(safeSubtasks(base)),
      follow_up_stories: Array.isArray(base.follow_up_stories) ? base.follow_up_stories : [],
    };
  }

  function persistCurrentDraftEdits() {
    if (!currentDraft) return;
    const edited = collectEditedDraft();
    currentDraft = edited;
    if (Array.isArray(currentDrafts) && currentDrafts.length) {
      currentDrafts[currentDraftIndex] = edited;
    }
  }

  function selectGeneratedStory(index) {
    if (!Array.isArray(currentDrafts) || !currentDrafts[index]) return;
    persistCurrentDraftEdits();
    currentDraftIndex = index;
    currentDraft = currentDrafts[index];
    renderDraft(currentDraft);
    renderMultiStoryPanel(currentDrafts, currentGenerationMode, currentBacklogSummary);
    saveState(false);
  }

  function setButtonLoading(button, isLoading, labelWhenLoading = "Working...") {
    if (!button) return;
    if (isLoading) {
      button.dataset.originalText = button.textContent;
      button.textContent = labelWhenLoading;
      button.disabled = true;
      button.classList.add("is-loading");
    } else {
      button.textContent = button.dataset.originalText || button.textContent;
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  }

  function setRequestStatus(type, title, text) {
    if (!fields.requestStatus) return;

    const normalizedType = type || "info";
    const iconByType = {
      loading: "⏳",
      success: "✅",
      warning: "⚠️",
      error: "❌",
      info: "ℹ️",
    };

    fields.requestStatus.classList.remove(
      "hidden",
      "request-status-loading",
      "request-status-success",
      "request-status-warning",
      "request-status-error",
      "request-status-info"
    );
    fields.requestStatus.classList.add(`request-status-${normalizedType}`);

    if (fields.requestStatusIcon) fields.requestStatusIcon.textContent = iconByType[normalizedType] || iconByType.info;
    if (fields.requestStatusTitle) fields.requestStatusTitle.textContent = title || "Working...";
    if (fields.requestStatusText) fields.requestStatusText.textContent = text || "StoryForge is processing your request.";
  }

  function hideRequestStatus() {
    fields.requestStatus?.classList.add("hidden");
  }

  async function postJson(url, payload) {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
      },
      body: JSON.stringify(payload),
    });

    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      const message =
        data?.error ||
        data?.message ||
        data?.detail ||
        `Request failed with HTTP ${response.status}`;
      throw new Error(message);
    }

    return data;
  }

  async function postJsonWithFallbacks(urls, payload) {
    let lastError = null;

    for (const url of urls) {
      try {
        return await postJson(url, payload);
      } catch (error) {
        lastError = error;
        // Try next endpoint only for missing endpoint/method style failures.
        if (!String(error.message).includes("404") && !String(error.message).includes("405")) {
          throw error;
        }
      }
    }

    throw lastError || new Error("No matching API endpoint found.");
  }

  function renderDraft(draft) {
    currentDraft = draft;
    if (!currentDrafts.length) currentDrafts = draft ? [draft] : [];

    const story = safeStory(draft);
    const subtasks = normalizeSubtasksForCurrentMode(safeSubtasks(draft));
    if (draft && !supportsChildWorkPanel()) draft.subtasks = [];
    updateModeAwareUiLabels();

    const requirementQuality = draft?.requirement_quality || {};
    const qualityScore = requirementQuality.score || "needs_clarification";

    if (fields.qualityScoreBadge) {
      const label =
        qualityScore === "ready"
          ? "Ready"
          : qualityScore === "not_ready"
            ? "Not ready"
            : "Needs clarification";
      fields.qualityScoreBadge.textContent = label;
      setQualityClass(fields.qualityScoreBadge, qualityScore);
    }

    if (fields.qualityReadyValue) {
      fields.qualityReadyValue.textContent = requirementQuality.ready_for_story_generation
        ? `Ready for ${parentIssueLabel()} generation`
        : `Not ready for direct ${parentIssueLabel()} generation`;
    }

    if (fields.qualityActionValue) {
      fields.qualityActionValue.textContent =
        requirementQuality.recommended_action || "Review missing information before creating Jira issues.";
    }

    if (fields.qualityReasonValue) {
      fields.qualityReasonValue.textContent =
        requirementQuality.reason || "No readiness reason recorded.";
    }

    renderPlainList(fields.qualityMissingList, requirementQuality.missing_information);
    renderPlainList(fields.qualityAssumptionsList, requirementQuality.assumptions);

    if (fields.emptyStoryState) fields.emptyStoryState.classList.add("hidden");
    if (fields.storyOutput) fields.storyOutput.classList.remove("hidden");

    if (fields.storySummary) fields.storySummary.value = story.summary || "";
    if (fields.storyDescription) fields.storyDescription.value = story.description || "";
    if (fields.storyAcceptanceCriteria) fields.storyAcceptanceCriteria.value = asTextList(story.acceptance_criteria);
    if (fields.storyDefinitionOfDone) fields.storyDefinitionOfDone.value = asTextList(story.definition_of_done);
    if (fields.storyDeliverables) fields.storyDeliverables.value = asTextList(story.deliverables);
    if (fields.storyImplementationNotes) fields.storyImplementationNotes.value = asTextList(story.implementation_notes);

    const sprintFit = story.sprint_fit || {};
    if (fields.sprintFitPill) {
      const fit = sprintFit.fits_in_one_sprint ? "Fits in 1 sprint ✅" : "Needs split ⚠️";
      const risk = sprintFit.risk_level || "medium";
      fields.sprintFitPill.textContent = `${fit} · ${risk}`;
    }

    const reviewNotes = story.review_notes || {};
    renderPlainList(fields.architectureConsiderationsList, reviewNotes.architecture_considerations);
    renderPlainList(fields.dependencyNotesList, reviewNotes.dependency_notes);
    renderPlainList(fields.scopeWarningsList, reviewNotes.scope_warnings);
    renderPlainList(fields.questionsToClarifyList, reviewNotes.questions_to_clarify);
    renderPlainList(fields.recommendedFollowupsList, reviewNotes.recommended_followups);

    if (fields.subtaskCount) fields.subtaskCount.textContent = String(subtasks.length);
    if (fields.subtasksOutput) {
      fields.subtasksOutput.innerHTML = "";
      subtasks.forEach((subtask, index) => {
        const card = document.createElement("article");
        card.className = "subtask-card";
        card.innerHTML = `
          <div class="subtask-card-header">
            <div class="subtask-index">${index + 1}</div>
            <div>
              <h3>${escapeHtml(subtask.summary || `${childWorkLabel(false)} ${index + 1}`)}</h3>
              <p>${escapeHtml(subtask.description || "")}</p>
            </div>
            <span class="chip chip-purple">${escapeHtml(subtask.size || "M")}</span>
          </div>

          <div class="subtask-sections">
            <div>
              <h4>Acceptance Criteria</h4>
              ${renderList(subtask.acceptance_criteria)}
            </div>
            <div>
              <h4>Definition of Done</h4>
              ${renderList(subtask.definition_of_done)}
            </div>
            <div>
              <h4>Deliverables</h4>
              ${renderList(subtask.deliverables)}
            </div>
            <div class="subtask-review-notes">
              <h4>Recommendations / Watch-outs</h4>
              ${renderList(subtask.review_notes)}
            </div>
          </div>
        `;
        fields.subtasksOutput.appendChild(card);
      });
    }

    updateChildWorkPanelVisibility(subtasks);

    saveState(false);
  }

  function renderList(items) {
    const list = Array.isArray(items) ? items : [];
    if (!list.length) {
      return `<p class="muted">No items.</p>`;
    }
    return `<ul>${list.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  async function generateDraft(triggerButton) {
    const payload = getGeneratePayload();

    if (!payload.description) {
      alert("Please describe what you want to build before generating a draft.");
      fields.descriptionInput?.focus();
      return;
    }

    setRequestStatus(
      "loading",
      "Generating draft...",
      "StoryForge is calling the AI provider and structuring the Jira item. This can take a few seconds."
    );
    setButtonLoading(triggerButton, true, "Generating...");

    try {
      const data = await postJson("/api/generate", payload);
      const draft = data?.draft || data;
      const drafts = Array.isArray(data?.drafts) && data.drafts.length ? data.drafts : [draft];
      currentDrafts = drafts;
      currentDraftIndex = 0;
      currentGenerationMode = data?.generation_mode || payload.generation_mode || "single_story";
      currentBacklogSummary = data?.backlog_summary || "";
      renderTokenUsage(data?.generation_usage || draft?.generation_usage || null);
      renderMultiStoryPanel(drafts, currentGenerationMode, currentBacklogSummary);
      renderDraft(draft);
      setRequestStatus(
        "success",
        "Generation completed",
        "The generated Jira item is ready for review below."
      );
    } catch (error) {
      console.error("StoryForge generate failed:", error);
      setRequestStatus("error", "Generation failed", error.message || "The draft could not be generated.");
      alert(`Generate failed: ${error.message}`);
    } finally {
      setButtonLoading(triggerButton, false);
    }
  }

  async function saveToBacklog() {
    if (!currentDraft) {
      alert("Generate a draft before saving to the local backlog.");
      return;
    }

    persistCurrentDraftEdits();

    const payload = {
      project_key: fields.projectKey?.value || "CVBOH",
      issue_type: fields.issueType?.value || "Story",
      generation_mode: fields.generationMode?.value || currentGenerationMode || "single_story",
      story_intent: fields.storyIntent?.value || "technical_delivery",
      implementation_profile: fields.implementationProfile?.value || "auto",
      template_id: fields.storyIntent?.value || "technical_delivery",
      description: fields.descriptionInput?.value?.trim() || "",
      draft: currentDraft,
      drafts: currentDrafts.length ? currentDrafts : [currentDraft],
      status: "Draft",
      generation_usage: currentGenerationUsage || {},
    };

    setRequestStatus("loading", "Saving to backlog...", "StoryForge is saving the current draft and related items locally.");
    setButtonLoading(fields.saveDraftButton, true, "Saving to Backlog...");

    try {
      const data = await postJson("/api/backlog/save", payload);
      const items = Array.isArray(data?.items) ? data.items : (data?.item ? [data.item] : []);
      const itemId = items[0]?.id;
      const message = items.length > 1
        ? `${items.length} backlog items saved to the local StoryForge backlog. Open the first one now for review?`
        : "Draft saved to the local StoryForge backlog. Open it now for review?";
      const shouldOpen = window.confirm(message);

      if (shouldOpen && itemId) {
        window.location.href = `/backlog/${itemId}`;
        return;
      }

      setRequestStatus("success", "Saved to backlog", `${items.length || 1} backlog item${(items.length || 1) === 1 ? "" : "s"} saved successfully.`);
      saveState(false);
    } catch (error) {
      console.error("StoryForge backlog save failed:", error);
      setRequestStatus("error", "Backlog save failed", error.message || "The draft could not be saved to the backlog.");
      alert(`Backlog save failed: ${error.message}`);
    } finally {
      setButtonLoading(fields.saveDraftButton, false);
    }
  }

  async function createInJira() {
    if (!currentDraft) {
      alert("Generate a draft first.");
      return;
    }

    persistCurrentDraftEdits();

    const payload = {
      project_key: fields.projectKey?.value || "CVBOH",
      issue_type: fields.issueType?.value || "Story",
      generation_mode: fields.generationMode?.value || currentGenerationMode || "single_story",
      story_intent: fields.storyIntent?.value || "technical_delivery",
      implementation_profile: fields.implementationProfile?.value || "auto",
      template_id: fields.storyIntent?.value || "technical_delivery",
      draft: currentDraft,
    };

    const directPublishNote = currentDrafts.length > 1
      ? "\n\nNote: Direct Jira publish creates only the currently previewed item. Use Save to Backlog to preserve the full generated hierarchy."
      : "";
    const confirmed = confirm(
      isEpicFlow()
        ? `Create 1 Epic only in Jira project ${payload.project_key}? Child Stories should be saved/reviewed from the local backlog first.${directPublishNote}`
        : supportsChildWorkPanel()
          ? `Create 1 ${fields.issueType?.value || "Story"} and ${safeSubtasks(payload.draft).length} Subtasks in Jira project ${payload.project_key}?${directPublishNote}`
          : `Create 1 ${fields.issueType?.value || "Task"} in Jira project ${payload.project_key}?${directPublishNote}`
    );

    if (!confirmed) {
      return;
    }

    setRequestStatus("loading", "Publishing to Jira...", "StoryForge is creating the Jira issue. Please keep this page open until it finishes.");
    setButtonLoading(fields.createJiraButton, true, "Creating in Jira...");

    try {
      const data = await postJsonWithFallbacks(
        ["/api/jira/create", "/api/create", "/api/create-jira", "/api/issues/create"],
        payload
      );

      const storyKey = data?.story?.key || data?.jira_result?.story?.key || "Story created";
      const subtaskKeys =
        data?.subtasks?.map((item) => item.key).filter(Boolean) ||
        data?.jira_result?.subtasks?.map((item) => item.key).filter(Boolean) ||
        [];
      const childKeys =
        data?.child_issues?.map((item) => item.key).filter(Boolean) ||
        data?.jira_result?.child_issues?.map((item) => item.key).filter(Boolean) ||
        [];
      const secondaryKeys = childKeys.length ? childKeys : subtaskKeys;

      setRequestStatus(
        "success",
        "Published to Jira",
        `${storyKey}${secondaryKeys.length ? ` plus ${secondaryKeys.length} child item${secondaryKeys.length === 1 ? "" : "s"}` : ""} created successfully.`
      );
      alert(`Created successfully:\n${storyKey}${secondaryKeys.length ? "\n" + secondaryKeys.join("\n") : ""}`);
      saveState(false);
    } catch (error) {
      console.error("StoryForge Jira create failed:", error);
      setRequestStatus("error", "Jira publish failed", error.message || "The Jira issue could not be created.");
      alert(`Jira create failed: ${error.message}`);
    } finally {
      setButtonLoading(fields.createJiraButton, false);
    }
  }

  function updateCharCount() {
    if (!fields.charCount || !fields.descriptionInput) return;
    fields.charCount.textContent = String(fields.descriptionInput.value.length);
  }

  function saveState(showToast = true) {
    persistCurrentDraftEdits();
    const state = {
      project_key: fields.projectKey?.value || "",
      issue_type: fields.issueType?.value || "Story",
      current_draft_index: currentDraftIndex,
      generation_mode: fields.generationMode?.value || currentGenerationMode || "single_story",
      story_intent: fields.storyIntent?.value || "",
      implementation_profile: fields.implementationProfile?.value || "",
      description: fields.descriptionInput?.value || "",
      draft: currentDraft ? collectEditedDraft() : null,
      drafts: currentDrafts.length ? currentDrafts : [],
      generation_usage: currentGenerationUsage,
      backlog_summary: currentBacklogSummary,
    };

    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));

    if (showToast) {
      alert("Draft saved locally in this browser.");
    }
  }

  function restoreState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;

      const state = JSON.parse(raw);

      if (fields.projectKey && state.project_key) fields.projectKey.value = state.project_key;
      if (fields.issueType && state.issue_type) fields.issueType.value = state.issue_type;
      if (fields.generationMode && state.generation_mode) fields.generationMode.value = state.generation_mode;
      if (fields.storyIntent && state.story_intent) fields.storyIntent.value = state.story_intent;
      if (fields.implementationProfile && state.implementation_profile) {
        fields.implementationProfile.value = state.implementation_profile;
      }
      if (fields.descriptionInput && state.description) fields.descriptionInput.value = state.description;

      updateCharCount();

      if (state.generation_usage) {
        renderTokenUsage(state.generation_usage);
      }

      if (Array.isArray(state.drafts) && state.drafts.length) {
        currentDrafts = state.drafts;
        currentDraftIndex = Number.isInteger(state.current_draft_index) ? state.current_draft_index : 0;
        if (!currentDrafts[currentDraftIndex]) currentDraftIndex = 0;
        currentGenerationMode = state.generation_mode || "single_story";
        currentBacklogSummary = state.backlog_summary || "";
        renderMultiStoryPanel(currentDrafts, currentGenerationMode, currentBacklogSummary);
      }

      if (Array.isArray(currentDrafts) && currentDrafts.length) {
        renderDraft(currentDrafts[currentDraftIndex] || currentDrafts[0]);
      } else if (state.draft) {
        renderDraft(state.draft);
      }
    } catch (error) {
      console.warn("Could not restore StoryForge local state:", error);
    }
  }

  function clearAll() {
    currentDraft = null;
    currentDrafts = [];
    currentDraftIndex = 0;
    currentGenerationUsage = null;
    currentGenerationMode = "single_story";
    currentBacklogSummary = "";
    renderTokenUsage(null);
    hideRequestStatus();

    if (fields.descriptionInput) fields.descriptionInput.value = "";
    updateCharCount();

    if (fields.storySummary) fields.storySummary.value = "";
    if (fields.storyDescription) fields.storyDescription.value = "";
    if (fields.storyAcceptanceCriteria) fields.storyAcceptanceCriteria.value = "";
    if (fields.storyDefinitionOfDone) fields.storyDefinitionOfDone.value = "";
    if (fields.storyDeliverables) fields.storyDeliverables.value = "";
    if (fields.storyImplementationNotes) fields.storyImplementationNotes.value = "";
    if (fields.sprintFitPill) fields.sprintFitPill.textContent = "Not generated";

    renderPlainList(fields.architectureConsiderationsList, []);
    renderPlainList(fields.dependencyNotesList, []);
    renderPlainList(fields.scopeWarningsList, []);
    renderPlainList(fields.questionsToClarifyList, []);
    renderPlainList(fields.recommendedFollowupsList, []);

    if (fields.subtasksOutput) fields.subtasksOutput.innerHTML = "";
    if (fields.subtaskCount) fields.subtaskCount.textContent = "0";

    renderMultiStoryPanel([], "single_story", "");

    fields.emptyStoryState?.classList.remove("hidden");
    fields.storyOutput?.classList.add("hidden");
    updateChildWorkPanelVisibility([]);

    localStorage.removeItem(STORAGE_KEY);
  }

  function bindEvents() {
    fields.descriptionInput?.addEventListener("input", () => {
      updateCharCount();
      saveState(false);
    });

    fields.projectKey?.addEventListener("change", () => saveState(false));
    fields.issueType?.addEventListener("change", () => { updateModeAwareUiLabels(); saveState(false); });
    fields.generationMode?.addEventListener("change", () => { updateModeAwareUiLabels(); saveState(false); });
    fields.storyIntent?.addEventListener("change", () => saveState(false));
    fields.implementationProfile?.addEventListener("change", () => saveState(false));

    fields.insertShortTemplateButton?.addEventListener("click", () => insertRequirementTemplate("short"));
    fields.insertDetailedTemplateButton?.addEventListener("click", () => insertRequirementTemplate("detailed"));

    fields.generateButton?.addEventListener("click", () => generateDraft(fields.generateButton));
    fields.regenerateButton?.addEventListener("click", () => generateDraft(fields.regenerateButton));
    fields.autoGenerateButton?.addEventListener("click", () => generateDraft(fields.autoGenerateButton));
    fields.clearButton?.addEventListener("click", clearAll);
    fields.saveDraftButton?.addEventListener("click", saveToBacklog);
    fields.createJiraButton?.addEventListener("click", createInJira);
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    restoreState();
    updateModeAwareUiLabels();
    updateCharCount();
  });
})();
