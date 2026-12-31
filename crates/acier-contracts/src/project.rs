//! Project snapshot, project file, revisions, and draft library contracts.
//!
//! Mirrors `desktop/src/services/contracts/project.ts`.
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::{
    geometry::{AiRetouchArchiveCheck, PanelReport},
    mechanics::{HistoryRecord, Run},
    primitives::{
        check_nonempty, check_sha256, ExtraFields, LoadsInput, MaterialInput, MechanicalInput,
        OptionalField, Raster, SettingsInput, Site, SupportKind,
    },
    ContractError, Validate,
};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SourceFile {
    pub path: String,
    pub sha256: String,
    pub original_name: String,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub catalog: OptionalField<Value>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for SourceFile {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("source.path", &self.path)?;
        if self.path.starts_with('/') || self.path.starts_with('\\') || self.path.split(['/', '\\']).any(|s| s == "..") {
            return Err(ContractError::validation("source.path", "must be a relative path without '..'"));
        }
        check_sha256("source.sha256", &self.sha256)?;
        check_nonempty("source.original_name", &self.original_name)?;
        if self.original_name.contains('/') || self.original_name.contains('\\') {
            return Err(ContractError::validation("source.original_name", "must not contain path separators"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RevisionSummary {
    pub id: String,
    pub directory: String,
    pub created_utc: String,
    pub settings: SettingsInput,
    pub raster: Raster,
    pub source_sha256: String,
    pub report_sha256: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for RevisionSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("revision.id", &self.id)?;
        check_nonempty("revision.directory", &self.directory)?;
        check_nonempty("revision.created_utc", &self.created_utc)?;
        self.settings.validate()?;
        self.raster.validate()?;
        check_sha256("revision.source_sha256", &self.source_sha256)?;
        check_sha256("revision.report_sha256", &self.report_sha256)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProjectFile {
    pub schema_version: u8,
    pub kind: String,
    pub name: String,
    pub source: SourceFile,
    pub settings: SettingsInput,
    pub raster: Raster,
    pub mechanical: MechanicalInput,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub site: Option<Site>,
    pub active_revision: Option<String>,
    pub dirty: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub created_utc: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub updated_utc: Option<String>,
    pub revisions: Vec<RevisionSummary>,
    pub history: Vec<HistoryRecord>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source_versions: Option<Vec<SourceFile>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source_cursor: Option<u64>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ProjectFile {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("project.schema_version", "must be 1"));
        }
        if self.kind != "AcierCortenProject" {
            return Err(ContractError::validation("project.kind", "must be 'AcierCortenProject'"));
        }
        check_nonempty("project.name", &self.name)?;
        self.source.validate()?;
        self.settings.validate()?;
        self.raster.validate()?;
        self.mechanical.validate()?;
        if let Some(ref site) = self.site {
            site.validate()?;
        }
        if let Some(ref rev) = self.active_revision {
            check_nonempty("project.active_revision", rev)?;
        }
        for rev in &self.revisions {
            rev.validate()?;
        }
        for h in &self.history {
            h.validate()?;
        }
        if let Some(ref versions) = self.source_versions {
            for s in versions {
                s.validate()?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ImportHistoryState {
    pub can_undo: bool,
    pub can_redo: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PendingCommand {
    pub request_id: String,
    pub operation: String,
    pub can_finish: bool,
    pub publication_pending: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DecisionStatus {
    Ready,
    Review,
    Missing,
    Blocked,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DecisionQuestionId {
    DrawingFidelity,
    UsageFit,
    CuttingReadiness,
    InstalledBehavior,
    SupplierAcceptance,
}

pub const DECISION_QUESTION_ORDER: [DecisionQuestionId; 5] = [
    DecisionQuestionId::DrawingFidelity,
    DecisionQuestionId::UsageFit,
    DecisionQuestionId::CuttingReadiness,
    DecisionQuestionId::InstalledBehavior,
    DecisionQuestionId::SupplierAcceptance,
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DecisionQuestion {
    pub id: DecisionQuestionId,
    pub question: String,
    pub status: DecisionStatus,
    pub status_label: String,
    pub summary: String,
    pub missing_proof: Option<String>,
    pub evidence: Vec<String>,
    pub next_action: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for DecisionQuestion {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("decision_question.question", &self.question)?;
        check_nonempty("decision_question.status_label", &self.status_label)?;
        check_nonempty("decision_question.summary", &self.summary)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DecisionCounts {
    pub ready: u64,
    pub review: u64,
    pub missing: u64,
    pub blocked: u64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DecisionSheet {
    pub schema_version: u8,
    pub purpose: String,
    pub no_average_score: bool,
    pub revision_id: Option<String>,
    pub dirty: bool,
    pub overall_status: DecisionStatus,
    pub overall_label: String,
    pub counts: DecisionCounts,
    pub technical_verdict: Option<Value>,
    pub questions: Vec<DecisionQuestion>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for DecisionSheet {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("decision_sheet.schema_version", "must be 1"));
        }
        if self.purpose != "project_decision_sheet" {
            return Err(ContractError::validation("decision_sheet.purpose", "unexpected literal"));
        }
        if !self.no_average_score {
            return Err(ContractError::validation(
                "decision_sheet.no_average_score",
                "must be true",
            ));
        }
        check_nonempty("decision_sheet.overall_label", &self.overall_label)?;
        if self.questions.len() != DECISION_QUESTION_ORDER.len()
            || self
                .questions
                .iter()
                .zip(DECISION_QUESTION_ORDER)
                .any(|(q, expected)| q.id != expected)
        {
            return Err(ContractError::validation(
                "decision_sheet.questions",
                "must contain the 5 decision questions in canonical order",
            ));
        }
        let mut worst = DecisionStatus::Ready;
        for q in &self.questions {
            q.validate()?;
            if q.status > worst {
                worst = q.status;
            }
        }
        if self.overall_status != worst {
            return Err(ContractError::validation(
                "decision_sheet.overall_status",
                "must equal the worst status among the 5 questions",
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProjectSnapshot {
    pub path: String,
    pub project: ProjectFile,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub decision_sheet: Option<DecisionSheet>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub import_history_state: Option<ImportHistoryState>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub ai_retouch_archives: Option<Vec<AiRetouchArchiveCheck>>,
    pub panels: Vec<PanelReport>,
    pub runs: Vec<Run>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub variant_studies: Option<Vec<Value>>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub recipe: OptionalField<Value>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub journal_context_sha256: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub review_projection_version: Option<u8>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub journal_recovery: OptionalField<Value>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub pending_command: OptionalField<PendingCommand>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub pending_save: OptionalField<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub settings_base_sha256: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub settings_drafts: Option<Vec<Value>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub original_image: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ProjectSnapshot {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("snapshot.path", &self.path)?;
        self.project.validate()?;
        if let Some(ref ds) = self.decision_sheet {
            ds.validate()?;
        }
        if let Some(ref archives) = self.ai_retouch_archives {
            for a in archives {
                a.validate()?;
            }
        }
        for p in &self.panels {
            p.validate()?;
        }
        for r in &self.runs {
            r.validate()?;
        }
        if let Some(ref h) = self.journal_context_sha256 {
            check_sha256("snapshot.journal_context_sha256", h)?;
        }
        if let Some(v) = self.review_projection_version {
            if v != 1 {
                return Err(ContractError::validation("snapshot.review_projection_version", "must be 1"));
            }
        }
        if let Some(ref h) = self.settings_base_sha256 {
            check_sha256("snapshot.settings_base_sha256", h)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DraftSummary {
    pub updated_utc: Option<String>,
    pub source_name: String,
    pub source_sha256: String,
    pub origin_name: Option<String>,
    pub revision: Option<String>,
    pub dirty: bool,
    pub settings: SettingsInput,
    pub raster: Raster,
    pub material: MaterialInput,
    pub support: SupportKind,
    pub loads: LoadsInput,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for DraftSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("draft.summary.source_name", &self.source_name)?;
        check_sha256("draft.summary.source_sha256", &self.source_sha256)?;
        self.settings.validate()?;
        self.raster.validate()?;
        self.material.validate()?;
        self.loads.validate()?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "state", rename_all = "snake_case")]
pub enum DraftEntry {
    Incomplete {
        path: String,
        name: String,
        error: String,
        #[serde(flatten)]
        extra: ExtraFields,
    },
    Ready {
        path: String,
        name: String,
        created_utc: String,
        summary: DraftSummary,
        #[serde(flatten)]
        extra: ExtraFields,
    },
    Recoverable {
        path: String,
        name: String,
        created_utc: String,
        summary: DraftSummary,
        #[serde(flatten)]
        extra: ExtraFields,
    },
}

impl Validate for DraftEntry {
    fn validate(&self) -> Result<(), ContractError> {
        match self {
            Self::Incomplete { path, name, error, .. } => {
                check_nonempty("draft.path", path)?;
                check_nonempty("draft.name", name)?;
                check_nonempty("draft.error", error)
            }
            Self::Ready { path, name, created_utc, summary, .. }
            | Self::Recoverable { path, name, created_utc, summary, .. } => {
                check_nonempty("draft.path", path)?;
                check_nonempty("draft.name", name)?;
                check_nonempty("draft.created_utc", created_utc)?;
                summary.validate()
            }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DraftList {
    pub directory: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub pending_creations: Option<Vec<Value>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub unreadable_creations: Option<Vec<Value>>,
    pub drafts: Vec<DraftEntry>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for DraftList {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("draft_list.directory", &self.directory)?;
        for d in &self.drafts {
            d.validate()?;
        }
        Ok(())
    }
}
